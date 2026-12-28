"""DiveDesk voice-first layer: talk, don't touch.

Mic -> energy VAD -> WAV -> Gemini transcription (user's own key) ->
wake/stop/yes-no logic -> agent task with voice approval + spoken
progress. Optional deps (sounddevice, numpy, pyttsx3) are imported
lazily; every pure function here is testable without a microphone.
"""
import base64
import io
import json
import math
import os
import struct
import urllib.request
import wave

from . import languages
from .gemini import DEFAULT_MODEL, call_generate_content, model_url

SAMPLE_RATE = 16000
FRAME_MS = 30
SILENCE_MS = 1200          # stop recording after ~1.2s of silence
MAX_UTTERANCE_MS = 20000   # hard cap per utterance
INSTALL_NOTE = ("Voice needs: pip install sounddevice numpy pyttsx3 "
                "(plus pillow pyautogui for hands)")

WAKE_WORDS = ["divedesk", "dive desk", "শোনো", "হ্যালো ডাইভডেস্ক",
              "হ্যালো dive desk", "hello divedesk"]
STOP_WORDS = ["থামো", "stop", "বন্ধ করো", "বন্ধ", "থাম"]
YES_WORDS = ["হ্যাঁ", "হ্যা", "yes", "করো", "ঠিক আছে", "ok", "okay",
             "allow"]
NO_WORDS = ["না", "no", "থামো", "করো না", "বন্ধ", "cancel"]


class VoiceDepsMissing(RuntimeError):
    pass


# ---------- pure audio helpers (no mic needed) ----------

def frame_rms(frame):
    """RMS energy of one PCM16 frame (bytes or sequence of ints)."""
    if isinstance(frame, (bytes, bytearray)):
        n = len(frame) // 2
        if n == 0:
            return 0.0
        samples = struct.unpack("<%dh" % n, bytes(frame[:n * 2]))
    else:
        samples = list(frame)
        if not samples:
            return 0.0
    return math.sqrt(sum(s * s for s in samples) / len(samples))


def segment_speech(frames, frame_ms=FRAME_MS, threshold=500.0,
                   silence_ms=SILENCE_MS, max_ms=MAX_UTTERANCE_MS):
    """Split PCM frames into utterances by energy VAD.

    Returns [(start_frame, end_frame_exclusive), ...]. An utterance
    starts at the first loud frame and ends after `silence_ms` of
    quiet, or at `max_ms`, whichever comes first.
    """
    silence_frames = max(1, round(silence_ms / frame_ms))
    max_frames = max(1, round(max_ms / frame_ms))
    segments, start, quiet = [], None, 0
    for i, frame in enumerate(frames):
        loud = frame_rms(frame) >= threshold
        if start is None:
            if loud:
                start, quiet = i, 0
            continue
        quiet = 0 if loud else quiet + 1
        if quiet >= silence_frames or (i - start + 1) >= max_frames:
            end = i - quiet + 1 if quiet >= silence_frames else i + 1
            segments.append((start, max(end, start + 1)))
            start, quiet = None, 0
    if start is not None:
        segments.append((start, len(frames)))
    return segments


def wav_bytes_from_pcm(pcm, sample_rate=SAMPLE_RATE):
    """Raw PCM16 mono bytes -> WAV file bytes."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sample_rate)
        w.writeframes(pcm)
    return buf.getvalue()


def calibrate_threshold(rms_samples, floor=200.0, ceiling=2500.0):
    """Noise-floor auto-calibration: threshold above ambient noise.

    Median ambient RMS x 3, clamped. Quiet room -> sensitive;
    noisy room -> threshold rises so fan/road noise is not speech.
    """
    vals = sorted(float(v) for v in (rms_samples or []) if v is not None)
    if not vals:
        return 500.0
    median = vals[len(vals) // 2]
    return max(floor, min(ceiling, median * 3.0 + 80.0))


# ---------- microphone (optional deps, lazy) ----------

def record_utterance(threshold=None, silence_ms=SILENCE_MS,
                     max_ms=MAX_UTTERANCE_MS, sample_rate=SAMPLE_RATE,
                     on_level=None, reopen_retries=2):
    """Wait for speech, record until ~1.2s silence (max 20s).

    Auto-calibrates the noise floor from the first ~0.5s when no
    threshold is given. If the mic stream dies (device unplugged,
    driver hiccup) it reopens and retries instead of crashing.
    on_level(rms) feeds the overlay waveform. Returns WAV bytes.
    """
    try:
        import numpy as np
        import sounddevice as sd
    except ImportError as e:
        raise VoiceDepsMissing(
            f"Microphone libraries missing. {INSTALL_NOTE}") from e
    frame_len = int(sample_rate * FRAME_MS / 1000)
    silence_frames = max(1, round(silence_ms / FRAME_MS))
    max_frames = max(1, round(max_ms / FRAME_MS))
    last_error = None
    for _attempt in range(reopen_retries + 1):
        frames, started, quiet = [], False, 0
        calib, thresh = [], threshold
        try:
            with sd.InputStream(samplerate=sample_rate, channels=1,
                                dtype="int16",
                                blocksize=frame_len) as stream:
                while True:
                    block, _ = stream.read(frame_len)
                    pcm = np.asarray(block, dtype=np.int16).tobytes()
                    rms = frame_rms(pcm)
                    if on_level:
                        try:
                            on_level(rms)
                        except Exception:
                            pass
                    if thresh is None:
                        calib.append(rms)
                        if len(calib) >= 16:  # ~0.5s of ambient
                            thresh = calibrate_threshold(calib)
                        continue
                    loud = rms >= thresh
                    if not started:
                        if not loud:
                            continue
                        started = True
                    frames.append(pcm)
                    quiet = 0 if loud else quiet + 1
                    if quiet >= silence_frames or \
                            len(frames) >= max_frames:
                        break
            return wav_bytes_from_pcm(b"".join(frames), sample_rate)
        except VoiceDepsMissing:
            raise
        except Exception as e:  # device error: reopen and retry
            last_error = e
            continue
    raise RuntimeError(
        f"Microphone error after retries: {last_error}. Check the "
        "mic is plugged in and allowed in Windows Privacy settings.")


# ---------- transcription (user's own Gemini key) ----------

TRANSCRIBE_PROMPT = (
    "Transcribe this audio exactly as spoken. The speaker may use "
    "Bangla, English, or Banglish (Bangla in Latin letters) - preserve "
    "the language and script they used. Reply with the transcript "
    "only, no quotes, no explanation.")


def build_transcribe_request(wav_bytes, model=DEFAULT_MODEL):
    url = model_url(model)
    body = {"contents": [{"parts": [
        {"text": TRANSCRIBE_PROMPT},
        {"inline_data": {"mime_type": "audio/wav",
                         "data": base64.b64encode(wav_bytes).decode()}},
    ]}], "generationConfig": {"temperature": 0.0}}
    return url, body


def _default_transport(url, body, headers):
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                 headers=headers)
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read())


def transcribe_gemini(wav_bytes, api_key, model=DEFAULT_MODEL,
                      transport=None, on_notice=None):
    """WAV bytes -> transcript text. transport(url, body, headers)
    is injectable for tests; 404 walks the fallback model chain."""
    if not api_key:
        raise ValueError("Gemini API key missing - add it in Settings")
    _, body = build_transcribe_request(wav_bytes, model)
    data, _model = call_generate_content(
        api_key, body, model, transport=transport, on_notice=on_notice)
    if isinstance(data, str):
        return data.strip()
    return data["candidates"][0]["content"]["parts"][0]["text"].strip()


def listen_once(api_key, model=DEFAULT_MODEL, on_notice=None, **record_kw):
    """Mic -> transcript. The real hands-free ear."""
    return transcribe_gemini(record_utterance(**record_kw), api_key,
                             model, on_notice=on_notice)


# ---------- speaking (offline SAPI via pyttsx3, else print) ----------

def speak(text, printer=print, lang="en"):
    """Say it out loud if pyttsx3 exists; always print; never crash.
    Best-effort voice selection for the user's language, else default."""
    printer(f"[DiveDesk] {text}")
    try:
        import pyttsx3
        engine = pyttsx3.init()
        want = languages.pack(lang)["tts"]
        for v in engine.getProperty("voices") or []:
            langs = [str(x).lower() for x in (getattr(v, "languages", []) or [])]
            if any(want in x for x in langs) or want in str(
                    getattr(v, "id", "")).lower():
                engine.setProperty("voice", v.id)
                break
        engine.say(str(text))
        engine.runAndWait()
        engine.stop()
        return True
    except Exception:
        return False


# ---------- wake / stop / yes-no (Bangla + English) ----------

def _norm(text):
    return " " + str(text or "").strip().lower() + " "


def _contains(text, words):
    t = _norm(text)
    return any(w.lower() in t for w in words)


def is_wake(text, lang="en"):
    return _contains(text, languages.words(lang, "wake"))


def is_stop(text, lang="en"):
    return _contains(text, languages.words(lang, "stop"))


def strip_wake(text, lang="en"):
    """Remove the wake phrase, return the remaining task (may be '')."""
    out = str(text or "").strip()
    low = out.lower()
    for w in sorted(languages.words(lang, 'wake'), key=len, reverse=True):
        i = low.find(w.lower())
        if i >= 0:
            out = (out[:i] + " " + out[i + len(w):]).strip(" ,।.")
            break
    return out.strip()


def parse_yes_no(text, lang="en"):
    """True=yes, False=no, None=unclear. No wins ties ('করো না')."""
    if not str(text or "").strip():
        return None
    if _contains(text, languages.words(lang, "no")):
        return False
    if _contains(text, languages.words(lang, "yes")):
        return True
    return None


def is_show_mode(text, lang="en"):
    return _contains(text, languages.words(lang, "show"))


def is_do_mode(text, lang="en"):
    return _contains(text, languages.words(lang, "do"))


def is_pause(text, lang="en"):
    return _contains(text, languages.words(lang, "pause"))


def is_resume(text, lang="en"):
    return _contains(text, languages.words(lang, "resume"))


def strip_mode_phrase(text, lang="en"):
    """Detect a Show/Do switch phrase; return (mode|None, rest).

    Only explicit phrases count ("show me", "শুধু দেখাও", "do it",
    "এবার করো"), so a normal task ending in করো never flips mode.
    """
    out = str(text or "").strip()
    for mode in ("show", "do"):
        for w in sorted(languages.words(lang, mode),
                        key=len, reverse=True):
            i = out.lower().find(w.lower())
            if i >= 0:
                rest = (out[:i] + " " + out[i + len(w):]).strip(" ,।.")
                return mode, rest.strip()
    return None, out


# ---------- the hands-free loop ----------

class VoiceLoop:
    """listen -> wake/stop/pause/mode -> task -> spoken progress.

    listen_fn() -> transcript str (or None on timeout/silence)
    run_task_fn(task, approve, on_step) -> {"status":..., "summary":...}
    speak_fn(text), on_status(state), on_mode(mode), on_task(entry)
    optional. Visible UI stays English; speech matches the user.

    interrupt=True: the task runs in a thread while the main thread
    keeps listening, so "থামো"/"pause"/"resume" work MID-TASK and
    approval yes/no is routed to the waiting task. Crash-guarded:
    listen/task exceptions are spoken and the loop keeps listening.
    """

    def __init__(self, listen_fn, run_task_fn, speak_fn=speak,
                 always=False, dry_run=True, stop_flag=None,
                 on_status=None, lang="en", auto_lang=True,
                 mode="do", control=None, on_mode=None, on_task=None,
                 interrupt=False):
        from .control import TaskControl
        self.listen_fn = listen_fn
        self.run_task_fn = run_task_fn
        self.speak_fn = speak_fn
        self.always = always
        self.dry_run = dry_run
        self.stop_flag = stop_flag
        self.on_status = on_status
        self.on_mode = on_mode
        self.on_task = on_task
        self.interrupt = interrupt
        self.control = control or TaskControl()
        self.mode = mode if mode in ("show", "do") else "do"
        self.log = []
        self.lang = lang or 'en'
        self.auto_lang = auto_lang
        self._approval_waiter = None  # queue when interrupting

    def _status(self, state):
        self.log.append(state)
        if self.on_status:
            try:
                self.on_status(state)
            except Exception:
                pass

    def _say(self, text):
        self.log.append(f"say: {text}")
        try:
            self.speak_fn(text, lang=self.lang)
        except TypeError:
            self.speak_fn(text)
        except Exception:
            pass

    def _say_key(self, key, **fmt):
        self._say(languages.say_text(self.lang, key, **fmt))

    def set_mode(self, mode, announce=True):
        if mode in ("show", "do") and mode != self.mode:
            self.mode = mode
            self.log.append(f"mode: {mode}")
            if self.on_mode:
                try:
                    self.on_mode(mode)
                except Exception:
                    pass
            if announce:
                self._say_key("show_mode" if mode == "show"
                              else "do_mode")
        return self.mode

    def _stop(self):
        self.control.request_stop()
        if self.stop_flag:
            os.makedirs(os.path.dirname(self.stop_flag) or ".",
                        exist_ok=True)
            open(self.stop_flag, "w").close()
        self._status("stopped")
        self._say_key("stopped")
        return {"status": "stopped", "log": self.log}

    def make_approve(self):
        """Voice approval: ask aloud, listen, default NO if unclear.
        In interrupt mode the answer comes from the listening thread."""
        def approve(action, reasons):
            self._status("approval")
            self._say_key("approval", action=action.get("action", ""),
                          text=action.get("text", ""))
            if self._approval_waiter is not None:
                import queue as _q
                answer_q = _q.Queue()
                self._approval_waiter.put(answer_q)
                try:
                    answer = answer_q.get(timeout=120)
                except Exception:
                    answer = None
            else:
                try:
                    answer = self.listen_fn()
                except Exception:
                    answer = None
            ok = parse_yes_no(answer, self.lang) is True
            self.log.append(f"approval answer={answer!r} -> {ok}")
            self._say_key("approved" if ok else "refused")
            return ok
        return approve

    def _on_step(self, entry):
        action = entry.get("action", {})
        reason = action.get("reason") or action.get("text") or ""
        if reason:
            self._say(str(reason)[:120])

    def _finish_task(self, task, res):
        status = res.get("status", "")
        if self.on_task:
            try:
                self.on_task({"task": task, "status": status,
                              "summary": res.get("summary", ""),
                              "mode": self.mode})
            except Exception:
                pass
        if status == "done":
            self._say_key("done", summary=res.get("summary", ""))
        elif status == "blocked":
            self._say_key("blocked")
        elif status == "ask":
            self._say(str(res.get("summary", ""))[:200])
        elif status != "stopped":
            self._say(f"{status} {res.get('summary', '')}")
        return status

    def _run_task_interruptible(self, task):
        """Task in a thread; keep listening for stop/pause/approval."""
        import queue as _q
        import threading
        self._approval_waiter = _q.Queue()
        result = {}

        def work():
            try:
                result["res"] = self.run_task_fn(
                    task, self.make_approve(), self._on_step)
            except Exception as e:
                result["res"] = {"status": "error", "summary": str(e)}

        thread = threading.Thread(target=work, daemon=True,
                                  name="divedesk-task")
        thread.start()
        pending_answer_q = None
        while thread.is_alive():
            try:
                pending_answer_q = self._approval_waiter.get_nowait()
            except _q.Empty:
                pass
            try:
                heard = self.listen_fn()
            except Exception:
                heard = None
            if not heard or not str(heard).strip():
                continue
            heard = str(heard).strip()
            self.log.append(f"heard(mid-task): {heard}")
            if is_pause(heard, self.lang):
                self.control.pause()
                self._status("paused")
                self._say_key("paused")
                continue
            if is_resume(heard, self.lang):
                self.control.resume()
                self._status("working")
                self._say_key("resumed")
                continue
            if is_stop(heard, self.lang):
                self.control.request_stop()
                self._say_key("stopped")
                break
            mode, _rest = strip_mode_phrase(heard, self.lang)
            if mode:
                self.set_mode(mode)
                continue
            if pending_answer_q is not None:
                pending_answer_q.put(heard)
                pending_answer_q = None
                continue
            # Anything else mid-task is ignored (not a new task).
        thread.join(timeout=30)
        self._approval_waiter = None
        return result.get("res", {"status": "stopped"})

    def run(self, max_turns=None):
        self.control.reset()
        self._status("listening")
        self._say_key("listening_always" if self.always else "listening")
        turns = 0
        awaiting_task = False
        listen_errors = 0
        while max_turns is None or turns < max_turns:
            turns += 1
            try:
                heard = self.listen_fn()
                listen_errors = 0
            except VoiceDepsMissing:
                raise
            except Exception as e:
                # Crash guard: report, keep listening (bounded).
                listen_errors += 1
                self.log.append(f"listen error: {e}")
                self._say_key("error", error=e)
                if listen_errors >= 5:
                    return {"status": "error", "error": str(e),
                            "log": self.log}
                continue
            if not heard or not str(heard).strip():
                continue
            heard = str(heard).strip()
            self.log.append(f"heard: {heard}")
            if self.auto_lang:
                detected = languages.detect_language(heard, self.lang)
                if detected != self.lang:
                    self.lang = detected
                    self.log.append(f"language: {detected}")
            if is_pause(heard, self.lang):
                self.control.pause()
                self._status("paused")
                self._say_key("paused")
                continue
            if is_resume(heard, self.lang):
                self.control.resume()
                self._status("listening")
                self._say_key("resumed")
                continue
            if is_stop(heard, self.lang):
                return self._stop()
            if not self.always and not awaiting_task and \
                    not is_wake(heard, self.lang):
                self._status("waiting_wake")
                continue
            task = strip_wake(heard, self.lang) \
                if is_wake(heard, self.lang) else heard
            mode, task = strip_mode_phrase(task, self.lang)
            if mode:
                self.set_mode(mode)
            if not task:
                awaiting_task = True
                self._say_key("say_task")
                continue
            awaiting_task = False
            if is_stop(task, self.lang):
                return self._stop()
            self.control.resume()
            self._status("working")
            self._say_key("working", task=task)
            try:
                if self.interrupt:
                    res = self._run_task_interruptible(task)
                else:
                    res = self.run_task_fn(task, self.make_approve(),
                                           self._on_step)
            except Exception as e:
                self._say_key("error", error=e)
                res = {"status": "error", "summary": str(e)}
            if self._finish_task(task, res) == "stopped" or \
                    self.control.stopped:
                return self._stop()
            self._status("listening")
        return {"status": "max_turns", "log": self.log}


def demo_voice():
    """Offline simulated voice loop: wake, task, approval, stop.
    No mic, no key, no internet."""
    heard = iter(["হ্যালো ডাইভডেস্ক",
                  "YouTube-এ lofi music search করো, তারপর message পাঠাও",
                  "হ্যাঁ",
                  "থামো"])
    spoken = []

    def fake_task(task, approve, on_step):
        on_step({"action": {"action": "click",
                            "reason": "search box-এ click করছি"}})
        on_step({"action": {"action": "type", "text": "lofi music",
                            "reason": "lofi music লিখছি"}})
        ok = approve({"action": "click", "text": "Send message"},
                     ["send keyword"])
        if not ok:
            return {"status": "blocked"}
        return {"status": "done",
                "summary": "lofi music search আর message পাঠানো শেষ"}

    loop = VoiceLoop(listen_fn=lambda: next(heard, None),
                     run_task_fn=fake_task,
                     speak_fn=lambda t: spoken.append(t),
                     always=False, dry_run=True, lang='bn')
    result = loop.run(max_turns=10)
    result["spoken"] = spoken
    return result

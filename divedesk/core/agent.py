"""DiveDesk agent loop.

Brain in the cloud (user's own Gemini key), hands on the laptop:
capture a compressed screenshot, ask the model for ONE JSON action,
validate it, check safety, execute (or dry-run), repeat.
"""
import base64
import io
import json
import os
import re
import time
import urllib.request

from . import safety
from .gemini import DEFAULT_MODEL, call_generate_content

ACTIONS = {"click", "type", "key", "scroll", "wait", "done", "ask"}

SYSTEM_PROMPT = """You are DiveDesk, a computer-use agent on a Windows laptop.
You see a screenshot. Reply with ONE JSON object only, no markdown:
{"action":"click|type|key|scroll|wait|done|ask","x":0-1000,"y":0-1000,
 "text":"text to type or key name or question","reason":"short why",
 "risk":"low|high"}
Coordinates are relative: x,y in 0..1000 across the screenshot.
Rules: one small step at a time. Never type passwords, OTPs or PINs -
use action "ask" instead. Mark risk "high" before sending messages,
deleting, paying, buying, or changing settings. When the task is
finished use action "done" with a short summary in text.
The user may write Bangla or English; reasons can be in either."""


class ActionError(ValueError):
    pass


def parse_action(raw):
    """Parse + validate the model's JSON action. Raises ActionError."""
    if isinstance(raw, dict):
        data = raw
    else:
        text = str(raw).strip()
        text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.M).strip()
        start, end = text.find("{"), text.rfind("}")
        if start < 0 or end < start:
            raise ActionError("no JSON object in model reply")
        try:
            data = json.loads(text[start:end + 1])
        except json.JSONDecodeError as e:
            raise ActionError(f"invalid JSON: {e}") from e
    action = str(data.get("action", "")).lower()
    if action not in ACTIONS:
        raise ActionError(f"unknown action: {action!r}")
    out = {"action": action,
           "text": str(data.get("text", "")),
           "reason": str(data.get("reason", "")),
           "target": str(data.get("target", "")),
           "risk": "high" if str(data.get("risk", "low")).lower() == "high" else "low"}
    if action in ("click", "scroll"):
        try:
            x, y = float(data["x"]), float(data["y"])
        except (KeyError, TypeError, ValueError) as e:
            raise ActionError(f"{action} needs numeric x,y") from e
        if not (0 <= x <= 1000 and 0 <= y <= 1000):
            raise ActionError("x,y must be within 0..1000")
        out["x"], out["y"] = x, y
    if action in ("type", "key", "ask") and not out["text"]:
        raise ActionError(f"{action} needs text")
    return out


def scale_coords(x, y, screen_w, screen_h):
    """0..1000 relative coords -> screen pixels, clamped on-screen."""
    x = max(0.0, min(1000.0, float(x)))
    y = max(0.0, min(1000.0, float(y)))
    return (round(x / 1000 * (screen_w - 1)),
            round(y / 1000 * (screen_h - 1)))


def smooth_move_seconds(distance):
    """Tween duration for the real mouse: glide, never teleport."""
    return max(0.25, min(0.9, distance / 1600.0))


def compress_screenshot(img, max_bytes=300_000, max_width=1280):
    """Downscale + JPEG-compress a PIL image under max_bytes."""
    from PIL import Image
    img = img.convert("RGB")
    if img.width > max_width:
        img = img.resize((max_width, round(img.height * max_width / img.width)),
                         Image.LANCZOS)
    quality = 80
    while True:
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=quality)
        data = buf.getvalue()
        if len(data) <= max_bytes or quality <= 25:
            return data
        quality -= 15


def capture_screenshot():
    from PIL import ImageGrab
    return ImageGrab.grab()


def capture_jpeg(screenshot_fn=capture_screenshot):
    """Screenshot -> compressed JPEG, with smaller-size fallback.

    First try normal size; if capture/compress fails, retry once at
    a smaller width (old GPUs / slow machines). Raises only if both
    attempts fail.
    """
    try:
        return compress_screenshot(screenshot_fn())
    except Exception:
        return compress_screenshot(screenshot_fn(), max_bytes=150_000,
                                   max_width=800)


def screen_fingerprint(jpeg_bytes):
    """Cheap hash to tell whether the screen changed after a click."""
    import hashlib
    return hashlib.md5(jpeg_bytes or b"").hexdigest()[:12]


class GeminiBrain:
    """Vision brain via the user's own free Gemini API key."""

    def __init__(self, api_key, model=DEFAULT_MODEL, transport=None,
                 on_notice=None):
        if not api_key:
            raise ValueError("Gemini API key missing - add it in Settings")
        self._key = api_key
        self.model = model or DEFAULT_MODEL
        self.transport = transport
        self.on_notice = on_notice

    def decide(self, task, history, jpeg_bytes):
        prompt = (SYSTEM_PROMPT + f"\n\nTask: {task}\n"
                  f"Steps so far: {json.dumps(history[-6:], ensure_ascii=False)}\n"
                  "Next single action JSON:")
        body = {"contents": [{"parts": [
            {"text": prompt},
            {"inline_data": {"mime_type": "image/jpeg",
                             "data": base64.b64encode(jpeg_bytes).decode()}},
        ]}], "generationConfig": {"temperature": 0.1}}
        data, self.model = call_generate_content(
            self._key, body, self.model, transport=self.transport,
            on_notice=self.on_notice)
        return data["candidates"][0]["content"]["parts"][0]["text"]


class Executor:
    """Executes actions with pyautogui, or only points in Show mode.

    mode="show": NEVER clicks/types - the overlay ring points and
    the reason is explained. mode="do": executes (unless dry_run).
    on_cursor(x, y, kind) fires before click/scroll so the overlay
    ring glides there first; in live mode the real mouse glides too.
    """

    def __init__(self, dry_run=True, screen_size=(1920, 1080),
                 mode="do", on_cursor=None, gui=None):
        self.dry_run = dry_run
        self.screen_size = screen_size
        self.mode = mode if mode in ("show", "do") else "do"
        self.on_cursor = on_cursor
        self._gui = gui
        self._last_pos = (screen_size[0] // 2, screen_size[1] // 2)
        if gui is not None:
            self.dry_run = False
        elif not dry_run and mode == "do":
            try:
                import pyautogui
                pyautogui.FAILSAFE = True  # slam mouse to corner = stop
                self._gui = pyautogui
                self.screen_size = pyautogui.size()
            except ImportError as e:
                raise RuntimeError(
                    "pyautogui not installed. Run: pip install pyautogui"
                ) from e

    @property
    def pointing_only(self):
        return self.mode == "show" or self.dry_run

    def _glide_real_mouse(self, px, py):
        g = self._gui
        dist = ((px - self._last_pos[0]) ** 2 +
                (py - self._last_pos[1]) ** 2) ** 0.5
        tween = getattr(g, "easeInOutQuad", None)
        try:
            g.moveTo(px, py, duration=smooth_move_seconds(dist),
                     tween=tween)
        except TypeError:
            g.moveTo(px, py, duration=smooth_move_seconds(dist))
        self._last_pos = (px, py)

    def execute(self, action):
        kind = action["action"]
        if kind in ("click", "scroll"):
            px, py = scale_coords(action["x"], action["y"],
                                  *self.screen_size)
            action["pixel"] = [px, py]
            if self.on_cursor:
                try:
                    self.on_cursor(px, py, kind)
                except Exception:
                    pass  # overlay must never break execution
        if self.mode == "show":
            return f"show:{kind}"
        if self.dry_run or kind in ("wait", "done", "ask"):
            if kind == "wait" and not self.dry_run:
                time.sleep(1.5)
            return f"{'[dry-run] ' if self.dry_run else ''}{kind}"
        g = self._gui
        if kind == "click":
            self._glide_real_mouse(*action["pixel"])
            g.click(*action["pixel"])
        elif kind == "scroll":
            self._glide_real_mouse(*action["pixel"])
            g.scroll(-600)
        elif kind == "type":
            g.typewrite(action["text"], interval=0.02)
        elif kind == "key":
            g.press(action["text"].lower())
        return kind


def run_agent(task, brain, executor, screenshot_fn=capture_screenshot,
              approve=None, max_steps=25, log_path=None, stop_flag=None,
              on_step=None, control=None, on_status=None,
              verify_click=False, max_errors=3):
    """The loop. approve(action, reasons)->bool gates high-risk steps.

    Crash-guarded: a failing screenshot/brain/executor step is
    reported and the loop continues; only `max_errors` consecutive
    failures end the task with status "error" (never an exception).
    control (TaskControl) honours pause/resume/stop between steps.
    """
    history, log = [], []
    errors = 0

    def emit(entry):
        log.append(entry)
        if on_step:
            try:
                on_step(entry)
            except Exception:
                pass
        if log_path:
            try:
                with open(log_path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(entry, ensure_ascii=False) + "\n")
            except OSError:
                pass

    def status(state):
        if on_status:
            try:
                on_status(state)
            except Exception:
                pass

    for step in range(1, max_steps + 1):
        if control is not None and not control.checkpoint():
            emit({"step": step, "event": "stopped", "reason": "stop"})
            status("stopped")
            return {"status": "stopped", "steps": log}
        if stop_flag and os.path.exists(stop_flag):
            emit({"step": step, "event": "stopped", "reason": "stop flag"})
            status("stopped")
            return {"status": "stopped", "steps": log}
        status("thinking")
        try:
            jpeg = capture_jpeg(screenshot_fn)
            raw = brain.decide(task, history, jpeg)
        except Exception as e:
            errors += 1
            emit({"step": step, "event": "error", "error": str(e)})
            history.append({"error": str(e)})
            if errors >= max_errors:
                status("error")
                return {"status": "error", "summary": str(e),
                        "steps": log}
            continue
        try:
            action = parse_action(raw)
        except ActionError as e:
            errors += 1
            emit({"step": step, "event": "parse_error", "error": str(e)})
            history.append({"error": str(e)})
            if errors >= max_errors:
                status("error")
                return {"status": "error", "summary": str(e),
                        "steps": log}
            continue
        errors = 0
        risk, reasons = safety.classify(action)
        entry = {"step": step, "action": action, "risk": risk,
                 "reasons": reasons, "screenshot_kb": len(jpeg) // 1024,
                 "mode": getattr(executor, "mode", "do")}
        if safety.is_password_action(action) and action["action"] == "type":
            entry["event"] = "refused_password"
            emit(entry)
            return {"status": "refused_password", "steps": log}
        show = getattr(executor, "mode", "do") == "show"
        if risk == "high" and not show and action["action"] not in ("done",):
            status("approval")
            try:
                approved = bool(approve and approve(action, reasons))
            except Exception:
                approved = False
            entry["approved"] = approved
            if not approved:
                entry["event"] = "blocked_no_approval"
                emit(entry)
                return {"status": "blocked", "steps": log}
        status("doing")
        before = screen_fingerprint(jpeg) if verify_click else None
        try:
            entry["event"] = executor.execute(action)
        except Exception as e:
            errors += 1
            entry["event"] = "execute_error"
            entry["error"] = str(e)
            emit(entry)
            history.append({"error": str(e)})
            if errors >= max_errors:
                status("error")
                return {"status": "error", "summary": str(e),
                        "steps": log}
            continue
        if verify_click and action["action"] in ("click", "key"):
            try:
                after = screen_fingerprint(capture_jpeg(screenshot_fn))
                entry["screen_changed"] = after != before
            except Exception:
                entry["screen_changed"] = None
        emit(entry)
        history.append({k: action[k] for k in ("action", "text", "reason")})
        if action["action"] == "done":
            status("done")
            return {"status": "done", "summary": action["text"],
                    "steps": log}
        if action["action"] == "ask":
            return {"status": "ask", "summary": action["text"],
                    "steps": log}
    return {"status": "max_steps", "steps": log}

# DiveDesk

![DiveDesk](assets/banner.svg)

**Voice-first computer use for a 13-year-old 4GB laptop. Don't touch it. Just talk.**

Launch it, then only speak: *"ডাইভডেস্ক, YouTube-এ lofi music search করো"* —
it listens, sees your screen, clicks and types by itself, tells you what
it's doing out loud, asks *"করব? হ্যাঁ বা না বলো"* before anything risky,
and stops when you say *"থামো"*. Hands never touch the laptop.
**The interface is English; your voice can be Bangla or 9 other
languages, and spoken replies match you.**

## Hands-free flow

```
  YOU (voice only)              YOUR OLD LAPTOP             CLOUD (brain)
  "ডাইভডেস্ক, ..."  ──mic──►  VAD records speech   ──WAV──►  Gemini transcribes
  "হ্যাঁ / না"      ◄─speaker─ spoken progress      ◄─JSON─  Gemini vision decides
  "থামো"           ──mic──►  click / type / key             (your free key)
```

## Why it runs on old hardware

Computer-use agents usually need a powerful machine. DiveDesk splits the job:

```
  YOUR OLD LAPTOP (hands)              CLOUD (brain)
  ┌──────────────────────┐   JPEG     ┌────────────────────┐
  │ screenshot, shrunk   │ ─────────► │ Gemini vision      │
  │ to <300 KB           │            │ (your free key)    │
  │                      │ ◄───────── │ one JSON action:   │
  │ click / type / key   │   action   │ click x,y / type…  │
  │ live log + approval  │            └────────────────────┘
  └──────────────────────┘
```

The laptop only captures, compresses, and clicks. All the thinking happens
in the cloud on **your own free Gemini API key** — so 4GB RAM is plenty.

## On-screen presence (v0.3.0)

DiveDesk is visible while it works - its own dark + lime identity:

- **Glowing border** pulses around your screen while the agent is active.
- **AI cursor**: a lime ring with a DiveDesk tag glides smoothly to each
  click point and pulses on click. In live mode the real mouse glides too.
- **Floating pill** (bottom center): live voice waveform, status
  (Listening / Thinking / Working / Done), your task, step toasts, and
  Stop / Pause / Show-Do buttons.
- **Show mode** - say *"show me"* / *"শুধু দেখাও"*: the ring points and
  explains, but **never clicks**. **Do mode** - say *"do it"* /
  *"এবার করো"*: DiveDesk does the task itself.
- **Interrupt anytime**: say *"থামো"* / "stop" mid-task to halt between
  steps, *"একটু থামো"* / "pause" to pause, *"আবার শুরু"* / "resume".
- **Startup self-test**: Brain / Mic / Screen / Hands status cards with
  green-amber-red dots; every problem shows the exact fix step and
  auto-retries once. Also `python -m divedesk selftest`.
- **History** of past tasks, rotating local log, and a
  **Copy debug info** button (API key always hidden).

## Worldwide: 10 languages

English, Bangla, Hindi, Urdu, Arabic, Spanish, Portuguese, French,
German, Indonesian — wake word, stop word, yes/no approval, spoken
replies and UI strings per language, data-driven in
`divedesk/core/languages.py` (add yours with one dict entry). Pick your
language in the UI, or `python -m divedesk voice --lang es`. Bangla /
Hindi / Arabic script is auto-detected from your first sentence.
Transcription always preserves the language you actually spoke.
"Stop" works in every language, always.

## One-click start (Windows)

Double-click **`start-divedesk.bat`** — it creates a venv, installs
everything, and opens the voice UI. First run shows a wizard:
1) free Gemini key page + paste in Settings, 2) mic test,
3) dry-run demo, 4) go live. Your key stays only on your PC.

**Mac / Linux notes:** `python3 -m venv .venv && .venv/bin/pip install
pillow pyautogui sounddevice numpy pyttsx3 && .venv/bin/python -m
divedesk voice --dry-run`. Grant microphone + accessibility/input
permissions when the OS asks; pyautogui needs a real desktop session.

**Accessibility:** big buttons and text, high-contrast dark UI, voice
for everything (no mouse needed after launch), runs on 4GB RAM /
integrated graphics, screenshots compressed <300 KB for slow internet,
offline demo needs no key or connection.

## Quickstart (Windows)

1. Install Python 3.10+ from python.org (tick "Add to PATH").
2. `pip install pillow pyautogui sounddevice numpy pyttsx3`
3. Get a free Gemini API key from Google AI Studio.
4. `python -m divedesk ui` → Settings → paste your key (stored only on
   your PC, in `~/.divedesk/config.json`, never in this repo).
5. Press the big **🎙 Voice Mode** button (or run
   `python -m divedesk voice --dry-run`). It starts listening at once.
   Say **"ডাইভডেস্ক"**, then the task. Say **"থামো"** to stop.
   `--always` skips the wake word. Keep **Dry-run ON** for first runs.
6. Windows may ask for **microphone permission** — allow it for Python,
   or voice mode cannot hear you.

No key yet? See the loop offline:

```
python -m divedesk demo
step 1: [dry-run] click ... risk=low shot=20KB
step 2: [dry-run] type lofi music
step 3: [dry-run] key enter
step 4: [dry-run] wait
step 5: [dry-run] done Searched YouTube for lofi music
demo status: done
```

CLI: `python -m divedesk voice --dry-run` (hands-free) ·
`python -m divedesk voice --mode show` (point only) ·
`python -m divedesk demo-voice` (offline simulated voice loop) ·
`python -m divedesk selftest` ·
`python -m divedesk run "open Notepad and write hello" --dry-run`

## বাংলা quickstart

পুরনো laptop-এও চলবে — মাথা cloud-এ, হাত laptop-এ। Python আর
`pip install pillow pyautogui` বসাও, Google AI Studio থেকে ফ্রি Gemini key
নিয়ে Settings-এ বসাও, বাংলায় বা English-এ কাজ লেখো, Start দাও।
প্রথমবার Dry-run ON রাখো — শুধু দেখাবে, click করবে না।

## Safety rules (built in, not optional)

- **Never types passwords, OTPs, or PINs** — it stops and asks you.
- **Approval required** before send / delete / pay / buy / settings changes
  (English and Bangla risk words both checked).
- **Dry-run is ON by default** on first run.
- **Stop anytime**: Stop button, stop-flag file, or slam the mouse into a
  screen corner (pyautogui failsafe).
- Your API key is stored locally outside the repo and redacted from logs.
- Every step is logged (JSONL) — you can audit exactly what it did.

## Model
Default `gemini-3.8-flash`. If a model is retired (HTTP 404), DiveDesk automatically tries `gemini-3.6-flash`, `gemini-3.5-flash-lite`, then `gemini-3.1-flash-lite` and remembers the one that works.

## Honest limits

- Needs internet and your own free Gemini key; free quotas apply.
- Vision models misclick sometimes. Watch the first runs; keep dry-run on
  for new task types.
- **Not yet tested on the real reference Fujitsu** — demo and tests pass;
  real mic capture, Gemini transcription, Windows/pyautogui runs are the
  next proof step. Background noise can confuse the wake word and VAD.
- No software is 100% problem-free, and DiveDesk does not claim to be.
  What it does: self-test with fix steps, network retry with backoff,
  model fallback, mic auto-reopen, crash guards and a watchdog, so most
  failures recover or explain themselves instead of dying silently.
- Overlay transparency / click-through on Windows is best-effort
  (color-key + WS_EX_TRANSPARENT); on some setups the border/cursor
  windows may capture a click. The floating pill is always clickable.
- Voice needs internet + your key for transcription; speech output is
  offline (Windows SAPI via pyttsx3) and may read Bangla imperfectly.
- It is an assistant, not an autopilot: approvals exist for a reason.

## Roadmap

- Better speech output voices per language
- More language packs (community PRs welcome)
- Local tiny-model fallback for offline simple tasks
- Task recipes (YouTube, Gmail draft, file organise)

## License

MIT. Built by **Moinul Islam** · [moinulstudio.xyz](https://moinulstudio.xyz)

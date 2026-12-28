# Changelog
## v0.3.0 - 2026-12-28
- On-screen overlay (original dark + lime design): pulsing glowing border while active, AI cursor ring + DiveDesk tag that glides to each click point and pulses, bottom-center floating pill with voice waveform, English status, task, step toasts, Stop/Pause/Show-Do buttons; Windows click-through best-effort (WS_EX_TRANSPARENT), pill always clickable
- Show mode vs Do mode: "show me" / "শুধু দেখাও" points and explains, never clicks; "do it" / "এবার করো" executes; mode cards in UI, `--mode show|do` in CLI
- English-only UI: every visible string, overlay, wizard and error in English; no language picker (voice language auto, Bangla + 9 more understood, spoken replies match the user)
- Main window redesign: hero header with drawn logo mark, Brain/Mic/Screen/Hands status cards, Show/Do cards, history list, big Voice button
- Robustness: startup self-test with exact fix steps + auto-retry once (`selftest` command), network retry with backoff honouring Retry-After (429/5xx/timeout), mic noise-floor auto-calibration + stream auto-reopen, agent/voice crash guards, voice-thread watchdog restart, rotating log in ~/.divedesk/logs, Copy debug info (key hidden), screenshot smaller-size fallback, coordinate clamping, smooth real-mouse glide
- Interrupt mid-task by voice: stop/থামো halts between steps, pause/resume by voice or pill; approval yes/no routed while task runs
- Task history store (~/.divedesk/history.json); first-run wizard progress now persists; 68 tests
## v0.2.1 - 2026-12-28
- Fix HTTP 404: gemini-2.5-flash retired; default model now gemini-3.8-flash everywhere
- Auto-fallback on 404: gemini-3.8-flash -> 3.6-flash -> 3.5-flash-lite -> 3.1-flash-lite, working model remembered in config (brain + transcription)
- HTTP errors now show the API message with a clear Bangla/English hint; saved retired model in config auto-upgrades on load
## v0.2.0 - 2026-12-28
- Voice-first hands-free mode: `python -m divedesk voice` starts listening immediately; say "ডাইভডেস্ক" then the task, "থামো" to stop, `--always` skips the wake word
- Mic capture with energy VAD (speech until ~1.2s silence, max 20s, 16kHz mono), Gemini transcription on the user's own key (Bangla/English/Banglish preserved)
- Spoken progress + voice approval for risky steps (হ্যাঁ/না, unclear = no), pyttsx3 offline speech with print fallback
- Worldwide: 10 language packs (en bn hi ur ar es pt fr de id) for wake/stop/yes-no, spoken replies, UI; language picker, script auto-detect, `--lang`
- One-click `start-divedesk.bat` (venv + deps + voice UI), first-run wizard (key/mic test/dry-run demo/go live), Mac/Linux notes, accessibility (big high-contrast UI)
- UI: big Voice Mode button + শুনছি/কাজ করছি status; offline `demo-voice`; 36 tests
## v0.1.0 - 2026-12-28
- Agent loop: compressed screenshot -> Gemini vision JSON action -> validate -> safety -> execute/dry-run
- Tkinter UI: Bangla/English task, live log, approval dialog, Settings for own free Gemini key
- Safety: never passwords, approval for send/delete/pay/settings, dry-run default, stop flag + corner failsafe
- Offline demo mode, CLI run/demo/ui, 13 tests

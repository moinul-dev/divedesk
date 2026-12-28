"""DiveDesk main window - English UI, dark glass + lime.

Voice input understands Bangla + 9 more languages and spoken
replies match the user, but every visible string here is English.
Layout: hero header with drawn logo mark, live status cards
(Brain/Mic/Screen/Hands from the startup self-test), Show/Do mode
cards, big Voice button, task box, history, log. The overlay
(border + AI cursor + floating pill) mirrors everything on screen.
"""
import os
import threading

from .core import applog, config, selftest
from .core.agent import Executor, GeminiBrain, capture_screenshot, run_agent
from .core.control import TaskControl, Watchdog
from .core.history import HistoryStore
from .core.wizard import AI_STUDIO_URL, Wizard

STOP_FLAG = os.path.join(os.path.expanduser("~/.divedesk"), "STOP")

# Palette - DiveDesk identity: near-black green, lime accent.
BG = "#0a0e0b"
PANEL = "#121a13"
PANEL2 = "#18231a"
EDGE = "#26382a"
LIME = "#a3e635"
LIME_DARK = "#65a30d"
TEXT = "#f2f7ee"
MUTED = "#9db89a"
AMBER = "#facc15"
RED = "#f87171"
FONT = "Segoe UI"


def launch():
    import tkinter as tk
    from tkinter import messagebox, simpledialog

    log = applog.get_logger()
    root = tk.Tk()
    root.title("DiveDesk - talk, don't touch")
    root.geometry("880x800")
    root.minsize(760, 660)
    root.configure(bg=BG)

    cfg0 = config.load()
    control = TaskControl()
    history = HistoryStore()
    state = {"mode": cfg0.get("mode", "do"), "voice_running": False,
             "overlay": None, "watchdog": None}

    # ---------- helpers ----------
    def write(line):
        text = config.redact(str(line))

        def _w():
            log_box.insert("end", text + "\n")
            log_box.see("end")
        root.after(0, _w)
        log.info(text)

    def set_status(text, colour=LIME):
        root.after(0, lambda: status_label.config(text=text, fg=colour))

    def overlay():
        return state["overlay"]

    def ensure_overlay():
        if state["overlay"] is None:
            try:
                from .core.overlay import OverlayState, TkOverlay
                ov_state = OverlayState(mode=state["mode"])
                state["overlay"] = TkOverlay(
                    root, state=ov_state,
                    on_stop=lambda: stop(),
                    on_pause=lambda: toggle_pause(),
                    on_mode=lambda: set_mode(
                        "show" if state["mode"] == "do" else "do"))
            except Exception as e:
                write(f"Overlay unavailable ({e}); continuing without it.")
                state["overlay"] = False
        return state["overlay"] or None

    # ---------- hero header ----------
    header = tk.Frame(root, bg=BG)
    header.pack(fill="x", padx=22, pady=(12, 2))
    logo = tk.Canvas(header, width=64, height=64, bg=BG,
                     highlightthickness=0)
    logo.pack(side="left")
    # Drawn logo mark: lime ring, dive arrow, dot. Original artwork.
    logo.create_oval(6, 6, 58, 58, outline=LIME, width=4)
    logo.create_oval(16, 16, 48, 48, outline=LIME_DARK, width=2)
    logo.create_line(22, 20, 42, 42, fill=LIME, width=5,
                     arrow="last", arrowshape=(12, 14, 6))
    logo.create_oval(28, 28, 36, 36, fill=LIME, outline="")
    title_box = tk.Frame(header, bg=BG)
    title_box.pack(side="left", padx=14)
    tk.Label(title_box, text="DiveDesk", bg=BG, fg=TEXT,
             font=(FONT, 26, "bold")).pack(anchor="w")
    tk.Label(title_box,
             text="Talk. It sees your screen and does the task. "
                  "Built for old 4GB laptops.",
             bg=BG, fg=MUTED, font=(FONT, 11)).pack(anchor="w")
    status_label = tk.Label(header, text="Ready", bg=BG, fg=LIME,
                            font=(FONT, 13, "bold"))
    status_label.pack(side="right", padx=6)

    tk.Label(root,
             text="Voice language: Auto - speak Bangla, English, Hindi, "
                  "Urdu, Arabic, Spanish and more. Replies match you.",
             bg=BG, fg=MUTED, font=(FONT, 10)).pack(
                 anchor="w", padx=22, pady=(2, 8))

    # ---------- status cards (self-test) ----------
    cards = tk.Frame(root, bg=BG)
    cards.pack(fill="x", padx=22)
    card_widgets = {}
    for i, name in enumerate(selftest.CHECKS):
        card = tk.Frame(cards, bg=PANEL, highlightbackground=EDGE,
                        highlightthickness=1)
        card.grid(row=0, column=i, sticky="nsew", padx=4, pady=4)
        cards.columnconfigure(i, weight=1)
        dot = tk.Label(card, text="●", bg=PANEL, fg=MUTED,
                       font=(FONT, 16))
        dot.pack(anchor="w", padx=12, pady=(5, 0))
        tk.Label(card, text=selftest.LABELS[name].split(" (")[0],
                 bg=PANEL, fg=TEXT, font=(FONT, 12, "bold")).pack(
                     anchor="w", padx=12)
        detail = tk.Label(card, text="checking...", bg=PANEL, fg=MUTED,
                          font=(FONT, 9), wraplength=170,
                          justify="left")
        detail.pack(anchor="w", padx=12, pady=(0, 6))
        card_widgets[name] = (dot, detail)

    def apply_self_test(results):
        colours = {"ok": LIME, "warn": AMBER, "fail": RED}
        for name, r in results.items():
            if name in card_widgets:
                dot, detail = card_widgets[name]
                dot.config(fg=colours.get(r["status"], MUTED))
                detail.config(text=r["detail"] or r["status"])
            if r["status"] != "ok":
                write(f"Self-test {r['label']}: {r['status']} - "
                      f"{r['detail']}")
                if r["fix"]:
                    write(f"  Fix: {r['fix']}")
        overall = selftest.overall_status(results)
        if overall == "ok":
            write("Self-test: all systems ready.")
        else:
            write("Self-test finished with warnings - see fixes above. "
                  "DiveDesk still runs; Show mode needs no clicking.")

    def run_self_test_async():
        def work():
            try:
                results = selftest.run_self_test(
                    selftest.default_probes(config.load()))
                root.after(0, lambda: apply_self_test(results))
            except Exception as e:
                write(f"Self-test error: {e}")
        threading.Thread(target=work, daemon=True).start()

    # ---------- first-run wizard (English) ----------
    wizard = Wizard(has_key=bool(cfg0.get("gemini_api_key")),
                    mic_ok=bool(cfg0.get("wizard_mic")),
                    demo_done=bool(cfg0.get("wizard_demo")))
    if not wizard.complete:
        wiz = tk.Frame(root, bg=PANEL2, highlightbackground=LIME_DARK,
                       highlightthickness=1)
        wiz.pack(fill="x", padx=22, pady=10)
        tk.Label(wiz, text="First run setup", bg=PANEL2, fg=LIME,
                 font=(FONT, 13, "bold")).pack(anchor="w", padx=14,
                                               pady=(10, 2))
        tk.Label(wiz, bg=PANEL2, fg=TEXT, font=(FONT, 11),
                 justify="left", text=(
                     "1) Get a free Gemini key and paste it in Settings\n"
                     "2) Mic test    3) Dry-run demo    "
                     "4) Press Voice Mode and just talk")).pack(
                         anchor="w", padx=14)
        wrow = tk.Frame(wiz, bg=PANEL2)
        wrow.pack(anchor="w", padx=14, pady=10)

        def open_key_page():
            import webbrowser
            webbrowser.open(AI_STUDIO_URL)

        def mic_test():
            def work():
                try:
                    from .core.voice import record_utterance
                    write("Mic test: say something...")
                    wav = record_utterance(max_ms=5000)
                    ok = len(wav) > 1000
                    wizard.complete_step("mic", ok)
                    if ok:
                        cfg = config.load(); cfg["wizard_mic"] = True
                        config.save(cfg)
                    write(f"Mic OK ({len(wav) // 1024} KB recorded)"
                          if ok else
                          "Mic: no sound heard. Check Windows Privacy "
                          "> Microphone allows Python.")
                    run_self_test_async()
                except Exception as e:
                    write(f"Mic test failed: {e}")
            threading.Thread(target=work, daemon=True).start()

        def dry_demo():
            from .core.voice import demo_voice
            res = demo_voice()
            for line in res["log"]:
                write(line)
            wizard.complete_step("demo", res["status"] == "stopped")
            cfg = config.load(); cfg["wizard_demo"] = True
            config.save(cfg)
            write("Demo done. Press Voice Mode to go live "
                  "(keep Dry-run ON first).")

        for text, cmd in (("1) Free key page", open_key_page),
                          ("2) Mic test", mic_test),
                          ("3) Dry-run demo", dry_demo)):
            tk.Button(wrow, text=text, command=cmd, bg=PANEL, fg=TEXT,
                      font=(FONT, 11), padx=10, pady=4).pack(
                          side="left", padx=4)

    # ---------- Show / Do mode cards ----------
    mode_row = tk.Frame(root, bg=BG)
    mode_row.pack(fill="x", padx=22, pady=(8, 2))
    mode_cards = {}

    def set_mode(mode):
        state["mode"] = mode
        cfg = config.load()
        cfg["mode"] = mode
        config.save(cfg)
        for m, (card, title, hint) in mode_cards.items():
            active = m == mode
            card.config(bg=PANEL2 if active else PANEL,
                        highlightbackground=LIME if active else EDGE,
                        highlightthickness=2 if active else 1)
            title.config(fg=LIME if active else TEXT,
                         bg=PANEL2 if active else PANEL)
            hint.config(bg=PANEL2 if active else PANEL)
        ov = overlay()
        if ov:
            ov.set_mode(mode)
        write("Mode: " + ("Show - point and explain, never click."
                          if mode == "show" else
                          "Do - DiveDesk does the task itself."))

    for i, (mode, title, hint) in enumerate((
            ("show", "Show", "Point + explain, no clicking"),
            ("do", "Do", "Do the task for me"))):
        card = tk.Frame(mode_row, bg=PANEL, highlightbackground=EDGE,
                        highlightthickness=1, cursor="hand2")
        card.grid(row=0, column=i, sticky="nsew", padx=4)
        mode_row.columnconfigure(i, weight=1)
        t = tk.Label(card, text=title, bg=card["bg"], fg=TEXT,
                     font=(FONT, 16, "bold"))
        t.pack(anchor="w", padx=14, pady=(10, 0))
        h = tk.Label(card, text=hint, bg=card["bg"], fg=MUTED,
                     font=(FONT, 10))
        h.pack(anchor="w", padx=14, pady=(0, 10))
        for widget in (card, t, h):
            widget.bind("<Button-1>", lambda _e, m=mode: set_mode(m))
        mode_cards[mode] = (card, t, h)

    # ---------- task box + dry-run ----------
    tk.Label(root, text="Task (type it, or just use your voice):",
             bg=BG, fg=MUTED, font=(FONT, 10)).pack(
                 anchor="w", padx=22, pady=(10, 2))
    task_box = tk.Entry(root, font=(FONT, 13), bg=PANEL, fg=TEXT,
                        insertbackground=LIME, relief="flat")
    task_box.pack(fill="x", padx=22, ipady=8)
    task_box.insert(0, "Search YouTube for lofi music")

    dry = tk.BooleanVar(value=True)
    tk.Checkbutton(
        root, text="Dry-run (show actions only, do not click) - "
                   "keep ON for first runs",
        variable=dry, bg=BG, fg=TEXT, selectcolor=PANEL,
        activebackground=BG, activeforeground=TEXT,
        font=(FONT, 10)).pack(anchor="w", padx=22, pady=4)

    # ---------- buttons (packed before the expanding
    # history/log area so they are always visible;
    # callbacks late-bound via _actions) ----------
    _actions = {}
    tk.Button(root, text="🎙  Voice Mode (hands-free)",
              command=lambda: voice_mode(), bg=LIME, fg="#0a0e0b",
              font=(FONT, 15, "bold"), relief="flat", pady=10).pack(
                  fill="x", padx=22, pady=(4, 6), side="bottom")
    row = tk.Frame(root, bg=BG)
    row.pack(pady=(0, 14), side="bottom")
    for text, cmd_name, bg, fg in (
            ("▶ Start task", "start_typed", PANEL2, TEXT),
            ("⏸ Pause", "toggle_pause", PANEL2, TEXT),
            ("■ Stop", "stop", "#7f1d1d", "#ffffff"),
            ("Settings (API key)", "settings", PANEL2, TEXT),
            ("Self-test", "run_self_test_async", PANEL2, TEXT),
            ("Copy debug info", "copy_debug", PANEL2, TEXT)):
        cmd = lambda name=cmd_name: _actions[name]()
        tk.Button(row, text=text, command=cmd, bg=bg, fg=fg,
                  font=(FONT, 11), relief="flat", padx=12,
                  pady=6).pack(side="left", padx=4)




    # ---------- history + log ----------
    bottom = tk.Frame(root, bg=BG)
    bottom.pack(fill="both", expand=True, padx=22, pady=6)
    hist_box = tk.Frame(bottom, bg=PANEL, highlightbackground=EDGE,
                        highlightthickness=1)
    hist_box.pack(side="left", fill="y", padx=(0, 8))
    tk.Label(hist_box, text="History", bg=PANEL, fg=LIME,
             font=(FONT, 11, "bold")).pack(anchor="w", padx=10,
                                           pady=(8, 2))
    hist_list = tk.Listbox(hist_box, width=34, height=6, bg=PANEL,
                           fg=TEXT, font=(FONT, 9), relief="flat",
                           highlightthickness=0)
    hist_list.pack(fill="both", expand=True, padx=6, pady=(0, 8))

    def refresh_history():
        def _r():
            hist_list.delete(0, "end")
            for e in history.list(20):
                mark = "✓" if e["status"] == "done" else "•"
                hist_list.insert(
                    "end", f"{mark} [{e['mode']}] {e['task'][:38]}")
        root.after(0, _r)

    log_box = tk.Text(bottom, height=6, font=("Consolas", 9),
                      bg=PANEL, fg=TEXT, relief="flat",
                      highlightbackground=EDGE, highlightthickness=1)
    log_box.pack(side="left", fill="both", expand=True)

    # ---------- actions ----------
    def approve_dialog(action, reasons):
        result, done = {}, threading.Event()

        def ask():
            result["ok"] = messagebox.askyesno(
                "DiveDesk approval",
                f"DiveDesk wants to: {action['action']} "
                f"{action.get('text', '')}\n"
                f"Why: {action.get('reason', '')}\n"
                f"Risk: {', '.join(reasons)}\n\nAllow?")
            done.set()
        root.after(0, ask)
        done.wait(timeout=120)
        return result.get("ok", False)

    def make_executor():
        ov = ensure_overlay()

        def on_cursor(x, y, kind):
            if ov:
                ov.glide_to(x, y, pulse=(kind == "click"))
        return Executor(dry_run=dry.get(), mode=state["mode"],
                        on_cursor=on_cursor)

    def step_handler(entry):
        write(str(entry))
        ov = overlay()
        if ov:
            reason = (entry.get("action", {}).get("reason") or
                      entry.get("event", ""))
            if reason:
                ov.toast(str(reason))

    def status_handler(st):
        labels = {"listening": "Listening...", "thinking": "Thinking...",
                  "doing": "Working...", "working": "Working...",
                  "approval": "Say yes or no", "paused": "Paused",
                  "done": "Done", "stopped": "Stopped",
                  "waiting_wake": "Say DiveDesk",
                  "error": "Something went wrong"}
        set_status(labels.get(st, st))
        ov = overlay()
        if ov:
            ov.set_status("doing" if st == "working" else
                          "idle" if st == "waiting_wake" else st)

    def record_history(entry):
        history.add(entry["task"], entry["status"],
                    entry.get("summary", ""), entry.get("mode", "do"))
        refresh_history()

    def need_key():
        cfg = config.load()
        if not cfg.get("gemini_api_key"):
            messagebox.showwarning(
                "DiveDesk",
                "Add your free Gemini API key in Settings first.")
            return None
        return cfg

    def start_typed():
        cfg = need_key()
        if not cfg:
            return
        control.reset()
        if os.path.exists(STOP_FLAG):
            os.remove(STOP_FLAG)
        brain = GeminiBrain(cfg["gemini_api_key"],
                            cfg.get("model", "gemini-3.8-flash"),
                            on_notice=write)
        executor = make_executor()
        task = task_box.get()
        ov = overlay()
        if ov:
            ov.show()
            ov.set_task(task)
            ov.set_mode(state["mode"])
        write(f"Starting: {task} (mode={state['mode']}, "
              f"dry-run={dry.get()})")

        def work():
            try:
                res = run_agent(task, brain, executor,
                                screenshot_fn=capture_screenshot,
                                approve=approve_dialog,
                                stop_flag=STOP_FLAG, control=control,
                                on_step=step_handler,
                                on_status=status_handler)
                write(f"Finished: {res['status']} "
                      f"{res.get('summary', '')}")
                record_history({"task": task, "status": res["status"],
                                "summary": res.get("summary", ""),
                                "mode": state["mode"]})
            except Exception as e:
                write(f"Error: {e}")
                status_handler("error")
        threading.Thread(target=work, daemon=True).start()

    def stop():
        control.request_stop()
        try:
            os.makedirs(os.path.dirname(STOP_FLAG), exist_ok=True)
            open(STOP_FLAG, "w").close()
        except OSError:
            pass
        state["voice_running"] = False
        status_handler("stopped")
        write("Stop requested.")

    def toggle_pause():
        paused = control.toggle_pause()
        status_handler("paused" if paused else "listening")
        write("Paused. Say resume or press Pause again."
              if paused else "Resumed.")
        return paused

    def settings():
        cfg = config.load()
        key = simpledialog.askstring(
            "Settings",
            "Your free Gemini API key (stored only on this PC):",
            show="*", initialvalue=cfg.get("gemini_api_key", ""))
        if key is not None:
            cfg["gemini_api_key"] = key.strip()
            config.save(cfg)
            write("API key saved locally.")
            run_self_test_async()

    def copy_debug():
        info = applog.debug_info()
        root.clipboard_clear()
        root.clipboard_append(info)
        write("Debug info copied (API key hidden). Paste it anywhere "
              "to report a problem.")

    def voice_mode():
        from .core.voice import VoiceLoop, listen_once, speak
        cfg = need_key()
        if not cfg or state["voice_running"]:
            return
        control.reset()
        if os.path.exists(STOP_FLAG):
            os.remove(STOP_FLAG)
        brain = GeminiBrain(cfg["gemini_api_key"],
                            cfg.get("model", "gemini-3.8-flash"),
                            on_notice=write)
        executor = make_executor()
        ov = overlay()
        if ov:
            ov.show()
            ov.set_mode(state["mode"])
            ov.set_status("listening")

        def run_task(task, approve, on_step):
            executor.mode = state["mode"]
            if ov:
                ov.set_task(task)
            return run_agent(
                task, brain, executor,
                screenshot_fn=capture_screenshot, approve=approve,
                stop_flag=STOP_FLAG, control=control,
                on_step=lambda e: (on_step(e), step_handler(e)),
                on_status=status_handler)

        def listen():
            return listen_once(
                cfg["gemini_api_key"], brain.model, on_notice=write,
                on_level=(ov.push_level if ov else None))

        loop = VoiceLoop(
            listen_fn=listen, run_task_fn=run_task,
            speak_fn=lambda t, lang="en": (write(t),
                                           speak(t, lang=lang)),
            always=False, dry_run=dry.get(), stop_flag=STOP_FLAG,
            lang=cfg.get("language", "en"), mode=state["mode"],
            control=control, interrupt=True,
            on_mode=lambda m: root.after(0, lambda: set_mode(m)),
            on_task=record_history, on_status=status_handler)
        state["voice_running"] = True
        write("Voice Mode: hands-free. Say DiveDesk, then the task. "
              "Say stop to stop, pause to pause, "
              "'show me' / 'do it' to switch mode.")

        def worker():
            loop.run()

        watchdog = Watchdog(
            worker, should_run=lambda: state["voice_running"],
            max_restarts=3,
            on_restart=lambda n, err: write(
                f"Voice thread restarted ({n}/3) after: {err}"),
            on_give_up=lambda errs: (
                write("Voice Mode stopped after repeated errors. "
                      "Press Voice Mode to try again."),
                status_handler("error")))
        state["watchdog"] = watchdog
        watchdog.start()

    _actions.update({"start_typed": start_typed,
                     "toggle_pause": toggle_pause, "stop": stop,
                     "settings": settings,
                     "run_self_test_async": run_self_test_async,
                     "copy_debug": copy_debug})
    set_mode(state["mode"] if state["mode"] in ("show", "do") else "do")
    refresh_history()
    write("DiveDesk ready. Running startup self-test...")
    run_self_test_async()
    root.mainloop()

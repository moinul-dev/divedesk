"""On-screen overlay: DiveDesk's visible presence (original design).

Dark + lime, DiveDesk's own identity: a pulsing lime border while
the agent is active, a glowing ring "AI cursor" that glides to each
click point with a DiveDesk tag, and a bottom-center floating pill
with voice waveform, status, task, and Stop/Pause/Mode buttons.

Pure logic (glide interpolation, waveform levels, toast queue,
state machine) is testable without a display. The Tk windows are
lazy and best-effort: transparency + click-through use Windows
ctypes (WS_EX_TRANSPARENT) when available and degrade gracefully.
The pill is NOT click-through, so its buttons always work.
"""
import math
import queue
import time

LIME = "#a3e635"
LIME_DARK = "#65a30d"
INK = "#0b0f0c"
PANEL = "#111a12"
TEXT = "#f2f7ee"
MUTED = "#9db89a"
TRANSPARENT_KEY = "#010203"  # Windows color-key for see-through parts

STATUSES = ("idle", "listening", "thinking", "doing", "speaking",
            "approval", "paused", "done", "error", "stopped")
ACTIVE_STATUSES = ("listening", "thinking", "doing", "speaking",
                   "approval")


# ---------- pure logic ----------

def ease_in_out(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def glide_points(start, end, steps=24):
    """Smooth eased path from start to end (inclusive), for the ring."""
    steps = max(2, int(steps))
    sx, sy = start
    ex, ey = end
    return [(sx + (ex - sx) * ease_in_out(i / (steps - 1)),
             sy + (ey - sy) * ease_in_out(i / (steps - 1)))
            for i in range(steps)]


def glide_steps_for_distance(distance, fps=60, speed=1600.0):
    """Animation frames so the ring glides, never teleports."""
    seconds = max(0.25, min(0.9, distance / max(1.0, speed)))
    return max(8, int(seconds * fps))


def waveform_levels(rms_history, bars=24, ceiling=6000.0):
    """Recent RMS values -> bar heights 0..1 (newest on the right)."""
    vals = list(rms_history or [])[-bars:]
    vals = [0.0] * (bars - len(vals)) + vals
    return [max(0.04, min(1.0, float(v) / ceiling)) for v in vals]


def synthetic_levels(t, bars=24, active=True):
    """Gentle idle/speaking wave when no mic level is available."""
    amp = 0.55 if active else 0.12
    return [max(0.04, amp * (0.5 + 0.5 * math.sin(t * 6 + i * 0.7)))
            for i in range(bars)]


class ToastQueue:
    """Step toasts near the pill; each lives `ttl` seconds."""

    def __init__(self, ttl=3.5, max_items=3):
        self.ttl = ttl
        self.max_items = max_items
        self._items = []  # (expires_at, text)

    def push(self, text, now=None):
        now = time.time() if now is None else now
        text = str(text or "").strip()
        if not text:
            return
        self._items.append((now + self.ttl, text[:140]))
        self._items = self._items[-self.max_items:]

    def active(self, now=None):
        now = time.time() if now is None else now
        self._items = [(e, t) for e, t in self._items if e > now]
        return [t for _e, t in self._items]


class OverlayState:
    """State machine behind the overlay windows."""

    def __init__(self, mode="do", lang="en"):
        self.status = "idle"
        self.mode = mode if mode in ("show", "do") else "do"
        self.lang = lang
        self.task = ""
        self.cursor = (200.0, 200.0)
        self.cursor_visible = False
        self.pulse = 0          # click pulse counter
        self.levels = []        # recent mic RMS values
        self.toasts = ToastQueue()

    @property
    def border_visible(self):
        return self.status in ACTIVE_STATUSES

    def set_status(self, status):
        if status in STATUSES:
            self.status = status
        return self.status

    def set_mode(self, mode):
        if mode in ("show", "do"):
            self.mode = mode
        return self.mode

    def toggle_mode(self):
        return self.set_mode("show" if self.mode == "do" else "do")

    def set_task(self, task):
        self.task = str(task or "")[:160]

    def move_cursor_to(self, x, y):
        """Glide path for the ring; updates resting position."""
        target = (float(x), float(y))
        dist = math.hypot(target[0] - self.cursor[0],
                          target[1] - self.cursor[1])
        points = glide_points(self.cursor, target,
                              glide_steps_for_distance(dist))
        self.cursor = target
        self.cursor_visible = True
        return points

    def click_pulse(self):
        self.pulse += 1
        return self.pulse

    def push_level(self, rms):
        self.levels.append(float(rms or 0))
        self.levels = self.levels[-48:]

    def bars(self, now=None):
        if self.status == "listening" and self.levels:
            return waveform_levels(self.levels)
        return synthetic_levels(now if now is not None else time.time(),
                                active=self.status in ACTIVE_STATUSES)

    def status_label(self):
        # Visible UI is English only, whatever language is spoken.
        return {"idle": "Say DiveDesk, then your task",
                "listening": "Listening...",
                "thinking": "Thinking...",
                "doing": "Working...",
                "speaking": "Speaking...",
                "approval": "Say yes or no",
                "paused": "Paused",
                "done": "Done",
                "error": "Something went wrong",
                "stopped": "Stopped"}.get(self.status, "Listening...")


# ---------- Tk windows (lazy, best-effort) ----------

def _make_click_through(window):
    """Windows: WS_EX_TRANSPARENT | WS_EX_LAYERED. Else no-op."""
    try:
        import ctypes
        hwnd = window.winfo_id()
        user32 = ctypes.windll.user32
        style = user32.GetWindowLongW(hwnd, -20)  # GWL_EXSTYLE
        user32.SetWindowLongW(hwnd, -20, style | 0x80000 | 0x20)
        return True
    except Exception:
        return False


class TkOverlay:
    """Border + AI cursor + floating pill, driven via a thread-safe
    queue. Call the public methods from any thread; a poll loop on
    the Tk main thread applies them."""

    def __init__(self, root, state=None, on_stop=None, on_pause=None,
                 on_mode=None):
        import tkinter as tk
        self.tk = tk
        self.root = root
        self.state = state or OverlayState()
        self.on_stop, self.on_pause, self.on_mode = on_stop, on_pause, on_mode
        self._queue = queue.Queue()
        self._destroyed = False
        self.screen_w = root.winfo_screenwidth()
        self.screen_h = root.winfo_screenheight()
        self._build_border()
        self._build_cursor()
        self._build_pill()
        self._poll()
        self._animate()

    # -- construction ------------------------------------------------
    def _toplevel(self, w, h, x, y):
        win = self.tk.Toplevel(self.root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.geometry(f"{w}x{h}+{x}+{y}")
        try:
            win.attributes("-transparentcolor", TRANSPARENT_KEY)
            win.configure(bg=TRANSPARENT_KEY)
        except Exception:
            try:
                win.attributes("-alpha", 0.92)
            except Exception:
                pass
            win.configure(bg=INK)
        return win

    def _build_border(self):
        self.border = self._toplevel(self.screen_w, self.screen_h, 0, 0)
        self.border_canvas = self.tk.Canvas(
            self.border, width=self.screen_w, height=self.screen_h,
            bg=TRANSPARENT_KEY, highlightthickness=0)
        self.border_canvas.pack()
        self._border_rect = self.border_canvas.create_rectangle(
            3, 3, self.screen_w - 3, self.screen_h - 3,
            outline=LIME, width=4)
        self.border.withdraw()
        self.border.update_idletasks()
        _make_click_through(self.border)

    def _build_cursor(self):
        self.cursor_win = self._toplevel(170, 72, 160, 160)
        self.cursor_canvas = self.tk.Canvas(
            self.cursor_win, width=170, height=72,
            bg=TRANSPARENT_KEY, highlightthickness=0)
        self.cursor_canvas.pack()
        c = self.cursor_canvas
        self._ring = c.create_oval(6, 6, 42, 42, outline=LIME, width=3)
        self._ring2 = c.create_oval(13, 13, 35, 35, outline=LIME_DARK,
                                    width=2)
        c.create_oval(21, 21, 27, 27, fill=LIME, outline="")
        c.create_rectangle(46, 12, 138, 36, fill=PANEL, outline=LIME)
        c.create_text(92, 24, text="DiveDesk", fill=LIME,
                      font=("Segoe UI", 10, "bold"))
        self.cursor_win.withdraw()
        self.cursor_win.update_idletasks()
        _make_click_through(self.cursor_win)

    def _build_pill(self):
        w, h = 620, 104
        x = max(0, (self.screen_w - w) // 2)
        y = max(0, self.screen_h - h - 48)
        self.pill = self._toplevel(w, h, x, y)
        try:
            self.pill.attributes("-transparentcolor", "")
        except Exception:
            pass
        self.pill.configure(bg=PANEL)
        frame = self.tk.Frame(self.pill, bg=PANEL,
                              highlightbackground=LIME_DARK,
                              highlightthickness=2)
        frame.pack(fill="both", expand=True)
        self.wave = self.tk.Canvas(frame, width=150, height=44, bg=PANEL,
                                   highlightthickness=0)
        self.wave.grid(row=0, column=0, rowspan=2, padx=10, pady=8)
        self.pill_status = self.tk.Label(
            frame, text="DiveDesk", bg=PANEL, fg=LIME,
            font=("Segoe UI", 13, "bold"), anchor="w")
        self.pill_status.grid(row=0, column=1, sticky="w")
        self.pill_task = self.tk.Label(
            frame, text="", bg=PANEL, fg=TEXT, font=("Segoe UI", 10),
            anchor="w", wraplength=300, justify="left")
        self.pill_task.grid(row=1, column=1, sticky="w")
        btns = self.tk.Frame(frame, bg=PANEL)
        btns.grid(row=0, column=2, rowspan=2, padx=8)
        self.mode_btn = self.tk.Button(
            btns, text="Do", width=7, bg=LIME, fg=INK,
            font=("Segoe UI", 10, "bold"),
            command=lambda: self.on_mode and self.on_mode())
        self.mode_btn.pack(side="left", padx=3)
        self.pause_btn = self.tk.Button(
            btns, text="Pause", width=7, bg=PANEL, fg=TEXT,
            font=("Segoe UI", 10),
            command=lambda: self.on_pause and self.on_pause())
        self.pause_btn.pack(side="left", padx=3)
        self.tk.Button(btns, text="Stop", width=7, bg="#7f1d1d",
                       fg="#ffffff", font=("Segoe UI", 10, "bold"),
                       command=lambda: self.on_stop and self.on_stop()
                       ).pack(side="left", padx=3)
        self.toast_label = self.tk.Label(
            frame, text="", bg=PANEL, fg=MUTED, font=("Segoe UI", 9),
            anchor="w", wraplength=560)
        self.toast_label.grid(row=2, column=0, columnspan=3,
                              sticky="w", padx=10)

    # -- thread-safe public API --------------------------------------
    def _send(self, fn, *args):
        self._queue.put((fn, args))

    def set_status(self, status):
        self._send(self._apply_status, status)

    def set_task(self, task):
        self._send(lambda t: (self.state.set_task(t),
                              self.pill_task.config(text=t)), task)

    def set_mode(self, mode):
        self._send(self._apply_mode, mode)

    def set_lang(self, lang):
        self._send(lambda l: setattr(self.state, "lang", l), lang)

    def glide_to(self, x, y, pulse=False):
        self._send(self._glide, float(x), float(y), bool(pulse))

    def toast(self, text):
        self._send(self._toast, text)

    def push_level(self, rms):
        self.state.push_level(rms)  # plain list append, thread-ok

    def show(self):
        self._send(lambda: self.pill.deiconify())

    def hide(self):
        self._send(self._hide_all)

    def destroy(self):
        self._destroyed = True
        self._send(self._destroy_now)

    # -- Tk-thread internals ------------------------------------------
    def _apply_status(self, status):
        self.state.set_status(status)
        self.pill_status.config(text=self.state.status_label())
        if self.state.border_visible:
            self.border.deiconify()
            self.border.lift()
            self.pill.lift()
        else:
            self.border.withdraw()
        if status in ("done", "stopped", "idle"):
            self.cursor_win.withdraw()

    def _apply_mode(self, mode):
        self.state.set_mode(mode)
        self.mode_btn.config(text="Show" if mode == "show" else "Do",
                             bg="#facc15" if mode == "show" else LIME)

    def _toast(self, text):
        self.state.toasts.push(text)
        self.toast_label.config(text="› " + str(text)[:110])

    def _glide(self, x, y, pulse):
        points = self.state.move_cursor_to(x, y)
        self.cursor_win.deiconify()
        self.cursor_win.lift()
        self.pill.lift()

        def step(i=0):
            if self._destroyed or i >= len(points):
                if pulse and not self._destroyed:
                    self._pulse_ring()
                return
            px, py = points[i]
            self.cursor_win.geometry(
                f"+{int(px) - 24}+{int(py) - 24}")
            self.root.after(16, step, i + 1)
        step()

    def _pulse_ring(self, grow=0):
        self.state.click_pulse()
        r = 18 + (grow if grow <= 10 else 20 - grow)
        self.cursor_canvas.coords(self._ring, 24 - r, 24 - r,
                                  24 + r, 24 + r)
        if grow < 20 and not self._destroyed:
            self.root.after(18, self._pulse_ring, grow + 2)
        else:
            self.cursor_canvas.coords(self._ring, 6, 6, 42, 42)

    def _hide_all(self):
        for win in (self.border, self.cursor_win, self.pill):
            try:
                win.withdraw()
            except Exception:
                pass

    def _destroy_now(self):
        for win in (self.border, self.cursor_win, self.pill):
            try:
                win.destroy()
            except Exception:
                pass

    def _poll(self):
        if self._destroyed and self._queue.empty():
            return
        try:
            while True:
                fn, args = self._queue.get_nowait()
                try:
                    fn(*args)
                except Exception:
                    pass  # overlay must never crash the app
        except queue.Empty:
            pass
        if not self._destroyed:
            self.root.after(50, self._poll)

    def _animate(self):
        if self._destroyed:
            return
        t = time.time()
        # pulsing border width
        if self.state.border_visible:
            width = 3 + int(2.5 * (0.5 + 0.5 * math.sin(t * 4)))
            try:
                self.border_canvas.itemconfig(self._border_rect,
                                              width=width)
            except Exception:
                pass
        # waveform bars
        try:
            self.wave.delete("bar")
            levels = self.state.bars(now=t)
            bw = 150 / len(levels)
            for i, lv in enumerate(levels):
                h = 4 + lv * 36
                self.wave.create_rectangle(
                    i * bw + 1, 22 - h / 2, (i + 1) * bw - 1, 22 + h / 2,
                    fill=LIME if lv > 0.25 else LIME_DARK,
                    outline="", tags="bar")
            toasts = self.state.toasts.active(now=t)
            if not toasts and self.toast_label.cget("text"):
                self.toast_label.config(text="")
        except Exception:
            pass
        self.root.after(90, self._animate)

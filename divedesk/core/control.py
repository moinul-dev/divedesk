"""Task control: stop / pause / resume shared by UI, voice, agent.

One TaskControl object is passed around; the agent loop checks it
between steps, the voice listener sets it when the user says
"থামো" / "pause" / "resume", and the overlay buttons set it too.
Also a small watchdog that restarts a dead voice thread.
"""
import threading
import time


class TaskControl:
    """Thread-safe stop + pause flags."""

    def __init__(self):
        self._stop = threading.Event()
        self._paused = threading.Event()

    # -- stop ------------------------------------------------------
    def request_stop(self):
        self._stop.set()
        self._paused.clear()  # never stay paused while stopping

    @property
    def stopped(self):
        return self._stop.is_set()

    def reset(self):
        self._stop.clear()
        self._paused.clear()

    # -- pause -----------------------------------------------------
    def pause(self):
        if not self._stop.is_set():
            self._paused.set()

    def resume(self):
        self._paused.clear()

    @property
    def paused(self):
        return self._paused.is_set()

    def toggle_pause(self):
        if self.paused:
            self.resume()
        else:
            self.pause()
        return self.paused

    # -- agent side ------------------------------------------------
    def wait_if_paused(self, poll=0.1, timeout=None):
        """Block while paused. Returns False if stop was requested."""
        waited = 0.0
        while self._paused.is_set() and not self._stop.is_set():
            if timeout is not None and waited >= timeout:
                break
            time.sleep(poll)
            waited += poll
        return not self._stop.is_set()

    def checkpoint(self):
        """Between-steps gate: honour pause, then report stop.

        Returns True if the agent may continue, False to halt.
        """
        if self._stop.is_set():
            return False
        return self.wait_if_paused()


class Watchdog:
    """Run a worker in a thread; restart it if it dies unexpectedly.

    worker() should block until done/stopped. If it returns or raises
    while should_run() is still True, restart up to max_restarts.
    Used so a crashed voice thread never kills the whole app.
    """

    def __init__(self, worker, should_run=None, max_restarts=3,
                 on_restart=None, on_give_up=None, restart_delay=0.5,
                 sleep_fn=time.sleep):
        self.worker = worker
        self.should_run = should_run or (lambda: True)
        self.max_restarts = max_restarts
        self.on_restart = on_restart
        self.on_give_up = on_give_up
        self.restart_delay = restart_delay
        self.sleep_fn = sleep_fn
        self.restarts = 0
        self.errors = []
        self._thread = None

    def _run(self):
        while True:
            try:
                self.worker()
            except Exception as e:  # worker crash != app crash
                self.errors.append(str(e))
            if not self.should_run():
                return
            if self.restarts >= self.max_restarts:
                if self.on_give_up:
                    self.on_give_up(list(self.errors))
                return
            self.restarts += 1
            if self.on_restart:
                self.on_restart(self.restarts,
                                self.errors[-1] if self.errors else "")
            self.sleep_fn(self.restart_delay)

    def start(self):
        self._thread = threading.Thread(target=self._run, daemon=True,
                                        name="divedesk-watchdog")
        self._thread.start()
        return self._thread

    @property
    def alive(self):
        return bool(self._thread and self._thread.is_alive())

    def join(self, timeout=None):
        if self._thread:
            self._thread.join(timeout)

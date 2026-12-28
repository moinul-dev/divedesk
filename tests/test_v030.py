"""v0.3.0: overlay logic, self-test, retry, crash guard, Show mode,
history, control/watchdog, voice mode-switch + interrupt, English UI."""
import io
import json
import os
import tempfile
import threading
import time
import unittest
import urllib.error

from divedesk.core import applog, overlay, selftest, voice
from divedesk.core.agent import Executor, run_agent, scale_coords
from divedesk.core.control import TaskControl, Watchdog
from divedesk.core.gemini import call_generate_content, retry_delay
from divedesk.core.history import HistoryStore
from divedesk.core.voice import VoiceLoop
from divedesk.demo import ScriptedBrain, fake_screen

OK = {"candidates": [{"content": {"parts": [{"text": "hi"}]}}]}


def http_error(code, message="err", headers=None):
    body = json.dumps({"error": {"code": code,
                                  "message": message}}).encode()
    return urllib.error.HTTPError("https://x", code, "err",
                                  headers or {}, io.BytesIO(body))


class TestOverlayLogic(unittest.TestCase):
    def test_glide_endpoints_and_easing(self):
        pts = overlay.glide_points((0, 0), (100, 50), steps=11)
        self.assertEqual(pts[0], (0.0, 0.0))
        self.assertEqual(pts[-1], (100.0, 50.0))
        # eased: middle step is halfway, early steps are slower
        self.assertAlmostEqual(pts[5][0], 50.0)
        self.assertLess(pts[1][0] - pts[0][0], pts[5][0] - pts[4][0])

    def test_state_machine(self):
        st = overlay.OverlayState()
        self.assertFalse(st.border_visible)
        st.set_status("listening")
        self.assertTrue(st.border_visible)
        self.assertEqual(st.status_label(), "Listening...")
        st.set_status("bogus")
        self.assertEqual(st.status, "listening")
        self.assertEqual(st.toggle_mode(), "show")
        self.assertEqual(st.toggle_mode(), "do")
        pts = st.move_cursor_to(500, 300)
        self.assertTrue(st.cursor_visible)
        self.assertEqual(pts[-1], (500.0, 300.0))
        self.assertEqual(st.click_pulse(), 1)

    def test_waveform_and_toasts(self):
        bars = overlay.waveform_levels([0, 3000, 6000], bars=5)
        self.assertEqual(len(bars), 5)
        self.assertAlmostEqual(bars[-1], 1.0)
        self.assertTrue(all(0 < b <= 1 for b in bars))
        q = overlay.ToastQueue(ttl=3)
        q.push("clicking search", now=100)
        q.push("typing", now=101)
        self.assertEqual(q.active(now=102),
                         ["clicking search", "typing"])
        self.assertEqual(q.active(now=105), [])

    def test_status_labels_english_only(self):
        st = overlay.OverlayState(lang="bn")
        for status in overlay.STATUSES:
            st.set_status(status)
            label = st.status_label()
            self.assertTrue(all(ord(c) < 0x900 for c in label), label)


class TestSelfTest(unittest.TestCase):
    def test_retry_once_then_ok(self):
        calls = {"n": 0}

        def flaky():
            calls["n"] += 1
            return ("ok", "fine") if calls["n"] > 1 else ("fail", "no")

        res = selftest.run_self_test({"mic": flaky})
        self.assertEqual(res["mic"]["status"], "ok")
        self.assertEqual(res["mic"]["attempts"], 2)
        self.assertEqual(res["mic"]["fix"], "")

    def test_fail_has_fix_and_never_raises(self):
        def boom():
            raise RuntimeError("device gone")
        res = selftest.run_self_test({"brain": boom,
                                      "hands": lambda: ("warn", "no gui")})
        self.assertEqual(res["brain"]["status"], "fail")
        self.assertIn("Settings", res["brain"]["fix"])
        self.assertEqual(selftest.overall_status(res), "fail")

    def test_brain_probe_fake_transport(self):
        cfg = {"gemini_api_key": "K", "model": "gemini-3.8-flash"}
        status, detail = selftest.brain_probe(
            cfg, transport=lambda k: {"models": [
                {"name": "models/gemini-3.8-flash"}]})
        self.assertEqual(status, "ok")
        status, _ = selftest.brain_probe({}, transport=lambda k: {})
        self.assertEqual(status, "fail")


class TestRetryBackoff(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["DIVEDESK_HOME"] = self.tmp.name

    def tearDown(self):
        os.environ.pop("DIVEDESK_HOME", None)
        self.tmp.cleanup()

    def test_503_retries_then_success(self):
        calls, sleeps = [], []

        def transport(url, body, headers):
            calls.append(url)
            if len(calls) < 3:
                raise http_error(503, "busy")
            return OK

        data, _ = call_generate_content(
            "KEY", {}, transport=transport, sleep_fn=sleeps.append)
        self.assertEqual(len(calls), 3)
        self.assertEqual(sleeps, [1.0, 2.0])

    def test_429_retry_after_respected(self):
        self.assertEqual(retry_delay(0, retry_after="7"), 7.0)
        self.assertEqual(retry_delay(3), 8.0)
        calls = []

        def transport(url, body, headers):
            calls.append(1)
            if len(calls) == 1:
                raise http_error(429, "quota", {"Retry-After": "5"})
            return OK
        sleeps = []
        call_generate_content("KEY", {}, transport=transport,
                              sleep_fn=sleeps.append)
        self.assertEqual(sleeps, [5.0])

    def test_network_error_retries(self):
        calls = []

        def transport(url, body, headers):
            calls.append(1)
            if len(calls) == 1:
                raise urllib.error.URLError("dns fail")
            return OK
        call_generate_content("KEY", {}, transport=transport,
                              sleep_fn=lambda s: None)
        self.assertEqual(len(calls), 2)


class FakeGui:
    easeInOutQuad = staticmethod(lambda t: t)

    def __init__(self):
        self.calls = []

    def moveTo(self, x, y, duration=0, tween=None):
        self.calls.append(("moveTo", x, y, duration))

    def click(self, x, y):
        self.calls.append(("click", x, y))

    def scroll(self, n):
        self.calls.append(("scroll", n))

    def typewrite(self, text, interval=0):
        self.calls.append(("type", text))

    def press(self, key):
        self.calls.append(("press", key))


class TestShowMode(unittest.TestCase):
    def test_show_never_executes(self):
        gui = FakeGui()
        ex = Executor(dry_run=False, mode="show", gui=gui,
                      screen_size=(1000, 1000))
        out = ex.execute({"action": "click", "x": 500, "y": 500})
        self.assertEqual(out, "show:click")
        ex.execute({"action": "type", "text": "hello"})
        self.assertEqual(gui.calls, [])  # nothing touched

    def test_do_glides_then_clicks(self):
        gui = FakeGui()
        seen = []
        ex = Executor(dry_run=False, mode="do", gui=gui,
                      screen_size=(1000, 1000),
                      on_cursor=lambda x, y, k: seen.append((x, y, k)))
        ex.execute({"action": "click", "x": 900, "y": 100})
        self.assertEqual(seen, [(899, 100, "click")])
        self.assertEqual(gui.calls[0][0], "moveTo")
        self.assertGreater(gui.calls[0][3], 0)  # tween duration
        self.assertEqual(gui.calls[1], ("click", 899, 100))

    def test_coords_clamped(self):
        self.assertEqual(scale_coords(1500, -50, 1920, 1080), (1919, 0))

    def test_show_mode_full_loop_no_approval_needed(self):
        ex = Executor(dry_run=False, mode="show", gui=FakeGui(),
                      screen_size=(1280, 720))
        res = run_agent("task", ScriptedBrain(), ex,
                        screenshot_fn=fake_screen,
                        approve=lambda a, r: False)
        self.assertEqual(res["status"], "done")
        self.assertTrue(all(s["event"].startswith("show:")
                            for s in res["steps"]))


class TestCrashGuard(unittest.TestCase):
    def test_brain_errors_then_recovers(self):
        brain = ScriptedBrain()
        real = brain.decide
        state = {"n": 0}

        def flaky(task, history, jpeg):
            state["n"] += 1
            if state["n"] <= 2:
                raise RuntimeError("network blip")
            return real(task, history, jpeg)
        brain.decide = flaky
        res = run_agent("task", brain,
                        Executor(dry_run=True, screen_size=(1280, 720)),
                        screenshot_fn=fake_screen)
        self.assertEqual(res["status"], "done")

    def test_persistent_errors_end_cleanly(self):
        class DeadBrain:
            def decide(self, task, history, jpeg):
                raise RuntimeError("down")
        res = run_agent("task", DeadBrain(),
                        Executor(dry_run=True),
                        screenshot_fn=fake_screen)
        self.assertEqual(res["status"], "error")
        self.assertEqual(len(res["steps"]), 3)

    def test_screenshot_fallback_smaller(self):
        calls = {"n": 0}

        def flaky_screen():
            calls["n"] += 1
            if calls["n"] == 1:
                raise RuntimeError("grab failed")
            return fake_screen()
        res = run_agent("task", ScriptedBrain(),
                        Executor(dry_run=True, screen_size=(1280, 720)),
                        screenshot_fn=flaky_screen)
        self.assertEqual(res["status"], "done")


class TestControlHistoryLog(unittest.TestCase):
    def test_pause_resume_stop(self):
        c = TaskControl()
        c.pause()
        self.assertTrue(c.paused)
        t = threading.Thread(target=lambda: (time.sleep(0.15),
                                             c.resume()))
        t.start()
        self.assertTrue(c.checkpoint())  # waits, then continues
        t.join()
        c.request_stop()
        self.assertFalse(c.checkpoint())

    def test_watchdog_restarts_dead_worker(self):
        runs = {"n": 0}
        alive = {"yes": True}

        def worker():
            runs["n"] += 1
            if runs["n"] == 1:
                raise RuntimeError("crash")
            alive["yes"] = False

        wd = Watchdog(worker, should_run=lambda: alive["yes"],
                      restart_delay=0, sleep_fn=lambda s: None)
        wd.start()
        wd.join(timeout=5)
        self.assertEqual(runs["n"], 2)
        self.assertEqual(wd.restarts, 1)

    def test_history_store(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = HistoryStore(os.path.join(tmp, "h.json"),
                                 max_entries=3)
            for i in range(5):
                store.add(f"task {i}", "done", mode="show")
            entries = store.list()
            self.assertEqual(len(entries), 3)
            self.assertEqual(entries[0]["task"], "task 4")
            # corrupt file tolerated
            with open(os.path.join(tmp, "h.json"), "w") as f:
                f.write("{broken")
            self.assertEqual(HistoryStore(
                os.path.join(tmp, "h.json")).list(), [])

    def test_debug_info_redacted(self):
        info = applog.debug_info({"gemini_api_key": "SECRET123",
                                  "model": "gemini-3.8-flash"})
        self.assertNotIn("SECRET123", info)
        self.assertIn("hidden", info)


class TestVoiceModes(unittest.TestCase):
    def test_calibration(self):
        self.assertEqual(voice.calibrate_threshold([]), 500.0)
        self.assertGreater(voice.calibrate_threshold([1000] * 10),
                           voice.calibrate_threshold([50] * 10))

    def test_mode_phrases(self):
        self.assertEqual(voice.strip_mode_phrase("শুধু দেখাও youtube খোলো"),
                         ("show", "youtube খোলো"))
        self.assertEqual(voice.strip_mode_phrase("show me the settings"),
                         ("show", "the settings"))
        mode, rest = voice.strip_mode_phrase("youtube search করো")
        self.assertIsNone(mode)  # normal task must not flip mode
        self.assertTrue(voice.is_pause("একটু থামো"))
        self.assertTrue(voice.is_resume("আবার শুরু"))

    def test_voice_switches_mode_and_pause(self):
        heard = iter(["divedesk শুধু দেখাও", "youtube খোলো", "থামো"])
        modes, tasks = [], []
        loop = VoiceLoop(
            lambda: next(heard, None),
            lambda t, a, s: tasks.append(t) or {"status": "done"},
            speak_fn=lambda t: None, lang="bn",
            on_mode=modes.append)
        res = loop.run(max_turns=6)
        self.assertEqual(modes, ["show"])
        self.assertEqual(loop.mode, "show")
        self.assertEqual(res["status"], "stopped")

    def test_interrupt_stop_mid_task(self):
        heard = iter(["divedesk youtube খোলো", "থামো"])
        control = TaskControl()
        steps = {"n": 0}

        def long_task(task, approve, on_step):
            while not control.stopped and steps["n"] < 100:
                steps["n"] += 1
                time.sleep(0.02)
            return {"status": "stopped" if control.stopped else "done"}

        loop = VoiceLoop(lambda: next(heard, None), long_task,
                         speak_fn=lambda t: None, lang="bn",
                         control=control, interrupt=True)
        res = loop.run(max_turns=4)
        self.assertEqual(res["status"], "stopped")
        self.assertTrue(control.stopped)

    def test_listen_crash_guard_keeps_listening(self):
        calls = {"n": 0}

        def flaky_listen():
            calls["n"] += 1
            if calls["n"] == 1:
                raise RuntimeError("mic hiccup")
            return "থামো"

        loop = VoiceLoop(flaky_listen,
                         lambda t, a, s: {"status": "done"},
                         speak_fn=lambda t: None, lang="bn")
        res = loop.run(max_turns=5)
        self.assertEqual(res["status"], "stopped")


class TestEnglishUI(unittest.TestCase):
    def test_no_bangla_in_visible_ui_files(self):
        root = os.path.join(os.path.dirname(__file__), "..")
        for rel in ("divedesk/ui.py", "divedesk/core/overlay.py",
                    "divedesk/core/selftest.py"):
            with open(os.path.join(root, rel), encoding="utf-8") as f:
                text = f.read()
            bangla = [c for c in text if "\u0980" <= c <= "\u09ff"]
            self.assertEqual(bangla, [], rel)


if __name__ == "__main__":
    unittest.main()

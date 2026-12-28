import os
import unittest

from divedesk.core import config, safety
from divedesk.core.agent import (ActionError, compress_screenshot,
                                 parse_action, scale_coords)
from divedesk.demo import run_demo


class TestParse(unittest.TestCase):
    def test_valid_click(self):
        a = parse_action('{"action":"click","x":500,"y":250,"reason":"ok","risk":"low"}')
        self.assertEqual(a["x"], 500)

    def test_markdown_fence(self):
        a = parse_action('```json\n{"action":"done","text":"finished"}\n```')
        self.assertEqual(a["action"], "done")

    def test_bad_action(self):
        with self.assertRaises(ActionError):
            parse_action('{"action":"explode"}')

    def test_coord_range(self):
        with self.assertRaises(ActionError):
            parse_action('{"action":"click","x":2000,"y":1}')

    def test_type_needs_text(self):
        with self.assertRaises(ActionError):
            parse_action('{"action":"type","text":""}')


class TestScale(unittest.TestCase):
    def test_corners_and_center(self):
        self.assertEqual(scale_coords(0, 0, 1920, 1080), (0, 0))
        self.assertEqual(scale_coords(1000, 1000, 1920, 1080), (1919, 1079))
        self.assertEqual(scale_coords(500, 500, 1920, 1080), (960, 540))


class TestSafety(unittest.TestCase):
    def test_send_is_high(self):
        risk, _ = safety.classify({"action": "click", "reason": "click send button"})
        self.assertEqual(risk, "high")

    def test_bangla_delete_is_high(self):
        risk, _ = safety.classify({"action": "click", "reason": "ফাইল মুছে ফেলো"})
        self.assertEqual(risk, "high")

    def test_plain_click_low(self):
        risk, _ = safety.classify({"action": "click", "reason": "open folder"})
        self.assertEqual(risk, "low")

    def test_password_detected(self):
        self.assertTrue(safety.is_password_action(
            {"action": "type", "text": "x", "reason": "password field"}))


class TestCompress(unittest.TestCase):
    def test_under_300kb(self):
        from PIL import Image
        import random
        random.seed(1)
        img = Image.new("RGB", (1920, 1080))
        img.putdata([(random.randrange(256),) * 3 for _ in range(1920 * 1080)])
        data = compress_screenshot(img)
        self.assertLessEqual(len(data), 300_000)


class TestDemo(unittest.TestCase):
    def test_demo_completes(self):
        res = run_demo()
        self.assertEqual(res["status"], "done")
        self.assertEqual(len(res["steps"]), 5)


class TestConfig(unittest.TestCase):
    def test_redact_key(self):
        cfg = {"gemini_api_key": "SECRETKEY123"}
        out = config.redact("error with SECRETKEY123 inside", cfg)
        self.assertNotIn("SECRETKEY123", out)
        self.assertIn("REDACTED", out)


if __name__ == "__main__":
    unittest.main()

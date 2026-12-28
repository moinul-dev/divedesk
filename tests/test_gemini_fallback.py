"""404 fallback chain, config migration, error body parsing."""
import io
import json
import os
import tempfile
import unittest
import urllib.error

from divedesk.core import config
from divedesk.core.gemini import (DEFAULT_MODEL, GeminiError,
                                  call_generate_content, is_retired_model,
                                  parse_error_body)
from divedesk.core.voice import transcribe_gemini, wav_bytes_from_pcm

OK = {"candidates": [{"content": {"parts": [{"text": "হ্যালো"}]}}]}


def http_error(code, message):
    body = json.dumps({"error": {"code": code, "message": message}}).encode()
    return urllib.error.HTTPError("https://x", code, "err", {},
                                  io.BytesIO(body))


class TestFallback(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["DIVEDESK_HOME"] = self.tmp.name

    def tearDown(self):
        os.environ.pop("DIVEDESK_HOME", None)
        self.tmp.cleanup()

    def test_404_then_success_and_remembered(self):
        calls, notices = [], []

        def transport(url, body, headers):
            calls.append(url)
            if "gemini-3.8-flash" in url:
                raise http_error(404, "model not found")
            return OK

        data, model = call_generate_content(
            "KEY123", {"contents": []}, transport=transport,
            on_notice=notices.append)
        self.assertEqual(model, "gemini-3.6-flash")
        self.assertEqual(len(calls), 2)
        self.assertIn("trying gemini-3.6-flash", notices[0])
        self.assertEqual(config.load()["model"], "gemini-3.6-flash")

    def test_all_404_clear_error_no_key(self):
        def transport(url, body, headers):
            raise http_error(404, "gone KEY123")
        with self.assertRaises(GeminiError) as cm:
            call_generate_content("KEY123", {}, transport=transport)
        msg = str(cm.exception)
        self.assertIn("404", msg)
        self.assertIn("Settings", msg)
        self.assertNotIn("KEY123", msg)

    def test_transcribe_uses_fallback(self):
        def transport(url, body, headers):
            if "3.8" in url or "3.6" in url:
                raise http_error(404, "not found")
            return OK
        text = transcribe_gemini(wav_bytes_from_pcm(b"\x00\x00" * 160),
                                 "KEY123", transport=transport)
        self.assertEqual(text, "হ্যালো")
        self.assertEqual(config.load()["model"], "gemini-3.5-flash-lite")

    def test_config_migration_retired(self):
        config.save({"gemini_api_key": "K", "model": "gemini-2.5-flash"})
        self.assertEqual(config.load()["model"], DEFAULT_MODEL)
        config.save({"model": "gemini-1.5-flash"})
        self.assertEqual(config.load()["model"], DEFAULT_MODEL)
        config.save({"model": "gemini-3.5-flash-lite"})
        self.assertEqual(config.load()["model"], "gemini-3.5-flash-lite")

    def test_retired_and_error_body(self):
        self.assertTrue(is_retired_model("gemini-2.5-flash"))
        self.assertFalse(is_retired_model("gemini-3.8-flash"))
        raw = json.dumps({"error": {"message": "bad key KEY123"}})
        self.assertEqual(parse_error_body(raw, "KEY123"),
                         "bad key ***REDACTED***")


if __name__ == "__main__":
    unittest.main()

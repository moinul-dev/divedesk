import base64
import json
import struct
import unittest
import wave
import io

from divedesk.core import voice
from divedesk.core.voice import (VoiceLoop, build_transcribe_request,
                                 demo_voice, frame_rms, is_stop, is_wake,
                                 parse_yes_no, segment_speech, strip_wake,
                                 transcribe_gemini, wav_bytes_from_pcm)


def pcm_frame(amplitude, n=480):
    return struct.pack("<%dh" % n, *([amplitude] * n))


class TestVAD(unittest.TestCase):
    def test_rms(self):
        self.assertEqual(frame_rms(pcm_frame(0)), 0.0)
        self.assertAlmostEqual(frame_rms(pcm_frame(1000)), 1000.0)

    def test_segmentation_silence_gap(self):
        # 30ms frames: 10 quiet, 20 loud, 50 quiet (1.5s), 10 loud, 50 quiet
        frames = ([pcm_frame(0)] * 10 + [pcm_frame(3000)] * 20 +
                  [pcm_frame(0)] * 50 + [pcm_frame(3000)] * 10 +
                  [pcm_frame(0)] * 50)
        segs = segment_speech(frames, threshold=500)
        self.assertEqual(len(segs), 2)
        self.assertEqual(segs[0][0], 10)
        self.assertEqual(segs[1][0], 80)

    def test_max_utterance_cap(self):
        frames = [pcm_frame(3000)] * 1000  # 30s loud, cap 20s
        segs = segment_speech(frames, threshold=500)
        self.assertLessEqual(segs[0][1] - segs[0][0], 667)

    def test_wav_bytes_valid(self):
        data = wav_bytes_from_pcm(pcm_frame(1000) * 10)
        with wave.open(io.BytesIO(data)) as w:
            self.assertEqual(w.getframerate(), 16000)
            self.assertEqual(w.getnchannels(), 1)


class TestWords(unittest.TestCase):
    def test_wake(self):
        for t in ["divedesk open youtube", "হ্যালো ডাইভডেস্ক", "শোনো, এটা করো"]:
            self.assertTrue(is_wake(t), t)
        self.assertFalse(is_wake("open youtube"))

    def test_stop(self):
        for t in ["থামো", "stop", "বন্ধ করো"]:
            self.assertTrue(is_stop(t), t)
        self.assertFalse(is_stop("youtube খোলো"))

    def test_strip_wake(self):
        self.assertEqual(strip_wake("হ্যালো ডাইভডেস্ক, youtube খোলো"),
                         "youtube খোলো")
        self.assertEqual(strip_wake("divedesk"), "")

    def test_yes_no(self):
        for t in ["হ্যাঁ", "yes", "করো", "ঠিক আছে"]:
            self.assertIs(parse_yes_no(t), True, t)
        for t in ["না", "no", "করো না", "থামো"]:
            self.assertIs(parse_yes_no(t), False, t)
        self.assertIsNone(parse_yes_no("হুমম আচ্ছা দেখি"))
        self.assertIsNone(parse_yes_no(""))
        self.assertIsNone(parse_yes_no(None))


class TestTranscribe(unittest.TestCase):
    def test_request_building_and_fake_transport(self):
        wav = wav_bytes_from_pcm(pcm_frame(1000))
        url, body = build_transcribe_request(wav, "gemini-3.8-flash")
        self.assertIn("gemini-3.8-flash:generateContent", url)
        part = body["contents"][0]["parts"][1]["inline_data"]
        self.assertEqual(part["mime_type"], "audio/wav")
        self.assertEqual(base64.b64decode(part["data"]), wav)

        seen = {}

        def fake_transport(u, b, headers):
            seen["url"], seen["headers"] = u, headers
            return {"candidates": [{"content": {"parts": [
                {"text": "  YouTube খোলো  "}]}}]}

        out = transcribe_gemini(wav, "test-key", transport=fake_transport)
        self.assertEqual(out, "YouTube খোলো")
        self.assertEqual(seen["headers"]["x-goog-api-key"], "test-key")

    def test_missing_key(self):
        with self.assertRaises(ValueError):
            transcribe_gemini(b"x", "")


class TestVoiceLoop(unittest.TestCase):
    def test_demo_voice_end_to_end(self):
        res = demo_voice()
        self.assertEqual(res["status"], "stopped")
        joined = "\n".join(res["log"])
        self.assertIn("approval answer='হ্যাঁ' -> True", joined)
        self.assertIn("হয়ে গেছে", joined)

    def test_approval_default_no_on_unclear(self):
        heard = iter(["divedesk message পাঠাও", "আচ্ছা দেখি", "থামো"])
        spoken = []

        def task(task_text, approve, on_step):
            ok = approve({"action": "click", "text": "Send"}, ["send"])
            return {"status": "done" if ok else "blocked"}

        loop = VoiceLoop(lambda: next(heard, None), task,
                         speak_fn=spoken.append)
        res = loop.run(max_turns=5)
        self.assertIn("approval answer='আচ্ছা দেখি' -> False",
                      "\n".join(res["log"]))

    def test_always_mode_no_wake_needed(self):
        heard = iter(["youtube খোলো", "stop"])
        tasks = []

        def task(task_text, approve, on_step):
            tasks.append(task_text)
            return {"status": "done", "summary": "ok"}

        loop = VoiceLoop(lambda: next(heard, None), task,
                         speak_fn=lambda t: None, always=True)
        res = loop.run(max_turns=5)
        self.assertEqual(tasks, ["youtube খোলো"])
        self.assertEqual(res["status"], "stopped")

    def test_ignores_speech_without_wake(self):
        heard = iter(["random kotha", "থামো"])
        tasks = []
        loop = VoiceLoop(lambda: next(heard, None),
                         lambda t, a, s: tasks.append(t) or
                         {"status": "done"},
                         speak_fn=lambda t: None)
        loop.run(max_turns=5)
        self.assertEqual(tasks, [])


if __name__ == "__main__":
    unittest.main()

import unittest

from divedesk.core import languages
from divedesk.core.voice import VoiceLoop, is_stop, is_wake, parse_yes_no
from divedesk.core.wizard import Wizard

# One native wake/stop/yes/no sample per language.
SAMPLES = {
    "en": ("divedesk open youtube", "stop", "yes", "no"),
    "bn": ("হ্যালো ডাইভডেস্ক", "থামো", "হ্যাঁ", "না"),
    "hi": ("सुनो, youtube खोलो", "रुको", "हाँ", "नहीं"),
    "ur": ("سنو، youtube کھولو", "رکو", "ہاں", "نہیں"),
    "ar": ("اسمع، افتح يوتيوب", "توقف", "نعم", "لا"),
    "es": ("escucha, abre youtube", "para", "sí", "no"),
    "pt": ("escuta, abre youtube", "para", "sim", "não"),
    "fr": ("écoute, ouvre youtube", "arrête", "oui", "non"),
    "de": ("hör zu, öffne youtube", "stopp", "ja", "nein"),
    "id": ("dengar, buka youtube", "berhenti", "ya", "tidak"),
}


class TestLanguagePacks(unittest.TestCase):
    def test_ten_languages_complete(self):
        self.assertEqual(set(languages.PACKS),
                         {"en", "bn", "hi", "ur", "ar", "es", "pt",
                          "fr", "de", "id"})
        for code, pack in languages.PACKS.items():
            for kind in ("wake", "stop", "yes", "no"):
                self.assertTrue(pack[kind], (code, kind))
            for key in ("listening", "say_task", "stopped", "working",
                        "approval", "approved", "refused", "done",
                        "blocked", "error"):
                self.assertIn(key, pack["say"], (code, key))
            self.assertTrue(pack["tts"])

    def test_wake_stop_yes_no_per_language(self):
        for code, (wake, stop, yes, no) in SAMPLES.items():
            self.assertTrue(is_wake(wake, code), (code, wake))
            self.assertTrue(is_stop(stop, code), (code, stop))
            self.assertIs(parse_yes_no(yes, code), True, (code, yes))
            self.assertIs(parse_yes_no(no, code), False, (code, no))

    def test_stop_safety_net_any_language(self):
        for code in languages.PACKS:
            self.assertTrue(is_stop("stop", code), code)
            self.assertTrue(is_stop("থামো", code), code)

    def test_say_text_formats(self):
        self.assertIn("youtube", languages.say_text(
            "es", "working", task="youtube"))
        self.assertTrue(languages.ui_text("de", "voice_mode"))

    def test_detect_language_script(self):
        self.assertEqual(languages.detect_language("youtube খোলো"), "bn")
        self.assertEqual(languages.detect_language("youtube खोलो"), "hi")
        self.assertEqual(languages.detect_language("open youtube"), "en")

    def test_loop_speaks_selected_language(self):
        heard = iter(["escucha abre youtube", "para"])
        spoken = []
        loop = VoiceLoop(lambda: next(heard, None),
                         lambda t, a, s: {"status": "done",
                                          "summary": "ok"},
                         speak_fn=lambda t, lang="en": spoken.append(t),
                         lang="es")
        res = loop.run(max_turns=5)
        self.assertEqual(res["status"], "stopped")
        self.assertTrue(any("Escuchando" in t for t in spoken))
        self.assertTrue(any("Listo" in t for t in spoken))


class TestWizard(unittest.TestCase):
    def test_order_enforced(self):
        w = Wizard()
        self.assertEqual(w.current, "key")
        self.assertFalse(w.complete_step("mic"))
        self.assertTrue(w.complete_step("key"))
        self.assertEqual(w.current, "mic")
        self.assertTrue(w.complete_step("mic"))
        self.assertTrue(w.complete_step("demo"))
        self.assertTrue(w.complete)
        self.assertEqual(w.progress(), (3, 3))

    def test_has_key_skips_first(self):
        w = Wizard(has_key=True)
        self.assertEqual(w.current, "mic")

    def test_no_key_in_state(self):
        self.assertNotIn("key_value", str(Wizard().to_dict()))


if __name__ == "__main__":
    unittest.main()

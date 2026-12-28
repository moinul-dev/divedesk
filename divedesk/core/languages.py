"""Language packs for DiveDesk worldwide use.

Data-driven: add a language by adding one dict entry with wake/stop/
yes/no words, spoken prompts, UI strings and a TTS language code.
English + Bangla words are always active as a safety net (stop must
work in every language, always).
"""

PACKS = {
    "en": {
        "name": "English", "tts": "en",
        "wake": ["divedesk", "dive desk", "hello divedesk", "hey divedesk"],
        "stop": ["stop", "cancel that", "halt"],
        "yes": ["yes", "do it", "ok", "okay", "allow", "go ahead"],
        "no": ["no", "don't", "do not", "cancel", "stop"],
        "say": {"listening": "Listening. Say DiveDesk, then your task.",
                "listening_always": "Listening.",
                "say_task": "I'm listening, tell me the task.",
                "stopped": "Okay, stopped.",
                "working": "Okay: {task}",
                "approval": "This is risky: {action} {text}. Should I do it? Say yes or no.",
                "approved": "Okay, doing it.",
                "refused": "Okay, I won't.",
                "done": "Done. {summary}",
                "blocked": "Stopped because you said no.",
                "error": "Problem: {error}"},
        "ui": {"voice_mode": "🎙 Voice Mode (hands-free)",
               "listening": "🎙 Listening...", "working": "⚙ Working...",
               "approval": "❓ Say yes / no", "stopped": "■ Stopped",
               "waiting_wake": "🎙 Say DiveDesk",
               "task": "Task:", "dry_run": "Dry-run (show only, no clicking)",
               "settings": "Settings (API key)", "start": "▶ Start",
               "stop": "■ Stop", "language": "Language"},
    },
    "bn": {
        "name": "বাংলা (Bangla)", "tts": "bn",
        "wake": ["divedesk", "dive desk", "শোনো", "হ্যালো ডাইভডেস্ক", "ডাইভডেস্ক"],
        "stop": ["থামো", "বন্ধ করো", "বন্ধ", "থাম"],
        "yes": ["হ্যাঁ", "হ্যা", "করো", "ঠিক আছে"],
        "no": ["না", "করো না", "থামো", "বন্ধ"],
        "say": {"listening": "শুনছি। ডাইভডেস্ক বলে কাজটা বলো।",
                "listening_always": "শুনছি।",
                "say_task": "শুনছি, বলো কী করতে হবে।",
                "stopped": "ঠিক আছে, থামলাম।",
                "working": "ঠিক আছে: {task}",
                "approval": "এটা ঝুঁকিপূর্ণ: {action} {text}। করব? হ্যাঁ বা না বলো।",
                "approved": "ঠিক আছে, করছি।",
                "refused": "ঠিক আছে, করলাম না।",
                "done": "হয়ে গেছে। {summary}",
                "blocked": "তুমি না বলায় থামলাম।",
                "error": "সমস্যা: {error}"},
        "ui": {"voice_mode": "🎙 Voice Mode (হাত ছাড়া)",
               "listening": "🎙 শুনছি...", "working": "⚙ কাজ করছি...",
               "approval": "❓ হ্যাঁ / না বলো", "stopped": "■ থামলাম",
               "waiting_wake": "🎙 ডাইভডেস্ক বলো",
               "task": "কাজ:", "dry_run": "Dry-run (শুধু দেখাবে, click করবে না)",
               "settings": "Settings (API key)", "start": "▶ শুরু",
               "stop": "■ থামো", "language": "ভাষা"},
    },
    "hi": {
        "name": "हिन्दी (Hindi)", "tts": "hi",
        "wake": ["divedesk", "dive desk", "सुनो", "हैलो डाइवडेस्क"],
        "stop": ["रुको", "बंद करो", "stop"],
        "yes": ["हाँ", "हां", "करो", "ठीक है", "yes"],
        "no": ["नहीं", "मत करो", "रुको", "no"],
        "say": {"listening": "सुन रहा हूँ। DiveDesk बोलकर काम बताओ।",
                "listening_always": "सुन रहा हूँ।",
                "say_task": "सुन रहा हूँ, काम बताओ।",
                "stopped": "ठीक है, रुक गया।",
                "working": "ठीक है: {task}",
                "approval": "यह जोखिम भरा है: {action} {text}। करूँ? हाँ या नहीं बोलो।",
                "approved": "ठीक है, कर रहा हूँ।",
                "refused": "ठीक है, नहीं करूँगा।",
                "done": "हो गया। {summary}",
                "blocked": "तुमने नहीं कहा, इसलिए रुक गया।",
                "error": "समस्या: {error}"},
        "ui": {"voice_mode": "🎙 Voice Mode", "listening": "🎙 सुन रहा हूँ...",
               "working": "⚙ काम कर रहा हूँ...", "approval": "❓ हाँ / नहीं बोलो",
               "stopped": "■ रुक गया", "waiting_wake": "🎙 DiveDesk बोलो",
               "task": "काम:", "dry_run": "Dry-run", "settings": "Settings",
               "start": "▶ शुरू", "stop": "■ रुको", "language": "भाषा"},
    },
    "ur": {
        "name": "اردو (Urdu)", "tts": "ur",
        "wake": ["divedesk", "dive desk", "سنو", "ہیلو ڈائیو ڈیسک"],
        "stop": ["رکو", "بند کرو", "stop"],
        "yes": ["ہاں", "کرو", "ٹھیک ہے", "yes"],
        "no": ["نہیں", "مت کرو", "رکو", "no"],
        "say": {"listening": "سن رہا ہوں۔ DiveDesk کہہ کر کام بتائیں۔",
                "listening_always": "سن رہا ہوں۔",
                "say_task": "سن رہا ہوں، کام بتائیں۔",
                "stopped": "ٹھیک ہے، رک گیا۔",
                "working": "ٹھیک ہے: {task}",
                "approval": "یہ خطرناک ہے: {action} {text}۔ کروں؟ ہاں یا نہیں کہیں۔",
                "approved": "ٹھیک ہے، کر رہا ہوں۔",
                "refused": "ٹھیک ہے، نہیں کروں گا۔",
                "done": "ہو گیا۔ {summary}",
                "blocked": "آپ نے نہیں کہا، اس لیے رک گیا۔",
                "error": "مسئلہ: {error}"},
        "ui": {"voice_mode": "🎙 Voice Mode", "listening": "🎙 سن رہا ہوں...",
               "working": "⚙ کام کر رہا ہوں...", "approval": "❓ ہاں / نہیں کہیں",
               "stopped": "■ رک گیا", "waiting_wake": "🎙 DiveDesk کہیں",
               "task": "کام:", "dry_run": "Dry-run", "settings": "Settings",
               "start": "▶ شروع", "stop": "■ رکو", "language": "زبان"},
    },
    "ar": {
        "name": "العربية (Arabic)", "tts": "ar",
        "wake": ["divedesk", "dive desk", "اسمع", "مرحبا دايف ديسك"],
        "stop": ["توقف", "قف", "stop"],
        "yes": ["نعم", "افعل", "حسنا", "yes"],
        "no": ["لا", "لا تفعل", "توقف", "no"],
        "say": {"listening": "أستمع. قل DiveDesk ثم المهمة.",
                "listening_always": "أستمع.",
                "say_task": "أستمع، أخبرني بالمهمة.",
                "stopped": "حسنا، توقفت.",
                "working": "حسنا: {task}",
                "approval": "هذا خطير: {action} {text}. هل أفعل؟ قل نعم أو لا.",
                "approved": "حسنا، سأفعل.",
                "refused": "حسنا، لن أفعل.",
                "done": "تم. {summary}",
                "blocked": "توقفت لأنك قلت لا.",
                "error": "مشكلة: {error}"},
        "ui": {"voice_mode": "🎙 Voice Mode", "listening": "🎙 أستمع...",
               "working": "⚙ أعمل...", "approval": "❓ قل نعم / لا",
               "stopped": "■ توقفت", "waiting_wake": "🎙 قل DiveDesk",
               "task": "المهمة:", "dry_run": "Dry-run", "settings": "Settings",
               "start": "▶ ابدأ", "stop": "■ توقف", "language": "اللغة"},
    },
    "es": {
        "name": "Español (Spanish)", "tts": "es",
        "wake": ["divedesk", "dive desk", "escucha", "hola divedesk"],
        "stop": ["para", "detente", "stop"],
        "yes": ["sí", "si", "hazlo", "vale", "yes"],
        "no": ["no", "no lo hagas", "para"],
        "say": {"listening": "Escuchando. Di DiveDesk y luego tu tarea.",
                "listening_always": "Escuchando.",
                "say_task": "Te escucho, dime la tarea.",
                "stopped": "Vale, me detuve.",
                "working": "Vale: {task}",
                "approval": "Esto es riesgoso: {action} {text}. ¿Lo hago? Di sí o no.",
                "approved": "Vale, lo hago.",
                "refused": "Vale, no lo haré.",
                "done": "Listo. {summary}",
                "blocked": "Me detuve porque dijiste no.",
                "error": "Problema: {error}"},
        "ui": {"voice_mode": "🎙 Modo voz", "listening": "🎙 Escuchando...",
               "working": "⚙ Trabajando...", "approval": "❓ Di sí / no",
               "stopped": "■ Detenido", "waiting_wake": "🎙 Di DiveDesk",
               "task": "Tarea:", "dry_run": "Dry-run", "settings": "Ajustes",
               "start": "▶ Iniciar", "stop": "■ Parar", "language": "Idioma"},
    },
    "pt": {
        "name": "Português (Portuguese)", "tts": "pt",
        "wake": ["divedesk", "dive desk", "escuta", "olá divedesk"],
        "stop": ["para", "pare", "stop"],
        "yes": ["sim", "faz", "faça", "ok", "yes"],
        "no": ["não", "nao", "não faz", "para"],
        "say": {"listening": "Ouvindo. Diga DiveDesk e depois a tarefa.",
                "listening_always": "Ouvindo.",
                "say_task": "Estou ouvindo, diga a tarefa.",
                "stopped": "Ok, parei.",
                "working": "Ok: {task}",
                "approval": "Isto é arriscado: {action} {text}. Faço? Diga sim ou não.",
                "approved": "Ok, fazendo.",
                "refused": "Ok, não farei.",
                "done": "Pronto. {summary}",
                "blocked": "Parei porque você disse não.",
                "error": "Problema: {error}"},
        "ui": {"voice_mode": "🎙 Modo voz", "listening": "🎙 Ouvindo...",
               "working": "⚙ Trabalhando...", "approval": "❓ Diga sim / não",
               "stopped": "■ Parado", "waiting_wake": "🎙 Diga DiveDesk",
               "task": "Tarefa:", "dry_run": "Dry-run", "settings": "Configurações",
               "start": "▶ Iniciar", "stop": "■ Parar", "language": "Idioma"},
    },
    "fr": {
        "name": "Français (French)", "tts": "fr",
        "wake": ["divedesk", "dive desk", "écoute", "bonjour divedesk"],
        "stop": ["arrête", "stop", "halte"],
        "yes": ["oui", "fais-le", "d'accord", "yes"],
        "no": ["non", "ne fais pas", "arrête"],
        "say": {"listening": "J'écoute. Dis DiveDesk, puis ta tâche.",
                "listening_always": "J'écoute.",
                "say_task": "Je t'écoute, dis la tâche.",
                "stopped": "D'accord, arrêté.",
                "working": "D'accord : {task}",
                "approval": "C'est risqué : {action} {text}. Je le fais ? Dis oui ou non.",
                "approved": "D'accord, je le fais.",
                "refused": "D'accord, je ne le ferai pas.",
                "done": "Terminé. {summary}",
                "blocked": "Arrêté car tu as dit non.",
                "error": "Problème : {error}"},
        "ui": {"voice_mode": "🎙 Mode vocal", "listening": "🎙 J'écoute...",
               "working": "⚙ Je travaille...", "approval": "❓ Dis oui / non",
               "stopped": "■ Arrêté", "waiting_wake": "🎙 Dis DiveDesk",
               "task": "Tâche :", "dry_run": "Dry-run", "settings": "Réglages",
               "start": "▶ Démarrer", "stop": "■ Arrêter", "language": "Langue"},
    },
    "de": {
        "name": "Deutsch (German)", "tts": "de",
        "wake": ["divedesk", "dive desk", "hör zu", "hallo divedesk"],
        "stop": ["stopp", "halt", "stop"],
        "yes": ["ja", "mach es", "ok", "yes"],
        "no": ["nein", "mach es nicht", "stopp"],
        "say": {"listening": "Ich höre zu. Sag DiveDesk, dann deine Aufgabe.",
                "listening_always": "Ich höre zu.",
                "say_task": "Ich höre, sag die Aufgabe.",
                "stopped": "Okay, gestoppt.",
                "working": "Okay: {task}",
                "approval": "Das ist riskant: {action} {text}. Soll ich? Sag ja oder nein.",
                "approved": "Okay, ich mache es.",
                "refused": "Okay, ich mache es nicht.",
                "done": "Fertig. {summary}",
                "blocked": "Gestoppt, weil du nein gesagt hast.",
                "error": "Problem: {error}"},
        "ui": {"voice_mode": "🎙 Sprachmodus", "listening": "🎙 Ich höre zu...",
               "working": "⚙ Ich arbeite...", "approval": "❓ Sag ja / nein",
               "stopped": "■ Gestoppt", "waiting_wake": "🎙 Sag DiveDesk",
               "task": "Aufgabe:", "dry_run": "Dry-run", "settings": "Einstellungen",
               "start": "▶ Start", "stop": "■ Stopp", "language": "Sprache"},
    },
    "id": {
        "name": "Bahasa Indonesia", "tts": "id",
        "wake": ["divedesk", "dive desk", "dengar", "halo divedesk"],
        "stop": ["berhenti", "stop", "henti"],
        "yes": ["ya", "lakukan", "oke", "yes"],
        "no": ["tidak", "jangan", "berhenti", "no"],
        "say": {"listening": "Mendengarkan. Katakan DiveDesk, lalu tugasmu.",
                "listening_always": "Mendengarkan.",
                "say_task": "Saya mendengarkan, katakan tugasnya.",
                "stopped": "Oke, berhenti.",
                "working": "Oke: {task}",
                "approval": "Ini berisiko: {action} {text}. Lakukan? Katakan ya atau tidak.",
                "approved": "Oke, dilakukan.",
                "refused": "Oke, tidak dilakukan.",
                "done": "Selesai. {summary}",
                "blocked": "Berhenti karena kamu bilang tidak.",
                "error": "Masalah: {error}"},
        "ui": {"voice_mode": "🎙 Mode suara", "listening": "🎙 Mendengarkan...",
               "working": "⚙ Bekerja...", "approval": "❓ Katakan ya / tidak",
               "stopped": "■ Berhenti", "waiting_wake": "🎙 Katakan DiveDesk",
               "task": "Tugas:", "dry_run": "Dry-run", "settings": "Pengaturan",
               "start": "▶ Mulai", "stop": "■ Berhenti", "language": "Bahasa"},
    },
}

# v0.3.0 Show/Do mode + pause/resume words and phrases, merged into
# every pack below. Show = point and explain, never click.
# Do = actually execute. Phrases are explicit ("show me",
# "শুধু দেখাও") so normal tasks containing করো don't flip the mode.
_MODE_WORDS = {
    "en": {"show": ["show me", "just show", "show mode", "only show"],
           "do": ["do it", "do mode", "do the task", "go do it"],
           "pause": ["pause", "wait a bit", "hold on"],
           "resume": ["resume", "continue", "carry on"]},
    "bn": {"show": ["শুধু দেখাও", "দেখাও শুধু", "show mode", "শুধু দেখা"],
           "do": ["এবার করো", "কাজটা করো", "do mode", "এখন করো"],
           "pause": ["একটু থামো", "পজ", "অপেক্ষা করো", "pause"],
           "resume": ["আবার শুরু", "চালিয়ে যাও", "resume", "continue"]},
    "hi": {"show": ["सिर्फ दिखाओ", "show me"], "do": ["अब करो", "do it"],
           "pause": ["रुको थोड़ा", "pause"], "resume": ["फिर शुरू", "continue"]},
    "ur": {"show": ["صرف دکھاؤ", "show me"], "do": ["اب کرو", "do it"],
           "pause": ["ذرا رکو", "pause"], "resume": ["پھر شروع", "continue"]},
    "ar": {"show": ["أرني فقط", "show me"], "do": ["افعل الآن", "do it"],
           "pause": ["انتظر قليلا", "pause"], "resume": ["تابع", "continue"]},
    "es": {"show": ["solo muéstrame", "show me"], "do": ["hazlo ahora", "do it"],
           "pause": ["pausa", "espera"], "resume": ["continúa", "continue"]},
    "pt": {"show": ["só mostra", "show me"], "do": ["faz agora", "do it"],
           "pause": ["pausa", "espera"], "resume": ["continua", "continue"]},
    "fr": {"show": ["montre-moi seulement", "show me"],
           "do": ["fais-le maintenant", "do it"],
           "pause": ["pause", "attends"], "resume": ["continue", "reprends"]},
    "de": {"show": ["zeig mir nur", "show me"], "do": ["mach es jetzt", "do it"],
           "pause": ["pause", "warte kurz"], "resume": ["weiter", "continue"]},
    "id": {"show": ["tunjukkan saja", "show me"],
           "do": ["lakukan sekarang", "do it"],
           "pause": ["jeda", "tunggu sebentar"],
           "resume": ["lanjutkan", "continue"]},
}
_MODE_SAY = {
    "en": {"paused": "Paused. Say resume to continue.",
           "resumed": "Resuming.",
           "show_mode": "Show mode. I will point and explain, not click.",
           "do_mode": "Do mode. I will do the task myself."},
    "bn": {"paused": "থামিয়ে রাখলাম। আবার শুরু বললেই চলবে।",
           "resumed": "আবার শুরু করছি।",
           "show_mode": "Show mode। শুধু দেখিয়ে বুঝিয়ে দেব, click করব না।",
           "do_mode": "Do mode। কাজটা নিজেই করে দেব।"},
}
_MODE_UI = {
    "en": {"thinking": "Thinking...", "doing": "Doing...",
           "done": "Done", "paused": "Paused",
           "show": "Show", "do": "Do",
           "show_hint": "Point + explain, no clicking",
           "do_hint": "Do the task for me",
           "history": "History", "self_test": "Self-test",
           "copy_debug": "Copy debug info", "pause": "Pause",
           "resume": "Resume"},
    "bn": {"thinking": "ভাবছি...", "doing": "করছি...",
           "done": "হয়ে গেছে", "paused": "থামানো আছে",
           "show": "Show (দেখাও)", "do": "Do (করো)",
           "show_hint": "দেখিয়ে বুঝিয়ে দেবে, click করবে না",
           "do_hint": "কাজটা নিজেই করে দেবে",
           "history": "আগের কাজ", "self_test": "Self-test",
           "copy_debug": "Debug info copy", "pause": "Pause",
           "resume": "Resume"},
}
for _code, _pack in PACKS.items():
    for _kind, _ws in _MODE_WORDS.get(_code, {}).items():
        _pack.setdefault(_kind, _ws)
    for _key, _text in _MODE_SAY.get(_code, _MODE_SAY["en"]).items():
        _pack["say"].setdefault(_key, _text)
    for _key, _text in _MODE_UI.get(_code, _MODE_UI["en"]).items():
        _pack["ui"].setdefault(_key, _text)

DEFAULT = "en"
# Safety net: these stop words work whatever language is selected.
ALWAYS_STOP = ["stop", "থামো"]


def pack(code):
    return PACKS.get(code or DEFAULT, PACKS[DEFAULT])


def words(code, kind):
    """Wake/stop/yes/no words: selected language + en + bn safety net."""
    out = []
    for c in (code or DEFAULT, "en", "bn"):
        for w in pack(c)[kind]:
            if w not in out:
                out.append(w)
    if kind == "stop":
        for w in ALWAYS_STOP:
            if w not in out:
                out.append(w)
    return out


def say_text(code, key, **fmt):
    text = pack(code)["say"].get(key) or PACKS["en"]["say"][key]
    try:
        return text.format(**fmt)
    except (KeyError, IndexError):
        return text


def ui_text(code, key):
    return pack(code)["ui"].get(key) or PACKS["en"]["ui"][key]


# Script ranges for auto-detecting language from a first transcript.
_SCRIPTS = [
    ("bn", "\u0980", "\u09ff"),   # Bengali
    ("hi", "\u0900", "\u097f"),   # Devanagari
    ("ar", "\u0600", "\u06ff"),   # Arabic script (ar/ur; default ar)
]


def detect_language(text, default=DEFAULT):
    """Best-effort script detection; Latin script stays default/en.
    Urdu vs Arabic share script - user picker wins there."""
    counts = {}
    for ch in str(text or ""):
        for code, lo, hi in _SCRIPTS:
            if lo <= ch <= hi:
                counts[code] = counts.get(code, 0) + 1
    if counts:
        return max(counts, key=counts.get)
    return default

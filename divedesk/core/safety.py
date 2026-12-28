"""DiveDesk safety rules.

The agent must never type passwords, and anything that sends, deletes,
pays, or changes settings needs a human approval first.
"""
import re

# Words that mark an action as high-risk wherever they appear
# (English + Bangla, since commands may be in either language).
HIGH_RISK_WORDS = [
    "send", "delete", "remove", "pay", "payment", "buy", "purchase",
    "checkout", "transfer", "password", "otp", "pin code", "uninstall",
    "format", "shutdown", "restart", "settings change", "factory reset",
    "পাঠাও", "মুছে", "ডিলিট", "পেমেন্ট", "কিনো", "টাকা পাঠা",
    "পাসওয়ার্ড", "বন্ধ করো",
]

PASSWORD_WORDS = ["password", "passcode", "otp", "pin code", "পাসওয়ার্ড"]


def _contains(text, words):
    t = (text or "").lower()
    return [w for w in words if w in t]


def classify(action):
    """Return (risk, reasons). risk is 'low' or 'high'."""
    reasons = []
    if action.get("risk") == "high":
        reasons.append("model marked high risk")
    blob = " ".join(str(action.get(k, "")) for k in ("action", "text", "reason", "target"))
    hits = _contains(blob, HIGH_RISK_WORDS)
    if hits:
        reasons.append("high-risk words: " + ", ".join(sorted(set(hits))))
    if action.get("action") == "ask":
        reasons.append("model asked the human")
    return ("high" if reasons else "low"), reasons


def is_password_action(action):
    blob = " ".join(str(action.get(k, "")) for k in ("text", "reason", "target"))
    return bool(_contains(blob, PASSWORD_WORDS))


def needs_approval(action):
    risk, _ = classify(action)
    return risk == "high"

"""Startup self-test: brain / mic / screen / hands, with fix steps.

Every check is a probe function returning (status, detail) where
status is "ok" | "warn" | "fail". Failed checks auto-retry once.
The UI shows green/amber/red dots plus the exact fix step, so a
problem says what to do instead of just breaking. Probes are
injectable, so all of this is testable without hardware.
"""
import json
import urllib.error
import urllib.request

from .gemini import DEFAULT_MODEL, parse_error_body

CHECKS = ["brain", "mic", "screen", "hands"]

FIX_STEPS = {
    "brain": ("Paste your free Gemini API key in Settings "
              "(aistudio.google.com/apikey) and check your internet."),
    "mic": ("Allow microphone access for Python in Windows Settings > "
            "Privacy > Microphone, and install: pip install "
            "sounddevice numpy"),
    "screen": ("Install Pillow: pip install pillow. Without screen "
               "capture DiveDesk cannot see your screen."),
    "hands": ("Install pyautogui: pip install pyautogui. Without it, "
              "only Show mode works (no clicking)."),
}

LABELS = {"brain": "Brain (Gemini)", "mic": "Mic",
          "screen": "Screen", "hands": "Hands (mouse/keyboard)"}


def _normalise(result):
    if isinstance(result, tuple) and len(result) == 2:
        status, detail = result
        if status not in ("ok", "warn", "fail"):
            status = "ok" if status else "fail"
        return status, str(detail or "")
    return ("ok" if result else "fail"), ""


def run_self_test(probes, retries=1):
    """Run probes {name: fn}; retry each non-ok check `retries` times.

    Returns {name: {"status","detail","fix","attempts"}} plus the
    caller can use overall_status(). A probe that raises is a fail
    with the exception as detail - never propagates.
    """
    results = {}
    for name, probe in probes.items():
        status, detail, attempts = "fail", "", 0
        for _ in range(retries + 1):
            attempts += 1
            try:
                status, detail = _normalise(probe())
            except Exception as e:
                status, detail = "fail", str(e)
            if status == "ok":
                break
        results[name] = {
            "status": status, "detail": detail, "attempts": attempts,
            "fix": "" if status == "ok" else FIX_STEPS.get(name, ""),
            "label": LABELS.get(name, name),
        }
    return results


def overall_status(results):
    statuses = [r["status"] for r in results.values()]
    if statuses and all(s == "ok" for s in statuses):
        return "ok"
    if any(s == "fail" for s in statuses):
        return "fail"
    return "warn"


# ---------- real probes (hardware / network, lazy imports) ----------

def _models_transport(api_key):
    req = urllib.request.Request(
        "https://generativelanguage.googleapis.com/v1beta/models",
        headers={"x-goog-api-key": api_key})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read())


def brain_probe(cfg, transport=None):
    """Light reachability check: list models, confirm ours exists."""
    key = (cfg or {}).get("gemini_api_key", "")
    if not key:
        return "fail", "no API key saved yet"
    model = (cfg or {}).get("model") or DEFAULT_MODEL
    try:
        data = (transport or _models_transport)(key)
    except urllib.error.HTTPError as e:
        return "fail", (f"HTTP {e.code}: "
                        + parse_error_body(e.read() if e.fp else b"", key))
    except Exception as e:
        return "warn", f"could not reach Gemini ({e}); will retry on use"
    names = [str(m.get("name", "")).split("/")[-1]
             for m in data.get("models", [])]
    if model in names:
        return "ok", f"{model} reachable"
    flash = [n for n in names if "flash" in n]
    if flash:
        return "warn", f"{model} not listed; fallback will use {flash[0]}"
    return "warn", "Gemini reachable but no flash model listed"


def mic_probe():
    try:
        import sounddevice as sd
    except ImportError:
        return "fail", "sounddevice not installed"
    try:
        devices = sd.query_devices()
        inputs = [d for d in devices
                  if d.get("max_input_channels", 0) > 0]
        if inputs:
            return "ok", str(inputs[0].get("name", "microphone"))[:60]
        return "fail", "no input device found"
    except Exception as e:
        return "fail", f"mic error: {e}"


def screen_probe():
    try:
        from .agent import capture_screenshot
        img = capture_screenshot()
        return "ok", f"{img.width}x{img.height}"
    except Exception as e:
        return "fail", f"screen capture failed: {e}"


def hands_probe():
    try:
        import pyautogui
        w, h = pyautogui.size()
        return "ok", f"pyautogui ready ({w}x{h})"
    except ImportError:
        return "warn", "pyautogui missing - Show mode only"
    except Exception as e:
        return "warn", f"pyautogui present but not usable: {e}"


def default_probes(cfg, transport=None):
    return {
        "brain": lambda: brain_probe(cfg, transport=transport),
        "mic": mic_probe,
        "screen": screen_probe,
        "hands": hands_probe,
    }

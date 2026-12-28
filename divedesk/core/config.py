"""Local config: API key lives OUTSIDE the repo, never logged."""
import json
import os


def config_path():
    base = os.environ.get("DIVEDESK_HOME") or os.path.expanduser("~/.divedesk")
    return os.path.join(base, "config.json")


def load():
    try:
        with open(config_path(), encoding="utf-8") as f:
            cfg = json.load(f)
    except (OSError, json.JSONDecodeError):
        return {}
    # Migrate retired model ids (gemini-2.5-flash 404s since Dec 2026).
    from .gemini import DEFAULT_MODEL, is_retired_model
    if is_retired_model(cfg.get("model")):
        cfg["model"] = DEFAULT_MODEL
        try:
            save(cfg)
        except OSError:
            pass
    return cfg


def save(cfg):
    path = config_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cfg, f)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return path


def redact(text, cfg=None):
    """Strip the API key from any text before logging/showing."""
    key = (cfg or load()).get("gemini_api_key", "")
    if key and key in str(text):
        return str(text).replace(key, "***REDACTED***")
    return text

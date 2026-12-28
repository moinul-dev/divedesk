"""Rotating local log + redacted debug info for bug reports.

Logs live in ~/.divedesk/logs/ (outside the repo). The API key is
redacted from debug info; it is never written to the log by us.
"""
import importlib.util
import logging
import logging.handlers
import os
import platform
import sys

from . import config

_logger = None


def home_dir():
    return os.environ.get("DIVEDESK_HOME") or os.path.expanduser("~/.divedesk")


def log_dir():
    return os.path.join(home_dir(), "logs")


def log_path():
    return os.path.join(log_dir(), "divedesk.log")


def get_logger(name="divedesk"):
    """Rotating file logger (3 x 512KB), created once."""
    global _logger
    if _logger is not None:
        return _logger
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    try:
        os.makedirs(log_dir(), exist_ok=True)
        handler = logging.handlers.RotatingFileHandler(
            log_path(), maxBytes=512 * 1024, backupCount=3,
            encoding="utf-8")
        handler.setFormatter(logging.Formatter(
            "%(asctime)s %(levelname)s %(message)s"))
        logger.addHandler(handler)
    except OSError:
        logger.addHandler(logging.NullHandler())
    _logger = logger
    return logger


def _dep_present(name):
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


def debug_info(cfg=None):
    """Human-readable debug block, safe to paste anywhere (no key)."""
    from .. import __version__
    cfg = cfg if cfg is not None else config.load()
    deps = {d: ("yes" if _dep_present(d) else "MISSING")
            for d in ("PIL", "pyautogui", "sounddevice", "numpy",
                      "pyttsx3", "tkinter")}
    lines = [
        "DiveDesk debug info",
        f"version: {__version__}",
        f"os: {platform.platform()}",
        f"python: {sys.version.split()[0]}",
        f"model: {cfg.get('model', '(default)')}",
        f"language: {cfg.get('language', 'en')}",
        f"mode: {cfg.get('mode', 'do')}",
        "api key: " + ("saved locally (hidden)"
                       if cfg.get("gemini_api_key") else "NOT saved"),
        "deps: " + ", ".join(f"{k}={v}" for k, v in deps.items()),
        f"log file: {log_path()}",
    ]
    return config.redact("\n".join(lines), cfg)

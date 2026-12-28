"""Task history store: what DiveDesk did, kept locally as JSON.

~/.divedesk/history.json, newest first, capped. Corrupt/missing
file is treated as empty history - it must never crash the app.
"""
import json
import os
import time

from .applog import home_dir

MAX_ENTRIES = 100


def history_path():
    return os.path.join(home_dir(), "history.json")


class HistoryStore:
    def __init__(self, path=None, max_entries=MAX_ENTRIES):
        self.path = path or history_path()
        self.max_entries = max_entries
        self._entries = self._load()

    def _load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list):
                return [e for e in data if isinstance(e, dict)]
        except (OSError, json.JSONDecodeError):
            pass
        return []

    def _save(self):
        try:
            os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self._entries, f, ensure_ascii=False)
            os.replace(tmp, self.path)
        except OSError:
            pass  # history is nice-to-have, never fatal

    def add(self, task, status, summary="", mode="do", when=None):
        entry = {
            "task": str(task or "")[:300],
            "status": str(status or ""),
            "summary": str(summary or "")[:300],
            "mode": mode if mode in ("show", "do") else "do",
            "when": int(when if when is not None else time.time()),
        }
        self._entries.insert(0, entry)
        self._entries = self._entries[:self.max_entries]
        self._save()
        return entry

    def list(self, limit=20):
        return list(self._entries[:limit])

    def clear(self):
        self._entries = []
        self._save()

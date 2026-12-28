"""First-run wizard state logic (pure, testable, no GUI).

Steps: 1 key -> 2 mic test -> 3 dry-run demo -> 4 go live.
The API key itself is never stored in wizard state, only whether
one exists (config.py owns the key, outside the repo).
"""

STEPS = ["key", "mic", "demo", "live"]
AI_STUDIO_URL = "https://aistudio.google.com/apikey"


class Wizard:
    def __init__(self, has_key=False, mic_ok=False, demo_done=False):
        self.done = {"key": bool(has_key), "mic": bool(mic_ok),
                     "demo": bool(demo_done), "live": False}

    @property
    def current(self):
        for step in STEPS:
            if not self.done[step]:
                return step
        return "live"

    @property
    def complete(self):
        return all(self.done[s] for s in STEPS[:3])

    def can_advance(self, step=None):
        step = step or self.current
        idx = STEPS.index(step)
        return all(self.done[s] for s in STEPS[:idx])

    def complete_step(self, step, ok=True):
        """Mark a step done only if earlier steps are done."""
        if step not in STEPS or not self.can_advance(step):
            return False
        self.done[step] = bool(ok)
        return self.done[step]

    def progress(self):
        return sum(1 for s in STEPS[:3] if self.done[s]), 3

    def to_dict(self):
        return {"done": dict(self.done), "current": self.current,
                "complete": self.complete}

"""Offline demo: fake screen + scripted brain, no key, no internet."""
import json

from .core.agent import Executor, run_agent


def fake_screen(step=[0]):
    from PIL import Image, ImageDraw
    step[0] += 1
    img = Image.new("RGB", (1280, 720), (16, 20, 24))
    d = ImageDraw.Draw(img)
    d.rectangle([80, 80, 1200, 640], fill=(28, 34, 42))
    d.rectangle([120, 140, 700, 200], fill=(240, 244, 248))   # search box
    d.rectangle([720, 140, 860, 200], fill=(163, 230, 53))    # button
    d.text((140, 160), "Search YouTube", fill=(90, 100, 110))
    d.text((745, 160), "Search", fill=(10, 14, 10))
    d.text((120, 260), f"Fake screen - step {step[0]}", fill=(200, 210, 220))
    return img


class ScriptedBrain:
    SCRIPT = [
        {"action": "click", "x": 320, "y": 235, "reason": "click search box", "risk": "low"},
        {"action": "type", "text": "lofi music", "reason": "type the search", "risk": "low"},
        {"action": "key", "text": "enter", "reason": "submit search", "risk": "low"},
        {"action": "wait", "reason": "results loading", "risk": "low"},
        {"action": "done", "text": "Searched YouTube for lofi music", "reason": "task complete", "risk": "low"},
    ]

    def __init__(self):
        self.i = 0

    def decide(self, task, history, jpeg_bytes):
        action = self.SCRIPT[min(self.i, len(self.SCRIPT) - 1)]
        self.i += 1
        return json.dumps(action)


def run_demo(on_step=None):
    return run_agent(
        "YouTube-e lofi music search koro",
        brain=ScriptedBrain(),
        executor=Executor(dry_run=True, screen_size=(1280, 720)),
        screenshot_fn=fake_screen,
        approve=lambda a, r: False,
        on_step=on_step,
    )

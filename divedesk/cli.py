import argparse
import json
import os

from .core import config
from .core.agent import Executor, GeminiBrain, capture_screenshot, run_agent
from .demo import run_demo


def _show(entry):
    a = entry.get("action", {})
    print(f"step {entry['step']}: {entry.get('event')} "
          f"{a.get('action', '')} {a.get('text', '')} "
          f"risk={entry.get('risk')} shot={entry.get('screenshot_kb')}KB")


def main(argv=None):
    p = argparse.ArgumentParser(prog="divedesk",
                                description="Computer-use agent for old laptops")
    sub = p.add_subparsers(dest="cmd")
    r = sub.add_parser("run", help="run a task")
    r.add_argument("task")
    r.add_argument("--dry-run", action="store_true")
    r.add_argument("--max-steps", type=int, default=25)
    r.add_argument("--mode", choices=["show", "do"], default="do",
                   help="show = point only, never click")
    sub.add_parser("demo", help="offline demo, no key needed")
    sub.add_parser("selftest", help="check brain/mic/screen/hands")
    sub.add_parser("demo-voice", help="offline simulated voice loop")
    v = sub.add_parser("voice", help="hands-free voice mode, starts listening")
    v.add_argument("--always", action="store_true",
                   help="no wake word needed")
    v.add_argument("--dry-run", action="store_true",
                   help="show actions, do not click")
    v.add_argument("--max-steps", type=int, default=25)
    v.add_argument("--lang", default=None,
                   help="voice language en bn hi ur ar es pt fr de id "
                        "(default: auto/saved; UI is English)")
    v.add_argument("--mode", choices=["show", "do"], default="do",
                   help="show = point only, never click")
    sub.add_parser("ui", help="open the window")
    args = p.parse_args(argv)

    if args.cmd == "selftest":
        from .core import selftest
        results = selftest.run_self_test(
            selftest.default_probes(config.load()))
        for r in results.values():
            print(f"{r['label']}: {r['status']} - {r['detail']}")
            if r["fix"]:
                print(f"  Fix: {r['fix']}")
        print("overall:", selftest.overall_status(results))
        return 0
    if args.cmd == "demo":
        res = run_demo(on_step=_show)
        print("demo status:", res["status"], "-", res.get("summary", ""))
        return 0
    if args.cmd == "demo-voice":
        from .core.voice import demo_voice
        res = demo_voice()
        for line in res["log"]:
            print(line)
        print("demo-voice status:", res["status"])
        return 0
    if args.cmd == "voice":
        return _voice(args)
    if args.cmd == "run":
        cfg = config.load()
        key = cfg.get("gemini_api_key") or os.environ.get("GEMINI_API_KEY", "")
        brain = GeminiBrain(key, cfg.get("model", "gemini-3.8-flash"),
                            on_notice=print)

        def approve(action, reasons):
            ans = input(f"APPROVE {action['action']} {action.get('text','')} "
                        f"({', '.join(reasons)})? [y/N] ")
            return ans.strip().lower() == "y"
        res = run_agent(args.task, brain,
                        Executor(dry_run=args.dry_run, mode=args.mode),
                        screenshot_fn=capture_screenshot, approve=approve,
                        max_steps=args.max_steps, on_step=_show)
        print("status:", res["status"], res.get("summary", ""))
        return 0
    from .ui import launch
    launch()
    return 0


def _voice(args):
    """Hands-free: launch it, then only talk. No touching the laptop."""
    from .core.voice import VoiceDepsMissing, VoiceLoop, listen_once, speak
    cfg = config.load()
    key = cfg.get("gemini_api_key") or os.environ.get("GEMINI_API_KEY", "")
    if not key:
        print("Gemini API key missing. Run: python -m divedesk ui "
              "-> Settings, paste your free key once. Then voice mode "
              "is hands-free.")
        return 2
    model = cfg.get("model", "gemini-3.8-flash")
    stop_flag = os.path.join(os.path.expanduser("~/.divedesk"), "STOP")
    if os.path.exists(stop_flag):
        os.remove(stop_flag)
    from .core.control import TaskControl
    from .core.history import HistoryStore
    brain = GeminiBrain(key, model, on_notice=print)
    executor = Executor(dry_run=args.dry_run, mode=args.mode)
    control = TaskControl()
    history = HistoryStore()

    def run_task(task, approve, on_step):
        executor.mode = loop.mode
        return run_agent(task, brain, executor,
                         screenshot_fn=capture_screenshot,
                         approve=approve, max_steps=args.max_steps,
                         stop_flag=stop_flag, control=control,
                         on_step=on_step)
    loop = VoiceLoop(
        listen_fn=lambda: listen_once(key, brain.model, on_notice=print),
        run_task_fn=run_task, speak_fn=speak,
        always=args.always, dry_run=args.dry_run, stop_flag=stop_flag,
        lang=args.lang or cfg.get('language', 'en'),
        mode=args.mode, control=control, interrupt=True,
        on_task=lambda e: history.add(e["task"], e["status"],
                                      e.get("summary", ""),
                                      e.get("mode", "do")),
        on_status=lambda st: print(f"[status] {st}"))
    try:
        res = loop.run()
    except VoiceDepsMissing as e:
        print(e)
        return 2
    print("voice status:", res["status"])
    return 0

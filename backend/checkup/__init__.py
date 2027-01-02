"""The system check: "check the system" looks at the computer and at what KOCHERLA needs, tells what is wrong, and lists the
open apps that are not being used, so they can be closed.

  checks.py    memory, processor, disk, battery, internet, Windows security, microphone, AI model, phone
  programs.py  which apps run, when each was last in front, closing and ending them
  intents.py   the sentences that start it, and "close them all", "close Teams", "keep them"
  phrases.py   what is said, in English, Telugu and Hindi"""
from __future__ import annotations

from .checks import ORDER, Checkup, progress
from .intents import apps_answer, check_intent
from .phrases import ENDABLE, check_phrase, checkup_phrase, closed_phrase, question
from .programs import LOOK_S, AppWatch

__all__ = ["CLOSERS", "ENDABLE", "LOOK_S", "ORDER", "AppWatch", "Checkup", "apps_answer", "check_intent", "check_phrase", "checkup_phrase",
           "closed_phrase", "progress", "question", "register_check_actions"]

CLOSERS = ("apps_close", "apps_end")


def register_check_actions(reg, checkup: Checkup) -> None:
    from ..security.context import current_device
    from ..tools.registry import Tool, ToolError

    def check() -> dict:
        here = current_device.get() is None  # a tablet is not told which apps are open on the computer
        return {**checkup.run(apps=here), "listed": here}

    def finish(end: bool):
        def run(apps: list[str]) -> dict:
            if current_device.get() is not None:
                raise ToolError("apps can only be closed at the computer", "check_only_here")
            return checkup.finish(apps, end)
        return run

    which = {"apps": {"type": "array", "maxItems": 12, "items": {"type": "string", "minLength": 1, "maxLength": 60}}}
    reg.register(Tool("system_check", "Check the computer (memory, disk, battery, internet, security...) and list open apps that are not being used",
                      {}, check, category="info", routable=False,
                      audit_result=lambda r: f"{sum(c['state'] == 'bad' for c in r['checks'])} problems, {len(r['apps'])} unused apps"))
    reg.register(Tool("apps_close", "Ask apps from the last system check to close (they can still ask to save work)", which, finish(False),
                      confirm=True, risk="sensitive", verifies=True, category="apps", routable=False, summarize=lambda a: question("apps_close", a, "en")))
    reg.register(Tool("apps_end", "Stop apps from the last system check that did not close; unsaved work in them is lost", which, finish(True),
                      confirm=True, risk="destructive", verifies=True, category="apps", routable=False, summarize=lambda a: question("apps_end", a, "en")))

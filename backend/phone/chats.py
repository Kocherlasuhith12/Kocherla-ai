"""Which chats of the phone KOCHERLA read out or showed lately, so that "reply ..." knows whose message is meant.

Kept in memory only and for a few minutes: the name of the chat and its app, never what was written in it.
"""
from __future__ import annotations

import time
from collections import OrderedDict

RECENT_S = 600.0  # so long after it was read out, "reply ..." means that message
JUST_S = 90.0  # so long, "tell him ...", "answer ..." and "say ..." do as well (reply.py)
FORGET_S = RECENT_S + 180  # a question that is still open may need it a little longer
MOST = 30


class Chats:
    """The chats KOCHERLA read out or showed, newest last: whose they are, never what they said."""

    def __init__(self) -> None:
        self._items: OrderedDict[str, dict] = OrderedDict()

    def told(self, notes: list[dict], device: str) -> None:
        """``notes`` were just shown or read, the newest last."""
        now = time.monotonic()
        for n in notes:
            if n.get("reply") and n.get("message") and n.get("key") and n.get("title"):
                self._items.pop(n["key"], None)
                self._items[n["key"]] = {**{k: n.get(k) for k in ("key", "app", "package", "title")}, "group": n.get("group") is True,
                                         "device": device, "at": now}
        while self._items and (len(self._items) > MOST or next(iter(self._items.values()))["at"] < now - FORGET_S):
            self._items.popitem(last=False)

    def keep(self, chat: dict) -> None:
        """This one is being answered now: it stays known until the "yes"."""
        self._items.pop(chat["key"], None)
        self._items[chat["key"]] = {**chat, "at": time.monotonic()}

    def get(self, key: str) -> dict | None:
        return self._items.get(key)

    def recent(self, within: float = RECENT_S) -> list[dict]:
        """Newest first."""
        now = time.monotonic()
        return [c for c in reversed(self._items.values()) if now - c["at"] < within]

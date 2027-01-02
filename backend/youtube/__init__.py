"""YouTube in the user's own browser: searching in YouTube's search box, playing the video that was named, choosing from
the page, the player's controls, YouTube's sections and channels. See page.py (the page), actions.py (what is done),
intents.py (the sentences) and phrases.py (the answers)."""
from __future__ import annotations

import threading
from collections.abc import Callable

from ..actions.system import ActionError
from . import actions, page
from .intents import youtube_intent
from .phrases import YOUTUBE_TOOLS, youtube_phrase

__all__ = ["YOUTUBE_TOOLS", "find_and_play", "register_youtube_actions", "search_or_open", "youtube_intent", "youtube_phrase"]

_one = threading.Lock()  # one thing at a time on the page


def _on_page(fn: Callable, start: str = "") -> dict:
    """``fn`` with the YouTube page. page.Unreadable when this browser does not let KOCHERLA see the page."""
    with _one:
        try:
            with page.open_page(start) as p:
                return fn(p)
        except (ActionError, page.Unreadable):
            raise
        except Exception as e:  # noqa: BLE001 - the tab was closed in the middle, or Windows could not reach it
            raise page.Unreadable(type(e).__name__) from e


def search_or_open(query: str = "") -> dict | None:
    """Words in YouTube's own search box. Without words: the YouTube tab, if there is one. None: open an address instead."""
    try:
        if not query:
            return _on_page(lambda p: {"query": "", "verified": True, "verification": "YouTube is the page in front"}) if page.where() else None
        found = _on_page(lambda p: actions.search(p, query), page.HOME)
    except (page.Unreadable, ActionError) as e:
        if getattr(e, "code", "") == "automation_stopped":
            raise
        return None
    top = actions.best(found, query)
    return {"query": query, "mode": "page", "count": len(found), "title": top.title if top else "", "verified": True,
            "verification": "YouTube shows the results for these words"}


def find_and_play(query: str) -> dict | None:
    """Searches for the video on YouTube, opens it and sees that it plays. None: this browser shows no page to KOCHERLA."""
    try:
        return _on_page(lambda p: actions.play(p, query), page.HOME)
    except page.Unreadable:
        return None
    except ActionError as e:
        if e.code == "youtube_no_answer":
            return None
        raise


def register_youtube_actions(reg) -> None:
    """The actions on a YouTube page that is open already, and YouTube's sections and channels. Searching and playing are
    "youtube_open" and "youtube_play" in actions/catalog.py."""
    from ..network import NET
    from ..security.context import current_device
    from ..tools.registry import Tool, ToolError

    def on(fn: Callable, start: str = "", reads: bool = False) -> dict:
        if not reg.youtube_enabled:
            raise ToolError("Opening YouTube is turned off.", "youtube_off")
        if reads and current_device.get() is not None:  # a tablet does not learn what is open on the computer
            raise ToolError("that is only possible at the computer", "page_only_here")
        if start and not NET.reach("www.youtube.com"):
            raise ToolError("There is no internet connection right now.", "no_internet")
        try:
            return _on_page(fn, start)
        except page.Unreadable as e:
            raise ToolError(f"the YouTube page could not be used ({e})", "youtube_unreadable") from None

    def youtube_pick(number: int = 0, words: str = "", kind: str = "") -> dict:
        if not number and not words.strip():
            raise ToolError("which video?", "bad_args")
        return on(lambda p: actions.pick(p, number, words.strip(), kind), page.HOME if number else "")

    def youtube_control(action: str, amount: int = 0) -> dict:
        return on(lambda p: actions.control(p, action, amount))

    def youtube_go(place: str) -> dict:
        return on(lambda p: actions.go(p, place), "" if place == "back" else page.HOME)

    def youtube_channel(name: str = "") -> dict:
        return on(lambda p: actions.channel(p, name.strip()), page.HOME if name.strip() else "")

    def youtube_titles() -> dict:
        return on(actions.titles, reads=True)

    def youtube_now() -> dict:
        return on(actions.now, reads=True)

    common = {"online": True, "category": "online", "routable": False}
    reg.register(Tool("youtube_pick", "Play a video from the YouTube page that is open: by its number on the page (-1 = the last one seen) or by words of its title",
                      {"number": {"type": "integer", "minimum": -1, "maximum": 50}, "words": {"type": "string", "maxLength": 200},
                       "kind": {"type": "string", "enum": ["", "video", "short", "playlist"]}}, youtube_pick, verifies=True, **common))
    reg.register(Tool("youtube_control", "Use the player of the YouTube video that is open", {
        "action": {"type": "string", "enum": list(actions.CONTROLS), "required": True}, "amount": {"type": "integer", "minimum": 0, "maximum": 86400}}, youtube_control, verifies=True, **common))
    reg.register(Tool("youtube_go", "Open one of YouTube's own pages (home, subscriptions, history ...) or go back to the page before",
                      {"place": {"type": "string", "enum": ["back", *actions.PLACES], "required": True}}, youtube_go, verifies=True, **common))
    reg.register(Tool("youtube_channel", "Open a YouTube channel by its name, or the channel of the video that is open",
                      {"name": {"type": "string", "maxLength": 100}}, youtube_channel, verifies=True, **common))
    # the log keeps only how many: the page can show what the user watches
    reg.register(Tool("youtube_titles", "Read out the titles of the videos on the YouTube page that is open", {}, youtube_titles,
                      audit_result=lambda r: f"{len(r['videos'])} titles read out", **common))
    reg.register(Tool("youtube_now", "Say which YouTube video is open", {}, youtube_now, audit_result=lambda r: "title read out", **common))

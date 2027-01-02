"""Reading web pages: see reader.py (a page's text), address.py (which page), helpers.py (lists from a page, projects on
GitHub) and intents.py (the sentences)."""
from __future__ import annotations

from collections.abc import Callable

from . import address, helpers, reader
from .intents import more_intent, web_intent
from .reader import passages, words_of

__all__ = ["helpers", "more_intent", "passages", "register_web_actions", "web_intent", "words_of"]


def _read(url: str) -> dict:
    """One page. A project on GitHub comes from GitHub's API (Agent-Reach), if that is installed."""
    url = reader.clean_url(url)
    if not (helpers.is_project(url) and helpers.python()):
        return reader.read_page(url)
    page = helpers.github_page(url)
    return {**page, "text": page["text"][:reader.KEPT], "chars": len(page["text"])}


def register_web_actions(reg, engine: Callable[[], tuple[str, str]] = lambda: ("", "")) -> None:
    """``engine``: the address and the model of the AI on this computer, for lists."""
    from ..security.context import current_device
    from ..tools.online import OnlineError
    from ..tools.registry import Tool, ToolError

    def allowed(page: str = "") -> None:
        if not reg.web_search_enabled:
            raise ToolError("Reading web pages uses the internet and is turned off. Turn on Web search in Tools & Permissions.", "websearch_off")
        if page and current_device.get() is not None:  # a tablet does not learn what is copied or open on the computer
            raise ToolError("that is only possible at the computer", "page_only_here")

    def online(fn):
        def call(**args):
            allowed(args.get("page", ""))
            try:
                return fn(**args)
            except OnlineError as e:
                raise ToolError(str(e), e.code) from None
        return call

    def which(url: str, page: str) -> str:
        return address.copied_link() if page == "copied" else address.open_page() if page == "open" else url

    def web_read(url: str = "", page: str = "") -> dict:
        return _read(which(url, page))

    def web_list(wanted: str, url: str = "", page: str = "") -> dict:
        program = helpers.start("list")
        try:
            found = _read(which(url, page))
            got = helpers.page_list(program, found, wanted, *engine())
        finally:
            helpers.end(program)
        if not got["items"]:
            raise OnlineError("Nothing like that was found on the page.", "page_no_list")
        return {"title": found["title"], "site": found["site"], "url": found["url"], "wanted": wanted, **got}

    def github_search(query: str) -> dict:
        found = helpers.github_search(query)
        if not found:
            raise OnlineError("No project was found.", "github_none")
        return {"query": query, "results": found}

    which_page = {"url": {"type": "string", "maxLength": 2000}, "page": {"type": "string", "enum": ["", "copied", "open"]}}
    reg.register(Tool("web_read", "Read a public web page: an address, the link the user copied (copied) or the page open in the browser (open)",
                      which_page, online(web_read), online=True, category="online", routable=False,
                      audit_result=lambda r: f"{r['site']}: {r['chars']} characters read"))
    reg.register(Tool("web_list", "Make a list of something from a public web page",
                      {"wanted": {"type": "string", "required": True, "maxLength": 200}, **which_page}, online(web_list), online=True, category="online", routable=False,
                      audit_result=lambda r: f"{r['site']}: {len(r['items'])} entries"))
    reg.register(Tool("github_search", "Find public projects on GitHub", {"query": {"type": "string", "required": True, "maxLength": 200}},
                      online(github_search), online=True, category="online", routable=False, audit_result=lambda r: f"{len(r['results'])} projects"))

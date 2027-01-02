"""Sentences that ask for a page to be read: "summarise https://...", "read the link I copied", "what does this article
say about the price?", and after a search or a page "tell me more", "read the second one"."""
from __future__ import annotations

import re

from .address import first_link

_HEAD = r"(?:(?:hey\s+kocherla|ok(?:ay)?|please|now|so|and|can\s+you|could\s+you|would\s+you|will\s+you)[\s,]+)*"
_VERB = (r"(?:read(?:\s+out)?|summari[sz]e|explain|check(?:\s+out)?|look\s+at|go\s+through|scrape|open\s+and\s+(?:read|summari[sz]e)|"
         r"tell\s+me\s+about|(?:give|tell)\s+me\s+(?:a|the)\s+summary\s+of|summary\s+of)(?:\s+(?:me|to\s+me|for\s+me))?")
_WHAT = r"(?:what\s+(?:is|are|does|do|did)|what'?s|who|when|where|how|why|which|is|are|does|do|did|find|get|tell\s+me|give\s+me|show\s+me)\b"
_PAGE = r"(?:web\s?page|web\s?site|site|page|article|news\s+article|blog(?:\s+post)?|post|story|link|url|address)"
_ADDRESS = r"(?P<url>https?://\S+|(?:[a-z0-9-]+\.)+[a-z]{2,}(?:/\S*)?)"

_READ = re.compile(rf"{_HEAD}{_VERB}\s+(?:the\s+|this\s+)?(?:{_PAGE}\s+)?(?:(?:at|from|on|of|called)\s+)?{_ADDRESS}(?P<rest>[\s,:;.!?].*)?", re.I | re.S)
_SAYS = re.compile(rf"{_HEAD}(?:what(?:'s|\s+is|\s+does|\s+do)?)\s+(?:(?:on|in|at)\s+)?(?:the\s+)?(?:{_PAGE}\s+)?{_ADDRESS}\s*(?P<rest>(?:say|says|about|have|contain)?\b.*)?", re.I | re.S)
_FIRST = re.compile(r"(?P<url>https?://\S+)(?P<rest>\s.*)?", re.I | re.S)
_LAST = re.compile(rf"{_HEAD}(?P<rest>{_WHAT}.+?)\s+(?:on|from|in|at|according\s+to|using)\s+(?:the\s+)?(?:{_PAGE}\s+)?(?P<url>https?://\S+)[\s?.!]*", re.I | re.S)
_DOT = re.compile(r"(?<=[a-z0-9])\s+dot\s+(?=[a-z]{2,})", re.I)
_SLASH = re.compile(r"(?<=[a-z0-9])\s+slash\s+(?=[a-z0-9])", re.I)

# "make a list of the prices on https://...", "list all the dates in this article"
_LIST = re.compile(rf"{_HEAD}(?:(?:make|give|get|show|write|create)\s+(?:me\s+)?(?:a\s+)?list\s+of|list(?:\s+out)?|extract|pull\s+out|collect|(?:get|find|give)(?:\s+me)?(?=\s+all\b))"
                   r"\s+(?:all\s+)?(?:of\s+)?(?P<rest>\S.*?)[\s.!?]*", re.I | re.S)
_WHERE = re.compile(r"\s+(?:on|from|in|at|of)\s+", re.I)
_THERE = re.compile(rf"(?:it|that\s+{_PAGE}|the\s+(?:same\s+)?{_PAGE})", re.I)
# "find a github project for reading web pages", "search github for a to-do app"
_PROJECTS = r"(?:projects?|repos?|repositor(?:y|ies)|code|libraries|library|tools?)"
_GITHUB = [re.compile(rf"{_HEAD}{p}[\s.!?]*", re.I) for p in (
    rf"(?:find|search|look|show|get|give|are\s+there|is\s+there)(?:\s+(?:me|for))*(?:\s+(?:a|an|any|some|the|good|best|popular))*\s+git\s?hub\s+{_PROJECTS}\s+(?:for|about|on|that|to|with|of|like)\s+(?P<q>.+?)",
    rf"(?:search|look|check)(?:\s+(?:on|in|through))?\s+git\s?hub\s+for\s+(?:(?:a|an|any|some|the)\s+)?(?:{_PROJECTS}\s+(?:for|about|that|to)\s+)?(?P<q>.+?)",
    rf"(?:find|search|look)(?:\s+(?:me|for))*\s+(?P<q>.+?)\s+(?:on|in)\s+git\s?hub")]
_PROJECT = re.compile(rf"{_HEAD}{_VERB}\s+(?:the\s+)?git\s?hub\s+{_PROJECTS}\s+(?P<who>[\w.-]+?)(?P<by>\s*/\s*|\s+slash\s+|\s+by\s+)(?P<name>[\w.-]+?)[\s.!?]*", re.I)

_COPIED = re.compile(rf"\b(?:{_PAGE}\s+(?:that\s+|which\s+)?i(?:'ve|\s+have)?\s+(?:just\s+)?copied|copied\s+{_PAGE}|{_PAGE}\s+(?:in|on|from)\s+(?:my\s+|the\s+)?clipboard)\b", re.I)
_OPEN = re.compile(r"\b(?:this|the\s+(?:current|open))\s+(?:web\s?page|web\s?site|site|article|news\s+article|blog(?:\s+post)?|story)\b", re.I)
_LINK = re.compile(r"https?://\S+", re.I)
_OTHER = re.compile(rf"{_HEAD}(?:open|go\s+to|visit|launch|start|show\s+me\s+https?:|remember|remind|type|write\s+down|save|note|add|send|share|post|message|whatsapp|"
                    r"e?mail|reply|tell\s+(?!me\b)\w+|copy|play|download|bookmark|close|delete|forget|order|call|search|google|set)\b", re.I)
_ASKS = re.compile(rf"{_HEAD}(?:{_VERB}|{_WHAT})\b", re.I)
_TALK = re.compile(r"\b(?:who\s+(?:made|built)|how\s+(?:do|can|to)\s+(?:i|you)|build|create|make|open\s+it|bookmark|close|download|share|send|copy)\b", re.I)

_MORE = re.compile(rf"{_HEAD}(?:(?:tell|give|show)\s+me\s+(?:some\s+)?more(?:\s+details?)?|(?:read|say)\s+(?:some\s+)?more|more\s+details?|what\s+else(?:\s+does\s+(?:it|the\s+{_PAGE})\s+say)?)"
                   r"(?:\s+(?:about|on)\s+(?P<q>.+?))?(?:\s+please)?[\s.!?]*", re.I)
_RESULT = re.compile(rf"{_HEAD}(?:{_VERB}|open)\s+(?:the\s+)?(?P<n>first|second|third|1st|2nd|3rd|top)(?:\s+(?:one|result|search\s+result|{_PAGE}))?[\s.!?]*", re.I)
_IT = re.compile(rf"{_HEAD}{_VERB}\s+(?:it|that|the\s+(?:full\s+|whole\s+)?{_PAGE})[\s.!?]*", re.I)
_ABOUT = re.compile(rf"{_HEAD}what\s+(?:does|did|do)\s+(?:it|that\s+{_PAGE}|the\s+{_PAGE}|they)\s+say(?:\s+(?:about|on)\s+(?P<q>.+?))?[\s.!?]*", re.I)
_THIS = re.compile(r"(?:it|this|that|them)", re.I)
_N = {"first": 1, "1st": 1, "top": 1, "second": 2, "2nd": 2, "third": 3, "3rd": 3}


def web_intent(text: str):
    """Intent("tool", "web_read", ...) for a sentence that names a page, else None."""
    from ..voice.intents import Intent

    t = re.sub(r"\s+", " ", text.replace("’", "'")).strip()
    if not t or len(t) > 2200:
        return None
    if len(t) < 300 and re.match(rf"{_HEAD}{_VERB}\b", t, re.I):  # spoken: "read python dot org slash about"
        t = _SLASH.sub("/", _DOT.sub(".", t))
    for rx in _GITHUB:
        if (m := rx.fullmatch(t)) and not first_link(t):
            return Intent("tool", "github_search", {"query": m.group("q")[:200]})
    if m := _PROJECT.fullmatch(t):
        who, name = (m.group("who"), m.group("name"))[::-1 if "by" in m.group("by").lower() else 1]
        return Intent("tool", "web_read", {"url": f"https://github.com/{who}/{name}"})
    if it := _list_intent(t):
        return it
    for rx in (_FIRST, _LAST, _READ, _SAYS):  # "what is booking.com" is no request to read it
        if (m := rx.fullmatch(t)) and first_link(m.group("url")) and (
                m.group("url")[:4].lower() == "http" or _site(m.group("url")) and (rx is not _SAYS or re.search(r"\bsays?\b|^\W*(?:\w+\W+)?what\S*(?:\s+is)?\s+on\b", t, re.I))):
            return Intent("tool", "web_read", {"url": first_link(m.group("url"))})
    if (m := _LINK.search(t)) and not _OTHER.match(t):  # asked without the page, the AI would pretend that it has read it
        return Intent("tool", "web_read", {"url": first_link(m.group())})
    if len(t.split()) > 30 or not _ASKS.match(t):
        return None
    if _COPIED.search(t):
        return Intent("tool", "web_read", {"page": "copied"})
    if _OPEN.search(t) and not _TALK.search(t):
        return Intent("tool", "web_read", {"page": "open"})
    return None


def _list_intent(t: str):
    from ..voice.intents import Intent

    for wanted, place in _list_parts(t):
        where = re.sub(rf"^(?:the\s+|this\s+)?(?:{_PAGE}\s+)?(?=https?:|[a-z0-9-]+\.)", "", place, flags=re.I)
        if (url := first_link(where)) and (url.startswith("http") or _site(url)) and " " not in where.strip():
            return Intent("tool", "web_list", {"wanted": wanted, "url": url})
        for page, rx in (("copied", _COPIED), ("open", _OPEN)):
            if rx.fullmatch(where) or rx.fullmatch(where.lower().removeprefix("the ")):
                return Intent("tool", "web_list", {"wanted": wanted, "page": page})
    return None


def _list_parts(t: str) -> list[tuple[str, str]]:
    """(what is wanted, where it stands): "the holidays in Scotland on example.com" can be split at "on" and at "in"."""
    if not (m := _LIST.fullmatch(t)):
        return []
    rest = m.group("rest")
    return [(rest[:x.start()], rest[x.end():]) for x in reversed(list(_WHERE.finditer(rest))) if 0 < x.start() <= 200]


_FILES = re.compile(r"\.(?:txt|pdf|docx?|xlsx?|pptx?|csv|py|js|ts|json|md|jpe?g|png|mp[34]|zip|exe|html?)$", re.I)


def _site(address: str) -> bool:
    """"python.org" is a site, "notes.txt" a file."""
    return "/" in address or not _FILES.search(address.rstrip(".,!?"))


def more_intent(text: str, last: str, searched: bool, read: bool) -> tuple[str, object] | None:
    """What a sentence wants after a search or a page. ``last``: what the answer just before was from ("search", "page" or
    ""), ``searched`` / ``read``: there was one in the last minutes. ("result", 2): the second page found; ("page",
    "the price"): this, from the page that was read; ("list", "the prices"): a list from it; None: it is about something else."""
    t = text.replace("’", "'").strip()
    if read and (it := next((w for w, place in _list_parts(t) if _THERE.fullmatch(place)), None)):  # "make a list of the dates on it"
        return "list", it
    if searched and (m := _RESULT.fullmatch(t)) and (last == "search" or re.search(r"result|page|article|link|site", t, re.I)):
        return "result", _N[m.group("n").lower()]
    if m := _MORE.fullmatch(t):
        q = (m.group("q") or "").strip()
        if last and (not q or _THIS.fullmatch(q) or last == "page"):
            return ("page", "" if _THIS.fullmatch(q) else q) if last == "page" else ("result", 0)
        return None
    if last == "search" and _IT.fullmatch(t):
        return "result", 0
    if m := _ABOUT.fullmatch(t):
        named = not re.search(r"\b(?:it|they)\s+say", t, re.I)
        if read and (last == "page" or named and last != "search"):
            return "page", (m.group("q") or "").strip()
        if last == "search":
            return "result", 0
    return None

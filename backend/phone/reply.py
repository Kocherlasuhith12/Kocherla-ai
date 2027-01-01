"""Answering a message on the phone by voice: "reply, yes, I'm on my way" (docs/android-companion.md).

* Which chat: the one KOCHERLA read out last, or the one that is named ("reply to Ravi, ..."). Only chats whose
  notification is still on the phone and has a reply box of its own (chats.py remembers which ones were read out).
* KOCHERLA always reads the answer and the person back and sends only after "yes" (the ``phone_reply`` tool).
* The language model has no part in it: not in what is meant, and not in what is sent.
"""
from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher

from ..actions.contacts import find_contact, names_of, sounds_like
from ..voice.intents import Intent
from .phrases import spoken_number, text

MAX_MESSAGE = 1000

COUNT = re.compile(r"\s*[(\[]\s*\d+\s+[^)\]]*[)\]]\s*:?\s*$")  # "Ravi (2 messages)"
_NUMBER = re.compile(r"\+?\d[\d\s\-()]{6,20}")


class ReplyError(Exception):
    def __init__(self, code: str, name: str = "") -> None:
        super().__init__(code)
        self.code, self.name = code, name


# -- who it is ------------------------------------------------------------------------------------------

def name_of(chat: dict, lang: str, saved: list[dict] = (), spoken: bool = True) -> str:
    """"Ravi", or the name in KOCHERLA's Contacts for a number that the phone does not know."""
    title = COUNT.sub("", chat["title"]).strip()
    if _NUMBER.fullmatch(title):
        from .tools import caller_of

        return caller_of({"number": title}, list(saved))["name"] or (spoken_number(title, lang) if spoken else title)
    return title


def who(chat: dict, lang: str, saved: list[dict] = (), spoken: bool = True) -> str:
    """"Ravi on WhatsApp", "the group Family on WhatsApp"."""
    return text("reply_group" if chat.get("group") else "note_from", lang, name=name_of(chat, lang, saved, spoken), app=chat["app"])


def _words(s: str) -> list[str]:
    return re.findall(r"[\w\u0C00-\u0C7F\u0900-\u097F]+", s.casefold())


def _names(chat: dict, saved: list[dict]) -> list[list[str]]:
    """Every name that may be said for this chat, as words: the phone's, and those in KOCHERLA's Contacts."""
    title = name_of(chat, "en", saved, spoken=False)
    c = find_contact(list(saved), title)[0] if saved and _words(title) else None
    same = c is not None and any(_words(n) == _words(title) for n in names_of(c))
    return [w for w in map(_words, [title] + (names_of(c) if same else [])) if w]


def _match(said: list[str], name: list[str]) -> tuple[float, int]:
    """(how well ``said`` begins with this name, how many of its words are the name)"""
    best = (0.0, 0)
    for k in range(min(len(said), len(name)), 0, -1):
        a, b = " ".join(said[:k]), " ".join(name[:k])
        if a == b:
            best = max(best, (1.0 + k, k))
        elif len(a) > 2:
            r = max(SequenceMatcher(None, a, b).ratio(), SequenceMatcher(None, sounds_like(a), sounds_like(b)).ratio() - 0.05)
            if r >= 0.8:
                best = max(best, (r, k))
    if said and said[0] in name[1:]:  # "Kumar" for "Ravi Kumar"
        best = max(best, (1.0, 1))
    return best


def _find(said: str, chats: list[dict], saved: list[dict]) -> tuple[dict | None, int]:
    """The chat whose name these words begin with, and how many of the words that name takes."""
    w, best, found = _words(said), (0.0, 0), None
    for c in chats:  # the first of two equal ones wins: they come newest first
        m = max((_match(w, n) for n in _names(c, saved)), default=(0.0, 0))
        if m > best:
            best, found = m, c
    return found, best[1]


def _skip(s: str, words: int) -> str:
    """``s`` without its first words."""
    for m in list(re.finditer(r"[\w\u0C00-\u0C7F\u0900-\u097F]+", s))[words - 1:words]:
        return re.sub(r"^['’]s\b", "", s[m.end():])
    return s


# -- what was said -------------------------------------------------------------------------------------------

_START = (r"^(?:hey\s+)?(?:kocherla\b\s*[,.]?\s*)?(?:(?:ok(?:ay)?|yes|yeah|no|nope|please|and|so|now|then|well|can\s+you|could\s+you|will\s+you|"
          r"just|let'?s|i\s+(?:want|need)\s+to|i'?d\s+like\s+to)\b\s*[,.]?\s*)*")
_REPLY = r"(?:re-?ply(?:\s+back)?|respond(?:\s+back)?|(?:write|text|message)\s+back|(?:send|give)\s+(?:(?:a|the|my|this|him|her|them)\s+)*(?:quick\s+)?(?:re-?ply|response|answer))"
# what the speech model writes for "reply" at times; taken only right after a message was read, and with words after it
_HEARD = r"(?:replay|ripley|rip\s?lie|replied?|replying|re\s+play|the\s+ply|reapply|apply|rely|rip\s?ly)"
_SEP = r"(?:\s*[,:;.!–—-]+\s*|\s+|$)"
STRICT = re.compile(rf"{_START}{_REPLY}{_SEP}(?P<rest>.*)$", re.I | re.S)
MISHEARD = re.compile(rf"{_START}{_HEARD}{_SEP}(?!(?:(?:the|this|that|my|last)\s+)*(?:song|music|video|track|it)\b)(?P<rest>.*\w.*)$", re.I | re.S)
ONLY_REPLY = re.compile(rf"{_START}repl(?:ying|ied)[\s.!…]*$", re.I)  # "Reply." on its own, written down like this
LOOSE = re.compile(rf"{_START}(?:answer(?:\s+back)?|say|tell\s+(?:him|her|them)|let\s+(?:him|her|them)\s+know){_SEP}(?P<rest>.*)$", re.I | re.S)
TELL = re.compile(rf"{_START}(?:tell|let)\s+(?P<rest>.+)$", re.I | re.S)
# "Reply in Telugu", "respond only with yes or no": about KOCHERLA's own answers
_TO_KOCHERLA = re.compile(
    r"^(?:(?:back\s+)?to\s+(?:me|us|my\s+\w+|this\s+(?:e?-?mail|letter|comment|review|post|question|tweet|ticket|complaint)|the\s+(?:following|question|e?-?mail|letter|comment|review))\b|"
    r"(?:only|always|never|briefly|shortly|quickly|fast(?:er)?|slow(?:er|ly)?|loud(?:er|ly)?|politely|short|in)\b(?!\s*,)|"
    r"with\s+(?:a|an|one|only|just|yes\s+or\s+no|single|short|the)\b)", re.I)
# "The reply button is not working": talk, unless a message was just read ("reply: is everything okay?")
_TALK = re.compile(r"^(?:(?:button|option|feature|box|key|all|rate|time|speed)\b|(?:is|was|were|did|didn'?t|does|doesn'?t|has|hasn'?t|not)\s+\w|(?:when|whenever|if)\s)", re.I)
_THAT_ONE = re.compile(
    r"^(?:back\s+)?to\s+(?:him|her|them|it|this(?:\s+(?:one|message|msg|text|chat|person))?|that(?:\s+(?:one|message|msg|text|chat|person))?|"
    r"(?:the|my)\s+(?:(?:last|latest|newest|new|recent)\s+)?(?:message|msg|text|one|chat|notification)|(?:the|this|that)\s+group)\b", re.I)
_TO = re.compile(r"^(?:back\s+)?to\s+(?P<who>\S.*)$", re.I | re.S)
_APPS = r"(?:whats\s?app|instagram|insta|telegram|messenger|facebook|messages|sms|signal|snapchat|teams|slack|discord)"
_ON_APP = re.compile(rf"^\s*(?:on|in|from|via)\s+(?P<app>{_APPS})\b", re.I)
_LINK = re.compile(r"^(?:\s*[,:;.!–—-]+\s*|\s+)?(?:(?:saying|say|says|with|and\s+(?:say|tell\s+(?:him|her|them)))\b(?:\s+that\b(?!\s+(?:is|was|would|will|works?|sounds?)\b))?\s*[,:;-]*\s*|"
                   r"that\s+(?=(?:i|i['’]\w+|we|we['’]\w+|he|she|they|you|it['’]s|my|our|yes|no|ok|okay)\b))?", re.I)
_SHORT_TO = re.compile(r"^(?P<m>(?:yes|no|ok(?:ay)?|sure|thanks|thank\s+you|hi|hello|good\s+(?:morning|night|evening|afternoon)|later|done|fine|great|coming)[.!]?)\s+to\s+(?P<who>\S+(?:\s+\S+){0,2}?)"
                       rf"(?:\s+on\s+{_APPS})?[\s.!]*$", re.I)

_TE_V = r"(?:ivvu|ivvandi|iyyi|pettu|pettandi|pampu|pampinchu|pampandi|cheyyi|chey|cheyyandi|ఇవ్వు|ఇవ్వండి|ఇయ్యి|పెట్టు|పెట్టండి|పంపు|పంపించు|పంపండి|చేయి|చెయ్యి|చేయండి)"
_HI_V = r"(?:karo|kar\s+do|kariye|kijiye|bhejo|bhej\s+do|do|de\s+do|likho|करो|कर\s+दो|करिए|कीजिए|भेजो|भेज\s+दो|दो|दे\s+दो|लिखो)"
_R = r"(?:reply|riplai|రిప్లై|రిప్లయ్|రిప్లె|रिप्लाई|रिप्लाय|रिप्लै)"
_TO_IN = r"(?:(?P<who>\S+(?:\s+\S+)?)\s*(?:ki|ku|gariki|ko|కి|కు|గారికి|को)\s+)?"
INDIAN = [re.compile(rf"^{_TO_IN}(?P<m>.+?)\s+(?:ani|అని)\s+{_R}\s*{_TE_V}?[\s.!।]*$", re.I),
          re.compile(rf"^{_TO_IN}{_R}\s*{_TE_V}(?!\w)[\s,:.]*(?P<m>.*)$", re.I),
          re.compile(rf"^{_TO_IN}{_R}\s+{_HI_V}(?!\w)[\s,:.]*(?:(?:ki|कि)\s+)?(?P<m>.*)$", re.I),
          re.compile(rf"^{_TO_IN}(?P<m>.+?)\s+{_R}\s+{_HI_V}[\s.!।]*$", re.I)]


def clean_message(m: str) -> str:
    """The words to send: one line, without quotation marks or the full stop that the speech model adds."""
    m = re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f\x7f]", " ", m)).strip()
    m = re.sub(r"^[\s,:;.!–—-]+", "", m).strip(" '\"“”") if re.search(r"\w", m) else m.strip()
    m = re.sub(r"(?<!\.)\.$", "", m).strip()
    return m[:1].upper() + m[1:MAX_MESSAGE]


def loose_reply(said: str, names: tuple[str, ...]) -> Intent | None:
    """"Tell him I'm late", "say yes", "tell Ravi I'm late", right after a message was read: taken for an answer
    to it when the words are no other command. KOCHERLA asks before it sends, as always."""
    t = unicodedata.normalize("NFC", said).strip()
    if not names or len(t) > MAX_MESSAGE or "\n" in t:
        return None
    if (m := LOOSE.match(t)) and m.group("rest").strip():
        return Intent("reply", args={"rest": m.group("rest")})
    if (n := TELL.match(t)) and any(_match(_words(n.group("rest")), _words(x))[0] >= 1 for x in names):
        return Intent("reply", args={"named": n.group("rest")})
    return None


def reply_intent(said: str, names: tuple[str, ...] = (), just: bool = False, phone: bool = True) -> Intent | None:
    """"Reply ...", or None. ``names``: the chats that were read out lately; ``just``: one was, a moment ago."""
    t = unicodedata.normalize("NFC", said).strip()
    if not t or len(t) > MAX_MESSAGE + 100 or not (phone or names) or "\n" in t:
        return None
    core = re.sub(r"^(?:hey\s+)?(?:kocherla\b\s*[,.]?\s*)?", "", t, flags=re.I)
    if re.search(_R, core, re.I):
        for rx in INDIAN:
            if m := rx.match(core):
                return Intent("reply", args={"to": (m.group("who") or "").strip(), "rest": m.group("m")})
    if just and ONLY_REPLY.match(t):
        return Intent("reply", args={"rest": ""})
    m = STRICT.match(t) or (MISHEARD.match(t) if just else None)
    if m is None:
        return None
    rest = m.group("rest").strip()
    if _TO_KOCHERLA.match(rest) or not just and _TALK.match(rest):
        return None
    if one := _THAT_ONE.match(rest):
        group = {"group": True} if re.search(r"\bgroup$", one.group(), re.I) else {}
        return Intent("reply", args={"rest": rest[one.end():], **group})
    if re.fullmatch(r"(?:back\s+)?to[\s.…]*", rest, re.I):
        return None  # "reply to ...": the name is still coming
    if to := _TO.match(rest):
        return Intent("reply", args={"named": to.group("who")})
    return Intent("reply", args={"rest": rest})


# -- putting the two together -----------------------------------------------------------------------------------

def _after(rest: str) -> tuple[str, str]:
    """(app, message): " on WhatsApp, saying I'm late" -> ("whatsapp", "I'm late")"""
    app = ""
    if m := _ON_APP.match(rest):
        app, rest = re.sub(r"\s", "", m.group("app").lower()), rest[m.end():]
    return app, clean_message(_LINK.sub("", rest, count=1))


def only_message(said: str) -> str:
    """The words for "What should I say to Ravi?": "say I'm late" and "I'm late" are the same answer."""
    return _after(said)[1]


def _same(a: dict, b: dict) -> bool:
    return a["key"] == b["key"] and COUNT.sub("", a["title"]).strip().casefold() == COUNT.sub("", b["title"]).strip().casefold()


def choose(args: dict, told: list[dict], now: list[dict] | None, saved: list[dict] = ()) -> tuple[dict, str]:
    """(the chat that is meant, the message: "" when none was said). ``told``: read out lately, newest first;
    ``now``: what is in the phone's notifications, newest first, or None when that is not known."""
    here = told if now is None else [n for n in now if n.get("reply") and n.get("message")]
    named, to, rest = args.get("named", ""), args.get("to", ""), args.get("rest", "")
    # those read out come first: "reply to Ravi" is the Ravi that was just heard
    order = [n for t in told for n in here if _same(n, t)]
    order += [n for n in here if n not in order]
    if not named and not to:
        if short := _SHORT_TO.match(rest):  # "reply yes to Ravi"
            chat, k = _find(short.group("who"), order, saved)
            if chat is not None and k:
                return chat, clean_message(short.group("m"))
        app, message = _after(rest)
        if args.get("group"):
            told, order = [], [n for n in order if n.get("group")]
        if app:
            order = [n for n in order if app[:5] in re.sub(r"\s", "", n["app"].lower())]
            if not order:
                raise ReplyError("reply_no_chat", app.capitalize())
        elif told and not any(_same(n, told[0]) for n in here):
            raise ReplyError("reply_gone", told[0]["key"])  # never somebody else's chat instead
        if not order:
            raise ReplyError("reply_none")
        return order[0], message
    chat, k = _find(named or to, order, saved)
    if to:
        if chat is None:
            raise ReplyError("reply_no_chat", to)
        return chat, clean_message(rest)
    if chat is None:
        gone, k = _find(named, [t for t in told if not any(_same(n, t) for n in here)], saved)
        if gone is not None:
            raise ReplyError("reply_gone", gone["key"])
        head = re.split(r"\s*[,:;.]\s*|\s+(?:saying|that|with|on)\s+", named, maxsplit=1)
        words = head[0].split()  # where the name ends is only known when something marks it
        raise ReplyError("reply_no_chat", " ".join(words if len(head) > 1 and len(words) <= 3 else words[:1]))
    app, message = _after(_skip(named, k))
    if app and app[:5] not in re.sub(r"\s", "", chat["app"].lower()):
        other, _ = _find(named, [n for n in order if app[:5] in re.sub(r"\s", "", n["app"].lower())], saved)
        if other is None:
            raise ReplyError("reply_no_chat", name_of(chat, "en", saved, spoken=False))
        chat = other
    return chat, message

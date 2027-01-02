"""The sentences that start a system check, and the answers to its question."""
from __future__ import annotations

import difflib
import re

_PC = r"(?:the\s+|my\s+|this\s+|our\s+)?(?:whole\s+|entire\s+|full\s+)?(?:system|laptop|computer|pc)(?:'s)?"
_FULL = r"(?:full\s+|complete\s+|quick\s+|new\s+)?"
_IN_TE = r"(?:system|laptop|computer|pc|సిస్టమ్|సిస్టం|ల్యాప్‌?టాప్|లాప్‌?టాప్|కంప్యూటర్)"
_IN_HI = r"(?:system|laptop|computer|pc|सिस्टम|लैपटॉप|कंप्यूटर|कम्प्यूटर)"
_UNUSED = r"(?:unused|idle|unnecessary|unwanted|useless)"
_SAID = [re.compile(rf"(?:hey\s+kocherla,?\s+)?(?:please\s+|can\s+you\s+|could\s+you\s+|ok(?:ay)?,?\s+|now\s+)*(?:{rx})(?:\s+(?:once|now|again|please|for\s+me|sir|fully|completely))*\s*[.!?।]*", re.I) for rx in (
    # "check the system", "check the system checks", "do a full system check"
    rf"(?:check|scan|examine|inspect|diagnose)\s+(?:on\s+)?{_PC}(?:\s+(?:checks?|status|health|performance|condition|resources))?",
    rf"(?:run|do|start|perform|give\s+me|show(?:\s+me)?|make)\s+(?:a\s+|the\s+|another\s+|one\s+)?{_FULL}(?:system|laptop|computer|pc)\s+(?:check(?:s|-?up)?|status|health(?:\s+check)?|scan|report|diagnos(?:is|tics?))",
    rf"{_FULL}(?:system|laptop|computer|pc)\s+(?:check(?:s|-?up)?|status|health(?:\s+check)?|diagnos(?:is|tics?)|report)",
    r"check\s+everything", rf"(?:what(?:'s|\s+is)\s+the\s+)(?:status|health|condition)\s+of\s+{_PC}",
    rf"(?:how\s+is|how's)\s+{_PC}(?:\s+(?:doing|running))?", rf"is\s+(?:everything|all)\s+(?:ok(?:ay)?|fine|alright|all\s+right|good)\s+(?:with|on|in)\s+{_PC}",
    rf"is\s+{_PC}\s+(?:ok(?:ay)?|fine|healthy|alright|all\s+right)",
    # the apps
    rf"(?:check|find|show|list|tell)\s+(?:me\s+)?(?:for\s+)?(?:the\s+|all\s+|any\s+|my\s+)*{_UNUSED}\s+(?:running\s+|open\s+)?(?:apps?|applications?|programs?|tasks?)(?:\s+(?:that\s+are\s+|are\s+)?(?:running|open))?",
    rf"(?:are\s+there|is\s+there|do\s+i\s+have|are|is)\s+(?:any\s+|some\s+|the\s+)?{_UNUSED}\s+(?:running\s+|open\s+)?(?:apps?|applications?|programs?|tasks?)(?:\s+(?:running|open))?",
    rf"(?:which|what)\s+{_UNUSED}\s+(?:apps?|applications?|programs?)\s+are\s+(?:running|open)",
    r"(?:which|what)\s+(?:apps?|applications?|programs?)\s+(?:am\s+i\s+not\s+using|are\s+(?:running|open)\s+(?:that\s+)?(?:i'?m|i\s+am)\s+not\s+using)",
    rf"(?:close|stop|end|quit)\s+(?:all\s+)?(?:the\s+|my\s+)?{_UNUSED}\s+(?:running\s+|open\s+)?(?:apps?|applications?|programs?|tasks?)",
    r"(?:what(?:'s|\s+is)|which\s+apps?\s+(?:is|are))\s+(?:using|eating|taking|filling)\s+(?:up\s+)?(?:all\s+)?(?:the\s+|my\s+|so\s+much\s+)?(?:memory|ram)",
    rf"why\s+is\s+{_PC}\s+(?:so\s+|very\s+|running\s+)*(?:slow|slowly|lagging|hanging)",
    # Telugu and Hindi
    rf"{_IN_TE}\s*(?:ni\s+|ని\s*)?(?:check|చెక్|చెకప్)\s*(?:chey|cheyi|cheyyi|cheyandi|cheyyandi|చెయ్|చేయి|చెయ్యి|చేయండి|చెయ్యండి)",
    rf"{_IN_TE}\s+(?:ela|ఎలా)\s+(?:undi|undhi|ఉంది)",
    rf"{_IN_HI}\s+(?:ko\s+|को\s+|ki\s+|की\s+)?(?:check|चेक|जाँच|जांच)\s*(?:karo|kar\s+do|kijiye|kariye|करो|कर\s+दो|कीजिए|करिए)",
    rf"(?:mera\s+|मेरा\s+)?{_IN_HI}\s+(?:kaisa|कैसा)\s+(?:hai|chal\s+raha\s+hai|है|चल\s+रहा\s+है)")]


def check_intent(text: str):
    from ..voice.intents import Intent

    t = text.strip().replace("’", "'")
    return Intent("tool", "system_check") if any(rx.fullmatch(t) for rx in _SAID) else None


# -- "yes, close them all" ------------------------------------------------------------------------------------------------
_YES = r"(?:(?:yes|yeah|yep|ok(?:ay)?|sure|haan|avunu|అవును|हाँ|हां)[\s,.]+)?(?:please\s+|now\s+)?"
_TAIL = r"(?:\s+(?:please|now|sir|too))*\s*[.!?।]*"
_THEM = r"(?:it|them(?:\s+all)?|all(?:\s+of\s+them)?|all\s+(?:the\s+|these\s+|those\s+)?(?:\w+\s+)?apps?|(?:the|these|those)\s+(?:\w+\s+)?apps?|that\s+app|everything|all\s+(?:two|three|four|five|six|seven|eight|\d))"
_ALL = [re.compile(rf"{_YES}(?:{rx}){_TAIL}", re.I) for rx in (
    rf"(?:close|quit|exit|shut(?:\s+down)?|turn\s+off|switch\s+off)\s+{_THEM}", r"(?:turn|switch|shut)\s+(?:it|them)(?:\s+all)?\s+(?:off|down)",
    r"(?:anni(?:ti)?(?:ni)?|vaatini|vatini|daanni|అన్నీ|అన్ని|అన్నిటినీ|వాటిని|దాన్ని)\s*(?:close|క్లోజ్|museyi|museyyi|museyandi|మూసేయ్|మూసేయి|మూసెయ్|మూసేయండి)(?:\s*(?:chey|cheyi|cheyyi|చెయ్|చేయి|చెయ్యి|చేయండి))?",
    r"(?:sab(?:hi)?|sabko|unhe|use|सब|सभी|सबको|उन्हें|उसे)\s*(?:ko\s+|को\s+)?(?:band|close|बंद|क्लोज़?)\s*(?:karo|kar\s+do|kijiye|करो|कर\s+दो|कीजिए)")]
_END = re.compile(rf"{_YES}(?:end|kill|force\s+(?:close|quit|stop)|terminate)\s+(?:the\s+)?(?:(?P<them>{_THEM}|tasks?|that\s+task|that)|(?:task\s+)?(?P<names>.+?)){_TAIL}", re.I)
_KEEP = re.compile(r"(?:no[\s,.]+)?(?:please\s+)?(?:(?:keep|leave)\s+(?:it|them|all|them\s+all|everything|the\s+apps)(?:\s+(?:open|running|as\s+(?:it\s+is|they\s+are)))?|"
                   r"(?:don'?t|do\s+not)\s+(?:close|end|quit)(?:\s+(?:it|them|any(?:\s+of\s+them)?|anything))?)\s*[.!?]*", re.I)
_CLOSE = [re.compile(rf"{_YES}(?:{rx}){_TAIL}", re.I) for rx in (
    r"(?:close|quit|exit|shut(?:\s+down)?|turn\s+off|switch\s+off)\s+(?:only\s+|just\s+)?(?P<names>.+?)", r"(?:only|just)\s+(?P<names>.+?)",
    r"(?P<names>.+?)\s*(?:ni\s+|ని\s*)?(?:close|క్లోజ్|museyi|museyyi|మూసేయ్|మూసేయి|మూసెయ్|మూసేయండి)(?:\s*(?:chey|cheyi|cheyyi|చెయ్|చేయి|చెయ్యి|చేయండి))?",
    r"(?P<names>.+?)\s*(?:ko\s+|को\s+)?(?:band|बंद)\s*(?:karo|kar\s+do|kijiye|करो|कर\s+दो|कीजिए)")]


def _named(said: str, names: list[str]) -> str | None:
    """Which of the listed apps "teams" is: one, or none when it could be two."""
    words = re.sub(r"^(?:the|my|only|just)\s+|\s+(?:app|application|window)$", "", said.strip().lower()).split()
    if not words:
        return None

    def fits(name: str) -> bool:
        have = name.lower().split()
        return all(w in have or len(w) > 4 and difflib.get_close_matches(w, have, 1, 0.82) for w in words) or "".join(words) == "".join(have)

    hits = [n for n in names if fits(n)]
    exact = [n for n in hits if n.lower().split() == words]
    return exact[0] if len(exact) == 1 else hits[0] if len(hits) == 1 else None


def _all_named(said: str, names: list[str]) -> list[str] | None:
    if one := _named(said, names):  # "Visual Studio and more" can be one name
        return [one]
    got = [_named(x, names) for x in re.split(r"\s*,\s*(?:and\s+)?|\s+(?:and|mariyu|aur|మరియు|और)\s+", said) if x]
    return None if not got or None in got else list(dict.fromkeys(got))


def apps_answer(text: str, names: list[str], asked: bool = True) -> tuple[str, list[str]] | None:
    """What an answer to "Should I close them?" means: ("close" | "end" | "keep", which). No names: those that were asked
    about. None: it is something else, such as an app that is not on the list. Not ``asked``: the question is answered or
    too old, so only a sentence that names an app, or all of them, can mean the list."""
    t = text.strip().replace("’", "'")
    if asked and _KEEP.fullmatch(t):
        return "keep", []
    if not asked and re.search(r"\b(?:it|that|task|everything)\b|^(?:only|just)\b", t, re.I):
        return None
    if any(rx.fullmatch(t) for rx in _ALL):
        return "close", []
    if m := _END.fullmatch(t):
        if m["them"]:
            return "end", []
        which = _all_named(m["names"], names)
        return ("end", which) if which else None
    for rx in _CLOSE:
        if (m := rx.fullmatch(t)) and (which := _all_named(m["names"], names)):
            return "close", which
    return None

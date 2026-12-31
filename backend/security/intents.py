"""Voice commands of the security centre, in English for now.

Like the other command rules, a pattern must match the whole utterance: "I disconnected this device
yesterday" stays conversation. "Stop" alone still only stops what KOCHERLA is saying or playing; the
emergency stop needs its own words.
"""
from __future__ import annotations

import re

from ..voice.intents import Intent

_HEAD = (r"^(?:hey\s+)?(?:kocherla\s*,?\s*)?(?:(?:please|ok|okay|now|so)\s*,?\s+)?(?:(?:can|could|will|would)\s+you\s+(?:please\s+)?|"
         r"i\s+want\s+(?:you\s+)?to\s+)?")
_TAIL = r"(?:\s+(?:please|now|right\s+now|immediately|for\s+me|sir))*[\s.!?]*$"
_ME = r"(?:me\s+)?"
_DEV = r"(?:devices?|phones?|tablets?|gadgets?)"
_AUTO = r"(?:automations?|automated\s+(?:tasks?|actions?)|(?:running\s+|automatic\s+)(?:tasks?|actions?|routines?|commands?))"


def _rx(body: str) -> re.Pattern:
    return re.compile(f"{_HEAD}(?:{body}){_TAIL}", re.I)


_SHOW = rf"(?:show|tell|list|give|read|display|see|check)\s+{_ME}(?:out\s+)?"
_ALL = r"(?:all\s+)?(?:of\s+)?(?:the\s+|my\s+)?"
_LINKED = r"(?:connected|paired|linked|trusted|active|authori[sz]ed)"

DEVICES = [
    _rx(rf"{_SHOW}{_ALL}{_LINKED}\s+{_DEV}(?:\s+(?:list|to\s+(?:you|kocherla)))?"),
    _rx(rf"(?:show|list|see)\s+{_ME}{_ALL}devices"),
    _rx(rf"(?:what|which)\s+{_DEV}\s+(?:are|is)\s+(?:currently\s+|still\s+)?{_LINKED}(?:\s+(?:to\s+(?:you|kocherla)|right\s+now))?"),
    _rx(rf"(?:who|what)(?:'s|\s+is)\s+(?:currently\s+)?connected(?:\s+to\s+(?:you|kocherla))?"),
    _rx(rf"(?:what|which)\s+(?:are\s+)?(?:the\s+|my\s+)?{_LINKED}\s+{_DEV}"),
    _rx(rf"(?:is|are)\s+(?:there\s+)?any\s+(?:other\s+)?{_DEV}\s+connected(?:\s+to\s+(?:you|kocherla))?"),
    _rx(rf"how\s+many\s+{_DEV}\s+are\s+{_LINKED}"),
]
_STRANGE = r"(?:unknown|unexpected|unauthori[sz]ed|strange|unfamiliar|new|other|unrecogni[sz]ed|suspicious)"
_TRY = (r"(?:attempt(?:ed|s|ing)?|try|tries|tried|trying)\s+to\s+(?:connect|get\s+in|pair|log\s*in|access|join)|connected|"
        r"accessed|gotten\s+in|got\s+in|come\s+in")
_TO_ME = r"(?:\s+(?:to|with|into)?\s*(?:you|kocherla|my\s+(?:computer|laptop|pc|system|devices?)|this\s+(?:computer|laptop|pc)))?"
UNKNOWN = [
    _rx(rf"(?:has|have|had|did|is|are|was|were|does|do)\s+(?:there\s+been\s+)?(?:any(?:\s*one|\s*body)?|some(?:\s*one|\s*body)?|an|a|the)?\s*"
        rf"(?:{_STRANGE}\s+)?(?:{_DEV}\s+|one\s+|body\s+|else\s+)?(?:been\s+)?(?:{_TRY}){_TO_ME}"),
    _rx(rf"(?:any|{_SHOW}{_ALL}|(?:are|is|were|was)\s+there\s+any|have\s+there\s+been\s+any)\s*"
        rf"(?:{_STRANGE}\s+(?:{_DEV}|connections?|connection\s+attempts?|attempts?|log\s*ins?)|connection\s+attempts?)"
        r"(?:\s+(?:today|recently|connected))?"),
    _rx(rf"who\s+(?:has\s+)?(?:{_TRY}){_TO_ME}"),
]
_SEC = r"security\s+(?:activit(?:y|ies)|events?|logs?|alerts?|history|notifications?|warnings?|status|report|summary)"
ACTIVITY = [
    _rx(rf"{_SHOW}{_ALL}(?:recent\s+|latest\s+|last\s+)?{_SEC}"),
    _rx(rf"(?:what(?:'s|\s+is|\s+are)|any|is\s+there\s+any|are\s+there\s+any|how(?:'s|\s+is))\s+(?:the\s+|my\s+|new\s+)*(?:recent\s+|latest\s+)?(?:{_SEC}|security)"),
    _rx(rf"(?:my\s+)?(?:recent\s+|latest\s+)?{_SEC}"),
    _rx(r"(?:is\s+everything|am\s+i|are\s+we)\s+(?:secure|safe)"),
]
STOP = [
    _rx(rf"(?:stop|halt|cancel|kill|end|pause|abort|shut\s*down)\s+(?:all\s+)?(?:of\s+)?(?:the\s+|my\s+|your\s+)?(?:running\s+|current\s+|active\s+)?{_AUTO}"),
    _rx(r"(?:do\s+an?\s+|hit\s+the\s+|press\s+the\s+)?emergency\s+(?:stop(?:ped)?|stock|stuff|step|top)(?:\s+(?:everything|all|it\s+all))?"),
    # how the speech model wrote "stop all" in tests on 2026-12-31. Taken as the stop: it is harmless, and the
    # words that follow mean nothing else
    _rx(rf"(?:(?:tap|top|step|stuff|stock|stopped|shop|pop)\s+all\s+(?:the\s+|my\s+)?|double\s+)running\s+{_AUTO}"),
    _rx(r"(?:stop|halt|abort|cancel)\s+(?:absolutely\s+)?everything(?:\s+(?:you(?:'re|\s+are)\s+doing|that(?:'s|\s+is)\s+running))?"),
]
RESUME = [
    _rx(rf"(?:resume|restart|continue|re\s*-?enable|enable|un\s*-?pause|allow)\s+(?:all\s+)?(?:of\s+)?(?:the\s+|my\s+|your\s+)?{_AUTO}(?:\s+again)?"),
    _rx(rf"(?:turn|switch)\s+(?:the\s+|my\s+|your\s+)?{_AUTO}\s+(?:back\s+)?on(?:\s+again)?"),
    _rx(rf"(?:turn|switch)\s+(?:back\s+)?on\s+(?:the\s+|my\s+|your\s+)?{_AUTO}(?:\s+again)?"),
    _rx(r"(?:end|cancel|release|undo|turn\s+off)\s+(?:the\s+)?emergency\s+stop"),
]
# the device: "this device", "my phone", "the iPad", "Suhith's iPad". Wi-Fi, Bluetooth and a call are not devices here.
_WHICH = (r"(?:(?P<this>(?:this|that|the)\s+(?:connected\s+)?device|it)|(?:the\s+|my\s+|this\s+|that\s+)?(?P<name>[\w'’.-]+(?:\s+[\w'’.-]+){0,4}?))")
_NOT_DEVICE = re.compile(r"\b(?:wi\s*-?\s*fi|wifi|blue\s*tooth|internet|network|hotspot|call|calls|spotify|vpn|speaker|headphones?|"
                         r"earphones?|earbuds?|airpods?|headset|everything|all|you|me|yourself|charger|usb|cable)\b", re.I)
DISCONNECT = [_rx(rf"(?:disconnect|un\s*-?link|kick\s+out|log\s+out|sign\s+out|cut\s+off|block)\s+{_WHICH}(?:\s+from\s+(?:you|kocherla|here|this\s+(?:computer|laptop|pc)))?")]
ALLOW = [_rx(rf"(?:allow|re\s*-?connect|un\s*-?block)\s+{_WHICH}(?:\s+(?:again|back|to\s+connect(?:\s+again)?|(?:back\s+)?in))?")]


def _device(rx: list[re.Pattern], t: str) -> dict | None:
    for r in rx:
        if m := r.match(t):
            if m.group("this"):
                return {"device": ""}
            name = m.group("name").strip(" .'’")
            if name and not _NOT_DEVICE.search(name):
                return {"device": name}
    return None


# "block" and "allow" are everyday words: with them, the thing must be called a device or be named like one
_DEVICE_WORD = re.compile(r"\b(?:device|phone|mobile|i\s*pad|i\s*phone|tablet|tab|galaxy|laptop|android|companion)\b", re.I)


def security_intent(text: str, names: tuple[str, ...] = ()) -> Intent | None:
    """names: the paired devices, so that "disconnect Suhith's iPad" and "allow Kitchen" work."""
    t = text.strip()
    if len(t) > 120:
        return None
    for rules, tool in ((STOP, "security_stop"), (RESUME, "security_resume"), (DEVICES, "security_devices"),
                        (ACTIVITY, "security_activity"), (UNKNOWN, "security_unknown")):
        if any(r.match(t) for r in rules):
            return Intent("tool", tool)
    for rules, tool in ((DISCONNECT, "security_disconnect"), (ALLOW, "security_allow")):
        if (args := _device(rules, t)) is not None:
            name = args["device"]
            known = any(name.lower() == n.lower() for n in names)
            if name and not known and not _DEVICE_WORD.search(name):
                continue
            if not name and re.match(rf"{_HEAD}\w+(?:\s+(?:out|off))?\s+it\b", t, re.I):
                continue  # "disconnect it", "allow it": what "it" is, is not known here
            return Intent("tool", tool, args)
    return None

"""Voice commands for the paired Android phone, in English, Telugu and Hindi.

Every command names the phone ("phone", "mobile", ఫోన్, మొబైల్, फ़ोन, मोबाइल), so "lock the screen"
still locks the PC and "open Instagram" still opens it on the PC. Patterns match the whole
utterance, so talk about phones ("my phone fell yesterday") stays conversation.
"""
from __future__ import annotations

import re

from ..voice.intents import Intent

_HEAD = r"^(?:hey\s+)?(?:kocherla\s*,?\s*)?(?:please\s+|can you\s+|could you\s+)?"
_TAIL = r"(?:\s+(?:please|now|kocherla|ippudu|abhi|ఇప్పుడు|अभी))?[\s.!?।]*$"
PH = (r"(?:(?:my|the|this)\s+)?(?:phone|mobile|cell\s*phone|smart\s*phone|ఫోన్|ఫోను|మొబైల్|"
      r"फ़ोन|फोन|मोबाइल)")
PH_POSS = rf"{PH}(?:'s|s)?"
_ACC = r"\s*(?:ni|nu|ko|ని|ను|को)?\s*"
_TE_DO = r"(?:cheyyi|chey|cheyyandi|chesey|cheseyi|చేయి|చెయ్యి|చేయండి|చేసేయ్|చేసేయి|cheyu|చేయు)"
_HI_DO = r"(?:karo|kar do|kariye|kijiye|करो|कर दो|करें|कीजिए|करिए)"
_DO = rf"(?:{_TE_DO}|{_HI_DO})"
UNLOCK_W = r"(?:unlock|un\s*lock|అన్‌?\s*లాక్|अनलॉक)"
LOCK_W = r"(?:lock|లాక్|लॉक)"
WAKE_W = r"(?:wake(?:\s+up)?|turn\s+on|switch\s+on)"
SCREEN_W = r"(?:screen|display|స్క్రీన్|स्क्रीन)"
ON_W = r"(?:on|ఆన్|ऑन|चालू)"
BATTERY_W = r"(?:battery|charge|charging|బ్యాటరీ|ఛార్జ్|ఛార్జింగ్|बैटरी|चार्ज|चार्जिंग)"
OPEN_W = r"(?:open|launch|start)"
OPEN_TE = r"(?:open\s+{d}|open|ఓపెన్\s+{d}|ఓపెన్|తెరువు|తెరవు|kholo|खोलो|ओपन\s+करो|चालू\s+करो)".format(d=_DO)


def _rx(body: str) -> re.Pattern:
    return re.compile(_HEAD + body + _TAIL, re.I)


UNLOCK = [_rx(rf"{UNLOCK_W}{_ACC}{PH}"), _rx(rf"{PH}{_ACC}{UNLOCK_W}(?:\s*{_DO})?"),
          _rx(rf"open{_ACC}{PH}(?:'s)?\s+lock(?:\s*screen)?")]
LOCK = [_rx(rf"{LOCK_W}{_ACC}{PH}"), _rx(rf"{PH}{_ACC}{LOCK_W}(?:\s*{_DO})?"),
        _rx(rf"turn\s+off\s+{PH_POSS}\s+screen"), _rx(rf"{PH}\s+{SCREEN_W}{_ACC}(?:off|ఆఫ్|ऑफ़|ऑफ)(?:\s*{_DO})?")]
WAKE = [_rx(rf"{WAKE_W}\s+{PH}(?:\s+up)?"), _rx(rf"{WAKE_W}\s+{PH_POSS}\s+{SCREEN_W}"),
        _rx(rf"{PH}(?:\s+{SCREEN_W})?{_ACC}{ON_W}(?:\s*{_DO})?"),
        _rx(rf"{PH}\s+(?:lepu|లేపు|jagao|जगाओ)")]
BATTERY = [_rx(rf"(?:what(?:'s| is)\s+)?{PH_POSS}\s+{BATTERY_W}(?:\s+(?:level|percentage|status))?"),
           _rx(rf"how\s+much\s+(?:battery|charge)\s+(?:does|is)\s+(?:left\s+(?:on|in)\s+)?{PH}(?:\s+have)?(?:\s+left)?"),
           _rx(rf"is\s+{PH}\s+charging"),
           _rx(rf"{PH}{_ACC}{BATTERY_W}\s*(?:entha|ఎంత|enta|ఎంత\s+ఉంది|entha\s+undi|kitni\s+hai|कितनी\s+है|कितनी)"),
           _rx(rf"{PH}\s+(?:ki|की)\s+{BATTERY_W}\s*(?:kitni\s+hai|कितनी\s+है|कितनी)")]
STATUS = [_rx(rf"(?:is\s+{PH}\s+connected|{PH}\s+status|check\s+{PH})")]
APPS_LIST = [_rx(rf"(?:what|which)\s+apps\s+(?:are\s+)?(?:on|in)\s+{PH}|list\s+(?:the\s+)?apps\s+on\s+{PH}")]
_APP = r"(?P<app>[^\s,.!?।][^,.!?।]{0,40}?)"
# App names said in Telugu / Hindi script, so they can be matched to the phone's (English) app labels.
SPOKEN_APPS = {"instagram": ["ఇన్‌స్టాగ్రామ్", "ఇన్స్టాగ్రామ్", "ఇన్‌స్టా", "इंस्टाग्राम", "इंस्टा"],
               "youtube": ["యూట్యూబ్", "यूट्यूब", "you tube"], "whatsapp": ["whats app", "వాట్సాప్", "వాట్సప్", "व्हाट्सएप", "व्हाट्सऐप"],
               "spotify": ["స్పాటిఫై", "स्पॉटिफ़ाई", "स्पॉटिफाई"], "gmail": ["జీమెయిల్", "जीमेल"],
               "chrome": ["క్రోమ్", "क्रोम"], "linkedin": ["లింక్డ్‌ఇన్", "లింక్డిన్", "लिंक्डइन"],
               "camera": ["కెమెరా", "कैमरा"], "phone": [], "settings": ["సెట్టింగ్స్", "सेटिंग्स"],
               "maps": ["మ్యాప్స్", "मैप्स"], "telegram": ["టెలిగ్రామ్", "टेलीग्राम"],
               "facebook": ["ఫేస్‌బుక్", "फ़ेसबुक", "फेसबुक"], "calculator": ["కాలిక్యులేటర్", "कैलकुलेटर"],
               "gallery": ["గ్యాలరీ", "गैलरी"], "messages": ["మెసేజెస్", "मैसेज"]}


def spoken_app(name: str) -> str:
    n = name.strip().lower()
    for key, names in SPOKEN_APPS.items():
        if n in names:
            return key
    return name.strip()
OPEN = [_rx(rf"{OPEN_W}\s+{_APP}\s+(?:on|in)\s+{PH}"), _rx(rf"(?:on|in)\s+{PH},?\s+{OPEN_W}\s+{_APP}"),
        _rx(rf"{PH}[\s\u200c]*(?:lo|లో)\s+{_APP}\s*(?:ni|ను|ని)?\s+{OPEN_TE}"),
        _rx(rf"{PH}\s*(?:par|pe|में|पर|पे)\s+{_APP}\s+(?:kholo|खोलो|open\s+karo|ओपन\s+करो|चालू\s+करो)")]


def phone_intent(text: str) -> Intent | None:
    t = text.strip()
    if not t or len(t) > 160 or not re.search(PH, t, re.I):
        return None
    for rules, tool in ((UNLOCK, "phone_unlock"), (LOCK, "phone_lock"), (WAKE, "phone_wake"),
                        (BATTERY, "phone_status"), (STATUS, "phone_status"), (APPS_LIST, "phone_list_apps")):
        if any(rx.match(t) for rx in rules):
            return Intent("tool", tool)
    for rx in OPEN:
        if m := rx.match(t):
            app = re.sub(r"^(?:the|my)\s+", "", m.group("app").strip(), flags=re.I)
            if spoken_app(app) == app:  # "the camera app" -> "camera"; "whats app" is a name
                app = re.sub(r"\s+(?:app|application|యాప్|ऐप)$", "", app, flags=re.I)
            if app and not re.fullmatch(PH, app, re.I):
                return Intent("tool", "phone_open_app", {"app": spoken_app(app)})
    return None

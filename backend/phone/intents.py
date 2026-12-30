"""Voice commands for the paired Android phone, in English, Telugu and Hindi.

Every command names the phone ("phone", "mobile", ఫోన్, మొబైల్, फ़ोन, मोबाइल), so "lock the screen"
still locks the PC and "open Instagram" still opens it on the PC. Calls are the exception: only
the phone can call, so "call Amma", "decline the call" and "open the dialer" need no phone word.
Patterns match the whole utterance, so talk about phones ("my phone fell yesterday") stays
conversation.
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
CLOSE_W = r"(?:close|quit|exit|shut)"
_CLOSE_TE = (r"(?:close\s+{d}|close|క్లోజ్\s+{d}|క్లోజ్|మూసేయి|మూసివేయి|మూసెయ్|మూసేయండి|moosey(?:i|andi)?|mooseyyi|moosivey|musey|band\s+{d}|బంద్\s+{d}|"
             r"band\s+kar\s+do|band\s+karo|बंद\s+कर\s+दो|बंद\s+करो|बंद\s+करें|क्लोज़\s+करो|क्लोज\s+करो)").format(d=_DO)
_OBJ = r"(?:\s*(?:ni|nu|ko|ని|ను|को))?"
CLOSE = [_rx(rf"{CLOSE_W}\s+{_APP}\s+(?:on|in)\s+{PH}"), _rx(rf"(?:on|in)\s+{PH},?\s+{CLOSE_W}\s+{_APP}"),
         _rx(rf"{PH}[\s\u200c]*(?:lo|లో)\s+{_APP}{_OBJ}\s+{_CLOSE_TE}"),
         _rx(rf"{PH}\s*(?:par|pe|में|पर|पे)\s+{_APP}{_OBJ}\s+{_CLOSE_TE}")]
OPEN = [_rx(rf"{OPEN_W}\s+{_APP}\s+(?:on|in)\s+{PH}"), _rx(rf"(?:on|in)\s+{PH},?\s+{OPEN_W}\s+{_APP}"),
        _rx(rf"{PH}[\s\u200c]*(?:lo|లో)\s+{_APP}\s*(?:ni|ను|ని)?\s+{OPEN_TE}"),
        _rx(rf"{PH}\s*(?:par|pe|में|पर|पे)\s+{_APP}\s+(?:kholo|खोलो|open\s+karo|ओपन\s+करो|चालू\s+करो)")]


# -- calls ----------------------------------------------------------------------------------
_FROM_PH = rf"(?:\s+(?:on|from|using|with)\s+{PH})?"
_WHO = r"(?P<who>[^\s,.!?।][^,.!?।]{0,40}?)"
# "call me later", "call it a day", "call of duty", "how do I call a function": not a person to call
_NOT_WHO = re.compile(r"(?:me|it|him|her|them|us|you|yourself|this|that|back|off|of|for|out|up|on|in|a|an|the|"
                      r"what|who|whom|how|someone|somebody|anyone|everyone|function|method|api)\b", re.I)
_HI_CALL_DO = r"(?:karo|kar do|lagao|laga do|milao|mila do|करो|कर दो|लगाओ|लगा दो|मिलाओ|मिला दो)"
CALL = [_rx(rf"(?:call|ring|make\s+a\s+(?:phone\s+)?call\s+to|place\s+a\s+call\s+to)\s+{_WHO}{_FROM_PH}"),
        _rx(rf"(?:on|from|using)\s+{PH},?\s+call\s+{_WHO}"),
        _rx(rf"(?:{PH}[\s\u200c]*(?:lo|nundi|nunchi|లో|నుండి|నుంచి)\s+)?{_WHO}\s*(?:ki|ku|కి|కు)\s*"
            rf"(?:call|phone|కాల్|ఫోన్)\s*{_TE_DO}"),
        _rx(rf"(?:{PH}\s*(?:se|से)\s+)?{_WHO}\s*(?:ko|को)\s*(?:call|phone|कॉल|फ़ोन|फोन)\s*{_HI_CALL_DO}")]
_END_V = r"(?:decline|reject|cut|end|disconnect|drop|stop)"
END_CALL = [_rx(rf"{_END_V}\s+(?:the\s+|this\s+|that\s+|my\s+)?(?:incoming\s+|phone\s+)?call{_FROM_PH}"),
            _rx(r"hang\s+up(?:\s+(?:the\s+)?(?:call|phone))?"),
            _rx(rf"(?:{PH}[\s\u200c]*(?:lo|లో)\s+)?(?:call|కాల్)\s*(?:ni|ను|ని)?\s*"
                rf"(?:cut|కట్|decline|reject|end|ఎండ్)\s*{_TE_DO}"),
            _rx(r"(?:call|కాల్)\s*(?:pettey|petteyi|pettesey|పెట్టేయ్|పెట్టేయి|పెట్టెయ్)"),
            _rx(r"(?:call|कॉल)\s*(?:kaato|kaat do|kato|kat do|kaatiye|kaat dijiye|cut karo|cut kar do|reject karo|"
                r"band karo|काटो|काट दो|काटिए|काट दीजिए|कट करो|कट कर दो|रिजेक्ट करो|बंद करो)"),
            _rx(r"(?:phone|फ़ोन|फोन)\s*(?:rakh do|rakho|रख दो|रखो)")]
DIALER_N = r"(?:dialer|dial\s*pad|dialpad|phone\s+app|calls?\s+app|calls?|కాల్స్|డయలర్|डायलर|कॉल्स)"
DIALER = [_rx(rf"{OPEN_W}\s+(?:the\s+|my\s+)?{DIALER_N}(?:\s+(?:on|in)\s+{PH})?"),
          _rx(rf"{OPEN_W}\s+(?:the\s+)?phone\s+(?:on|in)\s+{PH}"),  # "open phone on my mobile"
          _rx(rf"(?:on|in)\s+{PH},?\s+{OPEN_W}\s+(?:the\s+)?{DIALER_N}"),
          _rx(rf"(?:{PH}[\s\u200c]*(?:lo|లో)\s+)?{DIALER_N}\s*(?:ni|ను|ని)?\s+{OPEN_TE}"),
          _rx(rf"(?:{PH}\s*(?:par|pe|में|पर|पे)\s+)?{DIALER_N}\s+(?:kholo|खोलो|open\s+karo|ओपन\s+करो)")]
DIAL = [_rx(rf"dial\s+(?P<num>\+?\d[\d\s\-]{{1,20}}\d){_FROM_PH}")]


def _call_intent(t: str) -> Intent | None:
    for rx in CALL:
        if m := rx.match(t):
            who = re.sub(r"^(?:my|the)\s+", "", m.group("who").strip(), flags=re.I)
            if (not who or _NOT_WHO.match(who) or re.fullmatch(PH, who, re.I)
                    or (len(who.split()) > 3 and not re.fullmatch(r"[+\d\s\-]+", who))):
                return None
            return Intent("tool", "phone_call", {"contact": who})
    return None


def _level_intent(t: str) -> Intent | None:
    """'phone volume 50', 'increase brightness on my phone', 'mobile lo sound penchu': the PC's own volume
    and brightness wording, with the phone named; the same words without the phone change the PC."""
    from ..actions import commands as c

    if c.QUESTION.search(t):
        return None
    rest = re.sub(rf"(?:\b(?:on|in|of|for)\s+)?{PH_POSS}(?:[\s\u200c]*(?:lo|లో|ki|ka|ke|की|का|के|में|mein)(?!\w))?",
                  " ", t, flags=re.I)
    rest = re.sub(r"\s+", " ", rest).strip()
    dim, brighter = re.search(c.DIM_W, rest, re.I), re.search(c.BRIGHTER_W, rest, re.I)
    if re.search(c.BRIGHT_N, rest, re.I) or (re.search(c.SCREEN_N, rest, re.I) and (dim or brighter)):
        if re.search(r"\b(?:max(?:imum)?|full|poora|purti)\b|ఫుల్|पूरी|फुल", rest, re.I):
            return Intent("tool", "phone_brightness", {"level": 100})
        if re.search(r"\b(?:min(?:imum)?|lowest)\b", rest, re.I):
            return Intent("tool", "phone_brightness", {"level": 10})
        if it := c._level_intent(rest, "set", "change", 20):
            return Intent("tool", "phone_brightness", it.args)
        if dim or brighter:
            return Intent("tool", "phone_brightness", {"delta": -20 if dim else 20})
        return None
    if re.search(c.VOL_N, rest, re.I):
        if re.search(rf"\b(?:max(?:imum)?|full|poora|purti)\s+{c.VOL_N}|{c.VOL_N}\s+(?:full|max(?:imum)?)", rest, re.I):
            return Intent("tool", "phone_volume", {"level": 100})
        if it := c._level_intent(rest, "set", "change", 10):
            return Intent("tool", "phone_volume", it.args)
    return None


def phone_intent(text: str) -> Intent | None:
    t = text.strip()
    if not t or len(t) > 160:
        return None
    if any(rx.match(t) for rx in END_CALL):
        return Intent("tool", "phone_end_call")
    for rx in DIAL:
        if m := rx.match(t):
            return Intent("tool", "phone_dialer", {"number": m.group("num")})
    if any(rx.match(t) for rx in DIALER):
        return Intent("tool", "phone_dialer")
    if it := _call_intent(t):
        return it
    if not re.search(PH, t, re.I):
        return None
    for rules, tool in ((UNLOCK, "phone_unlock"), (LOCK, "phone_lock"), (WAKE, "phone_wake"),
                        (BATTERY, "phone_status"), (STATUS, "phone_status"), (APPS_LIST, "phone_list_apps")):
        if any(rx.match(t) for rx in rules):
            return Intent("tool", tool)
    if it := _level_intent(t):
        return it
    for rules, tool in ((CLOSE, "phone_close_app"), (OPEN, "phone_open_app")):
        if it := _app_intent(t, rules, tool):
            return it
    return None


def _app_intent(t: str, rules: list[re.Pattern], tool: str) -> Intent | None:
    for rx in rules:
        if m := rx.match(t):
            app = re.sub(r"^(?:the|my)\s+", "", m.group("app").strip(), flags=re.I)
            if spoken_app(app) == app:  # "the camera app" -> "camera"; "whats app" is a name
                app = re.sub(r"\s+(?:app|application|యాప్|ऐप)$", "", app, flags=re.I)
            if app and not re.fullmatch(PH, app, re.I):
                return Intent("tool", tool, {"app": spoken_app(app)})
    return None

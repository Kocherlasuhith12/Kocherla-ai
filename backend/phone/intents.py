"""Voice commands for the paired Android phone, in English, Telugu and Hindi.

Every command names the phone ("phone", "mobile", ఫోన్, మొబైల్, फ़ोन, मोबाइल), so "lock the screen"
still locks the PC and "open Instagram" still opens it on the PC. Calls and the flashlight are the
exception: only the phone has them, so "call Amma", "answer the call" and "turn on the torch" need
no phone word. Nor do notifications ("what are my notifications?"), unless the laptop is named. While a call rings, "answer", "cut it" and "who is it" are enough (ringing_intent), and
while one is on, "cut it" (active_call_intent); then call_command knows how such words are misheard.
Patterns match the whole utterance, so talk about phones ("my phone fell yesterday") stays
conversation.
"""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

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
    return re.compile(f"{_HEAD}(?:{body}){_TAIL}", re.I)


_LO = r"(?:lo|లో|ki|ka|ke|par|pe|mein|me|main|की|का|के|में|पर|पे)"  # "phone lo", "phone par", "फ़ोन में"
_BEFORE_PH = r"(?<![\w\u200c-])"  # the "phone" in "headphone" is not the phone
# "... on my phone", "phone lo ..."; the "on" of "turn on my phone's light" belongs to "turn"
PHONE_WORDS = re.compile(r"(?:(?<!\bturn )(?<!\bswitch )(?<!\bput )\b(?:on|in|of|for|from|with|using)\s+)?"
                         rf"{_BEFORE_PH}{PH_POSS}(?:[\s\u200c]*{_LO}(?!\w))?", re.I)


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
            _rx(r"hang\s+up(?:\s+(?:the\s+)?(?:call|phone))?"), _rx(r"(?:call|కాల్|कॉल)\s*(?:cut|కట్|कट)"),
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

# -- notifications and the screen ------------------------------------------------------------
NOTE_N = (r"(?:notifications?|notification'?s|notify?cations?|నోటిఫికేషన్(?:స్|లు|ల)?|నోటిఫికేషన్లు|"
          r"नोटिफ़?िकेशन(?:्स|स)?|नोटिफिकेशन(?:्स|स)?|सूचना(?:एँ|एं|ए|ओं)?)")
_MSG_N = r"(?:messages|texts|sms(?:es)?|మెసేజ్‌?(?:లు|ెస్)|మెసేజెస్|मैसेजेस|मैसेजेज़?)"
_MSG_ONE = r"(?:message|text|sms|మెసేజ్|मैसेज)"
_ASKS = re.compile(
    r"^(?:(?:so|and|ok|okay|now)\s+)*(?:what|which|whats|any|do\s+i|did\s+i|have\s+i|are\s+there|is\s+there|read|tell|show|check|see|"
    r"give|say|list|who)\b|(?:చదువు|చదివి|చెప్పు|ఏంటి|ఏమిటి|ఏమున్నాయి|ఉన్నాయా|వచ్చాయా|వచ్చిందా|వచ్చాయి|చూపించు|chaduvu|chadivi|cheppu|enti|emiti|unnaya|"
    r"vachaya|vacchaya|vachinda|पढ़|सुना|बता|दिखा|क्या|आया|आई|आए|हैं|padho|padhkar|sunao|batao|dikhao|kya|aaya|aaye|aayi|hai|hain)", re.I)
_NOT_ASKED = re.compile(r"^(?:how|why|when|where|can\s+i|should\s+i|i\s|explain)|\bwhat(?:'s|\s+is|\s+are)\s+(?:an?\s+|push\s+)*notifications?\W*$|"
                        r"\b(?:send|write|type|reply|compose|clear|delete|dismiss|remove|settings?)\b", re.I)
_ON_PC = re.compile(r"\b(?:laptop|computer|pc|windows|desktop)\b|ల్యాప్‌?టాప్|కంప్యూటర్|लैपटॉप|कंप्यूटर", re.I)
_WHEN_THEY_COME = re.compile(r"\b(?:when(?:ever)?|as|if|every\s+time|each\s+time)\s+(?:they|it|i|a|one|new|the|my|notifications?)\b|\balways\b|"
                             r"\b(?:automatically|by\s+yourself)\b|\b(?:every|each)\s+(?:new\s+)?notification\b|వచ్చినప్పుడు|వస్తే|vachinappudu|aate\s+hi|आते\s+ही|आने\s+पर", re.I)
_READS = r"(?:read(?:ing)?|announc(?:e|ing)|tell(?:ing)?|say(?:ing)?|speak(?:ing)?)"
_NOTES_OFF = re.compile(rf"\b(?:stop|quit)\s+{_READS}\b|\b(?:don'?t|do\s+not|never|no\s+need\s+to)\s+{_READS}\b|\b(?:turn|switch)\s+off\b|\b(?:mute|disable|stop)\s+"
                        rf"(?:(?:the|my|all|phone)\s+)*{NOTE_N}|{NOTE_N}\s+(?:reading\s+)?off[\s.!?]*$|చదవకు|చదవొద్దు|చదవద్దు|chadavaku|chadavoddu|మత|"
                        r"(?:mat|मत|ना)\s+(?:padho|padhna|sunao|batao|पढ़|सुना|बता)|(?:band|बंद)\s+(?:karo|kar\s+do|करो|कर\s+दो)", re.I)
_NOTES_ON = re.compile(rf"\b(?:start|keep|begin)\s+{_READS}\b|\b(?:turn|switch)\s+on\b|\b(?:enable|announce)\b|{NOTE_N}\s+(?:reading\s+)?on[\s.!?]*$", re.I)
_LATEST_ONE = re.compile(rf"^(?!what\s+are|any).*\b(?:last|latest|newest)\s+(?:\S+\s+)?(?:notification|message|text)\b(?!['’]?s)|(?:చివరి|last)\s+నోటిఫికేషన్(?!స్|లు)", re.I)
_NO_APP = {"my", "the", "new", "recent", "latest", "last", "newest", "any", "all", "phone", "mobile", "unread", "some", "are", "is", "me", "more", "other",
           "today's", "todays", "today", "of", "on", "from", "what", "which", "read", "out", "for", "get", "got", "and", "there", "have", "i", "do", "did",
           "check", "show", "see", "tell", "say", "list", "give", "these", "those", "this", "that", "notification", "notifications", "s", "aloud",
           "now", "it", "them", "app", "text", "every", "each", "who", "has", "message", "messages", "texts", "anyone", "anybody", "someone", "somebody", "your", "you", "can", "please", "kocherla"}
_FROM_APP = re.compile(r"\b(?:from|on|in|of)\s+(?:the\s+|my\s+)?(?P<app>[^\W\d_][\w'’.]*(?:\s+[^\W\d_][\w'’.]*)?)\s*(?:app\b\s*)?[?.!]*$", re.I)
_APP_NOTES = re.compile(rf"(?P<app>[^\W\d_][\w'’.\u200c]*)\s+(?:{NOTE_N}|{_MSG_N}|{_MSG_ONE})(?!\w)", re.I)


def _note_app(t: str) -> str:
    """"WhatsApp notifications", "notifications from Instagram": the app that is meant, if one is named."""
    rest = PHONE_WORDS.sub(" ", t)
    for rx in (_FROM_APP, _APP_NOTES):
        for m in rx.finditer(rest):
            app = " ".join(w for w in m.group("app").split() if w.lower() not in _NO_APP)
            if app and not re.fullmatch(rf"{NOTE_N}|{_MSG_N}|{_TAIL_W}", app, re.I):
                return spoken_app(re.sub(r"['’]s$", "", app))
    return ""


_TAIL_W = r"(?:please|now|today|yesterday|naa|na|నా|నాకు|kotha|కొత్త|mere|meri|मेरे|मेरी|मुझे|नए|नई|कोई)"


def _note_intent(t: str) -> Intent | None:
    """"What are my notifications?", "read my WhatsApp messages", "stop reading my notifications"."""
    about_notes = re.search(NOTE_N, t, re.I)
    if _ON_PC.search(t) or len(t.split()) > 16:
        return None
    core = re.sub(_HEAD, "", t, flags=re.I)
    if about_notes:
        if re.match(r"(?:how|why|what\s+happens|can\s+i|should\s+i)\b", core, re.I):
            return None
        if _NOTES_OFF.search(core):
            return Intent("tool", "phone_read_notifications", {"on": False})
        if _NOTES_ON.search(core) or _WHEN_THEY_COME.search(core) and re.search(_READS, core, re.I):
            return Intent("tool", "phone_read_notifications", {"on": True})
    if _NOT_ASKED.search(core):
        return None
    args: dict = {}
    if about_notes:
        bare = re.sub(NOTE_N, " ", PHONE_WORDS.sub(" ", core), flags=re.I)
        if not _ASKS.search(core) and [w for w in re.findall(r"[^\W_]+", bare) if w.lower() not in _NO_APP and not _app_word(w)]:
            return None  # "I like notifications": talk
    elif re.search(r"\bwho\s+(?:has\s+|have\s+)?(?:messaged|texted)\s+me\b|^(?:has|have|did)\s+any\s?(?:one|body)\s+(?:messaged?|text(?:ed)?)\s+me\b", core, re.I):
        args["only"] = "messages"
    elif (re.search(rf"(?<!\w){_MSG_N}(?!\w)", core, re.I) or re.search(rf"\b(?:new|unread|last|latest|recent)\s+(?:\w+\s+)?{_MSG_ONE}\b", core, re.I)) \
            and _ASKS.search(core) and not re.match(r"(?:what|which|who|show|tell)\b.*\b(?:should|can|could|about|mean|to|means)\b", core, re.I):
        args["only"] = "messages"
    else:
        return None
    if app := _note_app(core):
        args["app"] = app
    if _LATEST_ONE.search(core):
        args["one"] = True
    return Intent("tool", "phone_notifications", args)


def _app_word(w: str) -> bool:
    return spoken_app(w) != w or w.lower() in SPOKEN_APPS or w.lower() in {"instagram", "sms", "twitter", "snapchat", "swiggy", "zomato", "phonepe", "paytm"}


_WHATS = r"(?:(?:tell\s+me|say|read|show\s+me|check|see|describe|explain|summari[sz]e)\s+(?:me\s+|out\s+)?)?what(?:'s|’s|s|\s+is)\s+(?:there\s+|showing\s+|open\s+|written\s+|displayed\s+|currently\s+|now\s+)?(?:on|in)"
_NOW = r"(?:\s+(?:right\s+now|now|at\s+the\s+moment|aloud|out|for\s+me|to\s+me))*"
_LOOK = r"(?:read|describe|explain|summari[sz]e|check|see|tell\s+me|look\s+at)(?:\s+(?:out|me|about))?"
PHONE_SCREEN = [
    _rx(rf"{_WHATS}\s+{PH_POSS}(?:\s+{SCREEN_W})?{_NOW}"),
    _rx(rf"{_WHATS}\s+(?:my\s+|the\s+)?{SCREEN_W}\s+(?:on|in|of)\s+{PH_POSS}(?:\s+{SCREEN_W})?{_NOW}"),
    _rx(rf"(?:on|in)\s+{PH},?\s+what(?:'s|’s|s|\s+is)\s+on\s+(?:my\s+|the\s+)?{SCREEN_W}{_NOW}"),
    _rx(rf"{_LOOK}\s+{PH_POSS}\s+{SCREEN_W}{_NOW}"),
    _rx(rf"{_LOOK}\s+(?:my\s+|the\s+)?{SCREEN_W}\s+(?:on|in|of|from)\s+{PH_POSS}{_NOW}"),
    _rx(rf"what\s+(?:does|do)\s+{PH_POSS}(?:\s+{SCREEN_W})?\s+(?:say|show){_NOW}"),
    _rx(rf"what(?:'s|’s|\s+is|\s+does)\s+{PH_POSS}(?:\s+{SCREEN_W})?\s+(?:showing|saying|show|say){_NOW}"),
    _rx(rf"(?:what|which)\s+app\s+is\s+(?:open|running|showing)\s+(?:on|in)\s+{PH}{_NOW}"),
    _rx(rf"(?:naa\s+|na\s+|నా\s+)?{PH}[\s\u200c]*(?:(?:lo|లో)\s*)?(?:{SCREEN_W}[\s\u200c]*(?:(?:lo|meeda|mida|pai|లో|మీద|పై)\s*)?)(?:unnadi\s+|ఉన్నది\s+)?"
        r"(?:em\s*(?:undi|undhi)|emundi|enti|chaduvu|chadivi\s+(?:vinipinchu|cheppu)|ఏం\s*ఉంది|ఏముంది|ఏంటి|ఏమిటి|చదువు|చదివి\s*(?:వినిపించు|చెప్పు))"),
    _rx(rf"(?:mere\s+|मेरे\s+)?{PH}\s*(?:(?:ki|ke|par|pe|की|के|पर|पे)\s+)?{SCREEN_W}\s*(?:(?:par|pe|me|mein|पर|पे|में|को)\s*)?"
        r"(?:kya\s+(?:hai|likha\s+hai)|padho|padhkar\s+sunao|क्या\s+(?:है|लिखा\s+है|दिख\s+रहा\s+है)|पढ़ो|पढ़कर\s+सुनाओ|पढ़\s+के\s+सुनाओ)"),
]

# -- a ringing call -------------------------------------------------------------------------
_CALL_N = r"(?:call|phone|కాల్|ఫోన్|ఫోను|कॉल|फ़ोन|फोन)"
_THE = r"(?:(?:the|this|that|my)\s+)?(?:incoming\s+|ringing\s+|phone\s+)?"
_HI_DO2 = rf"(?:{_HI_DO}|kar\s+lo|कर\s+लो)"
_LIFT = (rf"(?:(?:lift|attend|answer|receive|accept|pick(?:\s+up)?|లిఫ్ట్|అటెండ్|ఆన్సర్|రిసీవ్|యాక్సెప్ట్)\s*{_TE_DO}|"
         rf"(?:receive|answer|attend|accept|pick(?:\s+up)?|रिसीव|आंसर|अटेंड|एक्सेप्ट|पिक(?:\s*अप)?)\s*{_HI_DO2}|"
         r"et(?:h?th|t)u|ettandi|ettey|ettesey|ఎత్తు|ఎత్తండి|ఎత్తేయ్|ఎత్తేయి|"
         r"utha(?:\s*(?:o|lo|do|iye|na))?|उठाओ|उठा\s*लो|उठा\s*दो|उठाइए|उठाना)")
ANSWER = [_rx(rf"(?:answer|pick\s+up|attend(?:\s+to)?|lift)\s+{_THE}(?:call|phone|mobile){_FROM_PH}(?:\s+for\s+me)?"),
          _rx(rf"(?:take|accept|receive|get)\s+{_THE}call{_FROM_PH}(?:\s+for\s+me)?"),
          _rx(r"pick\s+(?:the\s+|this\s+|my\s+)?(?:call|phone)\s+up"),
          _rx(rf"(?:{PH}[\s\u200c]*{_LO}\s+)?{_CALL_N}\s*(?:ni|nu|ko|ని|ను|को)?\s*{_LIFT}")]
_TE_ING = (r"(?:ch[ei]st?h?unn?aa?(?:ru|ro|du|di)|chestondi|చేస్తున్నారు|చేస్తున్నారో|చేస్తున్నాడు|చేస్తున్నది|చేస్తోంది)")
_TE_COMES = r"(?:vastondi|vastundi|vasthundi|vachindi|వస్తోంది|వస్తుంది|వస్తున్నది|వచ్చింది)"
_HI_ING = r"(?:kar\s+rah[aei]\s+h(?:ai|ain|e)|कर\s+रह[ाीे]\s+हैं?)"
_HI_COMES = r"(?:(?:aa\s+rah[ai]|aay?[ai]|आ\s+रह[ाी]|आया|आई|आयी)\s+)?(?:hai|है)"
_KISKA = r"(?:kis\s?k[aie]|किस\s?क[ाीे])"
WHO = [_rx(r"(?:tell\s+me\s+|say\s+|check\s+|see\s+)?who(?:'s|\s+is|s)\s+(?:calling|ringing|phoning)"
           r"(?:\s+(?:me|us|my\s+(?:phone|mobile)|the\s+phone|on\s+(?:my|the)\s+phone|right\s+now))*"),
       _rx(r"(?:tell\s+me\s+)?who(?:'s|\s+is)\s+the\s+caller"), _rx(r"(?:tell\s+me\s+)?whose\s+call\s+is\s+(?:it|this|that)"),
       _rx(rf"(?:(?:{PH}[\s\u200c]*{_LO}|naaku|naku|నాకు|mujhe|मुझे)\s+)?(?:evaru|ఎవరు)\s*{_CALL_N}\s*{_TE_ING}"
           r"(?:\s*(?:cheppu|చెప్పు))?"),
       _rx(rf"{_CALL_N}\s*(?:evaru|ఎవరు)\s*{_TE_ING}(?:\s*(?:cheppu|చెప్పు))?"),
       _rx(rf"(?:evari|ఎవరి)\s*(?:(?:nundi|nunchi|నుండి|నుంచి)\s*{_CALL_N}(?:\s*{_TE_COMES})?|"
           rf"(?:call|కాల్)(?:\s*(?:idi|adi|ఇది|అది|{_TE_COMES}))?|(?:phone|ఫోన్)\s*{_TE_COMES})"),
       _rx(rf"(?:ee\s+|ఈ\s+)?(?:call|కాల్)\s*(?:evaridi|ఎవరిది|(?:evari|ఎవరి)\s*(?:nundi|nunchi|నుండి|నుంచి)(?:\s*{_TE_COMES})?)"),
       _rx(rf"(?:{PH}\s*{_LO}\s+)?(?:kaun|kon|कौन)\s+(?:mujhe\s+|मुझे\s+)?{_CALL_N}\s*{_HI_ING}"),
       _rx(rf"(?:{PH}\s*{_LO}\s+)?(?:ye\s+|yeh\s+|यह\s+|ये\s+)?{_KISKA}\s+(?:call|phone|कॉल|फ़ोन|फोन)\s+{_HI_COMES}"),
       _rx(rf"(?:ye\s+|yeh\s+|यह\s+|ये\s+)?(?:call|कॉल)\s+{_KISKA}\s+{_HI_COMES}")]
_CALLERS = r"(?:my\s+|the\s+|all\s+|every\s+)?(?:incoming\s+|phone\s+)?(?:calls?|callers?(?:\s+names?)?)"
_WHEN_IT_RINGS = (rf"(?:when|whenever|if)\s+(?:{PH}\s+(?:rings|is\s+ringing)|(?:someone|somebody|anyone)\s+calls(?:\s+me)?|"
                  r"i\s+get\s+a\s+call|a\s+call\s+comes(?:\s+in)?)")
_WHEN_CALL = (rf"{_CALL_N}\s*(?:vachinappudu|vachinapudu|vaste|vasthe|వచ్చినప్పుడు|వస్తే|"
              r"aane\s+(?:par|pe)|aaye\s+to|आने\s+(?:पर|पे)|आए\s+तो)\s*(?:mujhe\s+|मुझे\s+|naaku\s+|నాకు\s*)?")
_WHO_IT_IS = (r"(?:(?:evaro|evaru(?:\s+chestunnaro)?|kaun\s+hai|kiska\s+hai|ఎవరో|ఎవరు(?:\s+చేస్తున్నారో)?|कौन\s+है|"
              r"किसका\s+है)\s*)?")
ANNOUNCE_OFF = [_rx(rf"(?:stop|don'?t|do\s+not|never)\s+(?:announc(?:e|ing)|read(?:ing)?\s+out)\s+{_CALLERS}{_FROM_PH}"),
                _rx(r"(?:turn|switch)\s+off\s+(?:the\s+)?call(?:er)?\s+announce(?:ments?|r)"),
                _rx(r"call(?:er)?\s+announce(?:ments?|r)\s+off(?:\s+(?:cheyyi|karo))?"),
                _rx(rf"(?:stop\s+(?:telling\s+me|saying)|(?:don'?t|do\s+not)\s+(?:tell\s+me|say))\s+who(?:'s|\s+is)\s+calling"
                    rf"(?:\s+{_WHEN_IT_RINGS})?"),
                _rx(rf"{_WHEN_CALL}{_WHO_IT_IS}(?:cheppaku|cheppoddu|cheppakandi|చెప్పకు|చెప్పొద్దు|చెప్పకండి|చెప్పవద్దు|"
                    r"(?:mat|na|मत|ना)\s+(?:batao|batana|bolo|बताओ|बताना|बोलो))")]
ANNOUNCE_ON = [_rx(rf"(?:announce|start\s+announcing|read\s+out)\s+{_CALLERS}{_FROM_PH}"),
               _rx(r"(?:turn|switch)\s+on\s+(?:the\s+)?call(?:er)?\s+announce(?:ments?|r)"),
               _rx(r"call(?:er)?\s+announce(?:ments?|r)\s+on(?:\s+(?:cheyyi|karo))?"),
               _rx(rf"(?:tell\s+me|say|announce)\s+who(?:'s|\s+is)\s+calling\s+{_WHEN_IT_RINGS}"),
               _rx(rf"{_WHEN_IT_RINGS},?\s+(?:tell\s+me|say|announce)\s+who(?:\s+is\s+calling|'s\s+calling|\s+it\s+is)"),
               _rx(rf"{_WHEN_CALL}{_WHO_IT_IS}(?:cheppu|cheppandi|చెప్పు|చెప్పండి|batao|batana|bata\s+do|बताओ|बताना|बता\s+दो)"
                   r"(?:\s+(?:kaun|कौन)\s+(?:hai|है))?")]

# Only while a call rings on the phone (RouteContext.phone_ringing): there "it" is the call. The
# microphone may also hear the ringtone, so words that are likely in a song ("get up", "drop") don't count.
_IT = r"(?:\s+(?:it|this|that))"
_FIRST_YES = re.compile(r"^(?:hey\s+)?(?:kocherla\b\s*,?\s*)?(?:yes|yeah|ok|okay|sure|haan|haa|avunu|sare|అవును|సరే|హా|हाँ|हां|"
                        r"no|nope|vaddu|nahi|nahin|వద్దు|नहीं)\s*,?\s+", re.I)
RING_ANSWER = [_rx(rf"(?:answer|accept|attend|receive|lift|pick){_IT}?(?:\s+for\s+me)?"), _rx(rf"(?:take|get){_IT}(?:\s+for\s+me)?"),
               _rx(rf"pick{_IT}?\s+up{_IT}?"), _rx(_LIFT)]
RING_DECLINE = [_rx(rf"(?:decline|reject|cut|disconnect){_IT}?|end{_IT}"),
                _rx(rf"(?:cut|reject|decline|కట్|రిజెక్ట్|कट|रिजेक्ट)\s*{_DO}|kaato|kaat\s+do|काटो|काट\s+दो|काटिए")]
RING_WHO = [_rx(r"who(?:(?:'s|\s+is)\s+(?:it|this|that|there|calling))?"),
            _rx(r"(?:(?:adi|idi|అది|ఇది)\s*)?(?:evaru|ఎవరు|ఎవరది|evaradi)(?:\s*(?:adi|idi|అది|ఇది))?"),
            _rx(r"(?:kaun|kon|कौन)(?:\s+(?:hai|है))?")]
RING_LEAVE = [_rx(rf"(?:don'?t|do\s+not)\s+(?:answer|pick|take|attend|lift|accept){_IT}?(?:\s+up)?(?:\s+(?:the\s+)?(?:call|phone))?"),
              _rx(r"(?:leave|ignore)\s+(?:it|this|that|the\s+call)"), _rx(r"let\s+it\s+ring"),
              _rx(rf"(?:{_CALL_N}\s*)?(?:ettaku|ettoddu|ettakandi|ఎత్తకు|ఎత్తొద్దు|ఎత్తకండి|ఎత్తవద్దు|mat\s+utha(?:o|na)|मत\s+उठाओ|मत\s+उठाना)")]

# What the speech models write for "end the call" and "cut the call". Measured 2026-12-31 with synthetic
# voices: "end the call" came out as "In the call", "And the call" or "Bend the call" about as often as right,
# "end call" nearly always as "And call", "cut the call" at times as "Head the call"; "decline the call" and
# "reject the call" were right every time but one. Only while a call rings or is on: elsewhere these words
# mean nothing of the kind.
_CALL_HEARD = r"(?:call|coal|core|cole)"
_MISHEARD_END = re.compile(
    rf"^(?:(?:(?:and|in|an|end|bend|ended)\s+(?:(?:the|this|my)\s+)?|(?:head|cut|recheck)\s+(?:the|this|my)\s+)"
    rf"{_CALL_HEARD}\b[\s.,!?]*)+$", re.I)
_MISHEARD_ANSWER = _rx(rf"enter\s+(?:the|this)\s+{_CALL_HEARD}")
# "Okay, bye. End the call." is said to the caller first
_GOODBYE = re.compile(r"^(?:(?:ok|okay|yes|yeah|so|now|alright|thank\s+you|thanks|good\s*bye|bye(?:[\s-]+bye)?)\b[\s.,!?]*)+",
                      re.I)


def ringing_intent(text: str) -> Intent | None:
    """Short answers to "Amma is calling your phone": answer, decline, who is it, or leave it."""
    t = _FIRST_YES.sub("", unicodedata.normalize("NFC", text).strip())  # "yes, answer it", "no, cut the call"
    for rules, it in ((RING_ANSWER + ANSWER, Intent("tool", "phone_answer_call")),
                      (RING_DECLINE + END_CALL, Intent("tool", "phone_end_call")),
                      (RING_WHO, Intent("tool", "phone_who_calling")), (RING_LEAVE, Intent("deny"))):
        if any(rx.match(t) for rx in rules):
            return it
    return None


def active_call_intent(text: str) -> Intent | None:
    """Said to KOCHERLA while a call is on: "cut it" is that call."""
    t = _FIRST_YES.sub("", unicodedata.normalize("NFC", text).strip())
    return Intent("tool", "phone_end_call") if any(rx.match(t) for rx in RING_DECLINE + END_CALL) else None


def call_command(text: str, ringing: bool) -> Intent | None:
    """A command about the call that is ringing or on, said without "Hey Kocherla". The microphone hears
    the user talking on the phone, so the call must be named ("end the call", "hang up"; not "cut it"),
    and the command must be all that was said, apart from a goodbye to the caller."""
    t = _GOODBYE.sub("", unicodedata.normalize("NFC", text).strip())
    if _MISHEARD_END.match(t) or any(rx.match(t) for rx in END_CALL):
        return Intent("tool", "phone_end_call")
    if ringing:
        if any(rx.match(t) for rx in [*ANSWER, _MISHEARD_ANSWER]):
            return Intent("tool", "phone_answer_call")
        if any(rx.match(t) for rx in WHO):
            return Intent("tool", "phone_who_calling")
    return None


# -- music, alarms, timers and the flashlight -----------------------------------------------
_OBJ_W = r"\s*(?:ni|nu|ko|ని|ను|को)?\s*"
_VIDEO_N = r"(?:videos?|playback|audio|వీడియోలు|వీడియో|वीडियो)"
_ALARM_W = r"(?:alarms?|అలారాలు|అలారం(?:లు|ల|స్)?|అలారమ్(?:లు|స్)?|अलार्म)"
_TIMER_W = r"(?:timers?|టైమర్(?:లు|ల|స్)?|टाइमर)"
_FLASH_N = (r"(?:flash\s*lights?|torch(?:\s*lights?)?|ఫ్లాష్\s*\u200c?\s*లైట్|టార్చ్(?:\s*\u200c?\s*లైట్)?|"
            r"(?:फ़्लैश|फ्लैश|फ़्लॅश)\s*लाइट|टॉर्च(?:\s*लाइट)?|टार्च)")
_FLASH_PH = rf"(?:{_FLASH_N}|flash|lights?|లైట్|లైటు|फ़्लैश|फ्लैश|लाइट)"  # enough when the phone is named


@lru_cache(maxsize=1)
def _place() -> re.Pattern:
    """The phone named as the place: "on my phone", "phone lo", "फ़ोन पर", "my phone's alarm"; not
    "set an alarm to charge my phone"."""
    from ..actions.commands import MUSIC_N

    noun = rf"(?:{_ALARM_W}|{_TIMER_W}|{_FLASH_PH}|{MUSIC_N}|{_VIDEO_N}|clock)"
    return re.compile(rf"\b(?:on|in|from|with|using)\s+{PH_POSS}(?!\w)|{_BEFORE_PH}{PH}[\s\u200c]*{_LO}(?!\w)|"
                      rf"{_BEFORE_PH}{PH_POSS}\s+(?={noun})", re.I)


def on_phone(text: str) -> bool:
    """The command is for the phone, so the PC's own music, alarms and timers must not act on it."""
    return bool(_place().search(unicodedata.normalize("NFC", text)))


_START_W = re.compile(r"^(?:hey\s+)?(?:kocherla\b\s*,?\s*)?(?:(?:please|can\s+you|could\s+you|will\s+you|would\s+you|"
                      r"i\s+(?:want|need)\s+you\s+to)\s+)*", re.I)
_END_W = re.compile(r"(?:\s+(?:please|now|kocherla|ippudu|abhi|for\s+me|ఇప్పుడు|अभी))*[\s.,!?।]*$", re.I)


def _core(t: str) -> str:
    """The command alone: no phone words, "hey Kocherla", "please" or full stop."""
    t = PHONE_WORDS.sub(" ", t)
    return re.sub(r"\s+", " ", _END_W.sub("", _START_W.sub("", re.sub(r"\s+", " ", t).strip(" ,")))).strip(" ,")


def _plain(core: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"\b(?:the|my|this|that|some|a|an|any)\b", " ", core, flags=re.I)).strip()


def _flash_rules(n: str) -> tuple[re.Pattern, re.Pattern]:
    on = (rf"(?:turn|switch|put)\s+on\s+{n}|(?:turn|switch|put)\s+{n}\s+on|(?:on|open|start|enable|light)\s+{n}|"
          rf"{n}{_OBJ_W}(?:on|ఆన్|ऑन|chalu|chaalu|చాలు|चालू|open|ఓపెన్|ओपन)(?:\s*{_DO})?|"
          rf"{n}{_OBJ_W}(?:veyyi|veyi|vey|veyyandi|veyandi|pettu|veliginchu|వెయ్యి|వేయి|వెయ్|వేయండి|పెట్టు|వెలిగించు|"
          r"jala(?:o|\s+do|iye)|chala(?:o|\s+do)|kholo|जलाओ|जला\s+दो|जलाइए|चलाओ|चला\s+दो|खोलो)")
    off = (rf"(?:turn|switch|put)\s+off\s+{n}|(?:turn|switch|put)\s+{n}\s+off|(?:off|close|stop|disable)\s+{n}|"
           rf"{n}{_OBJ_W}(?:off|ఆఫ్|ऑफ़|ऑफ|band|బంద్|बंद|close|క్లోజ్)(?:\s*{_DO})?|"
           rf"{n}{_OBJ_W}(?:aapu|aapey|aapesey|aarpu|aarpey|aarpesey|teesey|ఆపు|ఆపేయి|ఆపేయ్|ఆపండి|ఆర్పు|ఆర్పేయి|ఆర్పేయ్|తీసేయి|"
           r"bujha(?:o|\s+do)|बुझाओ|बुझा\s+दो)")
    return re.compile(on, re.I), re.compile(off, re.I)


_FLASH_ANY, _FLASH_NAMED = _flash_rules(_FLASH_N), _flash_rules(_FLASH_PH)


def _flash_intent(t: str) -> Intent | None:
    on, off = _FLASH_NAMED if on_phone(t) else _FLASH_ANY
    said = _plain(_core(t))
    if on.fullmatch(said):
        return Intent("tool", "phone_flashlight", {"on": True})
    if off.fullmatch(said):
        return Intent("tool", "phone_flashlight", {"on": False})
    return None


_STOP_V = (rf"(?:aapu|aapey|aapesey|aapandi|aapeyandi|roko|ruko|rok\s+do|ఆపు|ఆపేయి|ఆపేయ్|ఆపండి|ఆపేయండి|रोको|रोक\s+दो|रोकें|"
           rf"(?:stop|pause|off|band|స్టాప్|పాజ్|ఆఫ్|బంద్|स्टॉप|पॉज़|पॉज|ऑफ़|ऑफ|बंद)\s*{_DO})")
_NEXT_MORE = (r"(?:go|skip|move|change)\s+to\s+next(?:\s+(?:song|track|video|one))?|next\s+video|change\s+(?:song|track|music)|"
              r"(?:tarvati|taruvati|taruvata|తరువాతి|తరువాత)\s*(?:paata|pata|song|పాట|సాంగ్)(?:\s*(?:pettu|పెట్టు))?|"
              r"(?:paata|pata|song|పాట|సాంగ్)\s*(?:ni|nu|ని|ను)?\s*(?:marchu|maarchu|మార్చు|మార్చండి|"
              rf"(?:change|skip|చేంజ్|స్కిప్)\s*{_TE_DO})|"
              r"(?:gaana|gana|song|गाना|सॉन्ग)\s*(?:ko|को)?\s*(?:badlo|badal\s+do|बदलो|बदल\s+दो|"
              rf"(?:change|skip|चेंज|स्किप)\s*{_HI_DO})")
_PREV_MORE = r"go\s+(?:back\s+)?to\s+previous(?:\s+(?:song|track|video|one))?|previous\s+video"


def _media_intent(core: str) -> Intent | None:
    """"pause the music", "తర్వాతి పాట", "गाना चलाओ" with the phone named: the PC's own music wording.
    A song's name is passed on, so the reply can say that a song cannot be chosen there yet."""
    from ..actions import commands as c

    r = _plain(core)
    if c.QUESTION.search(r):
        return None
    n, app = rf"(?:{c.MUSIC_N}|{_VIDEO_N})", rf"(?:{c.YT_N}|{c.SP_N})"
    for action, rx, more in (
        ("next", c.NEXT, _NEXT_MORE), ("previous", c.PREV, _PREV_MORE),
        ("pause", c.PAUSE, rf"(?:pause|stop)\s+(?:{n}|{app})|(?:stop\s+playing|turn\s+off|switch\s+off|off)\s+{n}|"
                           rf"stop\s+playing|{n}\s+(?:off|stop|pause)|{n}{_OBJ_W}{_STOP_V}"),
        ("play", c.RESUME, rf"(?:play|resume|continue|unpause)(?:\s+(?:{n}|{app}|it))?|(?:start|keep)\s+playing(?:\s+{n})?|"
                           rf"(?:start|turn\s+on|switch\s+on|put)\s+{n}|"
                           rf"{n}{_OBJ_W}(?:on|play|start|chalu|shuru|ఆన్|స్టార్ట్|ऑन|चालू|शुरू)(?:\s*{_DO})?"),
    ):
        if r.lower() != "go back" and (rx.match(r) or re.fullmatch(more, r, re.I)):
            return Intent("tool", "phone_media", {"action": action})
    asked = re.match(c.EN_PLAY, r, re.I) or (re.search(rf"{n}|{app}", r, re.I) and (
        re.search(rf"(?<![a-z]){c.PLAY_V}$", r, re.I) or re.search(rf"^(?:open|start)\s+{app}.*\bplay\b", r, re.I)))
    if not asked or re.search(r"\bgames?\b|గేమ్|गेम", r, re.I):
        return None
    song = c._strip(re.sub(rf"^(?:open|start)\s+{app}\s*(?:,|{c.CONJ})?", " ", r, flags=re.I), c.PLAY_V, c.EN_PLAY, n, app)
    return Intent("tool", "phone_media", {"action": "play", **({"song": song} if song else {})})


_CLOCK_W = rf"(?:{_ALARM_W}|{_TIMER_W})"
_SHOW_CLOCK = re.compile(
    rf"(?:show|open|list|see|check|view)\s+(?:me\s+)?(?:(?:all|the|my|of)\s+)*{_CLOCK_W}|{_CLOCK_W}|"
    rf"(?:what|which)\s+{_CLOCK_W}(?:\s+(?:are|do\s+i\s+have|have\s+i))?(?:\s+(?:set|there|on|active))?|"
    rf"(?:what|when)\s+(?:are|is|time\s+is)\s+(?:(?:the|my|next)\s+)*{_CLOCK_W}(?:\s+set\s+for)?|"
    rf"(?:are\s+there|is\s+there|do\s+i\s+have)\s+(?:any\s+|an?\s+)?{_CLOCK_W}(?:\s+(?:set|on|at\b.*|for\b.*))?|"
    rf"{_CLOCK_W}{_OBJ_W}(?:chupinchu|choopinchu|chupinchandi|చూపించు|చూపించండి|dikhao|dikha\s+do|दिखाओ|दिखा\s+दो|{OPEN_TE})", re.I)
_CHANGE_CLOCK = re.compile(
    r"(?:cancel|delete|remove|stop|turn\s+off|switch\s+off|off|dismiss|snooze|disable|clear|close|end|pause|change|edit|reset)\s+"
    rf"(?:\S+\s+){{0,5}}?{_CLOCK_W}(?:\s+(?:off|(?:for|at|of|to|from)\b.{{1,30}}))?|(?:turn|switch)\s+(?:\S+\s+){{0,5}}?{_CLOCK_W}\s+off|"
    rf"(?:\S+\s+){{0,5}}?{_CLOCK_W}{_OBJ_W}(?:aapu|aapey|aapesey|aapandi|teesey|teeseyi|marchu|maarchu|hatao|hata\s+do|roko|rok\s+do|badlo|"
    r"ఆపు|ఆపేయి|ఆపేయ్|ఆపండి|తీసేయి|తీసెయ్|తీసేయండి|మార్చు|हटाओ|हटा\s+दो|रोको|रोक\s+दो|बदलो|"
    r"(?:off|cancel|delete|remove|stop|band|close|snooze|change|ఆఫ్|క్యాన్సిల్|క్యాన్సల్|డిలీట్|రిమూవ్|స్టాప్|బంద్|క్లోజ్|స్నూజ్|"
    rf"ऑफ़|ऑफ|कैंसल|कैंसिल|डिलीट|रिमूव|स्टॉप|बंद|क्लोज़|स्नूज़)\s*{_DO})", re.I)
_SET_START = re.compile(r"(?:i\s+(?:want|need)\s+(?:to\s+)?|let'?s\s+)?(?:set|put|create|make|add|keep|schedule|start|fix|give\s+me|"
                        r"turn\s+on|switch\s+on)\b|i\s+(?:want|need)\s+(?:an?|the)\b|wake\s+me\b", re.I)
_SET_END = re.compile(
    r"(?:pettu|pettandi|pettey|petteyi|పెట్టు|పెట్టండి|పెట్టేయి|పెట్టెయ్|lepu|lepandi|లేపు|లేపండి|laga(?:o|\s+do|iye|\s+dena)|"
    r"लगाओ|लगा\s+दो|लगाइए|लगा\s+देना|jaga(?:o|\s+do|\s+dena)|जगाओ|जगा\s+दो|जगा\s+देना|(?:utha|उठा)\s*(?:do|dena|दो|देना)|"
    rf"(?:set|start|on|chalu|shuru|సెట్|స్టార్ట్|ఆన్|सेट|स्टार्ट|ऑन|चालू|शुरू)\s*{_DO})$", re.I)
_WAKE_ME = re.compile(r"\bwake\s+me\b|\b(?:nannu|mujhe)\b.*\b(?:lepu|lepandi|jaga|jagao|utha)\b|నన్ను.*లేప|मुझे.*(?:जगा|उठा)", re.I)
_TODAY = re.compile(r"\b(?:today|ee\s?roju|ivala|ivaala|ivvala|aaj)\b|ఈ\s?రోజు|ఇవాళ|ఇవ్వాళ|आज", re.I)
_OTHER_DAY = re.compile(
    r"\b(?:every|each|daily|everyday|weekdays?|weekends?|days?|weeks?|months?|(?:mon|tues|wednes|thurs|fri|satur|sun)days?|"
    r"january|february|march|april|june|july|august|september|october|november|december|\d{1,2}(?:st|nd|rd|th)|"
    r"prati|prathi|roju(?:lu|la)?|rojuu|ellundi|[a-z]{2,8}va+ram|har|roz|rozana|parson?|"
    r"(?:som|mangal|budh|guru|veer|shukra|shani|ravi|it)va+r)\b|"
    r"ప్రతి|రోజు|రోజూ|ఎల్లుండి|వారం|వారాం|(?<![\u0900-\u097F])हर(?![\u0900-\u097F])|रोज|परसों|वार(?![\u0900-\u097F])|दिन(?:ों)?\s+(?:के\s+)?बाद",
    re.I)
_SMALL_W = {"for", "at", "on", "in", "to", "of", "the", "a", "an", "one", "my", "up", "me", "and", "tomorrow", "today", "tonight", "repu",
            "kal", "aaj", "ki", "ku", "ka", "ke", "ko", "oka", "ek", "కి", "కు", "ఒక", "రేపు", "का", "की", "के", "को", "एक", "कल", "आज"}


def _clock_intent(core: str) -> Intent | None:
    """Alarms and timers in the phone's own Clock app. A time that was not fully understood is asked
    again: an alarm at the wrong time is worse than none."""
    from ..actions import times
    from ..actions.commands import QUESTION

    timer = bool(re.search(_TIMER_W, core, re.I))
    if not timer and not re.search(_ALARM_W, core, re.I) and not _WAKE_ME.search(core):
        return None
    for rx, change in ((_SHOW_CLOCK, False), (_CHANGE_CLOCK, True)):
        if rx.fullmatch(core):
            return Intent("tool", "phone_clock", {"tab": "timers" if timer else "alarms", "change": change})
    if QUESTION.search(core):
        return None
    asked = bool(_SET_START.match(core) or _SET_END.search(core))  # "set ...", "... పెట్టు", not "my alarm rang at 6"
    if timer:
        length = times.length_minutes(core)
        sure = length is not None and not times.time_left_over(length[1])
        if not asked and not (sure and _only_small(length[1], _TIMER_W)):
            return None
        return Intent("tool", "phone_timer", {"minutes": round(length[0], 3) if sure else 0})
    day = "other" if _OTHER_DAY.search(_TODAY.sub(" ", core)) else "tomorrow" if times.TOMORROW.search(core) else \
        "today" if _TODAY.search(core) else ""
    at = times.clock_time(core)
    sure = at is not None and not times.time_left_over(at.rest)
    if not asked and not (sure and _only_small(at.rest, _ALARM_W)):
        return None
    return Intent("tool", "phone_alarm", {"at": at.at if sure and day != "other" else "", **({"day": day} if day else {})})


def _only_small(rest: tuple[str, ...], noun: str) -> bool:
    """Nothing but the noun and small words beside the time: "6 am alarm", not "my alarm rang at 6 am"."""
    from ..actions.times import part_of_day_word

    return all(w in _SMALL_W or part_of_day_word(w) or re.fullmatch(noun, w, re.I) for w in rest)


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
    rest = re.sub(r"\s+", " ", PHONE_WORDS.sub(" ", t)).strip()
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
    t = unicodedata.normalize("NFC", text).strip()
    if not t or len(t) > 160:
        return None
    from .find import find_intent

    if it := find_intent(t):  # before CALL: "call my phone" is no contact
        return it
    if any(rx.match(t) for rx in ANSWER):  # before CALL: "call lift cheyyi" is not a call to "lift cheyyi"
        return Intent("tool", "phone_answer_call")
    if any(rx.match(t) for rx in END_CALL):
        return Intent("tool", "phone_end_call")
    for rules, on in ((ANNOUNCE_OFF, False), (ANNOUNCE_ON, True)):
        if any(rx.match(t) for rx in rules):
            return Intent("tool", "phone_announce_calls", {"on": on})
    if any(rx.match(t) for rx in WHO):
        return Intent("tool", "phone_who_calling")
    for rx in DIAL:
        if m := rx.match(t):
            return Intent("tool", "phone_dialer", {"number": m.group("num")})
    if any(rx.match(t) for rx in DIALER):
        return Intent("tool", "phone_dialer")
    if it := _call_intent(t):
        return it
    if it := _flash_intent(t):
        return it
    if it := _note_intent(t):
        return it
    if not PHONE_WORDS.search(t):
        return None
    if any(rx.match(t) for rx in PHONE_SCREEN):
        return Intent("tool", "phone_screen")
    for rules, tool in ((UNLOCK, "phone_unlock"), (LOCK, "phone_lock"), (WAKE, "phone_wake"),
                        (BATTERY, "phone_status"), (STATUS, "phone_status"), (APPS_LIST, "phone_list_apps")):
        if any(rx.match(t) for rx in rules):
            return Intent("tool", tool)
    if it := _level_intent(t):
        return it
    if on_phone(t):  # before CLOSE and OPEN: "phone par gaana band karo" is not about an app called "gaana"
        core = _core(t)
        if it := _clock_intent(core) or _media_intent(core):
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

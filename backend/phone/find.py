""""Where's my phone?" makes the phone ring: what people say for it, and to stop it, in English, Telugu and Hindi.

The whole sentence must be about where the phone is: "where is my phone charger", "I lost my phone last year" and
"make a phone call" are something else. While it rings, one word is enough ("stop", "found it", "దొరికింది",
"मिल गया"); at any other time the ringing must be named ("stop ringing").
"""
from __future__ import annotations

import re
import unicodedata

from ..voice.intents import Intent
from .intents import _HI_DO, _TE_DO, _rx


def _r(body: str) -> re.Pattern:
    return _rx(unicodedata.normalize("NFC", body))


_MY = r"(?:(?:my|the|our|naa|na|maa|mera|meri|mere|నా|మా|मेरा|मेरी|मेरे|अपना)\s+)"
P = (rf"(?:{_MY}?(?:(?:android|samsung|mobile|cell)\s+)?(?:phone|mobile|cell\s*phone|smart\s*phone|handset|ఫోన్|ఫోను|మొబైల్|"
     r"फ़ोन|फोन|मोबाइल)(?:\s+phone|\s+ఫోన్)?)")
# "do you know where ...", "I don't remember where ..."
_LEAD = (r"(?:(?:do\s+you\s+(?:know|remember)|tell\s+me|say|check|see|show\s+me|(?:help\s+me\s+)?find(?:\s+out)?|any\s+idea|no\s+idea|"
         r"i\s+(?:do\s+not|don'?t|dont)\s+(?:know|remember)|i\s+(?:can'?t|cannot|can\s+not)\s+remember|i\s+(?:forgot|forget|wonder)|"
         r"i\s+have\s+(?:no\s+idea|forgotten)|i'?ve\s+forgotten)\s+)?")
_NOW = r"(?:\s+(?:is|at|now|right\s+now|gone|kept|hiding|lying|anywhere|for\s+me))*"
_PUT = r"(?:put|puts|leave|left|keep|kept|place|placed|drop|dropped|lay|laid|lose|lost|forget|forgot)"
_LOUD = r"(?:\s+(?:loud(?:ly)?|out\s+loud|very\s+loud(?:ly)?|at\s+full\s+volume|for\s+me|so\s+(?:that\s+)?i\s+can\s+find\s+it))*"
_NOISE = r"(?:(?:a|an|some|the|my|its)\s+)?(?:loud\s+)?(?:sound|noise|ring(?:tone|ing)?|siren|bell|buzzer|beep)"

_TE_WHERE = r"(?:ekkada|yekkada|ekada|ekkado|ఎక్కడ|ఎక్కడో)"
_TE_IS = r"(?:(?:undi|vundi|undhi|vundhi|undo|vundo|unnadi|unnado|ఉంది|ఉందో|ఉన్నది|ఉన్నదో|ఉందీ|వుంది|వుందో)(?:\s*(?:cheppu|cheppandi|చెప్పు|చెప్పండి|చూడు))?)"
_TE_NOT_FOUND = (
    r"(?:(?:kanipinch|kanabad|kanapad|dorak)(?:atledu|atlaedu|atam\s*ledu|adam\s*ledu|aledu|aledhu|adamledu|a\s*ledu)|"
    r"(?:కనిపించ|కనబడ|కనపడ|దొరక)(?:ట్లేదు|డం\s*లేదు|టం\s*లేదు|డంలేదు|లేదు|ట్లే|ట్లా)|కనబడుటలేదు|"
    r"poyindi|poindi|miss\s+(?:ayyindi|ayindi)|పోయింది|పోయిందీ|మిస్\s*(?:అయింది|అయ్యింది|ఐంది))")
_HI_WHERE = r"(?:kahan|kaha|kahaan|kahaa|kidhar|kidar|कहाँ|कहां|कहा|किधर)"
_HI_IS = r"(?:hai|he|gaya|gya|chala\s+gaya|pada\s+hai|rakha\s+hai|है|हैं|गया|चला\s+गया|पड़ा\s+है|रखा\s+है|रह\s+गया)"
_HI_TELL = r"(?:\s*(?:batao|bata\s+do|bataiye|dekho|बताओ|बता\s+दो|बताइए|देखो))?"

FIND = [_r(x) for x in (
    # English: where is it
    rf"{_LEAD}where(?:'s|’s|s|\s+is|\s+(?:on\s+earth|the\s+hell|the\s+heck)\s+is)?\s+{P}{_NOW}",
    rf"{_LEAD}where\s+(?:(?:did|have|had|do|could)\s+(?:i|we)|i(?:'ve|\s+have|\s+had)?|we)\s+(?:have\s+)?{_PUT}\s+{P}{_NOW}",
    rf"where\s+(?:did|has|could|can|might)\s+{P}\s+(?:go|gone|be)",
    rf"have\s+you\s+seen\s+{P}{_NOW}",
    # ... find it
    rf"(?:(?:i(?:'m|\s+am)?\s+(?:want|need|have|try|trying)\s+to)\s+)?(?:help\s+me\s+(?:to\s+)?|help\s+)?"
    rf"(?:find|locate|search(?:\s+for)?|look(?:\s+out)?\s+for|track(?:\s+down)?|trace)\s+{P}{_NOW}",
    rf"(?:i(?:'m|\s+am)\s+)?(?:looking|searching)\s+for\s+{P}{_NOW}",
    # ... let it ring
    rf"(?:ring|buzz|ping|beep|call)\s+{P}{_LOUD}",
    rf"(?:give\s+(?:a\s+(?:ring|call|missed\s+call|buzz)\s+to\s+{P}|{P}\s+a\s+(?:ring|call|missed\s+call|buzz))|make\s+a\s+(?:call|ring)\s+to\s+{P}){_LOUD}",
    rf"(?:make|let|get|have)\s+{P}\s+(?:to\s+)?(?:ring|beep|buzz|(?:make|play)\s+{_NOISE}){_LOUD}",
    rf"(?:play|make|ring|sound|start|set\s+off)\s+(?:{_NOISE}|an\s+alarm\s+sound)\s+(?:on|from|in|through)\s+{P}{_LOUD}",
    # ... it is gone
    rf"i\s*(?:can'?t|cannot|can\s+not|couldn'?t|could\s+not|am\s+not\s+able\s+to|am\s+unable\s+to|'m\s+not\s+able\s+to|'m\s+unable\s+to)\s+(?:find|locate|see)\s+{P}{_NOW}",
    rf"i(?:'ve|\s+have|\s+think\s+i(?:'ve|\s+have)?)?\s+(?:just\s+)?(?:lost|misplaced)\s+{P}(?:\s+(?:somewhere|again|now))*",
    rf"{P}(?:'s|’s|\s+is|\s+has\s+gone|\s+went|\s+got|\s+seems\s+to\s+be)?\s+(?:missing|lost|misplaced|nowhere(?:\s+to\s+be\s+found)?|not\s+found)(?:\s+(?:somewhere|again|now))*",
    # Telugu
    rf"(?:nenu\s+|నేను\s+)?{P}\s*(?:(?:ni|nu|ని|ను)\s*)?{_TE_WHERE}\s*{_TE_IS}?",
    rf"{P}\s*(?:ekkadundi|ekkadundo|ekkadunnadi|ఎక్కడుంది|ఎక్కడుందో|ఎక్కడున్నది)(?:\s*(?:cheppu|చెప్పు|చెప్పండి))?",
    rf"(?:{_TE_WHERE}\s*{_TE_IS}|ekkadundi|ఎక్కడుంది)\s+{P}",
    rf"(?:nenu\s+|నేను\s+)?{P}\s*(?:(?:ni|nu|ని|ను)\s*)?{_TE_WHERE}\s*(?:petta+n[uo]|pettesan[uo]|vadilesan[uo]|marchipoyan[uo]|marichipoyan[uo]|padesan[uo]|"
    r"పెట్టాను|పెట్టానో|పెట్టేశాను|పెట్టేశానో|పెట్టా|వదిలేశాను|వదిలేశానో|మర్చిపోయాను|మర్చిపోయానో|మరిచిపోయాను|పడేశాను|పడేశానో|పోగొట్టుకున్నాను)"
    r"(?:\s*(?:teliyadu|teliyatledu|teliyadam\s+ledu|gurth?u\s*ledu|marchipoyanu|తెలియదు|తెలియట్లేదు|తెలియడం\s*లేదు|గుర్తు\s*లేదు|గుర్తులేదు|గుర్తు\s*రావట్లేదు|మర్చిపోయాను))?",
    rf"(?:naaku\s+|naku\s+|నాకు\s+)?{P}\s*{_TE_NOT_FOUND}",
    rf"{P}\s*(?:(?:ni|nu|ని|ను)\s*)?(?:vet?h?uku|vet?h?ukandi|vet?h?iki\s+(?:pettu|pettandi|ivvu|cheppu)|kanukko|find\s*{_TE_DO}|"
    rf"వెతుకు|వెతుకండి|వెతకండి|వెదుకు|వెతికి\s*(?:పెట్టు|పెట్టండి|ఇవ్వు|చెప్పు)|కనుక్కో|ఫైండ్\s*{_TE_DO})",
    rf"{P}[\s\u200c]*(?:(?:ni|nu|ki|ku|ని|ను|కి|కు)\s*)?(?:(?:ring|రింగ్)\s*(?:{_TE_DO}|ivvu|ivvandi|ఇవ్వు|ఇవ్వండి)|mogin?chu|moginchandi|mogela\s+{_TE_DO}|"
    rf"మోగించు|మోగించండి|మోగేలా\s*{_TE_DO})",
    rf"{P}[\s\u200c]*(?:ki|ku|కి|కు)\s*(?:call|missed\s+call|కాల్|మిస్డ్\s*కాల్)\s*(?:{_TE_DO}|ivvu|ఇవ్వు)",
    # Hindi
    rf"(?:(?:mujhe\s+|मुझे\s+)?(?:batao|bata\s+do|बताओ|बता\s+दो)\s+)?{P}\s*{_HI_WHERE}\s*{_HI_IS}?{_HI_TELL}",
    rf"{_HI_WHERE}\s+{_HI_IS}\s+{P}",
    rf"(?:maine\s+|मैंने\s+|मैने\s+)?{P}\s*{_HI_WHERE}\s*(?:rakha|rakh\s+diya|chh?oda|chh?od\s+diya|रखा|रख\s+दिया|छोड़ा|छोड़\s+दिया)\s*(?:hai|tha|hoga|है|था|होगा)?"
    r"(?:\s*(?:pata\s+nahin?|yaad\s+nahin?|याद\s+नहीं|पता\s+नहीं)(?:\s*(?:hai|है))?)?",
    rf"(?:mujhe\s+|मुझे\s+)?{P}\s*(?:nahin?|नहीं|नही)\s*(?:mil\s+rah[ai]|dikh\s+rah[ai]|mila|मिल\s+रहा|मिल\s+रही|दिख\s+रहा|मिला)\s*(?:hai|है)?",
    rf"{P}\s*(?:kho\s+gaya|gum\s+(?:ho\s+)?gaya|खो\s+गया|गुम\s+(?:हो\s+)?गया)\s*(?:hai|है)?",
    rf"{P}\s*(?:(?:ko|को)\s+)?(?:d[hu]+[ou]*n?dh?(?:o|iye|na|\s+do|\s+ke\s+do)|khojo|khoj\s+do|find\s+{_HI_DO}|(?:ढूँढ|ढूंढ|ढूँढ़|ढूंढ़|ढुंढ)(?:ो|िए|ना|\s+दो|\s+के\s+दो|कर\s+दो)|"
    rf"खोजो|खोज\s+दो|खोजिए|फाइंड\s+{_HI_DO})",
    rf"{P}\s*(?:(?:ko|ki|par|pe|को|की|पर|पे)\s+)?(?:(?:ring|रिंग)\s*{_HI_DO}|(?:ghanti|ring|bell|घंटी|रिंग|बेल)\s*(?:bajao|baja\s+do|bajaiye|बजाओ|बजा\s+दो|बजाइए)|"
    r"bajao|baja\s+do|bajaiye|बजाओ|बजा\s+दो|बजाइए)",
    rf"{P}\s*(?:par|pe|ko|पर|पे|को)\s+(?:call|missed\s+call|कॉल|मिस्ड\s+कॉल)\s*{_HI_DO}",
)]

_RINGING = r"(?:ringing|ring|ringtone|bringing|wringing|rining|bell|siren)"
STOP_RINGING = [_r(x) for x in (
    rf"(?:stop|end|quit|turn\s+off|switch\s+off|cut)\s+(?:(?:the|that|this|my|your)\s+)?{_RINGING}(?:\s+(?:sound|noise|tone))?(?:\s+(?:(?:on|from|of|in)\s+)?(?:{P}|it|now))*",
    rf"stop\s+{P}(?:'s|’s|\s+from)?\s+(?:ringing|ring|sound|noise)", rf"(?:make|tell|get)\s+(?:{P}|it)\s+(?:to\s+)?stop(?:\s+ringing)?",
    rf"(?:turn|switch)\s+(?:the\s+)?{_RINGING}\s+off",
    rf"(?:{P}[\s\u200c]*(?:(?:lo|di|లో|ది)\s*)?)?(?:ring(?:ing|tone)?|ghanta|mogad?t?am|రింగ్|రింగింగ్|రింగ్\s*టోన్|రింగ్‌టోన్|మోగడం|మోగటం|మోత|గంట)\s*(?:(?:ni|nu|ని|ను)\s*)?"
    rf"(?:aapu|aapey|aapeyi|aapesey|aapandi|aapeyandi|aapumu|ఆపు|ఆపేయి|ఆపేయ్|ఆపండి|ఆపేయండి|(?:stop|band|off|స్టాప్|బంద్|ఆఫ్)\s*{_TE_DO})",
    rf"(?:{P}\s*(?:(?:ki|ka|ko|की|का|को)\s+)?)?(?:ring(?:ing|tone)?|ghanti|bajna|bajana|रिंग|रिंगिंग|रिंगटोन|घंटी|बजना|बजाना)\s*(?:(?:ko|को)\s+)?"
    rf"(?:bandh?\s+kar(?:o|\s+do|iye|na)|bandh?\s+{_HI_DO}|roko|rok\s+do|बंद\s+{_HI_DO}|रोको|रोक\s+दो|(?:stop|off|स्टॉप|ऑफ)\s*{_HI_DO})",
)]

# Only while it rings (RouteContext.phone_rung): "it" is the phone, and "stop" is its ringing.
_FOUND = [re.compile(rf"(?:{unicodedata.normalize('NFC', x)})\Z", re.I) for x in (
    r"(?:stop\s*)+(?:\s+(?:it|that|this|now|the\s+(?:sound|noise|phone)))?", rf"stop\s+{P}", r"(?:you\s+can|please)\s+stop(?:\s+(?:it|now|ringing))?",
    r"(?:that'?s\s+|that\s+is\s+)?enough(?:\s+now)?", r"(?:be\s+)?quiet|silence|shut\s+up|hush|shush", r"(?:turn|switch)\s+(?:it|that)\s+off|(?:turn|switch)\s+off|cut\s+it|off",
    rf"(?:i(?:'ve|’ve|\s+have)?\s+|we(?:'ve|’ve|\s+have)?\s+)?(?:just\s+)?(?:found|got|see|can\s+see|have)\s+(?:it|that|{P})(?:\s+(?:now|already|here))?",
    rf"(?:here|there)\s+(?:it|{P})\s+is|(?:it|{P})(?:'s|’s|\s+is)\s+(?:here|found)|found",
    rf"(?:{P}[\s\u200c]*)?(?:dorikindh?i|dorikesindi|dorikay?i|kanipinchindh?i|kanabadindi|దొరికింది|దొరికేసింది|దొరికిందిలే|కనిపించింది|కనబడింది|కనపడింది|ఉంది\s*ఇక్కడే)",
    r"(?:ink[ae]?\s+|ika\s+|ఇంక\s+|ఇక\s+)?(?:cha+lu|cha+lu\s+aapu|aapu|aapey|aapeyi|aapesey|aapandi|aagu|చాలు|చాలు\s+ఆపు|ఆపు|ఆపేయి|ఆపేయ్|ఆపండి|ఆపేయండి|ఆగు)",
    rf"(?:{P}\s*)?(?:mil\s+gay[ai]|मिल\s+गया|मिल\s+गई|मिल\s+गयी)(?:\s*(?:hai|है))?",
    r"(?:ab\s+|अब\s+)?(?:bas(?:\s+kar(?:o|\s+do))?|ruko|roko|rok\s+do|ruk\s+jao|bandh?\s+kar(?:o|\s+do)|बस(?:\s+कर(?:ो|\s+दो))?|रुको|रोको|रोक\s+दो|रुक\s+जाओ|बंद\s+कर(?:ो|\s+दो))",
)]
_SMALL = re.compile(r"(?:(?:hey|kocherla|ok|okay|yes|yeah|yep|oh|ah|alright|all\s+right|great|good|nice|cool|super|perfect|thanks|thank\s+you|thank\s+you\s+so\s+much|please|now|sir|"
                    r"avunu|sare|haan|haa|accha|achha|dhanyavadalu|shukriya|dhanyavaad|అవును|సరే|హా|థాంక్స్|థాంక్యూ|ధన్యవాదాలు|हाँ|हां|ठीक\s+है|अच्छा|धन्यवाद|शुक्रिया|थैंक\s*यू)\s*)+\Z", re.I)
_CLAUSE = re.compile(r"[\s]*[,.!?;।…–—-]+[\s]*|\s+(?:and|aur|और|inka|ఇంకా|మరియు|so)\s+")


def find_intent(text: str) -> Intent | None:
    """"Where's my phone?", "ring my phone", "stop ringing"."""
    t = unicodedata.normalize("NFC", text).strip()
    if any(rx.match(t) for rx in FIND):
        return Intent("tool", "phone_find")
    if any(rx.match(t) for rx in STOP_RINGING):
        return Intent("tool", "phone_stop_ringing")
    return None


def rung_intent(text: str) -> Intent | None:
    """While the phone rings because it is looked for: "stop", "okay, I found it, thanks", "దొరికింది". Every part of
    what was said must mean that, so "stop the music" stays a command for the music."""
    t = unicodedata.normalize("NFC", text).strip()
    parts = [_lead(p) for p in _CLAUSE.split(t)]
    parts = [p for p in parts if p and not _SMALL.match(p)]
    if parts and all(any(rx.match(p) for rx in _FOUND) or any(rx.match(p) for rx in STOP_RINGING) for p in parts):
        return Intent("tool", "phone_stop_ringing")
    return None


def _lead(part: str) -> str:
    """"Okay thanks I found it" -> "I found it", "I found it thanks" -> "I found it"."""
    part = re.sub(r"^(?:(?:hey|kocherla|ok|okay|yes|yeah|oh|ah|alright|great|good|nice|super|thanks|thank\s+you|please|now|sare|haan|accha|సరే|అవును|हाँ|हां|अच्छा)\s+)+(?=\S)", "", part.strip(), flags=re.I)
    return re.sub(r"(?<=\S)(?:\s+(?:kocherla|ok|okay|thanks|thank\s+you|please|now|sir))+$", "", part, flags=re.I)


def stop_without_name(text: str) -> bool:
    """Is this enough to stop the ringing without "Hey Kocherla" first? Only when the ringing or the phone is named:
    the microphone hears everything that is said in the room."""
    t = unicodedata.normalize("NFC", text).strip()
    return any(rx.match(t) for rx in STOP_RINGING) or (rung_intent(t) is not None and bool(
        re.search(r"\bphone\b|\bmobile\b|\bfound\b|ఫోన్|మొబైల్|దొరికింది|dorikind|फ़ोन|फोन|मोबाइल|मिल\s+गया|mil\s+gaya", t, re.I)))

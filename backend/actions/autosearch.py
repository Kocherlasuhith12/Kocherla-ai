"""When to search the web without being asked (only while web search and auto search are on).

Only questions that clearly need current facts are searched: rates, prices, statistics, results,
"latest", "current", "who won" and the like, in English, Telugu, Hindi and romanised forms.
Questions about the user or their own things ("my", "naa", "mera", notes, contacts...) never are,
because the search words leave the device. Nor are questions to the assistant itself ("how are
you today?"). Everything else stays with the local model.

This runs after the command rules found nothing, so it never changes what a command does.
"""
from __future__ import annotations

import re

_IND = "\u0900-\u097F\u0C00-\u0C7F"


def _w(*words: str) -> str:
    """Whole Telugu / Devanagari words. ``\\b`` does not work there: vowel signs are not word characters."""
    return "(?:" + "|".join(rf"(?<![{_IND}]){x}(?![{_IND}])" for x in words) + ")"


def _stem(*stems: str) -> str:
    """Telugu / Devanagari word starts (any ending)."""
    return "(?:" + "|".join(rf"(?<![{_IND}]){x}" for x in stems) + ")"


_EN_Q = (r"^(?:hey kocherla\s*,?\s*)?(?:what|what's|whats|how|who|whom|which|when|where|is|are|was|were|did|does|"
         r"do|tell me|give me|show me|can you tell me)\b")
_IN_Q = (_w("ఎంత", "ఎన్ని", "ఎవరు", "ఏమిటి", "ఏంటి", "ఎప్పుడు", "ఎక్కడ", "ఏది", "చెప్పు", "చెప్పండి",
            "कितना", "कितने", "कितनी", "कौन", "क्या", "कब", "कहाँ", "कहां", "बताओ", "बताइए", "बताइये")
         + r"|\b(?:entha|enta|enni|evaru|emiti|enti|eppudu|ekkada|cheppu|cheppandi|"
           r"kitna|kitne|kitni|kaun|kya|kab|kahan|batao|bataiye)\b")

# "today" alone is not enough ("how are you today?"); it has to come with a topic like these.
_EN_TOPIC = (r"\b(?:rates?|prices?|cost|costs|population|gdp|inflation|statistics|stats|percentage|ranking|rank|"
             r"scores?|results?|winners?|won|wins|election|elections|latest|current|currently|recent|recently|"
             r"this (?:year|week|month)|right now|stock|shares?|exchange rate|"
             r"gold|petrol|diesel|release date|released|box office|collection|budget|salary|ipl|match|"
             r"live in|lives in|prime minister|chief minister|president|ceo|governor|captain|20[2-3]\d)\b")
_IN_TOPIC = (_w("ధర", "ధరలు", "రేటు", "రేట్", "జనాభా", "ప్రస్తుత", "ప్రస్తుతం", "తాజా",
                "कीमत", "दाम", "दर", "रेट", "जनसंख्या", "आबादी", "ताज़ा", "ताजा", "मौजूदा", "वर्तमान",
                "जीता", "जीती", "नतीजे", "परिणाम", "स्कोर", "चुनाव", "प्रधानमंत्री", "मुख्यमंत्री")
             + "|" + _stem("గెలిచ", "ఫలితా", "స్కోర్", "ఎన్నికల", "ముఖ్యమంత్రి", "ప్రధానమంత్రి")
             + r"|\b(?:dhara|janabha|prastutham|thaja|gelich\w*|keemat|kimat|daam|jansankhya|aabadi|taaza|jeeta|"
               r"chunav|rate|price|score|result\w*|election\w*)\b")

# "I need to see the crime rate of India": a request for facts, worded as a statement.
_WANT_RE = (r"^(?:hey kocherla\s*,?\s*)?(?:please\s+)?(?:i\s+(?:need|want|would like|wanna)(?:\s+to)?\s+"
            r"(?:see|know|find|find out|check|get|look up)|i'?d like to (?:see|know|find out)|"
            r"let me (?:see|know)|i (?:wonder|wanna know))\b")
_WANT = re.compile(_WANT_RE, re.I)

# The user's own things: never sent to a search service.
_PERSONAL = re.compile(
    r"\b(?:i|me|my|mine|myself|we|our|naa|naaku|nenu|maa|mera|meri|mere|mujhe|hamara|hamari)\b|"
    + _w("నా", "నాకు", "నేను", "మా", "మాకు", "మేము", "मेरा", "मेरी", "मेरे", "मुझे", "मैं", "हम", "हमारा", "हमारी")
    + r"|\b(?:notes?|reminders?|alarms?|contacts?|memor(?:y|ies)|tasks?|playlists?|password|otp|account|bank|"
      r"doctor|wife|husband|mom|mother|dad|father|amma|nanna|friend|friends)\b", re.I)
# Questions to the assistant itself stay with the local model.
_ABOUT_YOU = re.compile(r"\b(?:you|your|yours|yourself|nuvvu|neeku|nee|meeru|tum|tumhe|tumhara|aap|aapko|aapka)\b|"
                        + _w("నువ్వు", "నీకు", "నీ", "మీరు", "तुम", "तुम्हें", "तुम्हारा", "आप", "आपको", "आपका"), re.I)
# Request wrappers are not about the user: "tell me the gold rate", "मुझे बताओ ...", "naaku cheppu ..."
_ASK = re.compile(r"\b(?:can|could|would|will)\s+you\s+(?:please\s+)?(?:tell|show|give|find)\s+me\b|\bdo you know\b|"
                  r"\b(?:please\s+)?(?:tell|show|give)\s+me\b|\bnaaku\s+cheppu\b|\bmujhe\s+batao\b|"
                  + _WANT_RE + "|"
                  + _w("నాకు చెప్పు", "నాకు చెప్పండి", "मुझे बताओ", "मुझे बताइए", "मुझे बताइये"), re.I)
# Answered on the device or by another feature: time, date, weather, news, maths.
_LOCAL = re.compile(r"\b(?:time|date|day is it|weather|temperature|rain|raining|forecast|news|headlines|calculate|"
                    r"plus|minus|times|divided|square root)\b|"
                    + _w("సమయం", "టైం", "టైమ్", "వాతావరణం", "వార్తలు", "समय", "मौसम", "ख़बर", "खबर", "ख़बरें", "खबरें"), re.I)


# What is different tomorrow, or after the next election: the AI on this computer learned it long ago, if at all.
_CHANGES = re.compile(
    r"\b(?:rates?|prices?|costs?|scores?|results?|winners?|won|wins|elections?|latest|current|currently|recent|recently|today|tonight|tomorrow|now|news|headlines|"
    r"weather|forecast|this (?:year|week|month|season)|stock|shares?|bitcoin|gold|silver|petrol|diesel|release date|released|box office|ipl|match|schedule|"
    r"prime minister|chief minister|home minister|cm|pm|president|ceo|governor|mayor|captain|richest|20[2-9]\d|keemat|kimat|daam|dhara|khabar\w*|vaarthalu|varthalu)\b|"
    + _w("ధర", "ధరలు", "రేటు", "రేట్", "ప్రస్తుత", "ప్రస్తుతం", "తాజా", "వార్తలు", "వాతావరణం", "ఈరోజు", "कीमत", "दाम", "दर", "रेट", "ताज़ा", "ताजा", "मौजूदा", "वर्तमान", "आज",
         "जीता", "जीती", "नतीजे", "परिणाम", "स्कोर", "चुनाव", "प्रधानमंत्री", "मुख्यमंत्री", "राष्ट्रपति", "खबर", "खबरें", "मौसम")
    + "|" + _stem("గెలిచ", "ఫలితా", "స్కోర్", "ఎన్నికల", "ముఖ్యమంత్రి", "ప్రధానమంత్రి", "రాష్ట్రపతి"), re.I)


def changes_often(text: str) -> bool:
    """A price, a score, the news, who holds an office: without the web it is not guessed."""
    return bool(_CHANGES.search(text))


def auto_search_query(text: str) -> str | None:
    """The search words for a question that needs current facts, or None."""
    t = text.strip()
    if not t or len(t) > 200 or len(t.split()) < 3:
        return None
    core = _ASK.sub(" ", t)
    if _PERSONAL.search(core) or _ABOUT_YOU.search(core) or _LOCAL.search(t):
        return None
    question = re.search(_EN_Q, t, re.I) or t.endswith("?") or re.search(_IN_Q, t, re.I) or _WANT.search(t)
    if not question or not (re.search(_EN_TOPIC, t, re.I) or re.search(_IN_TOPIC, t, re.I)):
        return None
    return _clean(t)


def _clean(t: str) -> str | None:
    q = re.sub(r"^(?:hey kocherla\s*,?\s*)", "", t.strip(), flags=re.I)
    q = _WANT.sub("", q).strip(" ?.!।,")
    return q or None


# "Help from Google", "google it", "search it online", "గూగుల్ లో వెతుకు", "गूगल पर देखो": the user asks
# for the question they just asked to be searched. The whole utterance must be only that;
# "search google for X" is a search command and never gets here.
_FOLLOWUP = re.compile(
    r"^(?:hey kocherla\s*,?\s*)?(?:please\s+|ok\s+|okay\s+|then\s+|so\s+)*(?:"
    r"(?:take |get |use )?help (?:from|of|with) google|ask google|use google|try google|check google|"
    r"google (?:it|that|this)|"
    r"(?:search|check|look|find)(?: (?:it|that|this))?(?: up)? (?:on|in|with|using|from|via) "
    r"(?:google|the internet|internet|the web|web|online)|"
    r"(?:search|look) (?:it|that|this) (?:up|online)|look it up|search online|search the (?:web|internet)|"
    r"google lo (?:vetuku|chudu|search cheyyi|chuudu)|google pe (?:dekho|search karo|khojo)|google par (?:dekho|khojo)"
    r")(?: please)?$"
    r"|^(?:గూగుల్|గూగుల్‌)\s*(?:లో|ద్వారా)?\s*(?:వెతుకు|వెతకండి|చూడు|చూడండి|సెర్చ్ చేయి|సెర్చ్ చెయ్యి)$"
    r"|^(?:गूगल|गुगल)\s*(?:पर|पे|में|से)?\s*(?:देखो|देखिए|खोजो|खोजिए|सर्च करो|सर्च कीजिए)$",
    re.I)


def is_search_followup(text: str) -> bool:
    return bool(_FOLLOWUP.search(text.strip().strip(" ?.!।,")))


def followup_query(previous_user_text: str) -> str | None:
    """Search words for the question asked just before "help from Google". The user asked for
    the search, so no topic is needed; the question's own words are sent as asked."""
    t = (previous_user_text or "").strip()
    if not t or len(t) > 200 or is_search_followup(t):
        return None
    return _clean(_ASK.sub(" ", t))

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
                  + _w("నాకు చెప్పు", "నాకు చెప్పండి", "मुझे बताओ", "मुझे बताइए", "मुझे बताइये"), re.I)
# Answered on the device or by another feature: time, date, weather, news, maths.
_LOCAL = re.compile(r"\b(?:time|date|day is it|weather|temperature|rain|raining|forecast|news|headlines|calculate|"
                    r"plus|minus|times|divided|square root)\b|"
                    + _w("సమయం", "టైం", "టైమ్", "వాతావరణం", "వార్తలు", "समय", "मौसम", "ख़बर", "खबर", "ख़बरें", "खबरें"), re.I)


def auto_search_query(text: str) -> str | None:
    """The search words for a question that needs current facts, or None."""
    t = text.strip()
    if not t or len(t) > 200 or len(t.split()) < 3:
        return None
    core = _ASK.sub(" ", t)
    if _PERSONAL.search(core) or _ABOUT_YOU.search(core) or _LOCAL.search(t):
        return None
    question = re.search(_EN_Q, t, re.I) or t.endswith("?") or re.search(_IN_Q, t, re.I)
    if not question or not (re.search(_EN_TOPIC, t, re.I) or re.search(_IN_TOPIC, t, re.I)):
        return None
    q = re.sub(r"^(?:hey kocherla\s*,?\s*)", "", t, flags=re.I).strip(" ?.!।")
    return q or None

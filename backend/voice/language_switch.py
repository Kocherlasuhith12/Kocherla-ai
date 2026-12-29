"""A spoken request to change the conversation's language for good: "speak in English",
"English only", "ఇంగ్లీష్ లో మాట్లాడు", "हिंदी में बोलो", "auto language".

Whisper writes the language names in whatever script it is decoding: in a Hindi conversation,
"speak in English" arrives as "स्पीक इन इंग्लिश" (seen 2026-12-29), so every name is matched in
Latin, Devanagari and Telugu script. The first language named wins, unless a "not" word comes
right before it ("English language, not Hindi, Telugu" -> English).

Only short utterances about language itself count: every word must be a language name, a "not"
word, or a word like speak / talk / language / only / in / lo / में, except for one unknown word
(Whisper heard "not" as "नॉर्थ"). So "play Telugu songs", "talk about Hindi movies" or "explain
photosynthesis in Hindi" are requests, not a switch; detect.explicit_language_request already
answers the last one in Hindi for that one reply.
"""
from __future__ import annotations

import re

NAMES = {
    "en": r"english|inglish|engilish|इंग्लिश|इंगलिश|इंग्लीश|अंग्रेज़ी|अंग्रेजी|ఇంగ్లీష్|ఇంగ్లిష్|ఇంగ్లీషు|ఆంగ్లం|ఆంగ్లము",
    "te": r"telugu|telgu|तेलुगु|तेलगू|तेलुगू|తెలుగు|తెలుగులో",
    "hi": r"hindi|हिंदी|हिन्दी|హిందీ|హింది",
}
AUTO = re.compile(r"\b(auto(matic)?|any|all)\s+languages?\b|\bdetect\s+(the\s+)?language\b", re.I)
NOT = re.compile(r"^(not|no|don'?t|dont|never|nahi|nahin|nai|vaddu|kaadu|kadu|नहीं|नही|नॉट|मत|వద్దు|కాదు|నాట్|నో)$", re.I)
# Negations that follow the name they negate (Hindi, Telugu): "Hindi nahi", "హిందీ వద్దు".
NOT_AFTER = re.compile(r"^(nahi|nahin|nai|vaddu|kaadu|kadu|नहीं|नही|मत|వద్దు|కాదు)$", re.I)
SKIP = re.compile(r"translat|meaning|mean in|अनुवाद|मतलब|అనువాద|అర్థం", re.I)
CUE = re.compile(r"^(speak|talk|reply|answer|respond|language|languages|switch|change|use|only|just|"
                 r"matladu|matladandi|maatladu|maatladandi|cheppu|cheppandi|bolo|boliye|bolna|baat|karo|"
                 r"बोलो|बोलिए|बोलें|बात|करो|कीजिए|भाषा|स्पीक|टॉक|लैंग्वेज|ओनली|सिर्फ|सिर्फ़|केवल|"
                 r"మాట్లాడు|మాట్లాడండి|మాట్లాడు|భాష|లాంగ్వేజ్|స్పీక్|టాక్|ఓన్లీ|మాత్రమే|చెప్పు|చెప్పండి)$", re.I)
FILLER = re.compile(r"^(in|into|to|please|lo|loo|me|mein|mai|now|from|ok|okay|hey|kocherla|the|a|"
                    r"इन|में|मे|प्लीज़|प्लीज|अब|से|ఇన్|లో|ఇక|ప్లీజ్|ఇప్పుడు|నుండి)$", re.I)
_NAME = re.compile("|".join(f"(?P<{k}>{v})" for k, v in NAMES.items()), re.I)
_TOKEN = re.compile(r"[^\s,.!?;:।]+")

MAX_WORDS = 9


def language_command(text: str) -> str | None:
    """"en" / "te" / "hi" to switch to, "auto" to stop forcing one, or None (not a request)."""
    words = _TOKEN.findall(text)
    if not words or len(words) > MAX_WORDS or SKIP.search(text):
        return None
    if AUTO.search(text):
        return "auto"
    unknown = [w for w in words if not (_NAME.search(w) or CUE.match(w) or FILLER.match(w) or NOT.match(w))]
    if len(unknown) > 1 or (unknown and not any(CUE.match(w) for w in words)):
        return None
    for i, w in enumerate(words):
        m = _NAME.search(w)
        if not m:
            continue
        # "not" applies to the next language named: walk back over "talk", "in" and the like,
        # stopping at the previous language name ("not Hindi, English" -> English).
        negated = False
        for j in range(i - 1, -1, -1):
            p = words[j]
            if NOT.match(p):
                # right after a name, the "not" is that name's ("Hindi nahi English")
                negated = not (j > 0 and _NAME.search(words[j - 1]) and NOT_AFTER.match(p))
                break
            if _NAME.search(p) or not (CUE.match(p) or FILLER.match(p)):
                break
        # Hindi and Telugu also put it after the name: "Hindi nahi", "హిందీ వద్దు".
        if negated or (i + 1 < len(words) and NOT_AFTER.match(words[i + 1])):
            continue
        return m.lastgroup
    return None

"""Spoken commands for KOCHERLA itself: "close KOCHERLA", "shut down KOCHERLA", "కోచెర్ల ఆపు",
"कोचरला बंद करो".

The name (or "the app" / "yourself") is required: "shut down" alone is the computer's power
action (actions/system.py), which asks for confirmation, and it must never quit KOCHERLA instead.

And "take rest", "you can sleep", "sleep mode activate": KOCHERLA stops listening until it is called by
name again. The computer's own sleep is meant only when the computer is named ("put my laptop to sleep").
"""
from __future__ import annotations

import re

# Whisper spells the name many ways: Kocherla, Kocharla, Kotcherla, Kochrela...
NAME_EN = r"(k[oa]t?ch?[ae]?r?e?la(\s+ai)?|the\s+app|the\s+assistant|yourself)"
QUIT = [
    re.compile(rf"^(please\s+|ok\s+|okay\s+)?(close|quit|exit|shut\s*down|turn\s+off|switch\s+off)\s+{NAME_EN}"
               r"(\s+(now|please))?[.!]*$", re.I),
    re.compile(r"(కోచెర్ల|కోచర్ల|కొచ్చెర్ల|కోచెర్లా)\s*(ను|ని)?\s*(క్లోజ్\s*చెయ్యి|క్లోజ్\s*చేయి|క్లోజ్|ఆపు|ఆపేయి|మూసేయి|మూసివేయి|బంద్\s*చెయ్యి)"),
    re.compile(r"(कोचरला|कोचेरला|कोचर्ला)\s*(को)?\s*(बंद\s*(करो|कर\s*दो|कीजिए|करें)|क्लोज़\s*करो|क्लोज\s*करो)"),
]


def quit_command(text: str) -> bool:
    t = text.strip()
    return any(rx.search(t) for rx in QUIT)


# Said around it: "Okay, now you can rest, Kocherla." (a comma or full stop may stand anywhere). After "hey"
# any name will do: Whisper wrote "Hey Kachua, take rest" for a clear "Hey Kocherla" (2027-01-01).
_BEFORE = (rf"(?:(?:hey|hi|hello)\s+\w+\s+)?(?:(?:ok|okay|alright|all right|right|fine|good|now|so|then|and|well|hey|please|just|thanks|thank you(?: so much)?|"
           rf"that'?s (?:all|it|enough)(?: for (?:now|today))?|i think|{NAME_EN})\s+)*")
_AFTER = (rf"(?:\s+(?:ok|okay|now|then|please|for (?:now|today|a while|some ?time)|a (?:bit|little|while)|well|thanks|thank you|"
          rf"bye|{NAME_EN}))*")
_YOU = r"(?:you\s+(?:can|may|could|should|must|have to|need to)\s+(?:now\s+|just\s+|also\s+)?)?"
_REST_MODE = r"(?:the\s+|your\s+)?(?:sleep|sleeping|rest|resting)\s*mode"
REST = [
    re.compile(rf"^{_BEFORE}{_YOU}(?:go\s+(?:and\s+)?)?(?:(?:take|have|get)\s+(?:a\s+|some\s+|the\s+|your\s+|little\s+)*"
               rf"(?:rest|nap|break|sleep)|rest|sleep|to\s+(?:sleep|rest|bed)|relax){_AFTER}$", re.I),
    re.compile(rf"^{_BEFORE}{_YOU}(?:(?:activate|start|enable|turn on|switch on|enter|go (?:to|into|in to|in)|switch to)\s+)?{_REST_MODE}"
               rf"(?:\s+(?:on|activate|activated|activation|active|start|enable|enabled))?{_AFTER}$", re.I),
    re.compile(rf"^{_BEFORE}{_YOU}stop\s+listening(?:\s+to\s+(?:me|us))?{_AFTER}$", re.I),
    re.compile(r"^(?:(?:సరే|ఓకే|ఇక|ఇంక|ఇప్పుడు|నువ్వు|మీరు|కొంచెం|కాసేపు)\s+)*(?:(?:టేక్\s+)?రెస్ట్(?:\s+(?:తీసుకో|తీసుకోండి))?|విశ్రాంతి\s+(?:తీసుకో|తీసుకోండి)|"
               r"పడుకో|పడుకోండి|నిద్రపో|నిద్రపోండి|స్లీప్\s*మోడ్(?:\s+(?:ఆన్|యాక్టివేట్))?(?:\s+(?:చెయ్యి|చేయి|చేయండి))?)$"),
    re.compile(r"^(?:(?:ठीक है|ओके|अब|तुम|आप|थोड़ा|थोड़ी देर)\s+)*(?:टेक\s+रेस्ट|(?:आराम|रेस्ट)\s+(?:करो|कर लो|करिए|कीजिए|लो|ले लो)|"
               r"सो\s+(?:जाओ|जाइए|जा)|स्लीप\s*मोड(?:\s+(?:ऑन|एक्टिवेट))?(?:\s+(?:करो|कर दो))?)$"),
]


def rest_command(text: str) -> bool:
    t = re.sub(r"\s+", " ", re.sub(r"[.,!?;:।…\"“”-]+", " ", text.replace("’", "'"))).strip()
    return bool(t) and len(t) <= 90 and any(rx.search(t) for rx in REST)

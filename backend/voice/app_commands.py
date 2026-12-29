"""Spoken commands for KOCHERLA itself: "close KOCHERLA", "shut down KOCHERLA", "కోచెర్ల ఆపు",
"कोचरला बंद करो".

The name (or "the app" / "yourself") is required: "shut down" alone is the computer's power
action (actions/system.py), which asks for confirmation, and it must never quit KOCHERLA instead.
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

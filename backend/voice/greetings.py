"""Greetings spoken after the wake intro ("Hey Kocherla" alone): one at random, in the
conversation's language, sometimes matched to the time of day, never the same twice in a row.

These are fixed phrases (like templates.py), not generated answers: they only invite a request.
Hindi lines avoid gendered verb forms (करूँ, not करता/करती हूँ), so they suit both voices.
"""
from __future__ import annotations

import random
from datetime import datetime

GENERAL = {
    "en": [
        "How may I assist you?",
        "How can I help you today?",
        "What can I do for you?",
        "I'm listening. What do you need?",
        "Yes? How can I help?",
        "Ready when you are. What's on your mind?",
        "Hi! What would you like me to do?",
        "At your service. What can I do?",
        "Go ahead, I'm all ears.",
        "Hello! What shall we do?",
        "What can I help you with?",
        "Tell me what you need.",
        "I'm here. How can I help?",
        "Hey there! What's up?",
        "What would you like to do?",
        "Need a hand? Just ask.",
    ],
    "te": [
        "నమస్కారం! నేను మీకు ఎలా సహాయం చేయగలను?",
        "చెప్పండి, ఏం చేయమంటారు?",
        "హాయ్! ఈరోజు మీకు ఏం కావాలి?",
        "నేను సిద్ధంగా ఉన్నాను. ఏం చేద్దాం?",
        "మీ కోసం ఏం చేయగలను?",
        "చెప్పండి, వింటున్నాను.",
        "ఏం సహాయం కావాలో చెప్పండి.",
        "హలో! మీకు ఏ విధంగా సహాయపడగలను?",
        "చెప్పండి, మీ కోసం ఏం చేయాలి?",
        "నేను ఇక్కడే ఉన్నాను. ఏం కావాలి?",
        "అడగండి, చేసి పెడతాను.",
        "ఏం పని ఉంది చెప్పండి?",
    ],
    "hi": [
        "नमस्ते! मैं आपकी क्या मदद करूँ?",
        "जी, बताइए, क्या करना है?",
        "नमस्ते! आज आपके लिए क्या करूँ?",
        "मैं तैयार हूँ। बताइए, क्या करें?",
        "कहिए, आपकी क्या सेवा करूँ?",
        "हाँ जी, क्या मदद चाहिए?",
        "जी, बोलिए।",
        "बताइए, आपके लिए क्या कर सकते हैं?",
        "हैलो! क्या करना है?",
        "मैं यहीं हूँ। बताइए, क्या चाहिए?",
        "आदेश कीजिए, क्या करूँ?",
        "बताइए, आज क्या काम है?",
    ],
}

# Hour ranges: morning 5-11, afternoon 12-16, evening 17-21, night 22-4.
BY_TIME = {
    "morning": {
        "en": ["Good morning! How can I help you today?", "Morning! What's first on the list?",
               "Good morning! What can I do for you?"],
        "te": ["శుభోదయం! ఈరోజు మీకు ఎలా సహాయం చేయగలను?", "శుభోదయం! ముందుగా ఏం చేద్దాం?"],
        "hi": ["सुप्रभात! आज मैं आपकी क्या मदद करूँ?", "सुप्रभात! बताइए, पहले क्या करें?"],
    },
    "afternoon": {
        "en": ["Good afternoon! How may I assist you?", "Good afternoon! What do you need?"],
        "te": ["నమస్కారం! ఈ మధ్యాహ్నం మీకు ఏం కావాలి?"],
        "hi": ["नमस्ते! इस दोपहर आपके लिए क्या करूँ?"],
    },
    "evening": {
        "en": ["Good evening! How can I help?", "Good evening! What can I do for you?"],
        "te": ["శుభ సాయంత్రం! ఏం చేయమంటారు?", "శుభ సాయంత్రం! మీకు ఎలా సహాయం చేయగలను?"],
        "hi": ["शुभ संध्या! बताइए, क्या करना है?", "शुभ संध्या! मैं आपकी क्या मदद करूँ?"],
    },
    "night": {
        "en": ["Working late? How can I help?", "Still up? What do you need?"],
        "te": ["ఇంత రాత్రి కూడా నేను సిద్ధమే. ఏం కావాలి?"],
        "hi": ["इतनी रात को भी मैं हाज़िर हूँ। क्या चाहिए?"],
    },
}

# The first line of the daily briefing ("good morning" / "good afternoon" / "good evening" routine):
# it follows the clock, not the words the user said ("good morning" at 8 pm is answered "Good evening!").
BRIEFING_OPENER = {
    "morning": {"en": "Good morning!", "te": "శుభోదయం!", "hi": "सुप्रभात!"},
    "afternoon": {"en": "Good afternoon!", "te": "శుభ మధ్యాహ్నం!", "hi": "शुभ दोपहर!"},
    "evening": {"en": "Good evening!", "te": "శుభ సాయంత్రం!", "hi": "शुभ संध्या!"},
    "night": {"en": "Hello! It's late, so here's a quick update.", "te": "నమస్కారం! రాత్రి అయింది, ఇదిగో మీ అప్‌డేట్.",
              "hi": "नमस्ते! रात हो गई है, यह रहा आपका अपडेट।"},
}


def briefing_opener(now: datetime | None = None) -> dict[str, str]:
    return BRIEFING_OPENER[part_of_day((now or datetime.now()).hour)]


_last: dict[str, str] = {}


def part_of_day(hour: int) -> str:
    if 5 <= hour < 12:
        return "morning"
    if 12 <= hour < 17:
        return "afternoon"
    if 17 <= hour < 22:
        return "evening"
    return "night"


def greeting(lang: str, now: datetime | None = None, rng: random.Random | None = None) -> str:
    """A greeting in lang (English if unknown). About one in three matches the time of day."""
    rng = rng or random
    lang = lang if lang in GENERAL else "en"
    timed = BY_TIME[part_of_day((now or datetime.now()).hour)].get(lang, [])
    pool = timed if timed and rng.random() < 1 / 3 else GENERAL[lang]
    choices = [g for g in pool if g != _last.get(lang)] or pool
    pick = rng.choice(choices)
    _last[lang] = pick
    return pick

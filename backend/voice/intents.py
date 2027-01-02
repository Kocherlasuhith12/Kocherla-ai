"""Deterministic multilingual command intents for the voice assistant.

Small CPU models (gemma3:4b) have no reliable tool calling, and a mis-fired
tool is worse than a missed one. Commands are therefore matched with explicit
patterns in English, Telugu and Hindi (native script and romanised). Anything
not matched goes to the LLM as normal conversation.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

YES = re.compile(r"^\s*(yes|yeah|yep|sure|ok(ay)?|confirm|go ahead|do it|avunu|aunu|haa|sare|sari|"
                 r"cheyyi|haan|ha|ji haan|theek hai|thik hai|kar do|అవును|సరే|చేయి|హా|हाँ|हां|ठीक है|कर दो)[\s.!]*$", re.I)
NO = re.compile(r"^\s*(no|nope|cancel|stop|don'?t|vaddu|ledu|kaadu|nahi|nahin|mat karo|rehne do|వద్దు|లేదు|"
                r"नहीं|मत करो|रहने दो)[\s.!]*$", re.I)

STOP = re.compile(r"^\s*(stop|be quiet|quiet|shut up|aagu|aapu|aapey|chup|ruko|bas|ఆగు|ఆపు|रुको|बस|चुप)[\s.!]*$", re.I)

TIME = re.compile(r"\b(what(?:'s| is) the time|current time|time (?:enta|entha|ento|enthaindi|entayindi)|"
                  r"samay kya|kitne baje|what time is it|time kya (?:hai|hua|ho gaya)|today'?s date|"
                  r"what(?:'s| is) the date|date enti|aaj ki tareekh)\b|"
                  # Telugu: టైం / టైమ్ / టైము / సమయం + ఎంత (అయింది/ఐంది) ; ఎన్ని గంటలు
                  r"(?:టైం|టైమ్|టైము|టైమ|సమయం)\s*(?:ఇప్పుడు\s*)?ఎంత|ఎన్ని\s*గంటలు|ఈ\s*రోజు\s*తేదీ|"
                  # Hindi: समय / टाइम + क्या / कितना ; कितने बजे
                  r"(?:समय|टाइम|टाईम)\s*(?:क्या|कितना)|कितने\s*बजे|आज\s*की\s*तारीख", re.I)

WEATHER = re.compile(r"\b(weather|wether|forecast|mausam|mosam|vatavaranam|vathavaranam|will it rain|"
                     r"is it raining|varsham (?:padutunda|vastunda|padutundi|vastundi)|baarish hogi|barish hogi)\b|"
                     r"వాతావరణం|వెదర్|వర్షం\s*(?:పడుతుందా|వస్తుందా|పడుతుంది|వస్తుంది)|"
                     r"मौसम|वेदर|बारिश\s*(?:होगी|हो रही)", re.I)
# "write a python weather app" is a coding request, not a weather lookup
NOT_WEATHER = re.compile(r"\b(app|application|code|python|java|api|program|script|function|project|website|"
                         r"html|build|develop|essay|poem|story|meaning|mean)\b", re.I)

APP_NAMES = {
    "notepad": ["notepad", "నోట్‌ప్యాడ్", "నోట్ప్యాడ్", "नोटपैड"],
    "calculator": ["calculator", "calc", "కాలిక్యులేటర్", "कैलकुलेटर"],
    "paint": ["paint", "पेंट"],
    "explorer": ["file explorer", "explorer", "files"],
    "settings": ["settings", "సెట్టింగ్స్", "सेटिंग्स"],
    "task_manager": ["task manager"],
}
OPEN_VERB = re.compile(r"\b(open|launch|start|kholo|khol do|chalu karo|open cheyyi|open chey|teruvu|tereu)\b|"
                       r"ఓపెన్|తెరువు|खोलो|खोल दो|चालू करो", re.I)

NOTE = re.compile(r"^(?:please\s+)?(?:take a note|make a note|note down|write down|create a note|note(?=[\s:,-]))\s*[:,-]?\s*(?P<body>.+)$", re.I)
REMEMBER = re.compile(r"^(?:please\s+)?(?:remember(?: that)?|don'?t forget(?: that)?|gurtupettuko|gurthupettuko|"
                      r"yaad rakhna|yaad rakho|గుర్తుపెట్టుకో|याद रखना|याद रखो)\s*[:,-]?\s*(?P<fact>.+)$", re.I)
REMEMBER_SUFFIX = re.compile(r"^(?P<fact>.+?)\s*(?:,\s*)?(?:gurtupettuko|gurthupettuko|yaad rakhna|yaad rakho|"
                             r"గుర్తుపెట్టుకో|याद रखना|याद रखो)[\s.!]*$", re.I)
REMIND = re.compile(r"remind me (?:in|after) (?P<n>\d+(?:\.\d+)?)\s*(?P<unit>min(?:ute)?s?|hours?|hrs?)\s*(?:to\s+)?(?P<text>.+)", re.I)
CALC = re.compile(r"^(?:what(?:'s| is)|calculate|compute|evaluate)\s+(?P<expr>[\d\s.+\-*/()x×÷^%]+)\??$", re.I)


@dataclass
class Intent:
    kind: str  # tool | remember | confirm | deny | stop | quiz | pronounce | ... (voice/session.py)
    tool: str | None = None
    args: dict = field(default_factory=dict)


def parse_intent(text: str) -> Intent | None:
    t = text.strip().rstrip("?.!। ").strip()
    if not t:
        return None
    if STOP.match(t):
        return Intent("stop")
    if YES.match(t):
        return Intent("confirm")
    if NO.match(t):
        return Intent("deny")
    from ..actions.shopping import shop_intent
    from ..checkup import check_intent
    from ..expenses import expense_intent
    from ..monitoring.alerts import alert_intent
    from ..network import network_intent
    from ..phone.intents import phone_intent
    from ..sounds.tools import sound_intent
    from ..web import web_intent

    # "spent 300 on Swiggy", "how much did I spend this week": before the store's own commands
    if it := expense_intent(text) or alert_intent(text) or sound_intent(text) or network_intent(text) or check_intent(text):
        return it
    # "summarise https://...", "read the link I copied", "what does this article say about the price?"
    if it := web_intent(text):
        return it
    # "order biryani on swiggy": a store's search, before "search X" becomes a web search
    if not t.lower().startswith("type ") and (it := shop_intent(text)):
        return it
    # the paired Android phone: every such command names the phone, so it is checked before the PC's
    # own commands ("lock my phone" is not "lock my PC"); text to type is left to desktop control
    if not t.lower().startswith("type ") and (it := phone_intent(text)):
        return it
    from ..actions.desktop_intents import desktop_intent

    # desktop control: first, because text to type can hold any words ("type remind me at 5")
    if it := desktop_intent(text):
        return it
    from ..actions.email_draft import email_intent

    # "send an email to my boss saying ...": the local model drafts it (voice/session.py)
    if e := email_intent(text):
        return Intent("tool", "email_draft", e)
    if m := REMEMBER.match(t):
        return Intent("remember", args={"fact": m.group("fact").strip()})
    if m := REMEMBER_SUFFIX.match(t):
        return Intent("remember", args={"fact": m.group("fact").strip()})
    from ..actions.notes_reminders import list_intent, note_intent, reminder_intent

    # English, Telugu and Hindi: "remind me to X in 5 minutes", "naaku 5 nimishalalo gurthu cheyyi",
    # "10 minute baad yaad dilana", "ek note likho: ...", "what are my reminders"
    if it := reminder_intent(t) or note_intent(t) or list_intent(t):
        return it
    if m := REMIND.search(t):
        n = float(m.group("n"))
        minutes = n * 60 if m.group("unit").lower().startswith(("hour", "hr")) else n
        return Intent("tool", "set_reminder", {"text": m.group("text").strip(), "minutes": minutes})
    if m := NOTE.match(t):
        body = m.group("body").strip()
        return Intent("tool", "create_note", {"title": body[:60], "body": body})
    from ..actions.commands import _app_in, gmail_intent, whatsapp_intent  # one app vocabulary for open and close

    # a WhatsApp message can contain any words ("... is the shop open?", "what time is it"): first
    if it := whatsapp_intent(text):
        return it
    from ..dictionary import word_intent
    from ..learning import learning_intent

    # "word of the day", "quiz me", "how do I say entrepreneur?"
    if not t.lower().startswith("type ") and (it := learning_intent(t)):
        return it
    # "what does serendipity mean", "spell necessary", "synonyms for happy": the offline English dictionary
    if not t.lower().startswith("type ") and (it := word_intent(t)):
        return it
    if m := CALC.match(t):
        expr = m.group("expr").replace("x", "*")
        if re.search(r"\d\s*[-+*/×÷^%]\s*\d", expr):
            return Intent("tool", "calculate", {"expression": expr.strip()})
    if TIME.search(t):
        return Intent("tool", "get_time")
    if WEATHER.search(t) and not NOT_WEATHER.search(t):
        from ..tools.weather import TOMORROW, extract_city

        return Intent("tool", "get_weather", {"city": extract_city(t),
                                              "day": "tomorrow" if TOMORROW.search(t) else "today"})
    if it := gmail_intent(t):  # before apps: "open gmail in chrome" opens Gmail, not just Chrome
        return it
    if OPEN_VERB.search(t):
        app = _app_in(t)
        if app:
            return Intent("tool", "open_app", {"app": app})
    return None

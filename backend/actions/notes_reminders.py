"""Voice commands for reminders and notes in English, Telugu and Hindi (script and romanised).

    "remind me to call amma in 10 minutes"      "naaku 5 nimishalalo gurthu cheyyi"
    "అమ్మకి ఫోన్ చేయాలని 10 నిమిషాల్లో గుర్తు చేయి"   "10 minute baad mujhe yaad dilana"
    "సాయంత్రం 6 గంటలకి మందులు అని గుర్తు చేయి"      "शाम छह बजे दवाई याद दिलाना"
    "ek note likho: doodh lana hai"             "నోట్ రాసుకో రేపు మీటింగ్ ఉంది"
    "what are my reminders" / "naa notes chupinchu" / "मेरे रिमाइंडर दिखाओ"

Like the other command rules, these are explicit: a request we cannot parse (no time, no note
text) falls through to the conversation model instead of guessing.
"""
from __future__ import annotations

import datetime as dt
import re

from ..voice.intents import Intent
from .commands import _NUM, _TENS, AM_W, PM_W, TASK_LIST_V, UNIT, _alarm_time, _unit_minutes, find_number

_W = r"[\w\u0C00-\u0C7F\u0900-\u097F']"  # a word character, Telugu and Devanagari signs included

# -- reminders -----------------------------------------------------------------------------
REMIND_V = (
    r"\bremind me\b|\bremind us\b|\bset (?:a |an )?reminder\b|\bcreate (?:a )?reminder\b|\badd (?:a )?reminder\b|"
    # romanised Telugu: gurthu / gurtu cheyyi
    r"\bgur+th?u\s*(?:cheyyi|chey|cheyi|cheyyu|cheyyandi|cheyandi|chestava|chesthava|cheyagalava|cheyyava)\b|"
    r"\bremind\s*(?:cheyyi|chey|cheyyandi)\b|\breminder\s*(?:pettu|set cheyyi|pettandi)\b|"
    # Telugu script
    r"గుర్తు\s*(?:చేయి|చెయ్యి|చెయ్|చేయండి|చేస్తావా|చేయగలవా|చెయ్యవా)|గుర్తుచేయి|"
    r"రిమైండ్\s*(?:చేయి|చెయ్యి)|రిమైండర్\s*(?:పెట్టు|సెట్\s*చేయి|పెట్టండి)|"
    # romanised Hindi: yaad dilana
    r"\byaad\s*(?:dilana|dilaana|dila dena|dilao|dila do|dilaiye|dila dijiye|dila dena|karwana|karana)\b|"
    r"\bremind\s*(?:karo|kar do|kar dena|karna|kariye)\b|\breminder\s*(?:lagao|laga do|set karo|set kar do)\b|"
    # Hindi script
    r"याद\s*(?:दिलाना|दिला देना|दिलाओ|दिला दो|दिलाइए|दिला दीजिए|करवाना|कराना)|"
    r"रिमाइंड\s*(?:करो|कर दो|कर देना|करना)|रिमाइंडर\s*(?:लगाओ|लगा दो|सेट करो|सेट कर दो)"
)
# words around the reminder text that are not part of it ("remind me TO ...", "... ANI gurthu cheyyi")
_EDGE = (r"please|plz|kocherla|hey|me|us|to|that|about|for|in|after|at|later|from now|ani|ane|naaku|naku|nannu|"
         r"nanu|mujhe|mujhko|humein|hume|ki|ke|ko|liye|ke liye|lo|tarvata|taruvata|tharvatha|baad|mein|oka|ek|"
         r"reminder|a|an|the|set|ga|gaa|chesi|"
         r"దయచేసి|నాకు|నన్ను|అని|అనే|లో|తర్వాత|తరువాత|కి|కు|ఒక|రిమైండర్|"
         r"मुझे|मुझको|हमें|को|के लिए|लिए|के|की|कि|बाद|में|एक|प्लीज़|प्लीज|ज़रा|रिमाइंडर")
_EDGE_HEAD = re.compile(rf"^(?:{_EDGE})(?!{_W})[\s,:\-]*", re.I)
_EDGE_TAIL = re.compile(rf"(?<!{_W})(?:{_EDGE})[\s,:\-.!?।]*$", re.I)
# the word after a duration: "5 minutes LATER", "5 nimishala TARVATA", "5 मिनट BAAD"
_AFTER = (rf"(?:\s*(?:later|from now|lo|tarvata|taruvata|tharvatha|baad|mein|me|తర్వాత|తరువాత|లో|बाद|में)"
          rf"(?!{_W}))*")
# a clock time: "at 6", "6 pm", "6:30 ki", "aaru gantalaki", "ఆరు గంటలకి", "छह बजे"
_NUMWORD = "|".join(sorted((re.escape(k) for k in _NUM if k not in ("a", "an", "do", "edu", "zero", "సున్నా")),
                           key=len, reverse=True))
_CLOCK_NUM = rf"(?:\d{{1,2}}(?:[:.]\d{{2}})?|(?:{_NUMWORD})(?!{_W}))"
CLOCK = re.compile(
    rf"(?:\bat\s+{_CLOCK_NUM}(?:\s*(?:am|pm|a\.m\.|p\.m\.|o'?clock))?|"
    rf"{_CLOCK_NUM}\s*(?:am|pm|a\.m\.|p\.m\.|o'?clock|baje|gantalaki|gantalaku|gantaki|gantaku|ki|ku)(?!\w)|"
    rf"{_CLOCK_NUM}\s*(?:గంటలకి|గంటలకు|గంటకి|గంటకు|కి|కు|बजे))", re.I)
_DAYPART = rf"(?:{AM_W}|{PM_W})"

_TE_HINT = re.compile(r"[\u0C00-\u0C7F]|\b(?:gur+th?u|naaku|naku|nannu|nimisha\w*|ganta\w*|tarvata|ani)\b", re.I)
_HI_HINT = re.compile(r"[\u0900-\u097F]|\b(?:yaad|mujhe|baad|ghante|ghanta|dilana|dila)\b", re.I)
DEFAULT_TEXT = {"en": "Reminder", "te": "మీరు అడిగిన రిమైండర్", "hi": "आपका रिमाइंडर"}


def _lang_of(t: str) -> str:
    return "te" if _TE_HINT.search(t) else "hi" if _HI_HINT.search(t) else "en"


def _amount_before(prefix: str) -> tuple[float, int] | None:
    """(number, where it starts) just before a unit word: '5 ', 'paanch ', 'ఇరవై ఐదు ', 'an '."""
    if m := re.search(r"(\d+(?:\.\d+)?)\s*$", prefix):
        return float(m.group(1)), m.start()
    words = list(re.finditer(rf"{_W}+", prefix))
    if not words or prefix[words[-1].end():].strip() or words[-1].group().lower() not in _NUM:
        return None
    last = words[-1]
    v, start = _NUM[last.group().lower()], last.start()
    if len(words) >= 2 and 0 < v < 10:
        prev = words[-2].group().lower()
        if prev in _NUM and _NUM[prev] in _TENS and not prefix[words[-2].end():last.start()].strip():
            v, start = v + _NUM[prev], words[-2].start()
    return float(v), start


def _duration(t: str) -> tuple[float, tuple[int, int]] | None:
    """(minutes, span) for 'in 5 minutes', '5 nimishalalo', 'ఒక గంట తర్వాత', 'aadha ghanta'."""
    from .commands import _HALF

    if m := _HALF.search(t):
        tail = re.match(_AFTER, t[m.end():], re.I)
        return 30.0, (m.start(), m.end() + tail.end())
    for m in re.finditer(UNIT, t, re.I):
        if m.start() and re.match(r"[A-Za-z]", t[m.start() - 1]):  # "min" inside "remind"
            continue
        word_rest = re.match(rf"{_W}*", t[m.end():]).group()
        whole = m.group() + word_rest
        if re.fullmatch(r"(?:ganta|gantala|gantalu)(?:ki|ku)|(?:గంట|గంటల)(?:కి|కు)", whole, re.I):
            continue  # "6 gantalaki" is a clock time, not six hours
        found = _amount_before(t[:m.start()])
        if found is None:
            continue
        n, start = found
        if before := re.search(r"\b(?:in|after|within)\s+$", t[:start], re.I):
            start = before.start()
        end = m.end() + len(word_rest)
        end += re.match(_AFTER, t[end:], re.I).end()
        return n * _unit_minutes(m.group("u")), (start, end)
    return None


def _clock(t: str) -> tuple[float, tuple[int, int]] | None:
    """(minutes until, span) for 'at 6 pm', 'సాయంత్రం 6 గంటలకి', 'शाम छह बजे'."""
    m = CLOCK.search(t)
    if not m:
        return None
    part = re.search(_DAYPART, t, re.I)
    at = _alarm_time(m.group() + (" " + part.group() if part else ""))
    if not at:
        return None
    h, mi = map(int, at.split(":"))
    now = dt.datetime.now()
    due = now.replace(hour=h, minute=mi, second=0, microsecond=0)
    if due <= now:
        due += dt.timedelta(days=1)
    start, end = m.span()
    if part and (part.end() <= start and not t[part.end():start].strip() or part.start() >= end
                 and not t[end:part.start()].strip()):
        start, end = min(start, part.start()), max(end, part.end())
    return max(1.0, round((due - now).total_seconds() / 60, 2)), (start, end)


def _clean(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip(" ,:-.!?।\"'“”")
    prev = None
    while prev != text:
        prev = text
        text = _EDGE_TAIL.sub("", _EDGE_HEAD.sub("", text)).strip(" ,:-.!?।\"'“”")
    return text


LONGEST_MIN = 366 * 24 * 60


def reminder_intent(text: str) -> Intent | None:
    t = text.strip().rstrip("?.!। ").strip()
    verb = re.search(REMIND_V, t, re.I)
    if not verb:
        return None
    from .times import moment

    now, parts = dt.datetime.now(), [verb.span()]
    if when := _duration(t):
        minutes = when[0]
        parts.append(when[1])
    elif said := moment(t, now):  # "tomorrow at 9 am", "on Monday at half past six"
        minutes = max(1.0, (said[0] - now).total_seconds() / 60)
        parts += said[1]
    elif when := _clock(t):
        minutes = when[0]
        parts.append(when[1])
    else:
        return None  # no time given: leave it to the conversation
    if not 1 <= minutes <= LONGEST_MIN:
        return None
    rest = t
    for s, e in sorted(parts, reverse=True):
        rest = rest[:s] + " " + rest[e:]
    body = _clean(rest)
    if not body:
        body = DEFAULT_TEXT[_lang_of(t)]
    return Intent("tool", "set_reminder", {"text": body[:300], "minutes": round(minutes, 2)})


# -- notes ---------------------------------------------------------------------------------
NOTE_V = (
    # romanised Telugu and Hindi first, so "note karo X" is not read as English "note: karo X"
    r"(?:oka\s+|ek\s+)?note\s*(?:cheyyi|chey|cheyyandi|chesuko|chesko|rasuko|raasuko|rayi|raayi|raaseyi|pettu|"
    r"save cheyyi|karo|kar lo|kar do|kariye|likho|likh lo|likh do|banao|bana do|save karo|save kar do)(?!\w)|"
    r"(?:ఒక\s*)?నోట్\s*(?:రాయి|రాసుకో|రాసేయి|చేయి|చెయ్యి|చేసుకో|పెట్టు|సేవ్\s*చేయి)|"
    r"(?:एक\s*)?नोट\s*(?:लिखो|लिख लो|लिख दो|करो|कर लो|कर दो|बनाओ|बना दो|सेव करो|सेव कर दो)|"
    r"take (?:a )?note|make (?:a )?note|note down|write down|create (?:a )?note|add (?:a )?note|save (?:a )?note|"
    r"new note|write (?:a )?note|note that|note(?=[\s:,-])"
)
NOTE_PRE = re.compile(rf"^(?:please\s+|hey kocherla\s*,?\s*)?(?:{NOTE_V})\s*[:,\-]?\s*(?:of\s+|that\s+)?(?P<body>.+)$",
                      re.I)
NOTE_SUF = re.compile(
    r"^(?P<body>.+?)\s*,?\s*(?:ani|ane|అని|ని|ను|को|ko)?\s*(?:"
    r"(?:oka\s+|ek\s+)?note\s*(?:cheyyi|chey|chesuko|chesko|rasuko|raasuko|rayi|raayi|pettu|save cheyyi|karo|"
    r"kar lo|kar do|likho|likh lo|likh do|banao|bana do|save karo)|"
    r"(?:ఒక\s*)?నోట్\s*(?:రాయి|రాసుకో|రాసేయి|చేయి|చెయ్యి|చేసుకో|పెట్టు|సేవ్\s*చేయి)|"
    r"(?:एक\s*)?नोट\s*(?:लिखो|लिख लो|लिख दो|करो|कर लो|कर दो|बनाओ|बना दो|सेव करो)|"
    r"note (?:it|this|that) down|write (?:it|this|that) down|make a note of (?:it|this|that))[\s.!।]*$", re.I)
_NOTE_EDGE = re.compile(r"^(?:oka|ek|ఒక|एक|a|an)(?!\w)\s*|(?<!\w)(?:ani|ane|అని|को|ko)\s*$", re.I)


def note_intent(text: str) -> Intent | None:
    t = text.strip().rstrip("?.!। ").strip()
    m = NOTE_SUF.match(t) or NOTE_PRE.match(t)
    if not m:
        return None
    body = m.group("body").strip(" ,:-\"'“”")
    prev = None
    while prev != body:
        prev, body = body, _NOTE_EDGE.sub("", body).strip(" ,:-\"'“”")
    if not body or re.fullmatch(r"(?:it|this|that)", body, re.I):
        return None  # "ek note likho" with nothing to write: ask in conversation
    return Intent("tool", "create_note", {"title": body.split("\n")[0][:60], "body": body})


# -- reading back ------------------------------------------------------------------------
REMINDERS_N = (r"\b(?:reminders?|alarms?|timers?)\b|రిమైండర్లు|రిమైండర్స్|రిమైండర్|అలారాలు|అలారమ్స్|అలారం|టైమర్లు|"
               r"టైమర్|रिमाइंडर्स|रिमाइंडर|अलार्म्स|अलार्म|टाइमर")
NOTES_N = r"\bnotes\b|\bnote list\b|నోట్స్|నోట్లు|नोट्स"
LIST_V = (TASK_LIST_V + r"|\b(?:any|which|what|how many|kitne|kitni|enni|emunnayi|unnaya|unnayi|hain|do i have|"
          r"pending|upcoming)\b|ఎన్ని|ఉన్నాయా|ఉన్నాయి|ఏమున్నాయి|कितने|कितनी|कौन से|हैं")
_SET_V = (r"\b(?:set|pettu|lagao|laga do|start|create|add|delete|remove|cancel|clear|snooze|stop)\b|పెట్టు|"
          r"లగావో|లగాదో|लगाओ|लगा दो|हटाओ|डिलीट|बंद")
_MY = r"(?:my|all(?: my)?|naa|na|mere|meri|నా|मेरे|मेरी)"


def list_intent(text: str) -> Intent | None:
    t = text.strip().rstrip("?.!। ").strip()
    if len(t.split()) > 8 or find_number(t) is not None or re.search(REMIND_V, t, re.I):
        return None
    probe = re.sub(r"\b(?:are|is)\s+set\b", " ", t, flags=re.I)
    if re.search(_SET_V, probe, re.I):
        return None
    for noun, tool in ((REMINDERS_N, "list_reminders"), (NOTES_N, "list_notes")):
        if re.search(noun, t, re.I) and (re.search(LIST_V, t, re.I) or
                                         re.fullmatch(rf"{_MY}?\s*(?:{noun})", t, re.I)):
            return Intent("tool", tool)
    return None

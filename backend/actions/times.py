"""Clock times and lengths of time in spoken commands, in English, Telugu and Hindi.

    "half past six", "6 30 am", "ఉదయం ఆరున్నరకి", "रात साढ़े नौ बजे", "in 20 minutes"  -> clock_time
    "1 hour 30 minutes", "an hour and a half", "రెండున్నర గంటలు", "डेढ़ घंटा"           -> length_minutes

An alarm at the wrong time is worse than no alarm, so both also return the words that are not part
of the time; a caller that must not guess (the phone's alarms) checks them with time_left_over().
"""
from __future__ import annotations

import datetime as dt
import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache

from .commands import _NUM, _TENS

NUM = {**_NUM, "chhah": 6, "cheh": 6, "छे": 6, "dus": 10, "gyaarah": 11, "pandra": 15, "chaalis": 40,
       "paintalees": 45, "irvai": 20, "nalabai": 40, "yabai": 50}
# "ek alarm laga do": these are numbers only beside a clock word ("do baje", "one thirty")
_ARTICLES = {"a", "an", "one", "ek", "एक", "oka", "ఒక", "do", "दो"}

_TOK = re.compile(r"\d{1,2}[:.]\d{2}(?!\d)|\d+\.\d+|\d+|[a-z]+(?:'[a-z]+)?|[\u0C00-\u0C7F]+|[\u0900-\u0963\u0970-\u097F]+")
_GREETING = re.compile(r"\bgood\s*(?:night|morning|evening|afternoon)\b|\bshubh\s+ra+tri\b|శుభ\s*రాత్రి|शुभ\s*रात्रि")
_TE_AT = ("కల్లా", "కే", "కి", "కు", "kalla", "ke", "ki", "ku")  # "ఆరుకి", "aaruki": at six
_TE_HALF = ("న్నర", "nnara", "nara")  # "ఆరున్నర", "aarunnara": half past six
_TE_QUARTER = ("ంపావు", "ంబావు", "mpaavu", "mpavu")  # "ఆరుంపావు": quarter past six
_TE_INTI = ("ింటికి", "ింటికే", "ింటి", "intiki", "intike")  # "ఆరింటికి", "aarintiki": at six

_HALF_W = {"half", "ara", "అర", "aadha", "adha", "aadhe", "adhe", "आधा", "आधे", "आधी"}
_SADHE = {"sadhe", "saadhe", "saade", "sade", "sarhe", "saarhe", "साढे"}  # and a half
_SAVA = {"sava", "sawa", "savaa", "sawaa", "सवा"}  # and a quarter
_PAUNE = {"paune", "pauney", "pone", "पौने"}  # a quarter less
_DEDH = {"dedh", "derh", "ded", "डेढ"}  # one and a half
_DHAI = {"dhai", "dhaai", "adhai", "adhaai", "ढाई", "अढाई"}  # two and a half
_PAAVU, _TAKKUVA = {"పావు", "paavu", "pavu"}, {"తక్కువ", "takkuva", "thakkuva"}  # "పావు తక్కువ ఏడు": 6:45
_FRACTIONS = _HALF_W | _SADHE | _SAVA | _PAUNE | _DEDH | _DHAI | _PAAVU | _TAKKUVA | {"quarter", "past"}

_SEC = re.compile(r"secs?|seconds?|సెక[\u0C00-\u0C7F]*|सेक[\u0900-\u097F]*")
_MIN = re.compile(r"mins?|minutes?|nim[iu]sh[a-z]*|ని(?:మి|ము)ష[\u0C00-\u0C7F]*|मिन[\u0900-\u097F]*")
_HOUR = re.compile(r"hours?|hrs?|gh[a]?nt[a-z]*|ganta[a-z]*|గంట[\u0C00-\u0C7F]*|घंट[\u0900-\u097F]*|घण्ट[\u0900-\u097F]*")
_TE_HOUR = re.compile(r"ganta[a-z]*|గంట[\u0C00-\u0C7F]*")  # hours, or "o'clock": "ఆరు గంటలకి" is at six
_BARE = re.compile(r"hour|ganta(?:nnara|lo)?|ghant[ae]|గంట(?:న్నర|లో)?|घंट[ाे]|घण्ट[ाे]|nimisham(?:lo)?|నిమిషం(?:లో)?")
_DAYS = re.compile(r"days?|weeks?|months?|roju(?:lu|la)?[a-z]*|రోజు[\u0C00-\u0C7F]+|వారా[\u0C00-\u0C7F]+|din|hafte|दिन|दिनों|हफ़?्ते")
_CLOCK_W = re.compile(r"oclock|baj[ae]|bajkar|bajke|बज[\u0900-\u097F]*|ganta[a-z]*|గంట[\u0C00-\u0C7F]*")
_THEN_MIN = re.compile(r"bajkar|bajke|बजकर|बजके|gantala|ganta|గంటల|గంట")  # minutes may follow: "छह बजकर तीस"
_AFTER = {"later", "lo", "లో", "tarvata", "taruvata", "tharvatha", "తర్వాత", "తరువాత", "తరవాత", "baad", "बाद",
          "mein", "me", "में"}
_BEFORE = {"in", "after", "within"}
_AND = {"and", "aur", "और"}

_AM = {"am", "morning", "udayam", "udayanne", "podduna", "poddunne", "subah", "savere", "ఉదయం", "ఉదయాన్నే", "పొద్దున",
       "పొద్దున్నే", "सुबह", "सवेरे"}
_PM = {"pm", "evening", "sayantram", "saayantram", "sayankalam", "shaam", "sham", "సాయంత్రం", "సాయంకాలం", "शाम"}
_NIGHT = {"night", "tonight", "ratri", "raatri", "raat", "రాత్రి", "रात", "रात्रि"}
_AFTERNOON = {"afternoon", "madhyahnam", "madhyanam", "dopahar", "dopaher", "మధ్యాహ్నం", "दोपहर"}
_NOON, _MIDNIGHT = {"noon", "midday"}, {"midnight", "ardharatri", "అర్ధరాత్రి", "अर्धरात्रि"}
TOMORROW = re.compile(r"\b(?:tomorrow|repu|kal)\b|రేపు|कल", re.I)


@dataclass(frozen=True)
class Spoken:
    hour: int
    minute: int
    rest: tuple[str, ...]  # the words that are not part of the time

    @property
    def at(self) -> str:
        return f"{self.hour:02d}:{self.minute:02d}"


def _words(text: str) -> list[str]:
    t = unicodedata.normalize("NFC", text.lower().replace("’", "'"))
    t = re.sub("[\u200b-\u200d\u093c]", "", t)  # joiners, and the dot that turns ढ into ढ़
    t = "".join(str(unicodedata.decimal(c)) if unicodedata.category(c) == "Nd" else c for c in t)
    t = _GREETING.sub(" ", t)  # "good night, wake me at 6" is not about 6 at night
    t = re.sub(r"(?<![a-z])([ap])\.\s?m(?![a-z])\.?", r"\1m", t)
    t = re.sub(r"\bo\s?'?\s?clock\b", "oclock", t)
    t = re.sub(r"తెల్లవారు\s?జాము[\u0C00-\u0C7F]*|\btellavaru\s?jam[a-z]*", "ఉదయం", t)  # dawn
    t = re.sub(r"[ఒవ]ంటి\s?(?=గంట)|\bv?onti\s?(?=ganta)", "1 ", t)  # "ఒంటి గంట": one o'clock
    t = re.sub(r"(?<=[\u0C00-\u0C7F])(?=గంట)", " ", t)  # "పదిగంటలకి"
    t = re.sub(r"\b(?:aadhi raat)\b|आधी\s+रात", "midnight", t)
    return _TOK.findall(t)


@lru_cache(maxsize=1024)
def _read(tok: str) -> tuple[int, int] | None:
    """(number, minutes past it) of one word: "ఆరు" (6, 0), "ఆరున్నరకి" (6, 30), "aarintiki" (6, 0)."""
    if tok.isdigit():
        return int(tok), 0
    for s in [tok] + [tok[:-len(e)] for e in _TE_AT if tok.endswith(e)]:
        if s in NUM:
            return NUM[s], 0
        for ends, past in ((_TE_HALF, 30), (_TE_QUARTER, 15)):
            for e in ends:
                if s.endswith(e) and s[:-len(e)] in NUM:
                    return NUM[s[:-len(e)]], past
    for e in _TE_INTI:
        if tok.endswith(e):
            for w, v in NUM.items():
                if 1 <= v <= 12 and len(w) > 2 and w[:-1] == tok[:-len(e)]:
                    return v, 0
    return None


def _number(w: list[str], i: int) -> tuple[int, int, int] | None:
    """(value, minutes past, next index); "forty five" and "నలభై ఐదు" are one number."""
    r = _read(w[i]) if i < len(w) else None
    if r is None:
        return None
    v, past = r
    if v in _TENS and not past and not w[i].isdigit() and i + 1 < len(w) and not w[i + 1].isdigit():
        r2 = _read(w[i + 1])
        if r2 and 0 < r2[0] < 10 and w[i + 1] not in _ARTICLES - {"one"}:
            return v + r2[0], r2[1], i + 2
    return v, past, i + 1


def _get(w: list[str], i: int) -> str:
    return w[i] if 0 <= i < len(w) else ""


# -- lengths of time ------------------------------------------------------------------------

def _unit(tok: str) -> tuple[float, float] | None:
    """(minutes in the unit, extra units): "గంటన్నర" is an hour and a half."""
    for rx, per in ((_SEC, 1 / 60), (_MIN, 1.0), (_HOUR, 60.0)):
        if rx.fullmatch(tok):
            return per, 0.5 if any(h in tok for h in _TE_HALF) else 0.0
    return None


def _one_length(w: list[str], i: int, bare: bool) -> tuple[float, int, float] | None:
    """(minutes, next index, minutes in its unit) of "10 minutes", "half an hour", "डेढ़ घंटा" ... at i."""
    t, n, j = w[i], None, i + 1
    if t in _HALF_W:
        n, j = 0.5, j + (_get(w, j) in ("a", "an"))
    elif t in _DEDH or t in _DHAI:
        n = 1.5 if t in _DEDH else 2.5
    elif t in _SADHE | _SAVA | _PAUNE:
        num = _number(w, j)
        if num:
            n, j = num[0] + (0.5 if t in _SADHE else 0.25 if t in _SAVA else -0.25), num[2]
        elif t in _SAVA:
            n = 1.25
    elif re.fullmatch(r"\d+\.\d+", t):
        n = float(t)
    elif num := _number(w, i):
        n, j = num[0] + num[1] / 60, num[2]
        if w[j:j + 3] == ["and", "a", "half"]:
            n, j = n + 0.5, j + 3
        elif _get(w, j) in _TE_HALF:  # "2 న్నర గంటలు"
            n, j = n + 0.5, j + 1
    elif bare and _BARE.fullmatch(t):  # "గంట తర్వాత", "hour timer": one of it
        n, j = 1.0, i
    if n is None:
        return None
    u = _unit(_get(w, j))
    if u is None:
        return None
    minutes = (n + u[1]) * u[0]
    j += 1
    if w[j:j + 3] == ["and", "a", "half"]:
        minutes, j = minutes + 0.5 * u[0], j + 3
    return minutes, j, u[0]


def _length(w: list[str], i: int, bare: bool = False) -> tuple[float, int] | None:
    """(minutes, next index) of the length that starts at i, with its parts: "1 hour and 30 minutes"."""
    got = _one_length(w, i, bare)
    if got is None:
        return None
    total, j, per = got
    while True:
        k = j + (_get(w, j) in _AND)
        more = _one_length(w, k, False) if k < len(w) else None
        if more is None or more[2] >= per:
            break
        total, j, per = total + more[0], more[1], more[2]
    if per == 60 and (num := _number(w, j)) and 0 < num[0] < 60 and _get(w, num[2]) not in ("am", "pm") \
            and not _CLOCK_W.fullmatch(_get(w, num[2])) and w[j] not in _ARTICLES:
        return total + num[0], num[2]  # "1 hour 30"
    return total, j


def length_minutes(text: str) -> tuple[float, tuple[str, ...]] | None:
    """The first length of time said, in minutes, and the words that are not part of it."""
    w = _words(text)
    for bare in (False, True):
        for i in range(len(w)):
            if (got := _length(w, i, bare)) and got[0] > 0:
                return got[0], tuple(w[:i] + w[got[1]:])
    return None


def _from_now(w: list[str]) -> tuple[float, int, int] | None:
    """(minutes, start, end) of "in 20 minutes", "2 గంటల తర్వాత", "for 20 minutes": a time counted from now.
    "6 గంటల 30 నిమిషాలకి" is a clock time: Telugu hours count from now only with a word that says so."""
    for i in range(len(w)):
        for bare in (False, True):
            got = _length(w, i, bare)
            if got is None:
                continue
            minutes, j = got
            start, last = i, w[j - 1]
            said_in = last.endswith(("ల్లో", "లో", "llo", "lo")) or _get(w, i - 1) in _BEFORE
            if said_in and _get(w, i - 1) in _BEFORE:
                start = i - 1
            if _get(w, j) in ("ke", "के") and _get(w, j + 1) in _AFTER:
                j += 1
            if _get(w, j) in _AFTER:
                said_in, j = True, j + 1
            elif w[j:j + 2] == ["from", "now"]:
                said_in, j = True, j + 2
            hours_te = any(_TE_HOUR.fullmatch(x) for x in w[i:j])
            if said_in or not (bare or hours_te):
                return minutes, start, j
    return None


# -- clock times ----------------------------------------------------------------------------

def _before(h: int, minutes: int) -> tuple[int, int]:
    return ((h - 1 or 12) if 1 <= h <= 12 else (h - 1) % 24), 60 - minutes


def _hour(w: list[str], i: int) -> tuple[int, int] | None:
    """(hour, next index) after a word that makes it one: "half past [one]"."""
    num = _number(w, i)
    if num is None or num[0] > 23 or num[1] or w[i] in ("a", "an"):
        return None
    return num[0], num[2] + bool(_CLOCK_W.fullmatch(_get(w, num[2])))


def _clock_at(w: list[str], i: int) -> tuple[int, int, int, bool] | None:
    """(hour, minute, next index, sure) of the clock time that starts at i. Not sure: a bare number."""
    t = w[i]
    if m := re.fullmatch(r"(\d{1,2})[:.](\d{2})", t):
        ok = int(m[1]) <= 23 and int(m[2]) <= 59
        return (int(m[1]), int(m[2]), i + 1, True) if ok else None
    if t in ("half", "quarter") and _get(w, i + 1) in ("past", "after") and (h := _hour(w, i + 2)):
        return h[0], 30 if t == "half" else 15, h[1], True
    if t == "quarter" and _get(w, i + 1) in ("to", "before", "of") and (h := _hour(w, i + 2)):
        return *_before(h[0], 15), h[1], True
    if t in _SADHE | _SAVA | _PAUNE and (h := _hour(w, i + 1)):
        return (h[0], 30, h[1], True) if t in _SADHE else (h[0], 15, h[1], True) if t in _SAVA else \
            (*_before(h[0], 15), h[1], True)
    if t in _DEDH | _DHAI:
        return 1 if t in _DEDH else 2, 30, i + 1 + bool(_CLOCK_W.fullmatch(_get(w, i + 1))), True
    if t in _PAAVU and _get(w, i + 1) in _TAKKUVA and (h := _hour(w, i + 2)):
        return *_before(h[0], 15), h[1], True
    num = _number(w, i)
    if num is None:
        return None
    v, past, j = num
    k = j + bool(_MIN.fullmatch(_get(w, j)))  # "ten past six", "20 minutes to 7"
    if _get(w, k) in ("past", "after", "to", "before") and 0 < v < 30 and (k > j or v % 5 == 0) and (h := _hour(w, k + 1)):
        return (h[0], v, h[1], True) if _get(w, k) in ("past", "after") else (*_before(h[0], v), h[1], True)
    if t.isdigit() and len(t) in (3, 4):  # "630 am", "1845"
        return (v // 100, v % 100, j, True) if v // 100 <= 23 and v % 100 <= 59 else None
    if v > 23:
        return None
    clock_w, nxt = _CLOCK_W.fullmatch(_get(w, j)), _get(w, j)
    mins = _number(w, j)
    # "six thirty", "6 05": not "6 5", which could be anything
    minutes_follow = mins is not None and not mins[1] and mins[0] < 60 and (mins[0] >= 10 or w[j].isdigit() and len(w[j]) == 2)
    if t in _ARTICLES and not (clock_w or nxt in ("am", "pm") or t == "one" and (
            minutes_follow or _get(w, i - 1) in ("at", "for", "by"))):
        return None
    if past:
        return v, past, j + bool(clock_w), True
    if nxt in _TE_HALF:  # "6 న్నర"
        return v, 30, j + 1, True
    if clock_w:
        after = _number(w, j + 1)
        if after and 0 < after[0] < 60 and not after[1] and (
                _MIN.fullmatch(_get(w, after[2])) or _THEN_MIN.fullmatch(nxt) and w[j + 1] not in _ARTICLES):
            return v, after[0], after[2] + bool(_MIN.fullmatch(_get(w, after[2]))), True
        return v, 0, j + 1, True
    if nxt in ("oh", "o", "zero") and (ones := _number(w, j + 1)) and 0 < ones[0] < 10:
        return v, ones[0], ones[2], True  # "six oh five"
    if minutes_follow:
        return v, mins[0], mins[2], True
    if _DAYS.fullmatch(nxt) or _get(w, i - 1) in _BEFORE:  # "in 3 days", "in 10": not a time of day
        return None
    if w[j:j + 3] == ["and", "a", "half"]:
        return v, 30, j + 3, True
    sure = (nxt in ("am", "pm", "ki", "ku", "కి", "కు") or _get(w, i - 1) in ("at", "for", "by", "to", "around")
            or not t.isdigit() and t not in NUM)  # "ఆరుకి", "aarintiki"
    return v, 0, j, sure


def part_of_day_word(t: str) -> bool:
    """"am", "morning", "రాత్రి", "सुबह" ..."""
    return any(t in names for names in (_AM, _PM, _NIGHT, _AFTERNOON, _NOON, _MIDNIGHT))


def _part_of_day(w: list[str]) -> str:
    for t in w:
        if t in ("am", "pm"):
            return t
    for t in w:
        for part, names in (("am", _AM), ("pm", _PM), ("night", _NIGHT | _MIDNIGHT), ("afternoon", _AFTERNOON | _NOON)):
            if t in names:
                return part
    return ""


def _to_24h(h: int, mi: int, part: str, tomorrow: bool, now: dt.datetime) -> int:
    if h > 12 or h == 0:
        return h  # said on the 24-hour clock
    if part == "am":
        return h % 12
    if part == "pm":
        return h % 12 + 12
    if part == "night":  # 9 at night is 21:00; 12 and 1 at night are after midnight
        return h % 12 if h == 12 or h < 5 else h + 12
    if part == "afternoon":
        return h if h >= 10 else h + 12
    if tomorrow:
        return h
    # no part of the day said: the next time this hour comes round
    this = now.hour * 60 + now.minute
    return min((h % 12, h % 12 + 12), key=lambda x: (x * 60 + mi - this - 1) % 1440)


def clock_time(text: str, now: dt.datetime | None = None) -> Spoken | None:
    """The time of day a command names, on the 24-hour clock, or None when it names none."""
    now = now or dt.datetime.now()
    w = _words(text)
    away = _from_now(w)
    best = None
    for i in range(len(w)):
        got = _clock_at(w, i)
        if got is None or away and away[1] <= i and got[2] <= away[2]:  # the "20" of "in 20 minutes"
            continue
        if best is None or got[3]:
            best = (i, *got)
            if got[3]:
                break
    if away is not None and not (best and best[4]):  # a sure clock time wins: "at 6 am for a 2 hour drive"
        if not 0 < away[0] < 1440:
            return None
        at = now + dt.timedelta(minutes=away[0])
        if at.second or at.microsecond:  # alarms go by whole minutes: never earlier than asked
            at += dt.timedelta(minutes=1)
        return Spoken(at.hour, at.minute, tuple(w[:away[1]] + w[away[2]:]))
    if best is None:
        for i, t in enumerate(w):
            if t in _NOON | _MIDNIGHT:
                return Spoken(12 if t in _NOON else 0, 0, tuple(w[:i] + w[i + 1:]))
        return None
    i, h, mi, j, _sure = best
    h = _to_24h(h, mi, _part_of_day(w), bool(TOMORROW.search(text)), now)
    return Spoken(h, mi, tuple(w[:i] + w[j:]))


def time_left_over(rest: tuple[str, ...]) -> bool:
    """True when the words beside a time still hold a number or a time word: it was not all understood."""
    return any(t in _FRACTIONS or _unit(t) or t not in _ARTICLES and (_read(t) or re.fullmatch(r"[\d:.]+", t))
               for t in rest)


# -- a moment: the day and the time ---------------------------------------------------------------------------------------

_WEEK = ["monday|somavaram|somvar|somwar|సోమవారం|सोमवार", "tuesday|mangalavaram|mangalvar|mangalwar|మంగళవారం|मंगलवार", "wednesday|budhavaram|budhvar|budhwar|బుధవారం|बुधवार",
         "thursday|guruvaram|guruvar|guruwar|గురువారం|गुरुवार|गुरूवार", "friday|shukravaram|sukravaram|shukravar|shukrawar|శుక్రవారం|शुक्रवार",
         "saturday|shanivaram|sanivaram|shanivar|shaniwar|శనివారం|शनिवार", "sunday|aadivaram|adivaram|ravivar|itvar|ఆదివారం|रविवार|इतवार"]
_MONTH = ["jan(?:uary)?|జనవరి|जनवरी", "feb(?:ruary)?|ఫిబ్రవరి|फ़?रवरी|फरवरी", "mar(?:ch)?|మార్చి|मार्च", "apr(?:il)?|ఏప్రిల్|अप्रैल", "may|మే|मई", "june?|జూన్|जून", "july?|జూలై|जुलाई",
          "aug(?:ust)?|ఆగస్టు|अगस्त", "sept?(?:ember)?|సెప్టెంబర్|सितंबर", "oct(?:ober)?|అక్టోబర్|अक्टूबर", "nov(?:ember)?|నవంబర్|नवंबर", "dec(?:ember)?|డిసెంబర్|दिसंबर"]
_B, _E = r"(?<![\w\u0900-\u0D7F])", r"(?![\w\u0900-\u0D7F]|'s)"  # whole words, and not "tomorrow's meeting"
_ON = r"(?:(?:on|for|by|this|the|coming|next)\s+)*"
_KI = r"(?:\s*(?:na|naadu|ko|ki|న|నాడు|को|కి))?"
_DAY_SAID = [(re.compile(rf"{_B}{_ON}(?:{rx}){_KI}{_E}", re.I), ahead) for rx, ahead in (
    (r"day after tomorrow|ellundi|ఎల్లుండి|parson|parso|परसों", 2), (r"tomorrow|repu|kal|రేపు|कल", 1), (r"today|ee\s?roju|eeroju|ఈ\s?రోజు|aaj|आज", 0))]
_WEEKDAY = re.compile(rf"{_B}{_ON}(?:{'|'.join(f'(?P<d{i}>{x})' for i, x in enumerate(_WEEK))}){_KI}{_E}", re.I)
_MONTHS = "|".join(f"(?P<m{i}>{x})" for i, x in enumerate(_MONTH))
_DATE = [re.compile(rf"{_B}{_ON}(?P<n>\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?(?:{_MONTHS}){_KI}{_E}", re.I),
         re.compile(rf"{_B}{_ON}(?:{_MONTHS})\s+(?:the\s+)?(?P<n>\d{{1,2}})(?:st|nd|rd|th)?{_KI}(?!\s*(?:am|pm|:)){_E}", re.I)]
_LEAD = {"at", "by", "around", "about", "exactly"}
_LINK = {"in", "the", "this", "at", "on"}


def _day_said(text: str, today: dt.date) -> tuple[dt.date, int, int, bool] | None:
    """(date, start, end, a weekday) of "tomorrow", "on Monday", "5 January" ..."""
    for rx, ahead in _DAY_SAID:
        if m := rx.search(text):
            return today + dt.timedelta(days=ahead), *m.span(), False
    if m := _WEEKDAY.search(text):
        i = next(i for i in range(7) if m[f"d{i}"])
        return today + dt.timedelta(days=(i - today.weekday()) % 7), *m.span(), True
    for rx in _DATE:
        if m := rx.search(text):
            month = next(i for i in range(12) if m[f"m{i}"]) + 1
            for year in (today.year, today.year + 1):
                try:
                    day = dt.date(year, month, int(m["n"]))
                except ValueError:
                    continue
                if day >= today:
                    return day, *m.span(), False
    return None


def _clock_span(text: str) -> tuple[int, int, str, int, int] | None:
    """(hour, minute, part of the day, start, end) of the surest time of day in ``text``, with "at" and "in the evening"."""
    words, found = [m.span() for m in re.finditer(r"\S+", text)], []
    for i in range(len(words)):
        for j in range(min(len(words), i + 9), i, -1):
            w = _words(text[words[i][0]:words[j - 1][1]])
            k = 0
            while k < len(w) and (w[k] in _LEAD or part_of_day_word(w[k])):
                k += 1
            got = _clock_at(w, k) if k < len(w) else None
            if got is None or not got[3]:
                continue
            after = w[got[2]:]
            if after and not part_of_day_word(after[-1]) or any(x not in _LINK and not part_of_day_word(x) for x in after):
                continue  # words of the reminder itself stand there
            clear = (w[0] in _LEAD) + bool(_part_of_day(w)) + (":" in w[k])
            found.append((clear, -i, got[0], got[1], _part_of_day(w), words[i][0], words[j - 1][1]))
            break
    return max(found)[2:] if found else None


def moment(text: str, now: dt.datetime | None = None) -> tuple[dt.datetime, list[tuple[int, int]], bool] | None:
    """When "tomorrow at 9 am", "on Monday at half past six", "at 7 in the evening" is; where that stands in ``text``; and
    whether a day was said. None without a time of day."""
    now = now or dt.datetime.now()
    # soon after midnight, "tomorrow morning" is this morning
    today = (now - dt.timedelta(hours=4)).date()
    day = _day_said(text, today)
    rest = text if day is None else text[:day[1]] + " " * (day[2] - day[1]) + text[day[2]:]
    clock = _clock_span(rest)
    if clock is None:
        return None
    h, mi, part, start, end = clock
    if not part:  # "tonight ... at nine", "in the evening remind me at six"
        part = _part_of_day(_words(rest))
    other = day is not None and day[0] != now.date()
    at = dt.datetime.combine(day[0] if day else now.date(), dt.time(_to_24h(h, mi, part, other, now), mi))
    if at <= now:
        at += dt.timedelta(days=7 if day and day[3] else 1)
    return at, [(start, end)] + ([day[1:3]] if day else []), day is not None

"""Amounts of money as they are said: 250, 1,200, 2k, "two hundred and fifty", "two fifty", రెండు వందల యాభై, ఐదొందలు, ढाई सौ.

A number with a unit behind it ("10 minutes", "5 kg") is not an amount."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from ..actions.times import _DEDH, _DHAI, _PAUNE, _SADHE, _SAVA, _TE_HALF, NUM
from ..tools.weather import te_number

MOST = 9_999_999.99  # more than this is a phone number or a slip


def clean(text: str) -> str:
    """Lower case, without joiners and nuktas, so that "पेट्रोल" and "పెట్రోల్‌" are written one way; digits as 0-9."""
    t = re.sub("[\u200b-\u200d\u093c]", "", unicodedata.normalize("NFC", text.lower().replace("’", "'")))
    return "".join(str(unicodedata.decimal(c)) if unicodedata.category(c) == "Nd" else c for c in t)


def words(text: str) -> set[str]:
    return {clean(x) for x in text.split()}


_TOK = re.compile(r"\d+(?:\.\d+)?|[a-z]+(?:'[a-z]+)?|[\u0C00-\u0C7F]+|[\u0900-\u0963\u0970-\u097F]+|[,.;:!?।%&]")


def tokens(text: str) -> list[str]:
    t = clean(text)
    t = re.sub(r"(?<![\d.])\d{1,3}(?:,\d{2,3})*,\d{3}(?!\d)", lambda m: m[0].replace(",", ""), t)  # 1,20,000
    t = re.sub(r"₹|(?<![a-z])(?:rs|inr)(?![a-z])\.?|(?<=\d)\s*/-", " rupees ", t)
    t = re.sub(r"[$€£]|(?<![a-z])(?:dollars?|euros?)(?![a-z])|డాలర్[\u0C00-\u0C7F]*|डॉलर", " dollars ", t)
    t = re.sub(r"\bo\s?'?\s?clock\b", "oclock", t)
    t = re.sub(r"(?<=[a-z])-(?=[a-z])", "", t)  # wi-fi, t-shirt
    return _TOK.findall(t)


MONEY = re.compile(r"rupees?|bucks|rup(?:ai|ay|ee|iy)[a-z]*|roop[a-z]+|రూపా[\u0C00-\u0C7F]*|రూ|रु|र[ुू]प[\u0900-\u097F]*")
UNITS = words("""
minute minutes min mins hour hours hr hrs second seconds sec secs day days week weeks month months year years am pm oclock km kms
kilometer kilometers kilometre kilometres kg kgs kilo kilos gram grams gm gms litre litres liter liters ml percent % degree
degrees time times people person persons member members mark marks point points page pages st nd rd th : gb mb
శాతం మంది సార్లు మార్కులు मिनट घंटे घंटा दिन दिनों हफ्ते महीने साल किलो लीटर ग्राम प्रतिशत लोग लोगों बजे बार अंक नंबर
nimishalu nimisham ganta gantalu rojulu ghante ghanta din hafte mahine saal baje log""")
_TE_UNIT = re.compile(r"(?:ని(?:మి|ము)ష|గంట|రోజు|వారా|నెల|కిలో|లీటర|గ్రా)[\u0C00-\u0C7F]*")

_SCALES = {100: "hundred hundreds వంద వందల వందలు నూట నూరు vanda vandala vandalu vandhala vandhalu noota nooru सौ sau",
           1000: "thousand thousands k వెయ్యి వేయి వేల వేలు veyyi veyi vela velu हज़ार hazaar hazar hajaar hajar",
           100_000: "lakh lakhs lac లక్ష లక్షల లక్షలు laksha lakshalu लाख", 10_000_000: "crore crores కోటి కోట్లు करोड़"}
SCALE = {w: s for s, names in _SCALES.items() for w in words(names)}
_MORE = {"पैंसठ": 65, "पचासी": 85, "पचानवे": 95, "पंचानवे": 95, "painsath": 65, "pachasi": 85, "pachanve": 95, "pachhattar": 75,
         "pachattar": 75, "पैंतीस": 35, "बाईस": 22, "चौबीस": 24}
_SMALL = {clean(w): v for w, v in {**NUM, **_MORE}.items() if 0 < v < 100}
# "ఐదువందలు", and as it is mostly said, "ఐదొందలు", "aidondalu": 500
_JOINED = {}
for _w, _v in _SMALL.items():
    if _v < 100 and re.match(r"[\u0C00-\u0C7F]", _w):
        _JOINED.update({_w + s: (_v * m, m) for s, m in (("వందలు", 100), ("వందల", 100), ("వేలు", 1000), ("వేల", 1000))})
        if 1 < _v < 10:
            _JOINED.update({_w[:-1] + s: (_v * 100, 100) for s in ("ొందలు", "ొందల")})
    elif 1 < _v < 10 and _w in words("rendu moodu mudu nalugu aidu ayidu aaru yedu edu enimidi tommidi"):
        _JOINED.update({_w[:-1] + s: (_v * 100, 100) for s in ("ondalu", "ondala", "ondhalu", "ondhala")})
_ONE = {"one", "two", "three", "four", "five", "six", "seven", "eight", "nine"}
_TENS = {20, 30, 40, 50, 60, 70, 80, 90}
_ARTICLE = words("a an one ek एक oka ఒక do दो")  # mostly not a number: "kar do", "a tea"
_AND = words("and aur और")


@dataclass(frozen=True)
class Amount:
    value: float
    start: int
    end: int  # the index after it
    pair: bool = False  # said as "two fifty", which could also be a time


def _get(w: list[str], i: int) -> str:
    return w[i] if 0 <= i < len(w) else ""


def is_unit(t: str) -> bool:
    return t in UNITS or bool(_TE_UNIT.fullmatch(t))


def _small(w: list[str], i: int) -> tuple[float, int] | None:
    """(value, next index) of a number word below 100: "forty five", "యాభై", "రెండున్నర"."""
    t = _get(w, i)
    for half in _TE_HALF:
        if t.endswith(half) and t[:-len(half)] in _SMALL:
            return _SMALL[t[:-len(half)]] + 0.5, i + 1
    v = _SMALL.get(t)
    if v is None:
        return None
    ones = _SMALL.get(_get(w, i + 1), 0)
    if v in _TENS and ones < 10 and ones and w[i + 1] not in _ARTICLE - {"one"}:
        return v + ones, i + 2
    return v, i + 1


def _group(w: list[str], i: int, below: float) -> tuple[float, int, int] | None:
    """(value, its scale, next index) of "250", "two hundred", "ढाई सौ", "వెయ్యి" at i, if it is smaller than ``below``."""
    t, n, j = _get(w, i), None, i + 1
    if t in _JOINED:
        return (*_JOINED[t], j) if _JOINED[t][0] < below else None
    part = t in _DEDH | _DHAI | _SADHE | _SAVA | _PAUNE
    if re.fullmatch(r"\d+(?:\.\d+)?", t):
        # "two fifty" is sometimes written 2.50; nothing costs two and a half rupees
        n = float(t) * (100 if re.fullmatch(r"[1-9]\.\d\d", t) and _get(w, j) not in SCALE else 1)
    elif t in _DEDH | _DHAI:
        n = 1.5 if t in _DEDH else 2.5
    elif part:
        num = _small(w, j)
        if num is not None:
            n, j = num[0] + (0.5 if t in _SADHE else 0.25 if t in _SAVA else -0.25), num[1]
        elif t in _SAVA:
            n = 1.25
    elif (num := _small(w, i)) is not None:
        n, j = num
    elif t in SCALE and t != "k":
        n, j = 1.0, i
    if n is None:
        return None
    scale = SCALE.get(_get(w, j), 1)
    if part and scale == 1:
        return None  # "डेढ़ घंटा"
    v = n * scale
    return (v, scale, j + (scale > 1)) if v < below else None


def amount_at(w: list[str], i: int) -> Amount | None:
    got = _group(w, i, 1e12)
    if got is None:
        return None
    total, scale, j = got
    if scale == 1 and w[i] in _ONE and (two := _small(w, j)) and two[0] >= 10:
        return Amount(total * 100 + two[0], i, two[1], pair=True)  # "two fifty"
    if scale == 1 and w[i] in _ARTICLE:
        return None
    while scale > 1:
        k = j + (_get(w, j) in _AND)
        more = _group(w, k, scale) if _get(w, k) not in _ARTICLE - {"one"} else None
        if more is None or is_unit(_get(w, more[2])):
            break
        total, scale, j = total + more[0], more[1], more[2]
    return Amount(round(total, 2), i, j)


def find_amounts(w: list[str]) -> tuple[list[Amount], set[int]]:
    """The amounts said, and the indices of the numbers that are measures ("5 kg", "10:30")."""
    out, measures, i = [], set(), 0
    while i < len(w):
        a = amount_at(w, i)
        if a is None:
            i += 1
        elif is_unit(_get(w, a.end)) or a.value > MOST:
            end = a.end + is_unit(_get(w, a.end))
            if _get(w, a.end) == ":" and (rest := amount_at(w, end)):
                end = rest.end + (_get(w, rest.end) in ("am", "pm"))
            measures.update(range(a.start, end))
            i = end
        else:
            out.append(a)
            i = a.end
    return out, measures


# -- amounts in spoken replies -----------------------------------------------------------------------------

_TE_SIZES = ((10_000_000, "కోటి", "కోట్లు", "కోట్ల"), (100_000, "లక్ష", "లక్షలు", "లక్షల"), (1000, "వెయ్యి", "వేలు", "వేల"),
             (100, "వంద", "వందలు", "వందల"))


def te_count(n: int, noun: bool = False) -> str:
    """1250 -> "వెయ్యి రెండు వందల యాభై" (the Telugu voice cannot read digits). ``noun``: a word such as rupees follows,
    "రెండు వేల రూపాయలు"."""
    if n < 200:
        return "ఒక" if noun and n == 1 else te_number(n)
    size, one, many, before = next(s for s in _TE_SIZES if n >= s[0])
    q, rest = divmod(n, size)
    head = one if q == 1 else f"{te_count(q)} {before if rest or noun else many}"
    return f"{head} {te_count(rest, noun)}" if rest else head


def _count(n: int, lang: str, noun: bool = True) -> str:
    if lang == "te":
        return te_count(n, noun)
    if n >= 100_000:  # as it is said in India: 1 lakh 20,000
        q, rest = divmod(n, 100_000)
        return f"{q} {'लाख' if lang == 'hi' else 'lakh'}" + (f" {_count(rest, lang)}" if rest else "")
    return str(n) if lang == "hi" or n < 1000 else f"{n:,}"


def money(value: float, lang: str, unit: bool = True) -> str:
    """"1,250 rupees", "వెయ్యి రెండు వందల యాభై రూపాయలు"; ``unit=False``: the number alone, where rupees was just said."""
    rupees, paise = divmod(round(value * 100), 100)
    one = rupees == 1 and not paise
    name = {"te": "రూపాయి" if one else "రూపాయలు", "hi": "रुपया" if one else "रुपये"}.get(lang, "rupee" if one else "rupees")
    if paise and not rupees:
        return f"{_count(paise, lang)} {({'te': 'పైసలు', 'hi': 'पैसे'}.get(lang, 'paise'))}"
    if paise:
        small = {"te": "పైసలు", "hi": "पैसे"}.get(lang, "paise")
        return f"{_count(rupees, lang)} {name} {_count(paise, lang)} {small}"
    return f"{_count(rupees, lang)} {name}" if unit else _count(rupees, lang, noun=False)

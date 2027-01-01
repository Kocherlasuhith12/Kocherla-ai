"""Live weather from Open-Meteo (https://open-meteo.com).

This is KOCHERLA's only internet tool, and it is **off by default**: the user turns it on in
Tools & Permissions. When on, a weather request sends only the city name (to the geocoding
API) and its coordinates (to the forecast API). No account, no API key, no personal data.
Open-Meteo is free for non-commercial use; its data is licensed CC BY 4.0.

City names are geocoded in Latin script only, so common Telugu- and Hindi-script city names
are mapped to English here. The Telugu voice cannot read Latin letters or digits reliably,
so Telugu replies spell numbers in Telugu words and use the Telugu city name when known.
"""
from __future__ import annotations

import datetime as dt
import math
import re
import threading
import time

import httpx

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
SOURCE = "Open-Meteo.com (CC BY 4.0)"
TIMEOUT_S = 8.0

# (English, Telugu, Hindi)
CITIES: list[tuple[str, str, str]] = [
    ("Hyderabad", "హైదరాబాద్", "हैदराबाद"),
    ("Secunderabad", "సికింద్రాబాద్", "सिकंदराबाद"),
    ("Visakhapatnam", "విశాఖపట్నం", "विशाखापत्तनम"),
    ("Vijayawada", "విజయవాడ", "विजयवाड़ा"),
    ("Guntur", "గుంటూరు", "गुंटूर"),
    ("Warangal", "వరంగల్", "वारंगल"),
    ("Tirupati", "తిరుపతి", "तिरुपति"),
    ("Nellore", "నెల్లూరు", "नेल्लोर"),
    ("Kurnool", "కర్నూలు", "कुरनूल"),
    ("Kakinada", "కాకినాడ", "काकीनाडा"),
    ("Rajahmundry", "రాజమండ్రి", "राजमुंदरी"),
    ("Karimnagar", "కరీంనగర్", "करीमनगर"),
    ("Khammam", "ఖమ్మం", "खम्मम"),
    ("Nizamabad", "నిజామాబాద్", "निज़ामाबाद"),
    ("Anantapur", "అనంతపురం", "अनंतपुर"),
    ("Kadapa", "కడప", "कडपा"),
    ("Ongole", "ఒంగోలు", "ओंगोल"),
    ("Eluru", "ఏలూరు", "एलुरु"),
    ("Nalgonda", "నల్గొండ", "नलगोंडा"),
    ("Mahbubnagar", "మహబూబ్‌నగర్", "महबूबनगर"),
    ("Srikakulam", "శ్రీకాకుళం", "श्रीकाकुलम"),
    ("Vizianagaram", "విజయనగరం", "विजयनगरम"),
    ("Chennai", "చెన్నై", "चेन्नई"),
    ("Bengaluru", "బెంగళూరు", "बेंगलुरु"),
    ("Mumbai", "ముంబై", "मुंबई"),
    ("Delhi", "ఢిల్లీ", "दिल्ली"),
    ("Kolkata", "కోల్‌కతా", "कोलकाता"),
    ("Pune", "పూణె", "पुणे"),
    ("Ahmedabad", "అహ్మదాబాద్", "अहमदाबाद"),
    ("Jaipur", "జైపూర్", "जयपुर"),
    ("Lucknow", "లక్నో", "लखनऊ"),
    ("Patna", "పాట్నా", "पटना"),
    ("Bhopal", "భోపాల్", "भोपाल"),
    ("Varanasi", "వారణాసి", "वाराणसी"),
    ("Kochi", "కొచ్చి", "कोच्चि"),
]
EN_ALIASES = {"vizag": "Visakhapatnam", "bangalore": "Bengaluru", "rajamahendravaram": "Rajahmundry",
              "calcutta": "Kolkata", "bombay": "Mumbai", "madras": "Chennai", "cochin": "Kochi",
              "anantapuram": "Anantapur", "cuddapah": "Kadapa", "benares": "Varanasi"}

_ZW = dict.fromkeys(map(ord, "\u200c\u200d"))


def _plain(s: str) -> str:
    return s.translate(_ZW)


_NATIVE = sorted(((_plain(te), en) for en, te, _ in CITIES), key=lambda x: -len(x[0])) + \
          sorted(((_plain(hi), en) for en, _, hi in CITIES), key=lambda x: -len(x[0]))
_BY_EN = {en.lower(): (te, hi) for en, te, hi in CITIES}

TOMORROW = re.compile(r"\b(tomorrow|repu|kal)\b|రేపు|कल", re.I)
# Words that are never (part of) a city name in a weather request
_FILLER = {"the", "my", "our", "this", "that", "today", "tomorrow", "now", "right", "currently", "please",
           "weather", "report", "forecast", "like", "is", "it", "be", "will", "ee", "roju", "eroju", "ivala",
           "repu", "aaj", "kal", "abhi", "ikkada", "yahan", "here", "there", "outside", "and", "tell", "me",
           "what", "whats", "how", "temperature", "mausam", "vatavaranam", "ela", "undi", "enti", "kaisa", "hai"}
_PREP = re.compile(r"\b(?:in|at|for)\s+", re.I)
_CITY_LO = re.compile(r"\b(?P<city>[a-z][a-z.'-]{2,})\s+(?:lo|loni|mein|me|main)\b", re.I)


def _clean_city(candidate: str) -> str:
    words = [w for w in candidate.strip(" .'-").split() if w]
    # keep only the leading place words: "hyderabad right now please" -> "hyderabad"
    out: list[str] = []
    for w in words:
        if w.lower().strip(".'-") in _FILLER:
            if out:
                break
            continue
        out.append(w)
    name = " ".join(out[:3]).strip(" .'-")
    return EN_ALIASES.get(name.lower(), name.title()) if name else ""


def extract_city(text: str) -> str:
    """Return the English city name mentioned in a weather request, or '' if none is found."""
    t = _plain(text)
    for native, en in _NATIVE:
        if native in t:
            return en
    latin = re.sub(r"\s+", " ", re.sub(r"[^A-Za-z .'-]", " ", t)).strip()
    # "weather for today in hyderabad": try the text after the LAST "in/at/for" first
    parts = _PREP.split(latin)
    for cand in reversed(parts[1:]):
        if city := _clean_city(cand):
            return city
    for m in _CITY_LO.finditer(latin):  # romanised: "hyderabad lo weather", "delhi mein mausam"
        if city := _clean_city(m.group("city")):
            return city
    return ""


# -- WMO weather codes -> condition ------------------------------------------------
COND = {
    "clear": {"en": "clear skies", "te": "ఆకాశం నిర్మలంగా ఉంది", "hi": "आसमान साफ़ है"},
    "partly": {"en": "partly cloudy", "te": "అక్కడక్కడ మబ్బులు ఉన్నాయి", "hi": "हल्के बादल हैं"},
    "overcast": {"en": "overcast", "te": "మబ్బు పట్టి ఉంది", "hi": "बादल छाए हैं"},
    "fog": {"en": "foggy", "te": "పొగమంచు ఉంది", "hi": "कोहरा है"},
    "drizzle": {"en": "drizzling", "te": "చిరుజల్లులు పడుతున్నాయి", "hi": "हल्की बूंदाबांदी हो रही है"},
    "rain": {"en": "raining", "te": "వర్షం పడుతోంది", "hi": "बारिश हो रही है"},
    "snow": {"en": "snowing", "te": "మంచు కురుస్తోంది", "hi": "बर्फ़ गिर रही है"},
    "storm": {"en": "stormy with thunder", "te": "ఉరుములతో వర్షం పడుతోంది", "hi": "गरज के साथ बारिश हो रही है"},
}
# Forecast wording for tomorrow (future tense)
COND_FUTURE = {
    "clear": {"en": "clear skies", "te": "ఆకాశం నిర్మలంగా ఉంటుంది", "hi": "आसमान साफ़ रहेगा"},
    "partly": {"en": "partly cloudy", "te": "అక్కడక్కడ మబ్బులు ఉంటాయి", "hi": "हल्के बादल रहेंगे"},
    "overcast": {"en": "overcast", "te": "మబ్బు పట్టి ఉంటుంది", "hi": "बादल छाए रहेंगे"},
    "fog": {"en": "foggy", "te": "పొగమంచు ఉంటుంది", "hi": "कोहरा रहेगा"},
    "drizzle": {"en": "light drizzle", "te": "చిరుజల్లులు పడతాయి", "hi": "हल्की बूंदाबांदी होगी"},
    "rain": {"en": "rain", "te": "వర్షం పడుతుంది", "hi": "बारिश होगी"},
    "snow": {"en": "snow", "te": "మంచు కురుస్తుంది", "hi": "बर्फ़ गिरेगी"},
    "storm": {"en": "thunderstorms", "te": "ఉరుములతో వర్షం పడుతుంది", "hi": "गरज के साथ बारिश होगी"},
}


def condition(code: int | None) -> str:
    c = int(code or 0)
    if c == 0:
        return "clear"
    if c in (1, 2):
        return "partly"
    if c == 3:
        return "overcast"
    if c in (45, 48):
        return "fog"
    if 51 <= c <= 57:
        return "drizzle"
    if 61 <= c <= 67 or 80 <= c <= 82:
        return "rain"
    if 71 <= c <= 77 or c in (85, 86):
        return "snow"
    if c >= 95:
        return "storm"
    return "overcast"


# -- numbers in Telugu words ---------------------------------------------------------
_TE_ONES = ["సున్నా", "ఒకటి", "రెండు", "మూడు", "నాలుగు", "ఐదు", "ఆరు", "ఏడు", "ఎనిమిది", "తొమ్మిది", "పది",
            "పదకొండు", "పన్నెండు", "పదమూడు", "పద్నాలుగు", "పదిహేను", "పదహారు", "పదిహేడు", "పద్దెనిమిది",
            "పందొమ్మిది"]
_TE_TENS = {2: "ఇరవై", 3: "ముప్పై", 4: "నలభై", 5: "యాభై", 6: "అరవై", 7: "డెబ్బై", 8: "ఎనభై", 9: "తొంభై"}


def _round(v: float) -> int:
    """Round half away from zero (18.5 -> 19), not Python's round-half-to-even."""
    return int(math.floor(abs(v) + 0.5)) * (1 if v >= 0 else -1)


def te_number(n: float) -> str:
    """Integer 0..199 (and negatives) in Telugu words; larger numbers stay as digits."""
    n = _round(n)
    if n < 0:
        return "మైనస్ " + te_number(-n)
    if n < 20:
        return _TE_ONES[n]
    if n < 100:
        tens, ones = divmod(n, 10)
        return _TE_TENS[tens] + ("" if ones == 0 else " " + _TE_ONES[ones])
    if n == 100:
        return "వంద"
    if n < 200:
        return "నూట " + te_number(n - 100)
    return str(n)


# -- HTTP ---------------------------------------------------------------------------
_geo_cache: dict[str, dict] = {}
_geo_lock = threading.Lock()


def _client() -> httpx.Client:
    from ..network import online_client

    return online_client(timeout=TIMEOUT_S, headers={"User-Agent": "KOCHERLA-AI"})


def geocode(city: str, client: httpx.Client) -> dict | None:
    key = city.lower()
    with _geo_lock:
        if key in _geo_cache:
            return _geo_cache[key]
    r = client.get(GEOCODE_URL, params={"name": city, "count": 1, "format": "json"})
    r.raise_for_status()
    results = r.json().get("results") or []
    if not results:
        return None
    g = results[0]
    place = {"name": g.get("name", city), "admin1": g.get("admin1", ""), "country": g.get("country", ""),
             "latitude": g["latitude"], "longitude": g["longitude"]}
    with _geo_lock:
        _geo_cache[key] = place
    return place


def fetch(city: str, day: str = "today") -> dict:
    """Current conditions and the daily forecast for ``city``, with the whole week under "week" (see keep). Raises
    LookupError if not found."""
    with _client() as c:
        place = geocode(city, c)
        if place is None:
            raise LookupError(city)
        r = c.get(FORECAST_URL, params={
            "latitude": place["latitude"], "longitude": place["longitude"], "timezone": "auto", "forecast_days": 7,
            "current": "temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,weather_code,"
                       "wind_speed_10m",
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code",
        })
        r.raise_for_status()
        data = r.json()
    cur, daily = data.get("current", {}), data.get("daily", {})

    def on(i: int) -> dict:
        def d(k):
            v = daily.get(k) or []
            return v[i] if len(v) > i else None

        return {"date": d("time"), "max_c": d("temperature_2m_max"), "min_c": d("temperature_2m_min"),
                "rain_chance_pct": d("precipitation_probability_max"), "day_condition": condition(d("weather_code"))}

    return {
        "city": place["name"], "region": place["admin1"], "country": place["country"], "day": day,
        "observed_at": cur.get("time"),
        "temperature_c": cur.get("temperature_2m"), "feels_like_c": cur.get("apparent_temperature"),
        "humidity_pct": cur.get("relative_humidity_2m"), "wind_kmh": cur.get("wind_speed_10m"),
        "condition": condition(cur.get("weather_code")),
        **on(1 if day == "tomorrow" else 0), "source": SOURCE,
        "week": [on(i) for i in range(len(daily.get("time") or []))],
    }


# -- without internet: the forecast of the last time --------------------------------------------------------------------
SAVED = "weather_saved"  # the setting: {city as it was asked for: {"at": ..., "city": ..., "week": [...]}}
CITIES_KEPT = 5


def keep(saved: dict, asked: str, w: dict) -> dict:
    """``saved`` with this forecast in it. Takes "week" out of ``w``: only this needs it."""
    week = w.pop("week", None)
    if not week:
        return saved
    new = {"at": time.time(), "week": week, **{k: w[k] for k in ("city", "region", "country")}}
    rest = {k: v for k, v in saved.items() if k != asked.lower()}
    return {asked.lower(): new, **dict(list(rest.items())[:CITIES_KEPT - 1])}


def from_saved(saved: dict, asked: str, day: str) -> dict | None:
    """What the last forecast for this city said about today or tomorrow, if it goes that far."""
    e = saved.get(asked.lower())
    date = (dt.date.today() + dt.timedelta(days=day == "tomorrow")).isoformat()
    that = next((x for x in e["week"] if x["date"] == date), None) if e else None
    return None if that is None else {**{k: e[k] for k in ("city", "region", "country")}, "day": day, "temperature_c": None,
                                      "condition": that["day_condition"], **that, "source": SOURCE, "saved_at": e["at"]}


# -- spoken summary --------------------------------------------------------------------
def describe(w: dict, lang: str) -> str:
    """One or two short sentences, worded for the given language and its voice."""
    def r(v):
        return None if v is None else _round(v)

    t, feels, hi_, lo = r(w.get("temperature_c")), r(w.get("feels_like_c")), r(w.get("max_c")), r(w.get("min_c"))
    rain = r(w.get("rain_chance_pct"))
    tomorrow = w.get("day") == "tomorrow"
    old = ""
    if w.get("saved_at"):
        from ..actions.phrases import ago
        from ..voice.templates import say

        old = say("weather_saved", lang, when=ago(w["saved_at"], lang)) + " "
    te_name, hi_name = _BY_EN.get(w["city"].lower(), ("", ""))

    if lang == "te":
        n = te_number
        place = f"{te_name} లో " if te_name else ""
        rain_s = (f"వర్షం పడే అవకాశం {n(rain)} శాతం." if rain is not None and rain >= 30
                  else "వర్షం పడే అవకాశం తక్కువ.")
        if tomorrow or old:
            return (f"{old}{'రేపు' if tomorrow else 'ఈ రోజు'} {place}{COND_FUTURE[w['day_condition']]['te']}. గరిష్టంగా {n(hi_)}, కనిష్టంగా "
                    f"{n(lo)} డిగ్రీలు ఉంటుంది. {rain_s}")
        return (f"{place}ఇప్పుడు {COND[w['condition']]['te']}, {n(t)} డిగ్రీలు. ఈ రోజు గరిష్టంగా {n(hi_)}, "
                f"కనిష్టంగా {n(lo)} డిగ్రీలు. {rain_s}")
    if lang == "hi":
        place = f"{hi_name or w['city']} में "
        rain_s = (f"बारिश की संभावना {rain} प्रतिशत है।" if rain is not None and rain >= 30
                  else "बारिश की संभावना कम है।")
        if tomorrow or old:
            return (f"{old}{'कल' if tomorrow else 'आज'} {place}{COND_FUTURE[w['day_condition']]['hi']}। अधिकतम तापमान {hi_} और न्यूनतम "
                    f"{lo} डिग्री रहेगा। {rain_s}")
        return (f"{place}अभी {COND[w['condition']]['hi']}, तापमान {t} डिग्री है। आज अधिकतम {hi_} और "
                f"न्यूनतम {lo} डिग्री रहेगा। {rain_s}")
    rain_s = f"Chance of rain {rain} percent." if rain is not None and rain >= 30 else "Rain is unlikely."
    if tomorrow or old:
        return (f"{old}{'Tomorrow' if tomorrow else 'Today'} in {w['city']}: {COND_FUTURE[w['day_condition']]['en']}, a high of {hi_} and a low of "
                f"{lo} degrees. {rain_s}")
    return (f"In {w['city']} right now it's {COND[w['condition']]['en']}, {t} degrees, feels like {feels}. "
            f"Today's high is {hi_} and the low {lo} degrees. {rain_s}")

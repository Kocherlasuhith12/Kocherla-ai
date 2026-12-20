"""Weather tool: intent matching, city extraction, Telugu numbers, wording, and the off switch.

No network: the live API is not called here.
"""
import pytest

from backend.memory.store import Store
from backend.tools import weather
from backend.tools.registry import ToolRegistry
from backend.voice.intents import parse_intent


@pytest.mark.parametrize("text,city,day", [
    ("I need weather report of today in hyderabad", "Hyderabad", "today"),
    ("what's the weather in New Delhi today?", "New Delhi", "today"),
    ("weather for today in vizag", "Visakhapatnam", "today"),
    ("weather in Bangalore tomorrow", "Bengaluru", "tomorrow"),
    ("hyderabad lo weather enti", "Hyderabad", "today"),
    ("repu vijayawada lo varsham padutunda", "Vijayawada", "tomorrow"),
    ("హైదరాబాద్‌లో వాతావరణం ఎలా ఉంది?", "Hyderabad", "today"),
    ("రేపు విశాఖపట్నం వాతావరణం", "Visakhapatnam", "tomorrow"),
    ("दिल्ली में मौसम कैसा है", "Delhi", "today"),
    ("delhi mein mausam kaisa hai", "Delhi", "today"),
    ("what's the weather like today", "", "today"),
    ("ఈ రోజు వాతావరణం ఎలా ఉంది", "", "today"),
])
def test_weather_intent(text, city, day):
    it = parse_intent(text)
    assert it is not None and it.tool == "get_weather"
    assert it.args == {"city": city, "day": day}


@pytest.mark.parametrize("text", [
    "write a python weather app",
    "how do I call a weather api in javascript",
    "what does weather mean",
    "what's the time",
])
def test_not_weather(text):
    it = parse_intent(text)
    assert it is None or it.tool != "get_weather"


@pytest.mark.parametrize("n,words", [
    (0, "సున్నా"), (7, "ఏడు"), (18, "పద్దెనిమిది"), (20, "ఇరవై"), (24, "ఇరవై నాలుగు"),
    (29.4, "ఇరవై తొమ్మిది"), (18.5, "పందొమ్మిది"), (100, "వంద"), (-3, "మైనస్ మూడు"), (250, "250"),
])
def test_te_number(n, words):
    assert weather.te_number(n) == words


@pytest.mark.parametrize("code,cond", [(0, "clear"), (2, "partly"), (3, "overcast"), (45, "fog"), (53, "drizzle"),
                                       (63, "rain"), (81, "rain"), (75, "snow"), (95, "storm"), (None, "clear")])
def test_condition(code, cond):
    assert weather.condition(code) == cond


SAMPLE = {"city": "Hyderabad", "day": "today", "temperature_c": 23.9, "feels_like_c": 23.4, "max_c": 29.2,
          "min_c": 18.5, "rain_chance_pct": 0, "condition": "overcast", "day_condition": "overcast"}


def test_describe_telugu_has_no_digits_or_latin():
    s = weather.describe(SAMPLE, "te")
    assert "హైదరాబాద్" in s and "ఇరవై నాలుగు డిగ్రీలు" in s and "మబ్బు" in s
    assert not any(c.isascii() and c.isalnum() for c in s), s  # the Telugu voice cannot read these


def test_describe_en_hi_and_tomorrow():
    en = weather.describe(SAMPLE, "en")
    assert en.startswith("In Hyderabad right now it's overcast, 24 degrees") and "Rain is unlikely" in en
    hi = weather.describe(SAMPLE, "hi")
    assert "हैदराबाद में" in hi and "24 डिग्री" in hi
    rainy = {**SAMPLE, "day": "tomorrow", "rain_chance_pct": 70, "day_condition": "rain"}
    assert "రేపు" in weather.describe(rainy, "te") and "డెబ్బై శాతం" in weather.describe(rainy, "te")
    assert "70 percent" in weather.describe(rainy, "en")


def test_weather_is_off_by_default_and_never_calls_network(tmp_path, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("network must not be used while weather is off")

    monkeypatch.setattr(weather, "fetch", boom)
    reg = ToolRegistry(Store(tmp_path / "t.db"))
    assert reg.weather_enabled is False
    res = reg.request("get_weather", {"city": "Hyderabad", "day": "today"}, origin="test")
    assert res["status"] == "error" and res["code"] == "weather_off"


def test_weather_on_uses_last_city(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(weather, "fetch", lambda city, day: calls.append((city, day)) or {**SAMPLE, "city": city})
    store = Store(tmp_path / "t.db")
    store.set_setting("weather_enabled", True)
    reg = ToolRegistry(store)
    assert reg.request("get_weather", {"city": "", "day": "today"})["code"] == "weather_no_city"
    assert reg.request("get_weather", {"city": "Guntur", "day": "today"})["status"] == "ok"
    assert reg.request("get_weather", {"city": "", "day": "tomorrow"})["status"] == "ok"
    assert calls == [("Guntur", "today"), ("Guntur", "tomorrow")]

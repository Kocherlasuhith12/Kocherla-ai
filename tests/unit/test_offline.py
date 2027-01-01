"""KOCHERLA without internet (backend/network.py, docs/offline.md): it notices, says so, and does the next best thing.
The connection, the AI model, the music player and the websites are stand-ins here."""
import asyncio
import datetime as dt
import json
import time
import types

import httpx
import pytest

from backend import network as nw
from backend.actions.catalog import DeviceActions
from backend.actions.phrases import ago, phrase
from backend.actions.router import RouteContext, route_rules
from backend.inference import llamacpp_server as ls
from backend.inference.base import InferenceError
from backend.memory.store import Store
from backend.monitoring.alerts import Alerts
from backend.music.hub import MusicHub
from backend.network import INTERNET, LOCAL, NET, NONE, SIGN_IN, Network
from backend.tools import online, weather
from backend.tools.registry import ToolRegistry
from backend.voice.templates import say

from test_ram_saver import _managed, _settings
from test_voice_ahead import talk  # noqa: F401


def without(level=NONE, connects=False):
    NET.look, NET.connects = (lambda: level), (lambda host: connects)


# -- is there internet? -------------------------------------------------------------------------------------------------
def test_windows_is_believed_until_a_site_answers():
    n, tried = Network(), []
    n.look, n.connects = (lambda: INTERNET), (lambda host: tried.append(host))
    assert not n.gone and n.reach("example.org") and tried == []  # with internet nothing is tried
    n.look = lambda: LOCAL
    assert n.gone and not n.reach("a.org") and not n.reach("b.org") and tried == ["a.org"]  # the second one is not waited for
    n._failed_at = time.monotonic() - nw.AGAIN_S
    n.connects = lambda host: True  # Windows is wrong: something blocks its own check
    assert n.reach("a.org") and not n.gone and n.level() == INTERNET
    n.look = lambda: NONE  # the cable is out now: what a site proved before no longer counts
    assert n.gone


def test_it_cannot_say(monkeypatch):
    assert nw.windows_level() in (NONE, LOCAL, INTERNET, SIGN_IN)
    monkeypatch.setattr(nw.socket, "create_connection", lambda *a, **k: (_ for _ in ()).throw(OSError("no route")))
    assert nw.connects("example.org") is False


def test_requests_give_up_at_once_but_not_those_to_this_computer():
    without()
    client = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200)), event_hooks={"request": [NET.before_request]})
    with pytest.raises(httpx.ConnectError, match="no internet"):
        client.get("https://example.org/x")
    assert client.get("http://127.0.0.1:8080/x").status_code == 200
    without(INTERNET)
    assert client.get("https://example.org/x").status_code == 200


def test_every_client_that_goes_online_asks_first(monkeypatch):
    monkeypatch.undo()  # the real clients; nothing is sent with them
    for make in (online._client, weather._client):
        with make() as c:
            assert c.event_hooks["request"] == [NET.before_request] and c.timeout.connect == 8


# -- "is the internet working?" -----------------------------------------------------------------------------------------
@pytest.mark.parametrize("said, about", [
    ("Is the internet working?", "now"), ("is my wifi connected", "now"), ("Do we have internet?", "now"), ("Are you online?", "now"), ("check the internet connection", "now"),
    ("Is there any internet?", "now"), ("internet unda", "now"), ("ఇంటర్నెట్ ఉందా?", "now"), ("ఇంటర్నెట్ పని చేస్తుందా", "now"), ("kya internet chal raha hai", "now"), ("क्या इंटरनेट चल रहा है?", "now"),
    ("Can you work without the internet?", "alone"), ("do you need the internet", "alone"), ("do you work offline", "alone"), ("What can you do without internet?", "alone"),
    ("ఇంటర్నెట్ లేకుండా పని చేస్తావా", "alone"), ("kya tum bina internet ke kaam karte ho", "alone"), ("क्या तुम बिना इंटरनेट के काम कर सकते हो", "alone")])
def test_it_can_be_asked(said, about):
    it = route_rules(said, RouteContext())
    assert it is not None and (it.tool, it.args) == ("internet_status", {"about": about})


@pytest.mark.parametrize("said", ["turn off the wifi", "search the internet for kittens", "what is the internet", "who invented the internet", "internet speed of 5G",
                                  "open the browser", "how does the internet work", "are you there", "google it"])
def test_other_sentences_about_the_internet(said):
    it = route_rules(said, RouteContext())
    assert it is None or it.tool != "internet_status"


def test_the_answers(tmp_path):
    reg = ToolRegistry(Store(tmp_path / "t.db"))
    nw.register_network_actions(reg)

    def ask(level, lang="en", about="now"):
        without(level)
        return phrase("internet_status", reg.request("internet_status", {"about": about}), lang)

    assert ask(INTERNET) == "The internet is working."
    assert ask(NONE).startswith("There's no internet: this computer isn't connected to any network.") and ask(LOCAL).startswith("This computer is connected to a network, but")
    assert "sign in first" in ask(SIGN_IN) and ask(NONE, about="alone").startswith("I work without the internet")
    for lang in ("te", "hi"):
        said = [ask(x, lang) for x in (INTERNET, NONE, LOCAL, SIGN_IN)] + [ask(NONE, lang, "alone")]
        assert len(set(said)) == 5 and not any(c.isascii() and c.isalpha() for c in "".join(said))


# -- weather and news: the last time ------------------------------------------------------------------------------------
TODAY = dt.date.today()


def forecast(request):
    if "geocoding" in request.url.host:
        return httpx.Response(200, json={"results": [{"name": "Hyderabad", "admin1": "Telangana", "country": "India", "latitude": 17.4, "longitude": 78.5}]})
    days = range(int(request.url.params["forecast_days"]))
    return httpx.Response(200, json={
        "current": {"time": "x", "temperature_2m": 26.4, "apparent_temperature": 27, "relative_humidity_2m": 50, "wind_speed_10m": 5, "weather_code": 0},
        "daily": {"time": [(TODAY + dt.timedelta(d)).isoformat() for d in days], "temperature_2m_max": [30 + d for d in days], "temperature_2m_min": [18 + d for d in days],
                  "precipitation_probability_max": [10 * d for d in days], "weather_code": [0, 61, 3, 3, 3, 3, 3]}})


@pytest.fixture
def reg(tmp_path, monkeypatch):
    monkeypatch.setattr(weather, "_client", lambda: httpx.Client(transport=httpx.MockTransport(forecast), event_hooks={"request": [NET.before_request]}))
    weather._geo_cache.clear()
    r = ToolRegistry(Store(tmp_path / "t.db"))
    for k in ("weather_enabled", "news_enabled", "web_search_enabled"):
        r.store.set_setting(k, True)
    return r


def test_the_last_forecast_is_used_and_says_when_it_is_from(reg):
    live = reg.request("get_weather", {"city": "Hyderabad", "day": "today"})["result"]
    assert live["temperature_c"] == 26.4 and "week" not in live and "saved_at" not in live
    without()
    res = reg.request("get_weather", {"city": "hyderabad", "day": "today"})
    assert res["status"] == "ok" and res["result"]["temperature_c"] is None and res["result"]["max_c"] == 30
    said = phrase("get_weather", res, "en")
    assert said.startswith("I can't get the live weather right now. The forecast from today at ") and "Today in Hyderabad: clear skies, a high of 30 and a low of 18 degrees." in said
    assert "Tomorrow in Hyderabad: rain, a high of 31" in phrase("get_weather", reg.request("get_weather", {"day": "tomorrow"}), "en")
    assert "ఈ రోజు హైదరాబాద్ లో ఆకాశం నిర్మలంగా ఉంటుంది" in phrase("get_weather", res, "te") and "आज हैदराबाद में आसमान साफ़ रहेगा" in phrase("get_weather", res, "hi")
    assert reg.request("get_weather", {"city": "Mumbai"})["code"] == "weather_offline"  # never asked about


def test_a_forecast_ends(reg, monkeypatch):
    reg.request("get_weather", {"city": "Hyderabad"})
    without()

    class Later(dt.date):
        ahead = 6

        @classmethod
        def today(cls):
            return TODAY + dt.timedelta(cls.ahead)

    monkeypatch.setattr(weather.dt, "date", Later)
    assert reg.request("get_weather", {})["result"]["max_c"] == 36 and reg.request("get_weather", {"day": "tomorrow"})["code"] == "weather_offline"
    Later.ahead = 7
    assert reg.request("get_weather", {})["code"] == "weather_offline"


def test_five_cities_are_kept_and_erased_with_the_rest(reg):
    for c in ("A", "B", "C", "D", "E", "F", "A"):
        reg.request("get_weather", {"city": c})
    assert list(reg.store.get_setting(weather.SAVED)) == ["a", "f", "e", "d", "c"]
    reg.store.erase_all()
    assert reg.store.get_setting(weather.SAVED) is None


def test_the_last_headlines_are_read_with_their_time(reg, monkeypatch):
    d = DeviceActions(reg, types.SimpleNamespace())
    found = {"topic": "", "lang": "en", "provider": "Google News", "items": [{"title": "Rain is coming", "source": "The Paper", "url": "", "published": None}]}
    monkeypatch.setattr(online, "news_headlines", lambda topic, lang, limit: found)
    assert d.news() == found

    def fails(topic, lang, limit):
        raise online.OnlineError("x", "news_offline")

    monkeypatch.setattr(online, "news_headlines", fails)
    said = phrase("news", {"status": "ok", "result": d.news()}, "en")
    assert said.startswith("I can't get new headlines right now. These are from today at ") and said.endswith("1. Rain is coming, from The Paper.")
    for args in ({"topic": "cricket"}, {"lang": "te"}):  # not what was asked for
        with pytest.raises(Exception, match="x"):
            d.news(**args)
    old = reg.store.get_setting("news_saved")
    old["en"]["saved_at"] -= 2 * 86400
    reg.store.set_setting("news_saved", old)
    with pytest.raises(Exception, match="x"):
        d.news()


def test_when_it_was():
    at = dt.datetime.combine(TODAY, dt.time(9, 40))
    assert ago(at.timestamp(), "en") == "today at 9:40 AM" and ago((at - dt.timedelta(1)).timestamp(), "en") == "yesterday at 9:40 AM"
    three = at - dt.timedelta(3)
    assert ago(three.timestamp(), "en") == f"{three:%A} at 9:40 AM" and ago(at.timestamp(), "hi") == "आज 9:40 बजे" and ago(at.timestamp(), "te").startswith("ఈ రోజు ఉదయం తొమ్మిది")


# -- YouTube, Spotify, Gmail and music ------------------------------------------------------------------------------------
class Library:
    def __init__(self, *songs):
        self.songs = songs

    def search(self, query, language="", favourites=False):
        return [s for s in self.songs if query.lower() in s.lower()]

    def count(self):
        return len(self.songs)


@pytest.fixture
def device(reg):
    d = DeviceActions(reg, types.SimpleNamespace())
    d.hub = hub = MusicHub.__new__(MusicHub)
    hub.index, hub._youtube_allowed = Library("Sample Song"), lambda: True
    hub._verify_start = lambda tracks, start=0: {"track": tracks[0], "verified": True}
    hub.store = reg.store
    return d


def test_a_song_for_youtube_or_spotify_comes_from_the_own_music(device):
    without()  # opening a browser or Spotify would fail the test (conftest.py)
    for tool, call in (("youtube_play", device.youtube_play), ("spotify_open", device.spotify_open)):
        r = call("sample song")
        assert r["mode"] == "own" and r["verified"]
        assert phrase(tool, {"status": "ok", "result": r}, "en") == "There's no internet right now, so I'm playing Sample Song from your own music."


def test_what_cannot_be_done_is_said(device):
    without()
    for call in (lambda: device.youtube_play("another song"), lambda: device.spotify_open("another song"), lambda: device.youtube_open("cats"), device.youtube_open, device.gmail_open):
        with pytest.raises(Exception) as e:
            call()
        assert phrase("x", {"status": "error", "code": e.value.code}, "en") == "There's no internet right now, so I can't open that."


@pytest.mark.parametrize("free_music", [False, True])
def test_youtube_is_not_offered_without_internet(device, free_music):
    device.reg.store.set_setting("music_online_enabled", free_music)
    without()
    with pytest.raises(Exception) as e:
        device.hub.play_request("another song")
    assert e.value.code == "music_no_internet" and "no internet to look for it" in say(e.value.code, "en")


# -- questions -------------------------------------------------------------------------------------------------------------
def ask(t, text):
    async def go():
        await t.on_text(json.dumps({"type": "text", "text": text}))
        await t.finish()

    asyncio.run(go())


@pytest.fixture
def chat(talk):  # noqa: F811
    t = talk()
    t.s.tools = types.SimpleNamespace(web_search_enabled=True, auto_web_search=True, serpapi_api_key="", brave_api_key="k",
                                      request=lambda tool, args, source: {"status": "error", "code": "websearch_offline", "error": "x"})
    t.model.words = "It is Mount Everest."
    return t


@pytest.mark.parametrize("said", ["search the web for the highest mountain", "what is the population of India"])
def test_a_search_becomes_an_answer_of_the_local_model_which_says_so(chat, said):
    ask(chat, said)
    prompt = chat.model.asked[-1][-1].content
    assert prompt.endswith(said) and "If you do not know it, say so, and do not guess." in prompt
    want = "I can't search the web right now, so this is what I know myself. It is Mount Everest."
    assert chat.got("assistant_done")[0]["text"] == want and " ".join(chat.voice.said) == want
    assert "".join(m["text"] for m in chat.got("assistant_delta")) == want
    ask(chat, "why is that")  # an ordinary question is answered as always, and the next one does not see that note
    assert chat.got("assistant_done")[1]["text"] == "It is Mount Everest." and "do not guess" not in str(chat.model.asked[-1])


def test_neither_the_web_nor_the_model(chat):
    chat.model.error = InferenceError("llamacpp", "gone")
    ask(chat, "search the web for the highest mountain")
    assert chat.voice.said == ["I can't search the web right now, so this is what I know myself.", say("llm_error", "en")]


# -- told by itself ------------------------------------------------------------------------------------------------------------
@pytest.fixture
def room(tmp_path, monkeypatch):
    from test_alerts import Window

    win = Window()
    store = Store(tmp_path / "t.db")
    s = types.SimpleNamespace(store=store, sessions={win}, phone=None, music=None, monitor=types.SimpleNamespace(battery=lambda: None),
                              tools=types.SimpleNamespace(web_search_enabled=False, weather_enabled=True, news_enabled=False))
    a = Alerts(s)

    def look(level, times=2):
        without(level)
        for _ in range(times):
            asyncio.run(a.check())
        said, win.said = win.said, []
        return said

    return types.SimpleNamespace(s=s, a=a, look=look, win=win)


def test_gone_and_back_are_told_once(room):
    assert room.look(INTERNET) == []
    assert room.look(LOCAL, times=1) == [] and room.look(INTERNET) == []  # Wi-Fi changed the channel: not worth a word
    assert room.look(NONE) == [say("net_gone", "en")] and room.look(LOCAL) == room.look(NONE, times=5) == []
    assert room.look(INTERNET) == ["The internet is back."] and room.look(INTERNET) == []
    assert room.look(NONE) == [] and room.look(INTERNET) == []  # again so soon: not told, and so its end is not told either
    room.a.net_at -= 1000
    assert room.look(NONE) == [say("net_gone", "en")]


def test_nobody_is_told_who_does_not_need_it(room):
    room.s.tools.weather_enabled = False  # nothing here uses the internet
    assert room.look(NONE) == []
    room.s.tools.weather_enabled = True
    room.s.store.set_setting("proactive_alerts", False)
    assert room.look(NONE) == []
    room.s.store.set_setting("proactive_alerts", True)
    room.win.free = False  # in the middle of an answer: afterwards
    assert room.look(NONE) == []
    room.win.free = True
    assert room.look(NONE) == [say("net_gone", "en")]


# -- the AI server ends by itself --------------------------------------------------------------------------------------------------
def test_the_ai_server_starts_again(tmp_path, monkeypatch):
    m, starts = _managed(tmp_path, monkeypatch)
    assert not m.asleep
    m.proc.poll = lambda: 3  # ended by itself
    assert m.asleep and not m.running()

    async def two():
        return await asyncio.gather(m.wake(), m.wake())

    assert sorted(asyncio.run(two())) == [False, True] and starts == [1] and m.running() and not m.asleep


def test_a_server_that_was_never_started_is_not_asleep(tmp_path):
    assert not ls.ManagedLlamaServer(_settings(tmp_path)).asleep


@pytest.mark.parametrize("said", ["what is the price of gold", "search the web for the latest news about ISRO", "who is the chief minister of Telangana", "google who won the match", "petrol dhara web lo search cheyyi"])
def test_what_changes_often_is_not_guessed(chat, said):
    ask(chat, said)
    assert chat.model.asked == [] and len(chat.voice.said) >= 1
    assert chat.got("assistant_done")[0]["text"] in {say("no_search_changes", x) for x in ("en", "te", "hi")} | {say("no_search_changes", "en").replace("now, and", "now, sir, and")}

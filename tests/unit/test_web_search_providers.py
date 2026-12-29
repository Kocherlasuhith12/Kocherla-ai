"""Google (SerpApi) and Brave Search providers, their order and monthly limits, and auto search.

All HTTP is faked with httpx.MockTransport: no request leaves the machine and no key is needed.
The response shapes follow SerpApi's and Brave's documentation."""
from __future__ import annotations

import httpx
import pytest

from backend.actions.autosearch import auto_search_query, followup_query, is_search_followup
from backend.actions.commands import parse_command
from backend.tools import online

SERP_OK = {
    "answer_box": {"type": "organic_result", "title": "Crime rate in India", "snippet": "The crime rate was 448.3 in 2023.",
                   "link": "https://ncrb.gov.in/"},
    "organic_results": [
        {"title": "Crime in India 2023", "link": "https://ncrb.gov.in/report", "snippet": "NCRB <b>report</b> for 2023.",
         "date": "Sep 30, 2025"},
        {"title": "Statista", "link": "https://statista.com/x", "snippet": "Crime rate by state."},
    ],
}
BRAVE_OK = {"web": {"results": [{"title": "Crime in <strong>India</strong>", "url": "https://example.org/crime",
                                 "description": "Rate &amp; totals for <strong>2023</strong>.", "age": "2 months ago"}]}}
WIKI_SEARCH = {"query": {"search": [{"title": "Crime in India"}]}}
WIKI_PAGES = {"query": {"pages": [{"title": "Crime in India", "extract": "Crime in India is recorded by NCRB.",
                                   "fullurl": "https://en.wikipedia.org/wiki/Crime_in_India"}]}}


def fake(monkeypatch, serp=None, brave=None, calls=None):
    """Route requests to canned answers; ``serp``/``brave`` are (status, json)."""
    calls = calls if calls is not None else []

    def handler(req: httpx.Request) -> httpx.Response:
        calls.append(req)
        host = req.url.host
        if host == "serpapi.com":
            st, body = serp or (200, SERP_OK)
            return httpx.Response(st, json=body)
        if host == "api.search.brave.com":
            st, body = brave or (200, BRAVE_OK)
            return httpx.Response(st, json=body)
        if host.endswith("wikipedia.org"):
            return httpx.Response(200, json=WIKI_PAGES if "prop" in req.url.params else WIKI_SEARCH)
        if host == "api.duckduckgo.com":
            return httpx.Response(200, json={})
        return httpx.Response(404)

    monkeypatch.setattr(online, "_client", lambda: httpx.Client(transport=httpx.MockTransport(handler)))
    return calls


def test_serpapi_is_used_first_with_google_params(monkeypatch):
    calls = fake(monkeypatch)
    used = []
    r = online.web_search("crime rate in India", "en", serpapi_key="s" * 64, brave_key="b" * 30, used=used.append)
    assert r["provider"] == "serpapi" and used == ["serpapi"]
    assert [c.url.host for c in calls] == ["serpapi.com"]  # Brave and Wikipedia not asked
    p = calls[0].url.params
    assert (p["engine"], p["gl"], p["hl"], p["google_domain"]) == ("google", "in", "en", "google.co.in")
    assert r["results"][0]["text"] == "The crime rate was 448.3 in 2023."  # answer box first
    assert r["results"][1]["text"] == "Sep 30, 2025: NCRB report for 2023."  # date kept, HTML removed
    assert {x["source"] for x in r["results"]} == {"Google (via SerpApi)"}


def test_serpapi_language_follows_the_question(monkeypatch):
    calls = fake(monkeypatch)
    online.web_search("బంగారం ధర", "te", serpapi_key="s" * 64)
    assert calls[0].url.params["hl"] == "te"


def test_brave_is_the_backup_when_serpapi_is_used_up(monkeypatch):
    calls = fake(monkeypatch, serp=(429, {"error": "Your account has run out of searches."}))
    r = online.web_search("crime rate in India", serpapi_key="s" * 64, brave_key="b" * 30)
    assert r["provider"] == "brave" and r["skipped"] == ["serpapi: websearch_quota"]
    assert calls[1].headers["X-Subscription-Token"] == "b" * 30
    assert r["results"][0] == {"title": "Crime in India", "text": "2 months ago: Rate & totals for 2023.",
                               "url": "https://example.org/crime", "source": "Brave Search"}


def test_monthly_limit_skips_a_provider_without_sending(monkeypatch):
    calls = fake(monkeypatch)
    r = online.web_search("crime rate", serpapi_key="s" * 64, brave_key="b" * 30, allow=lambda p: p != "serpapi")
    assert r["provider"] == "brave" and [c.url.host for c in calls] == ["api.search.brave.com"]
    assert r["skipped"] == ["serpapi: monthly limit reached"]


def test_wikipedia_only_when_neither_key_can_answer(monkeypatch):
    calls = fake(monkeypatch, serp=(401, {"error": "Invalid API key."}), brave=(401, {}))
    r = online.web_search("crime in India", serpapi_key="s" * 64, brave_key="b" * 30)
    assert r["provider"] == "wikipedia" and r["skipped"] == ["serpapi: websearch_key", "brave: websearch_key"]
    assert r["results"][0]["source"] == "Wikipedia (en)"
    hosts = [c.url.host for c in calls]
    assert hosts[:2] == ["serpapi.com", "api.search.brave.com"]


def test_no_keys_behaves_as_before(monkeypatch):
    calls = fake(monkeypatch)
    r = online.web_search("crime in India")
    assert r["provider"] == "wikipedia" and "serpapi.com" not in [c.url.host for c in calls]


def test_errors_never_contain_the_key(monkeypatch):
    fake(monkeypatch, serp=(500, {}), brave=(403, {}))
    monkeypatch.setattr(online, "_free_search", lambda q, lang="en": (_ for _ in ()).throw(
        online.OnlineError("Could not reach the search services.", "websearch_offline")))
    with pytest.raises(online.OnlineError) as e:
        online.web_search("x y z", serpapi_key="SECRETKEY" * 8, brave_key="BRAVESECRET" * 3)
    assert "SECRET" not in str(e.value)


def test_web_search_tool_counts_usage_and_respects_limits(tmp_path, monkeypatch):
    from backend.actions.catalog import register_device_actions
    from backend.actions.media import LocalPlayer, MediaActions, MusicLibrary
    from backend.config import get_settings
    from backend.memory.store import Store
    from backend.tools.registry import ToolRegistry

    calls = fake(monkeypatch)
    reg = ToolRegistry(Store(tmp_path / "t.db"))
    register_device_actions(reg, MediaActions(MusicLibrary(lambda: []), LocalPlayer()))
    reg.store.set_setting("web_search_enabled", True)
    reg.store.set_setting("serpapi_api_key", "s" * 64)
    reg.store.set_setting("brave_api_key", "b" * 30)
    res = reg.request("web_search", {"query": "crime rate in India"}, "test")
    assert res["status"] == "ok" and res["result"]["provider"] == "serpapi"
    assert reg.search_usage()["serpapi"] == 1
    # at the limit: SerpApi is skipped, Brave answers
    u = reg.search_usage()
    reg.store.set_setting("search_usage", {**u, "serpapi": get_settings().serpapi_monthly_limit})
    calls.clear()
    res = reg.request("web_search", {"query": "crime rate in India"}, "test")
    assert res["result"]["provider"] == "brave" and [c.url.host for c in calls] == ["api.search.brave.com"]
    assert reg.search_usage()["brave"] == 1
    # a new month starts from zero
    reg.store.set_setting("search_usage", {"month": "1999-01", "serpapi": 999, "brave": 999})
    assert reg.search_usage()["serpapi"] == 0


def test_keys_are_saved_but_never_returned(app_client):
    r = app_client.put("/api/tools/settings", json={"serpapi_api_key": "a1" * 32, "brave_api_key": "BSA" + "x" * 27})
    assert r.status_code == 200
    body = r.json()
    assert body["serpapi_api_key_set"] and body["brave_api_key_set"]
    assert "a1" * 32 not in r.text and "BSA" + "x" * 27 not in r.text
    assert body["search_usage"]["limits"] == {"serpapi": 250, "brave": 900}
    assert app_client.put("/api/tools/settings", json={"serpapi_api_key": "not a key!"}).status_code == 400
    assert app_client.put("/api/tools/settings", json={"brave_api_key": ""}).json()["brave_api_key_set"] is False
    audit = app_client.get("/api/tools/audit?limit=20").text
    assert "a1" * 32 not in audit


@pytest.mark.parametrize("text,query", [
    ("search crime rate in India", "crime rate in India"),
    ("search for crime in India", "crime in India"),
    ("google gold rate in hyderabad", "gold rate in hyderabad"),
])
def test_search_commands(text, query):
    it = parse_command(text)
    assert it is not None and it.tool == "web_search" and it.args["query"] == query


@pytest.mark.parametrize("text", ["search my files for invoices", "search notes for milk", "search youtube for songs",
                                  "search the music folder"])
def test_search_of_own_things_is_not_a_web_search(text):
    it = parse_command(text)
    assert it is None or it.tool != "web_search"


@pytest.mark.parametrize("text", [
    "What is the crime rate in India?", "What is the current price of gold in Hyderabad?", "Who won the IPL 2026 final?",
    "who is the chief minister of Telangana", "tell me the gold rate in Hyderabad", "What is the inflation rate in the US?",
    "భారతదేశంలో నేరాల రేటు ఎంత?", "ఈ రోజు బంగారం ధర ఎంత?", "తెలంగాణ ముఖ్యమంత్రి ఎవరు?", "నాలుగు రాష్ట్రాల జనాభా ఎంత?",
    "भारत में अपराध दर कितनी है?", "मुझे बताओ आज सोने का दाम क्या है", "petrol price entha hyderabad lo",
])
def test_auto_search_takes_current_fact_questions(text):
    assert auto_search_query(text)


@pytest.mark.parametrize("text", [
    "What is my doctor's number?", "what time is it", "what is the weather today", "Explain photosynthesis",
    "What is love?", "how are you today", "ఈ రోజు ఎలా ఉంది నీకు?", "నా నోట్స్ చూపించు", "मेरा अगला रिमाइंडर क्या है?",
    "what is 25 times 4", "tell me a story", "what is the rate of my salary hike", "आप कैसे हो आज",
])
def test_auto_search_leaves_personal_and_chat_alone(text):
    assert auto_search_query(text) is None


@pytest.mark.parametrize("text,query", [
    ("I need to see the crime rate of India.", "the crime rate of India"),
    ("I want to know the gold price today", "the gold price today"),
    ("I need to know who won the IPL 2026", "who won the IPL 2026"),
])
def test_auto_search_takes_requests_worded_as_statements(text, query):
    assert auto_search_query(text) == query


@pytest.mark.parametrize("text", ["I need to see my bank balance", "I want to sleep now", "I want to know about you",
                                  "I need to see my notes"])
def test_statement_requests_about_the_user_stay_local(text):
    assert auto_search_query(text) is None


@pytest.mark.parametrize("text", ["Help from Google.", "google it", "take help from Google", "search it on google",
                                  "look it up", "search online", "గూగుల్ లో వెతుకు", "गूगल पर देखो", "Google lo vetuku"])
def test_search_followups(text):
    assert is_search_followup(text)


@pytest.mark.parametrize("text", ["search google for cricket", "I love google", "what is google", "open google",
                                  "who founded google"])
def test_not_search_followups(text):
    assert not is_search_followup(text)


def test_followup_query_uses_the_earlier_question():
    assert followup_query("I need to see the crime rate of India.") == "the crime rate of India"
    assert followup_query("tell me the population of Hyderabad") == "the population of Hyderabad"
    assert followup_query("google it") is None
    assert followup_query("") is None


def test_voice_followup_searches_the_previous_question_not_the_word_it():
    import asyncio
    import types

    from backend.inference.base import ChatMessage
    from backend.voice.session import Turn, VoiceSession

    calls, replies = [], []

    class Tools:
        def request(self, tool, args, source):
            calls.append((tool, args))
            return {"status": "ok", "result": {"query": args["query"], "provider": "serpapi", "results": []}}

    vs = VoiceSession.__new__(VoiceSession)
    vs.s = types.SimpleNamespace(tools=Tools(), llm_router=None, llm_router_enabled=False, media=None, devices=None)
    vs.history = [ChatMessage("user", "I need to see the crime rate of India."),
                  ChatMessage("assistant", "I do not have real-time access.")]

    async def emit(*a, **k):
        pass

    async def llm_reply(text, lang, style, turn, search=None):
        replies.append((text, search["query"]))

    vs.emit, vs._llm_reply, vs._route_ctx = emit, llm_reply, lambda: None
    turn = Turn.__new__(Turn)
    turn.metrics = {}
    assert asyncio.run(vs._handle_intent("google it", "en", turn)) is True
    assert calls == [("web_search", {"query": "the crime rate of India"})]
    assert replies == [("I need to see the crime rate of India.", "the crime rate of India")]
    assert turn.metrics["router"] == "search_followup"


def test_auto_search_never_takes_the_benchmark_conversation_sentences():
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[2] / "benchmarks" / "datasets"
    for ds in ("voice_commands.json", "voice_commands_heldout.json"):
        for c in json.loads((root / ds).read_text(encoding="utf-8"))["commands"]:
            if c["expect"] is None:
                assert auto_search_query(c["text"]) is None, c["text"]


def test_spoken_source_names():
    from backend.actions.phrases import search_phrase, spoken_source

    assert spoken_source("Google (via SerpApi)") == "Google"
    assert spoken_source("Google (via SerpApi)", "te") == "గూగుల్"
    r = {"results": [{"title": "t", "text": "The crime rate was 448.3 in 2023. More.", "url": "u",
                      "source": "Google (via SerpApi)"}]}
    assert search_phrase(r, "en") == "According to Google: The crime rate was 448.3 in 2023. More."


def test_system_messages_are_merged_for_strict_chat_templates():
    """Gemma's template in llama.cpp refuses a second system message (live error on 2026-12-29)."""
    from backend.inference.base import ChatMessage, merge_system

    msgs = [ChatMessage("system", "persona"), ChatMessage("system", "results"), ChatMessage("user", "q"),
            ChatMessage("assistant", "a"), ChatMessage("user", "q2")]
    out = merge_system(msgs)
    assert [m.role for m in out] == ["system", "user", "assistant", "user"]
    assert out[0].content == "persona\n\nresults"
    assert merge_system([ChatMessage("user", "hi")]) == [ChatMessage("user", "hi")]


def test_openai_compat_sends_one_system_message(monkeypatch):
    import asyncio
    import json as _json

    from backend.inference.base import ChatMessage, GenerationOptions
    from backend.inference.providers.openai_compat import OpenAICompatProvider

    sent = {}

    def handler(req):
        sent.update(_json.loads(req.content))
        return httpx.Response(200, text="data: [DONE]\n\n", headers={"content-type": "text/event-stream"})

    p = OpenAICompatProvider("llamacpp", "http://127.0.0.1:8080/v1")
    monkeypatch.setattr(p, "_client", lambda: httpx.AsyncClient(base_url=p.base_url,
                                                                transport=httpx.MockTransport(handler)))

    async def run():
        async for _ in p.stream_generate("m", [ChatMessage("system", "a"), ChatMessage("system", "b"),
                                               ChatMessage("user", "q")], GenerationOptions(), "r1"):
            pass

    asyncio.run(run())
    assert [m["role"] for m in sent["messages"]] == ["system", "user"]

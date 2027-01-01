"""Action engine: schemas, permissions, verification semantics, routing, routines and phrases.

No device is touched here (no audio, no volume, no apps): real effects are covered by
tests/integration/test_device_actions.py.
"""
import asyncio
import json
from pathlib import Path

import pytest

from backend.actions import phrases
from backend.actions.catalog import register_device_actions
from backend.actions.commands import find_number, parse_command
from backend.actions.media import LocalPlayer, MediaActions, MusicLibrary, Track
from backend.actions.router import RouteContext, looks_like_command, route, route_rules
from backend.actions.routines import DEFAULT_ROUTINES, match_routine, validate_routine
from backend.actions.schema import SchemaError, validate
from backend.learning import register_learning_actions
from backend.memory.store import Store
from backend.tools.registry import Tool, ToolRegistry

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def reg(tmp_path):
    r = ToolRegistry(Store(tmp_path / "t.db"))
    register_device_actions(r, MediaActions(MusicLibrary(lambda: []), LocalPlayer()))
    register_learning_actions(r, r.store).book._lookup = lambda: None  # without the offline dictionary
    return r


# -- schemas ------------------------------------------------------------------------
def test_schema_validation():
    params = {"level": {"type": "integer", "minimum": 0, "maximum": 100},
              "action": {"type": "string", "enum": ["pause", "next"]}, "q": {"type": "string", "maxLength": 5}}
    assert validate({"level": "40", "action": "pause"}, params, ["level"]) == {"level": 40, "action": "pause"}
    for bad in ({"level": 140}, {"level": 4.5}, {"level": True}, {"level": 1, "action": "rm"},
                {"level": 1, "q": "toolong"}, {"level": 1, "shell": "x"}, {}):
        with pytest.raises(SchemaError):
            validate(bad, params, ["level"])


def test_registry_rejects_bad_args_and_audits(reg):
    res = reg.request("volume_set", {"level": 500})
    assert res["status"] == "error" and res["code"] == "bad_args"
    assert reg.store.audit_entries()[0]["status"] == "rejected"


def test_function_specs_are_mcp_style(reg):
    specs = {s["name"]: s for s in reg.function_specs()}
    assert specs["volume_set"]["parameters"]["properties"]["level"]["maximum"] == 100
    assert specs["volume_set"]["parameters"]["required"] == ["level"]
    assert specs["media_control"]["parameters"]["properties"]["action"]["enum"] == \
        ["pause", "resume", "next", "previous", "stop"]
    assert all(s["parameters"]["additionalProperties"] is False for s in specs.values())


# -- verification semantics ----------------------------------------------------------------
def test_unverified_result_is_never_ok(reg):
    reg.register(Tool("fake_effect", "test", {}, lambda: {"verified": False, "verification": "not seen"},
                      verifies=True))
    reg.register(Tool("fake_no_report", "test", {}, lambda: {"done": True}, verifies=True))
    reg.register(Tool("fake_good", "test", {}, lambda: {"verified": True, "verification": "seen"}, verifies=True))
    assert reg.request("fake_effect")["status"] == "unverified"
    assert reg.request("fake_no_report")["status"] == "unverified"
    ok = reg.request("fake_good")
    assert ok["status"] == "ok" and ok["verified"] is True
    assert [e["status"] for e in reg.store.audit_entries()][:3] == ["ok", "unverified", "unverified"]


def test_unverified_phrase_does_not_claim_success():
    res = {"status": "unverified", "result": {"key": "play_pause"}, "verification": "sent"}
    assert "sent" in phrases.phrase("media_control", res, "en").lower()
    res2 = {"status": "unverified", "result": {"closed": "notepad"}, "verification": "still open"}
    assert "still open" in phrases.phrase("close_app", res2, "en")


def test_close_app_needs_confirmation_and_apps_must_be_enabled(reg):
    r = reg.request("close_app", {"app": "notepad"})
    assert r["status"] == "needs_confirmation"
    reg.store.set_setting("enabled_apps", [])
    out = reg.confirm(r["action_id"])
    assert out["status"] == "error" and out["code"] == "app_disabled"


def test_media_control_without_kocherla_player_is_unverified_media_key(reg, monkeypatch):
    from backend.actions import system

    sent = []
    monkeypatch.setattr(system, "media_key", lambda k: sent.append(k) or {"key": k, "verified": False,
                                                                          "verification": "media key sent"})
    res = reg.request("media_control", {"action": "pause"})
    assert sent == ["play_pause"] and res["status"] == "unverified"


def test_music_errors(reg):
    res = reg.request("media_play", {"query": "anything"})
    assert res["status"] == "error" and res["code"] == "music_empty"


def test_youtube_permission(reg, monkeypatch):
    from backend.actions import system

    monkeypatch.setattr(system, "open_url", lambda url: {"url": url, "verified": True, "verification": "x"})
    ok = reg.request("youtube_open", {"query": "telugu news"})
    assert ok["status"] == "ok" and ok["result"]["url"].endswith("search_query=telugu+news")
    reg.store.set_setting("youtube_enabled", False)
    assert reg.request("youtube_open", {"query": "x"})["code"] == "youtube_off"


def test_timer_and_alarm_are_saved(reg):
    t = reg.request("set_timer", {"minutes": 5, "label": "tea"})
    assert t["status"] == "ok" and t["verified"]
    a = reg.request("set_alarm", {"at": "06:30"})
    assert a["status"] == "ok"
    assert reg.request("set_alarm", {"at": "25:00"})["code"] == "bad_args"
    assert len(reg.store.list_reminders()) == 2


# -- library search --------------------------------------------------------------------------
def test_library_search(tmp_path):
    lib = MusicLibrary(lambda: [])
    lib.tracks = [Track("C:/m/telugu/Samajavaragamana.mp3", "Samajavaragamana", "Sid Sriram", "Ala Vaikunthapurramuloo"),
                  Track("C:/m/hindi/Kesariya.mp3", "Kesariya", "Arijit Singh", "Brahmastra"),
                  Track("C:/m/lofi/rain.mp3", "Rainy night", "", "Lofi beats")]
    lib.scanned_at = 9e18
    assert lib.search("arijit songs")[0].title == "Kesariya"
    assert lib.search("samajavaragamana")[0].artist == "Sid Sriram"
    assert lib.search("lofi")[0].title == "Rainy night"
    assert lib.search("telugu")[0].title == "Samajavaragamana"  # folder name
    assert len(lib.search("")) == 3
    assert lib.search("metallica") == []


# -- routing ----------------------------------------------------------------------------------
def _load(name):
    return json.loads((ROOT / "benchmarks" / "datasets" / f"{name}.json").read_text(encoding="utf-8"))["commands"]


@pytest.mark.parametrize("dataset", ["voice_commands", "voice_commands_heldout"])
def test_benchmark_commands_route_correctly(dataset):
    import scripts.bench_commands as bench

    ctx = RouteContext(routines=DEFAULT_ROUTINES)
    wrong = [c["text"] for c in _load(dataset) if not bench.matches(route_rules(c["text"], ctx), c["expect"])]
    assert wrong == []


def test_bare_play_resumes_when_paused_else_shuffles():
    assert parse_command("play", player_paused=True).args == {"action": "resume"}
    assert parse_command("play", player_paused=False).args == {"query": "", "shuffle": True}


def test_numbers():
    assert find_number("volume ఇరవై ఐదు పెట్టు") == 25
    assert find_number("पचास") == 50
    assert find_number("set it to 70 percent") == 70
    assert find_number("a song") is None


def test_llm_gate():
    assert looks_like_command("naaku manchi melody songs vinipinchu")
    assert not looks_like_command("my friend told me to open a bakery")
    assert not looks_like_command("which is better, spotify or youtube music?")
    assert not looks_like_command("how do I play music in python")
    assert not looks_like_command(" ".join(["play"] * 20))


def test_llm_router_choice_is_validated(reg):
    class FakeLLM:
        last = {}

        async def classify(self, text):
            from backend.voice.intents import Intent

            return Intent("tool", "volume_set", {"level": 900})

    it, how = asyncio.run(route("konchem sound penchu please now", RouteContext(), None))
    assert how == "rules"
    it, how = asyncio.run(route("unmatched command please pettu", RouteContext(), FakeLLM()))
    assert how == "llm"
    from backend.tools.registry import ToolError

    with pytest.raises(ToolError):
        reg.check(it.tool, it.args)  # the session treats this as conversation


# -- routines --------------------------------------------------------------------------------
@pytest.mark.parametrize("text,rid", [
    ("good morning", "good_morning"), ("Good morning Kocherla!", "good_morning"), ("శుభోదయం", "good_morning"),
    ("coding mode on", "coding_mode"), ("కోడింగ్ మోడ్ ఆన్ చేయి", "coding_mode"), ("कोडिंग मोड चालू करो", "coding_mode"),
    ("study mode shuru karo", "study_mode"), ("good night", "good_night"),
])
def test_routine_triggers(text, rid):
    assert match_routine(text, DEFAULT_ROUTINES)["id"] == rid


@pytest.mark.parametrize("text", ["good morning, can you explain recursion?", "what is coding mode in vim",
                                  "I said good night to my friend"])
def test_routine_not_triggered_by_conversation(text):
    assert match_routine(text, DEFAULT_ROUTINES) is None


def test_default_routines_are_valid(reg):
    for r in DEFAULT_ROUTINES:
        validate_routine(r, reg.tools)


def test_routine_validation_rejects_bad_steps(reg):
    base = {"id": "x", "name": "X", "triggers": ["x mode"]}
    for steps in ([{"tool": "run_routine", "args": {"routine": "x"}}], [{"tool": "run_shell", "args": {}}],
                  [{"tool": "volume_set", "args": {"level": 900}}], [], [{"say": {"fr": "bonjour"}}]):
        with pytest.raises(ValueError):
            validate_routine({**base, "steps": steps}, reg.tools)


def test_routine_opens_apps_without_asking(reg, monkeypatch):
    from backend.actions import system

    calls = []
    monkeypatch.setattr(system, "set_volume", lambda level: calls.append(("vol", level)) or
                        {"level": level, "verified": True, "verification": "read back"})
    monkeypatch.setattr(system, "open_app", lambda app: calls.append(("open", app)) or
                        {"opened": app, "verified": True, "verification": "process seen"})
    reg.store.set_setting("enabled_apps", ["vscode"])
    out = reg.request("run_routine", {"routine": "coding_mode"})
    assert out["status"] == "ok"  # opening an approved app does not ask
    assert ("open", "vscode") in calls and ("vol", 30) in calls
    steps = out["result"]["steps"]
    assert any(s.get("skipped") for s in steps)  # music: library empty -> optional step skipped
    assert "Coding mode on." in phrases.phrase("run_routine", out, "en")


def test_routine_with_a_step_that_asks_asks_once(reg, monkeypatch):
    from backend.actions import system

    calls = []
    monkeypatch.setattr(system, "set_volume", lambda level: calls.append(("vol", level)) or
                        {"level": level, "verified": True, "verification": "read back"})
    monkeypatch.setattr(system, "close_app", lambda app: calls.append(("close", app)) or
                        {"closed": app, "verified": True, "verification": "process gone"})
    reg.store.set_setting("enabled_apps", ["vscode"])
    reg.tools["run_routine"].fn.__self__.save_routines([{"id": "wrap_up", "name": "Wrap Up", "triggers": ["wrap up"],
        "steps": [{"tool": "close_app", "args": {"app": "vscode"}}, {"tool": "volume_set", "args": {"level": 20}}]}])
    r = reg.request("run_routine", {"routine": "wrap_up"})
    assert r["status"] == "needs_confirmation" and "close app vscode" in r["summary"]
    assert calls == []  # nothing runs before the user says yes
    out = reg.confirm(r["action_id"])
    assert out["status"] == "ok" and ("close", "vscode") in calls and ("vol", 20) in calls


def test_routine_without_sensitive_steps_runs_directly(reg, monkeypatch):
    from backend.actions import system

    monkeypatch.setattr(system, "set_volume", lambda level: {"level": level, "verified": True, "verification": ""})
    out = reg.request("run_routine", {"routine": "good_night"})
    assert out["status"] == "ok"


def test_good_morning_briefing_reads_tasks_and_news(reg, monkeypatch):
    from backend.actions import system
    from backend.tools import online

    asked = []
    monkeypatch.setattr(system, "set_volume", lambda level: {"level": level, "verified": True, "verification": ""})
    monkeypatch.setattr(online, "news_headlines", lambda topic, lang, limit=5: asked.append(lang) or {
        "provider": "google", "lang": lang, "topic": "",
        "items": [{"title": f"Headline {i}", "source": "Paper"} for i in range(1, 6)]})
    reg.store.set_setting("news_enabled", True)
    reg.store.add_task("call the bank")
    out = reg.request("run_routine", {"routine": "good_morning", "lang": "hi"})
    assert out["status"] == "ok" and asked == ["hi"]  # the news follows the reply language
    said = phrases.phrase("run_routine", out, "en")
    assert "call the bank" in said and "Headline 3" in said and "Headline 4" not in said  # top 3 only


@pytest.mark.parametrize("text", ["good afternoon", "Good evening Kocherla", "శుభ సాయంత్రం", "शुभ दोपहर",
                                  "गुड इवनिंग"])
def test_afternoon_and_evening_start_the_briefing(text):
    assert match_routine(text, DEFAULT_ROUTINES)["id"] == "good_morning"


@pytest.mark.parametrize("hour,en,te", [(8, "Good morning!", "శుభోదయం!"), (14, "Good afternoon!", "శుభ మధ్యాహ్నం!"),
                                        (20, "Good evening!", "శుభ సాయంత్రం!"), (1, "Hello!", "నమస్కారం!")])
def test_briefing_greets_by_the_clock(reg, monkeypatch, hour, en, te):
    from datetime import datetime

    from backend.actions import system
    from backend.voice import greetings

    monkeypatch.setattr(system, "set_volume", lambda level: {"level": level, "verified": True, "verification": ""})
    real = greetings.briefing_opener
    monkeypatch.setattr(greetings, "briefing_opener", lambda now=None: real(datetime(2026, 12, 29, hour, 5)))
    out = reg.request("run_routine", {"routine": "good_morning"})  # said "good morning", whatever the time
    assert phrases.phrase("run_routine", out, "en").startswith(en)
    assert phrases.phrase("run_routine", out, "te").startswith(te)


def test_by_time_survives_saving_the_routine(reg):
    clean = validate_routine(DEFAULT_ROUTINES[0], reg.tools)
    assert clean["steps"][0].get("by_time") is True


def test_good_morning_skips_news_while_it_is_off(reg, monkeypatch):
    from backend.actions import system

    monkeypatch.setattr(system, "set_volume", lambda level: {"level": level, "verified": True, "verification": ""})
    out = reg.request("run_routine", {"routine": "good_morning"})
    news = next(s for s in out["result"]["steps"] if s.get("tool") == "news")
    assert out["status"] == "ok" and news.get("skipped")
    assert "no open tasks" in phrases.phrase("run_routine", out, "en").lower() or "task" in \
        phrases.phrase("run_routine", out, "en").lower()


# -- phrases ------------------------------------------------------------------------------
def test_telugu_phrases_have_no_digits():
    import datetime as dt

    now = dt.datetime(2026, 12, 20, 18, 45)
    s = phrases.phrase("get_time", {"status": "ok", "result": {"iso": now.isoformat()}}, "te")
    assert "సాయంత్రం ఆరు గంటల నలభై ఐదు నిమిషాలు" in s and not any(c.isdigit() for c in s)
    s = phrases.phrase("volume_set", {"status": "ok", "result": {"level": 40}}, "te")
    assert "నలభై" in s and not any(c.isdigit() for c in s)
    s = phrases.phrase("set_timer", {"status": "ok", "result": {"minutes": 5}}, "te")
    assert "ఐదు నిమిషాల" in s


def test_confirm_question_is_localised():
    assert phrases.confirm_summary("open_app", {"app": "notepad"}, "te") == "నోట్‌ప్యాడ్ ఓపెన్"
    assert phrases.confirm_summary("close_app", {"app": "chrome"}, "hi") == "क्रोम को बंद"

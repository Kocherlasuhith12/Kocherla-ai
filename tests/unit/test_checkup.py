"""The system check (backend/checkup): what it finds, which apps it offers to close, and what "close them all" may do.
No real program is looked at or closed: the apps here are made up."""
import asyncio
import json
import re
import time
import types

import pytest

from backend.actions.system import ActionError
from backend.checkup import AppWatch, Checkup, apps_answer, check_phrase, checks, closed_phrase, programs, register_check_actions
from backend.config import Settings
from backend.memory.store import Store
from backend.security.center import SecurityCenter
from backend.security.context import current_device
from backend.tools.registry import ToolRegistry
from backend.voice import session as vs
from backend.voice.intents import parse_intent

HOUR = 3600.0
REAL = programs.running_apps  # before the fixture of conftest.py replaces it


# -- the sentences ----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("said", [
    "check the system checks", "Check the system.", "system check", "run a system check", "do a full system check now", "please check my laptop",
    "check everything", "how is my system?", "is my laptop okay", "why is my laptop so slow?", "are any unused apps running", "show me unused apps",
    "are there any unused apps open", "close unused apps", "which apps am I not using", "what is eating my memory", "సిస్టమ్ చెక్ చెయ్యి",
    "సిస్టమ్ ఎలా ఉంది", "system check cheyi", "सिस्टम चेक करो", "मेरा लैपटॉप कैसा है", "system check karo"])
def test_ways_of_asking(said):
    it = parse_intent(said)
    assert it is not None and it.tool == "system_check"


@pytest.mark.parametrize("said", ["check the weather", "check my notifications", "how are you", "is everything okay", "close chrome", "check the time",
                                  "shut down the computer", "security check", "battery status", "scan my system for viruses", "put my laptop to sleep"])
def test_other_things_stay_what_they_are(said):
    it = parse_intent(said)
    assert it is None or it.tool != "system_check"


NAMES = ["Microsoft Teams", "Steam", "Zoom", "Paint"]


@pytest.mark.parametrize("said,what,which", [
    ("Yes, close them all.", "close", []), ("close all four", "close", []), ("close it", "close", []), ("turn them off", "close", []),
    ("close Teams", "close", ["Microsoft Teams"]), ("Close steam, zoom and paint.", "close", ["Steam", "Zoom", "Paint"]),
    ("only Steam", "close", ["Steam"]), ("keep them", "keep", []), ("don't close them", "keep", []), ("end it", "end", []),
    ("end the task", "end", []), ("end paint", "end", ["Paint"]), ("teams close cheyi", "close", ["Microsoft Teams"]),
    ("అన్నీ క్లోజ్ చెయ్యి", "close", []), ("सब बंद कर दो", "close", [])])
def test_answers(said, what, which):
    assert apps_answer(said, NAMES) == (what, which)


@pytest.mark.parametrize("said", ["close chrome", "close Teams and Chrome", "end the call", "turn off the lights", "open teams", "yes", "close time"])
def test_what_is_no_answer(said):
    assert apps_answer(said, NAMES) is None


def test_without_an_open_question_only_clear_words_count():
    for said in ("close it", "end it", "end task", "keep them", "only Steam", "close everything"):
        assert apps_answer(said, NAMES, asked=False) is None, said
    assert apps_answer("close Teams", NAMES, asked=False) == ("close", ["Microsoft Teams"])
    assert apps_answer("close them all", NAMES, asked=False) == ("close", [])


def test_a_name_that_could_be_two_is_none():
    assert apps_answer("close visual studio", ["Visual Studio Code", "Visual Studio Installer"]) is None
    assert apps_answer("close visual studio", ["Visual Studio Code", "Visual Studio"]) == ("close", ["Visual Studio"])


# -- the checks -------------------------------------------------------------------------------------------------------
def test_memory_processor_and_disk(monkeypatch):
    monkeypatch.undo()
    for name, out in (("virtual_memory", lambda: types.SimpleNamespace(percent=91.2)), ("cpu_percent", lambda s: 12.4),
                      ("disk_usage", lambda p: types.SimpleNamespace(free=7 * checks.GB, total=400 * checks.GB))):
        monkeypatch.setattr(checks.psutil, name, out)
    assert checks.memory() == {"id": "memory", "state": "bad", "value": "full", "n": 91}
    assert checks.processor() == {"id": "processor", "state": "ok", "value": "busy", "n": 12}
    assert checks.disk() == {"id": "disk", "state": "bad", "value": "free", "n": 7}


def test_battery(monkeypatch):
    monkeypatch.setattr(checks, "charging", lambda: True)
    assert checks.battery(None) is None
    assert checks.battery((15, False)) == {"id": "battery", "state": "bad", "value": "left", "n": 15}
    assert checks.battery((15, True))["state"] == "ok" and checks.battery((15, True))["value"] == "charging"


@pytest.mark.parametrize("virus,firewall,state,value", [(0, 0, "ok", "on"), (2, 0, "bad", "virus_off"), (1, 0, "bad", "virus_look"),
                                                        (0, 3, "bad", "firewall_off"), (None, 0, "ok", "on")])
def test_windows_security(monkeypatch, virus, firewall, state, value):
    monkeypatch.setattr(checks, "security_health", lambda p: virus if p == 4 else firewall)
    assert checks.security() == {"id": "security", "state": state, "value": value}


def test_nothing_is_said_about_what_windows_does_not_tell(monkeypatch):
    monkeypatch.setattr(checks, "security_health", lambda p: None)
    monkeypatch.setattr(checks, "microphone_state", lambda: "")
    assert checks.security() is None and checks.microphone() is None


def test_the_ai_model():
    def router(available, starting=False, asleep=False):
        async def health():
            return types.SimpleNamespace(available=available, starting=starting)

        return types.SimpleNamespace(default_provider="x", providers={"x": types.SimpleNamespace(
            health_check=health, sleeper=types.SimpleNamespace(asleep=asleep))})

    assert [checks.ai(r)["value"] for r in (router(True), router(True, asleep=True), router(False, starting=True), router(False))] == [
        "ready", "asleep", "starting", "off"]
    assert checks.ai(types.SimpleNamespace(default_provider="x", providers={}))["state"] == "bad"


# -- which apps are offered -------------------------------------------------------------------------------------------
class Proc:
    def __init__(self, pid, cpu=0.0, io=0):
        self.pid, self.alive, self.cpu, self.io, self.t, self.n = pid, True, cpu, io, 0.0, 0

    def is_running(self):
        return self.alive

    def cpu_times(self):
        self.t += self.cpu
        return types.SimpleNamespace(user=self.t, system=0.0)

    def io_counters(self):
        self.n += self.io
        return types.SimpleNamespace(read_bytes=self.n, write_bytes=0, other_bytes=0)


class Desk:
    """A made-up desktop: apps, the one in front, and what they do when they are asked to close."""

    def __init__(self, monkeypatch):
        self.apps, self.front, self.loud, self.rec, self.stubborn, self.asked, self.stopped = {}, 0, set(), set(), {}, [], []
        now = time.time()
        for i, (name, mb, window) in enumerate((("Microsoft Teams", 610, True), ("Steam", 480, False), ("Zoom", 390, True), ("Paint", 120, True))):
            self.add(name, mb, window, now - 5 * HOUR, 100 + i)
        monkeypatch.setattr(programs, "SAMPLE_S", 0.01)
        monkeypatch.setattr(programs, "CLOSE_S", 0.05)
        monkeypatch.setattr(programs, "END_S", 0.05)
        monkeypatch.setattr(programs, "running_apps", lambda: [a for a in self.apps.values() if a.procs[0].alive])
        monkeypatch.setattr(programs, "app_windows", lambda: {a.procs[0].pid: [1] for a in self.apps.values()
                                                              if a.procs[0].alive and a.windows})
        monkeypatch.setattr(programs, "in_front", lambda: 0)
        monkeypatch.setattr(programs, "heard", lambda: self.loud)
        monkeypatch.setattr(programs, "recording", lambda: self.rec)
        monkeypatch.setattr(programs, "ask_to_close", self._close)
        monkeypatch.setattr(programs, "stop_program", self._stop)

    def add(self, name, mb, window, started, pid, **proc):
        key = f"c:\\program files\\{name.lower()}\\{name.split()[-1].lower()}.exe"
        self.apps[name] = programs.App(key, name, [Proc(pid, **proc)], [pid] if window else [], mb, started, {key})

    def _of(self, pid):
        return next(a for a in self.apps.values() if a.procs[0].pid == pid)

    def _close(self, hwnds, pids):
        a = self._of(pids[0])
        self.asked.append(a.name)
        a.procs[0].alive = a.name in self.stubborn

    def _stop(self, p):
        self.stopped.append(self._of(p.pid).name)
        p.alive = False


@pytest.fixture
def desk(monkeypatch):
    return Desk(monkeypatch)


@pytest.fixture
def watch(desk):
    w = AppWatch()
    w.since -= 5 * HOUR  # KOCHERLA runs for five hours
    return w


def test_the_largest_first_with_how_long(desk, watch):
    watch.front[desk.apps["Zoom"].key] = time.time() - 2 * HOUR - 5
    assert watch.unused() == [{"name": "Microsoft Teams", "why": "idle", "minutes": 300, "mb": 610},
                              {"name": "Steam", "why": "background", "minutes": 300, "mb": 480},
                              {"name": "Zoom", "why": "idle", "minutes": 120, "mb": 390},
                              {"name": "Paint", "why": "idle", "minutes": 300, "mb": 120}]
    assert watch.names() == NAMES


def test_what_is_in_use_is_not_offered(desk, watch):
    now = time.time()
    watch.front[desk.apps["Zoom"].key] = now - 60  # in front a minute ago
    desk.loud = {desk.apps["Steam"].procs[0].pid}  # plays music
    desk.rec = {"teams.exe"}  # in a call
    desk.add("Exporter", 300, True, now - 5 * HOUR, 200, cpu=0.02)  # works, without a window in front
    desk.add("Copier", 300, True, now - 5 * HOUR, 201, io=50_000)
    desk.add("Small", 20, False, now - 5 * HOUR, 202)  # not worth a question
    desk.add("Starting", 300, False, now - 30, 203)
    assert [a["name"] for a in watch.unused()] == ["Paint"]


def test_right_after_kocherla_started_an_open_window_may_still_be_used(desk):
    assert [a["name"] for a in AppWatch().unused()] == ["Steam"]


@pytest.mark.parametrize("file,company,name,window,kept", [
    ("c:\\program files\\zoom\\zoom.exe", "Zoom", "Zoom Workplace", False, False),
    ("c:\\program files\\kocherla\\kocherla-desktop.exe", "", "KOCHERLA AI", True, True),
    ("c:\\program files\\norton\\nortonui.exe", "Gen Digital Inc.", "Norton", True, True),
    ("c:\\program files\\microsoft onedrive\\onedrive.exe", "Microsoft Corporation", "Microsoft OneDrive", False, True),
    ("c:\\program files\\some vpn\\client.exe", "Some", "Some VPN", False, True),
    ("c:\\program files\\nvidia\\app.exe", "NVIDIA Corporation", "NVIDIA App", True, True),
    ("c:\\tools\\thing.exe", "", "", False, True),  # nobody could tell what it is
    ("c:\\program files\\windowsapps\\microsoft.widgets_1\\widgets.exe", "Microsoft Corporation", "Widgets", False, True),
    ("c:\\program files\\windowsapps\\msteams_1\\ms-teams.exe", "Microsoft Corporation", "Microsoft Teams", False, False)])
def test_never_offered(monkeypatch, file, company, name, window, kept):
    monkeypatch.setattr(programs, "file_text", lambda e: {"FileDescription": name, "ProductName": name, "CompanyName": company})
    assert programs._kept(programs.App(file, name, windows=[1] if window else [])) is kept


def test_an_app_with_its_helpers_is_one_app_and_windows_is_none(monkeypatch):
    class P:
        def __init__(self, pid, exe, parent):
            self.pid, self._exe, self._parent = pid, exe, parent

        def oneshot(self):
            import contextlib
            return contextlib.nullcontext()

        exe = lambda self: self._exe  # noqa: E731
        ppid = lambda self: self._parent  # noqa: E731
        create_time = lambda self: 100.0 + self.pid  # noqa: E731
        memory_info = lambda self: types.SimpleNamespace(rss=100 * 1024 * 1024)  # noqa: E731

    zoom, edge = "C:\\Program Files\\Zoom\\bin\\Zoom.exe", "C:\\Program Files (x86)\\Microsoft\\EdgeWebView\\1\\msedgewebview2.exe"
    some = [P(1, "C:\\Windows\\explorer.exe", 0), P(2, zoom, 1), P(3, zoom, 2), P(4, edge, 2), P(5, "C:\\Program Files\\Zoom\\bin\\helper.exe", 3),
            P(6, "C:\\Program Files\\Kocherla\\kocherla-desktop.exe", 1), P(7, edge, 6), P(8, zoom, 1)]
    monkeypatch.setattr(programs.psutil, "process_iter", lambda: some)
    monkeypatch.setattr(programs, "own_session", lambda: {p.pid for p in some} - {8})  # the last one is another user's
    monkeypatch.setattr(programs, "app_windows", lambda: {2: [22], 6: [66]})
    monkeypatch.setattr(programs, "_own_programs", lambda: {6})
    monkeypatch.setattr(programs, "file_text", lambda e: {"FileDescription": "Zoom", "ProductName": "Zoom", "CompanyName": "Zoom"})
    monkeypatch.setattr(programs, "WINDOWS_DIR", "c:\\windows\\")
    apps = REAL()
    assert [(a.name, sorted(p.pid for p in a.procs), a.windows, a.mb) for a in apps] == [("Zoom", [2, 3, 4, 5], [22], 400)]


# -- closing and ending -----------------------------------------------------------------------------------------------
def test_only_what_was_listed_can_be_closed(desk, watch):
    with pytest.raises(ActionError):
        watch.close(["Steam"])  # nothing was listed yet
    watch.unused()
    for names in (["Chrome"], ["Steam", "Chrome"], []):
        with pytest.raises(ActionError) as e:
            watch.close(names)
        assert e.value.code == "check_not_listed"
    watch.listed_at -= programs.LISTED_S + 1  # too long ago
    with pytest.raises(ActionError):
        watch.close(["Steam"])
    assert desk.asked == [] and desk.stopped == []


def test_closing_asks_and_never_stops(desk, watch):
    desk.stubborn = {"Paint": 1, "Steam": 1}
    watch.unused()
    r = watch.close(NAMES)
    assert [a["name"] for a in r["closed"]] == ["Microsoft Teams", "Zoom"] and not r["verified"] and not r["ended"]
    assert [(a["name"], a["why"]) for a in r["open"]] == [("Steam", "background"), ("Paint", "asking")]
    assert desk.stopped == [] and watch.names() == ["Steam", "Paint"]
    r = watch.end(["Paint"])
    assert r["verified"] and desk.stopped == ["Paint"] and watch.names() == ["Steam"]


def test_an_app_used_since_the_list_stays_open_unless_it_is_named(desk, watch):
    watch.unused()
    watch.front[desk.apps["Zoom"].key] = time.time() + 5
    r = watch.close(["Zoom", "Paint"])
    assert [(a["name"], a["why"]) for a in r["open"]] == [("Zoom", "in_use")] and desk.asked == ["Paint"]
    assert watch.close(["Zoom"])["verified"]


def test_an_app_that_closed_by_itself_counts_as_closed(desk, watch):
    watch.unused()
    desk.apps["Zoom"].procs[0].alive = False
    assert watch.close(["Zoom"])["verified"] and desk.asked == []


# -- the actions ------------------------------------------------------------------------------------------------------
class Quiet:
    def __init__(self):
        self.errors = []

    def record_error(self, *a):
        self.errors.append(a)

    def battery(self):
        return None


@pytest.fixture
def kit(tmp_path, desk, watch, monkeypatch):
    item = checks._item
    monkeypatch.setattr(checks, "memory", lambda: item("memory", "bad", "full", 91))
    monkeypatch.setattr(checks, "processor", lambda: item("processor", "ok", "busy", 12))
    monkeypatch.setattr(checks, "disk", lambda: item("disk", "ok", "free", 200))
    monkeypatch.setattr(checks, "security", lambda: item("security", "ok", "on"))
    monkeypatch.setattr(checks, "microphone", lambda: item("microphone", "ok", "ready"))
    monkeypatch.setattr(checks, "ai", lambda r: item("ai", "ok", "ready"))
    monkeypatch.setattr(checks, "phone", lambda h, s: None)
    monkeypatch.setattr(programs.psutil, "virtual_memory", lambda: types.SimpleNamespace(
        percent=91 - 3 * sum(not a.procs[0].alive for a in desk.apps.values())))
    store = Store(tmp_path / "s.db")
    tools = ToolRegistry(store)
    tools.security = SecurityCenter(store)
    services = types.SimpleNamespace(monitor=Quiet(), router=None, phone=None, store=store, tools=tools)
    services.checkup = Checkup(services, watch)
    register_check_actions(tools, services.checkup)
    return services


def test_the_check_needs_no_yes_and_the_log_holds_no_app_names(kit):
    r = kit.tools.request("system_check", {}, "voice")
    assert r["status"] == "ok"
    assert [c["id"] for c in r["result"]["checks"]] == ["memory", "processor", "disk", "internet", "security", "microphone", "ai"]
    assert r["result"]["apps_mb"] == 1600 and kit.checkup.last["apps"] == r["result"]["apps"]
    row = kit.store.audit_entries(1)[0]
    assert row["result"] == "1 problems, 4 unused apps" and "Steam" not in str(row)


def test_closing_and_ending_always_ask(kit, desk):
    kit.tools.request("system_check", {}, "voice")
    for tool in ("apps_close", "apps_end"):
        for origin in ("voice", "ui", "api"):
            assert kit.tools.request(tool, {"apps": ["Steam"]}, origin)["status"] == "needs_confirmation"
    assert desk.asked == [] and desk.stopped == []
    for bad in ({}, {"apps": []}, {"apps": "Steam"}, {"apps": [1]}, {"apps": ["x" * 61]}):
        assert kit.tools.request("apps_close", bad, "ui")["status"] in ("error", "needs_confirmation")


def test_a_paired_device_sees_no_apps_and_closes_none(kit, desk):
    kit.tools.request("system_check", {}, "voice")
    mark = current_device.set({"id": "d1", "name": "Sample tablet", "permissions": {"actions": True, "voice": True}})
    try:
        r = kit.tools.request("system_check", {}, "voice")
        assert r["result"]["apps"] == [] and "apps" not in check_phrase(r["result"], "en").lower()
        asked = kit.tools.request("apps_close", {"apps": ["Steam"]}, "voice")
        if asked["status"] == "needs_confirmation":
            asked = kit.tools.confirm(asked["action_id"], True)
        assert asked["status"] == "error" and desk.asked == []
    finally:
        current_device.reset(mark)
    assert kit.checkup.last["apps"]  # the page on the computer keeps its own


def test_a_check_that_fails_stops_nothing(kit, monkeypatch):
    def broken():
        raise OSError("no such thing")

    monkeypatch.setattr(checks, "disk", broken)
    r = kit.checkup.run()
    assert next(c for c in r["checks"] if c["id"] == "disk") == {"id": "disk", "state": "info", "value": "unknown"} and len(r["apps"]) == 4
    assert "I could not check everything." in check_phrase({**r, "listed": True}, "en") and kit.monitor.errors


def test_the_last_check_follows_what_was_closed(kit):
    kit.checkup.run()
    kit.checkup.finish(["Steam", "Zoom"], end=False)
    assert [a["name"] for a in kit.checkup.last["apps"]] == ["Microsoft Teams", "Paint"] and kit.checkup.last["apps_mb"] == 730


# -- what is said -----------------------------------------------------------------------------------------------------
def test_the_words_in_every_language():
    some = [{"name": n} for n in NAMES]
    for lang, script in (("en", "[A-Za-z]"), ("te", "[\u0C00-\u0C7F]"), ("hi", "[\u0900-\u097F]")):
        bad = [{"id": i, "state": "bad", "value": v, "n": 5} for i, v in (
            ("memory", "full"), ("processor", "busy"), ("disk", "free"), ("battery", "left"), ("internet", "none"), ("internet", "local"), ("internet", "sign_in"),
            ("security", "virus_off"), ("security", "virus_look"), ("security", "firewall_off"), ("security", "firewall_look"), ("microphone", "none"),
            ("microphone", "muted"), ("microphone", "blocked"), ("ai", "off"))]
        for c in bad:
            assert re.search(script, check_phrase({"checks": [c], "apps": []}, lang))
        for said in (check_phrase({"checks": bad, "apps": some}, lang, ask=True),
                     closed_phrase({"closed": some[:2], "open": [{"name": "Paint", "why": w} for w in ("asking", "background", "in_use", "not_ended")],
                                    "memory": 80, "memory_before": 90}, lang, True)):
            assert "{" not in said and "  " not in said
            if lang == "te":
                assert not re.search(r"\d", said), said  # the Telugu voice cannot read digits


def test_no_gain_is_claimed_when_memory_did_not_fall():
    r = {"closed": [{"name": "Zoom"}], "open": [], "memory_before": 80, "memory": 81}
    assert closed_phrase(r, "en") == "Zoom is closed."


# -- the conversation -------------------------------------------------------------------------------------------------
@pytest.fixture
def talk(kit, monkeypatch):
    monkeypatch.setattr(vs.system, "output_peak", lambda: 0.0)
    chats = types.SimpleNamespace(recent=lambda *a: [], told=lambda *a: None)
    s = vs.VoiceSession(types.SimpleNamespace(
        store=kit.store, settings=Settings(warm_llm=False), tools=kit.tools, llm_router=None, llm_router_enabled=False, devices=None, security=None,
        sessions=set(), media=types.SimpleNamespace(player=types.SimpleNamespace(duck=lambda on: None, active=False, state="stopped")),
        memory_enabled=False, quit_at=None, learning=None, checkup=kit.checkup, monitor=kit.monitor,
        phone=types.SimpleNamespace(call_state=lambda: "idle", conns={}, last_seen={}, rung=lambda: [], chats=chats),
        stt=types.SimpleNamespace(available=lambda m: True, vocab=[])), None, None)
    s.events, s.spoken = [], []

    async def emit(kind, **data):
        s.events.append((kind, data))

    async def sound(text, lang, speed=1.0):
        s.spoken.append(text)
        return types.SimpleNamespace(text=text, speed=speed, processing_s=0.1, audio_s=1.0, sample_rate=16000, voice="v", pcm16=b"\0\0" * 1600)

    async def piece(sp, text, first, after_break=False):
        s.audio_seq += 1

    async def llm(text, *a, **k):
        s.spoken.append("model: " + text)

    s.emit, s._make_speech, s._send_piece, s._llm_reply = emit, sound, piece, llm
    loop = asyncio.new_event_loop()

    def say(*texts):
        s.spoken.clear()
        s.events.clear()
        for t in texts:
            loop.run_until_complete(s._turn(None, typed=t))
        return " ".join(s.spoken)

    def press(do, *apps):
        async def go():
            await s.on_text(json.dumps({"type": "apps", "do": do, "apps": list(apps)}))
            await s.turn_task

        s.spoken.clear()
        s.events.clear()
        loop.run_until_complete(go())
        return " ".join(s.spoken)

    s.say, s.press = say, press
    yield s
    loop.close()


def test_as_in_the_picture(talk, desk):
    talk.overlay = True
    desk.stubborn = {"Paint": 1}
    assert talk.say("check the system checks") == ("Memory is nearly full, at 91 percent, sir. Everything else is fine. Four apps are open that you aren't "
                                                   "using. Should I close them?")
    shown = [d for k, d in talk.events if k == "system_check"]
    assert shown[0]["order"][0] == "memory" and [d["item"]["id"] for d in shown[1:]] == ["memory", "processor", "disk", "internet", "security", "microphone", "ai"]
    kinds = [k for k, _ in talk.events]
    assert kinds.index("tool") > max(i for i, k in enumerate(kinds) if k == "system_check") and desk.asked == []
    assert talk.say("Yes, close them all") == ("Three apps are closed, and memory is down to 82 percent, sir. Paint is still open. Should I end it? "
                                               "Unsaved work in it would be lost.")
    assert desk.asked == NAMES and desk.stopped == []
    assert talk.say("yes") == "Paint is closed, and memory is down to 79 percent, sir."
    assert desk.stopped == ["Paint"]


def test_in_the_main_window_the_apps_are_named(talk):
    assert "aren't using: Microsoft Teams, Steam, Zoom and Paint. Should I close them?" in talk.say("check the system")
    assert [d["tool"] for k, d in talk.events if k == "confirm_required"] == ["apps_close"]


def test_no_closes_nothing(talk, desk):
    for no in ("no", "keep them", "leave them open"):
        talk.say("check the system", no)
        assert desk.asked == [] and talk.pending_action is None and talk.spoken[-1] == "Okay, I'll leave them open, sir."
    assert talk.say("yes").startswith("model:")  # nothing is asked any more


def test_only_the_named_ones(talk, desk):
    talk.say("check the system")
    assert "Steam" in talk.say("close Steam") and desk.asked == ["Steam"]
    assert talk.say("close Teams") == "Shall I close Microsoft Teams, sir?" or "Microsoft Teams" in " ".join(talk.spoken)
    assert desk.asked == ["Steam"]  # a new question, so it is asked first
    talk.say("yes")
    assert desk.asked == ["Steam", "Microsoft Teams"]


def test_end_it_first_only_closes(talk, desk):
    desk.stubborn = dict.fromkeys(NAMES, 1)
    talk.say("check the system", "end them")
    assert desk.asked == NAMES and desk.stopped == []  # unsaved work is given up only after the second question
    talk.say("end Paint")
    assert desk.stopped == ["Paint"]


def test_close_the_app_means_the_listed_one_while_it_is_asked(talk, desk, monkeypatch):
    async def quit_app(*a):
        talk.spoken.append("goodbye")

    monkeypatch.setattr(talk, "_quit_app", quit_app)
    talk.say("check the system", "close the app")
    assert desk.asked == NAMES and "goodbye" not in talk.spoken
    assert talk.say("close the app") == "goodbye"


def test_the_buttons_of_the_card(talk, desk):
    desk.stubborn = {"Paint": 1}
    talk.say("check the system")
    assert talk.press("close", "Zoom") == "Zoom is closed, and memory is down to 88 percent, sir."
    talk.press("close", "Paint")  # the button names it: that is the yes
    assert desk.asked == ["Zoom", "Paint"] and desk.stopped == []
    talk.press("end", "Paint")  # the answer to "Should I end it?"
    assert desk.stopped == ["Paint"]
    talk.press("end", "Steam")  # nothing was said about its unsaved work yet
    assert desk.stopped == ["Paint"] and "lose unsaved work" in " ".join(talk.spoken)
    talk.press("keep")
    assert talk.say("yes").startswith("model:")


def test_a_button_on_a_paired_device_does_nothing(talk, desk):
    talk.say("check the system")
    talk.device = {"id": "d1", "name": "Sample tablet"}
    asyncio.new_event_loop().run_until_complete(talk.on_text(json.dumps({"type": "apps", "do": "close", "apps": []})))
    assert desk.asked == []


def test_blocked_in_the_security_settings(talk, kit, desk, monkeypatch):
    monkeypatch.setattr(kit.tools.security, "refusal", lambda tool, args: ("blocked", "not allowed") if tool.category == "apps" else None)
    said = talk.say("check the system")
    assert "Should I" not in said and "Four apps are open" in said
    talk.say("close Steam")
    assert desk.asked == []

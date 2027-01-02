"""What KOCHERLA says by itself (backend/monitoring/alerts.py): a low battery, and 5 minutes before a reminder."""
import asyncio
import time
import types

import pytest

from backend.actions.phrases import phrase
from backend.actions.router import RouteContext, route_rules
from backend.memory.store import Store
from backend.monitoring import alerts as al
from backend.monitoring.alerts import Alerts, alert_intent, register_alert_actions
from backend.monitoring.system import Monitor
from backend.phone.notes import quiet_window
from backend.tools.registry import ToolRegistry
from backend.voice import session as vs
from backend.voice.echo import is_echo


class Window:
    """What the alerts need of a voice session."""
    def __init__(self, overlay=False, main_visible=False, lang="en"):
        self.overlay, self.main_visible, self.lang = overlay, main_visible, lang
        self.closed, self.device, self.last_audio = False, None, 0.0
        self.free, self.asked, self.said = True, False, []

    def is_free(self):
        return self.free

    def may_read_notes(self):
        return not self.asked

    def notice_language(self):
        return self.lang

    async def announce_notes(self, shown, said, aloud, reply=False, key="phone_note"):
        assert aloud and key == "alert" and said == [(shown, said[0][1])]
        self.said.append(shown)
        return True


@pytest.fixture
def w(tmp_path, monkeypatch):
    clock = types.SimpleNamespace(now=1_800_000_000.0, call="idle", battery=(80, False))
    monkeypatch.setattr(al, "time", types.SimpleNamespace(time=lambda: clock.now))
    monkeypatch.setattr("backend.memory.store._now", lambda: clock.now)
    win = Window()
    s = types.SimpleNamespace(store=Store(tmp_path / "t.db"), sessions={win}, phone=types.SimpleNamespace(call_state=lambda: clock.call),
                              monitor=types.SimpleNamespace(battery=lambda: clock.battery, record_error=lambda *a: None))
    clock.s, clock.win, clock.alerts = s, win, Alerts(s)

    def look(battery=None, times=2):
        if battery is not None:
            clock.battery = battery
        for _ in range(times):
            asyncio.run(clock.alerts.check())
        said, win.said = win.said, []
        return said
    clock.look = look
    return clock


def test_battery_is_told_at_15_and_at_7_percent_and_again_after_charging(w):
    assert w.look((16, False)) == []
    assert w.look((15, False)) == ["Battery at 15 percent, please plug in."]
    assert w.look((12, False)) == w.look((8, False)) == []
    assert w.look((7, False)) == ["Only 7 percent battery left. Please plug in now."]
    assert w.look((5, False)) == []
    assert w.look((6, True)) == w.look((14, True)) == []  # charging
    assert w.look((14, False)) == ["Battery at 14 percent, please plug in."]


def test_one_odd_reading_is_not_told(w):
    assert w.look((3, False), times=1) == [] and w.look((80, False)) == []
    assert w.look((9, False), times=1) == [] and w.look((9, True)) == []


def test_a_computer_without_a_battery(w):
    w.battery = None
    assert w.look() == []


def test_low_when_it_starts(w):
    assert w.look((4, False)) == ["Only 4 percent battery left. Please plug in now."] and w.look() == []


@pytest.mark.parametrize("lang, want", [("te", "బ్యాటరీ పదిహేను శాతమే ఉంది, ఛార్జర్ పెట్టండి."), ("hi", "बैटरी 15 प्रतिशत है, चार्जर लगा दीजिए।")])
def test_in_the_language_of_the_window(w, lang, want):
    w.win.lang = lang
    assert w.look((15, False)) == [want]


def test_a_reminder_is_told_5_minutes_before_and_once(w):
    w.s.store.add_reminder("call Amma", w.now + 1800)
    assert w.look() == []
    w.now += 1499
    assert w.look() == []
    w.now += 2
    assert w.look() == ["Your reminder is in 5 minutes. Call Amma"]
    w.now += 60
    assert w.look() == [] and [r["fired"] for r in w.s.store.list_reminders()] == [0]  # the reminder itself still comes
    assert Alerts(w.s)._reminder() is None  # also after a restart


def test_reminder_in_telugu(w):
    w.s.store.add_reminder("అమ్మకి ఫోన్ చేయాలి", w.now + 900)
    w.now += 660
    assert w.look() == ["మీ రిమైండర్ ఇంకో నాలుగు నిమిషాల్లో ఉంది. అమ్మకి ఫోన్ చేయాలి"]


def test_which_reminders_are_not_told_before(w):
    w.s.store.add_reminder("tea", w.now + 420)  # set 7 minutes ahead
    w.s.store.add_reminder("Alarm", w.now + 3600, kind="alarm")
    w.s.store.add_reminder("Timer", w.now + 3600, kind="timer")
    w.now += 200
    assert w.look() == []
    w.now += 3200
    assert w.look() == []
    w.s.store.add_reminder("late", w.now + 900)
    w.now += 870
    assert w.look() == []  # 30 seconds left: the reminder comes at once


def test_it_waits_for_a_quiet_moment(w):
    for block, clear in (((w.win, "free", False), True), ((w.win, "asked", True), False), ((w, "call", "offhook"), "idle")):
        setattr(*block)
        assert w.look((15, False)) == [] and asyncio.run(w.alerts.check())  # waiting: look again soon
        setattr(block[0], block[1], clear)
        assert w.look() == ["Battery at 15 percent, please plug in."]
        w.look((80, True))


def test_told_by_one_window_only(w):
    overlay, tablet = Window(overlay=True), Window()
    tablet.device = {"id": "d"}
    w.s.sessions |= {overlay, tablet}
    assert w.look((15, False)) == [] and overlay.said == ["Battery at 15 percent, please plug in."] and tablet.said == []
    overlay.main_visible = True
    assert quiet_window(w.s.sessions) is w.win
    w.s.sessions.clear()
    w.look((80, True))
    w.look((15, False))
    assert not asyncio.run(w.alerts.check())  # no window at all


def test_when_the_user_begins_to_speak_it_is_told_later(w, monkeypatch):
    async def no(*a, **k):
        return False
    monkeypatch.setattr(w.win, "announce_notes", no)
    assert w.look((15, False)) == []
    monkeypatch.undo()
    assert w.alerts.told == al.FULL


def test_switched_off_and_on_by_voice(w):
    reg = ToolRegistry(w.s.store)
    register_alert_actions(reg, w.s.store)
    w.s.store.add_reminder("call Amma", w.now + 1500)
    w.now += 1230
    off = reg.request("alerts_set", alert_intent("Turn off alerts.").args, "voice")
    assert phrase("alerts_set", off, "en").startswith("Okay, no more alerts") and off["status"] == "ok"
    assert w.look((15, False)) == []
    on = reg.request("alerts_set", alert_intent("turn on the battery alerts").args, "voice")
    assert phrase("alerts_set", on, "en") == "Okay, I'll tell you when the battery is low, when the internet is gone, and 5 minutes before a reminder."
    assert w.look() == ["Battery at 15 percent, please plug in.", "Your reminder is in 4 minutes. Call Amma"]


@pytest.mark.parametrize("text, on", [
    ("turn off alerts", False), ("Turn the alerts off.", False), ("stop battery alerts", False), ("disable proactive alerts", False), ("stop the reminder alerts", False),
    ("don't tell me about the battery", False), ("stop warning me about my battery", False), ("turn on alerts", True), ("enable the battery warnings please", True),
    ("warn me when the battery is low", True), ("tell me if my laptop battery gets low", True),
    ("బ్యాటరీ అలర్ట్స్ ఆపు", False), ("అలర్ట్స్ ఆఫ్ చేయి", False), ("అలర్ట్స్ ఆన్ చేయి", True), ("battery alerts aapeyi", False), ("alerts on cheyyi", True),
    ("अलर्ट बंद करो", False), ("बैटरी के अलर्ट चालू करो", True), ("battery ke alerts band karo", False), ("alerts chalu karo", True)])
def test_said_in_many_ways(text, on):
    it = route_rules(text, RouteContext())
    assert (it.tool, it.args) == ("alerts_set", {"on": on})


@pytest.mark.parametrize("text", ["show me the security alerts", "stop", "turn off the alarm", "stop reading my notifications", "what are my reminders", "how much battery is left",
                                  "tell me about batteries", "delete the last reminder", "remind me in 10 minutes to check the battery", "turn off the lights"])
def test_other_requests_are_left_alone(text):
    it = route_rules(text, RouteContext())
    assert it is None or it.tool != "alerts_set"


def test_the_monitor_gives_the_battery(monkeypatch):
    for given, want in ((types.SimpleNamespace(percent=42, power_plugged=True), (42, True)), (None, None)):
        monkeypatch.setattr("backend.monitoring.system.psutil.sensors_battery", lambda given=given: given)
        assert Monitor.battery() == want


def test_in_a_real_window_its_own_voice_is_no_command(tmp_path, monkeypatch):
    """"... Call Amma": heard back through the microphone, that must not start a call."""
    from backend.config import Settings

    services = types.SimpleNamespace(store=Store(tmp_path / "s.db"), settings=Settings(warm_llm=False), sessions=set(), memory_enabled=False, security=None, phone=None,
                                     stt=types.SimpleNamespace(available=lambda m: False), tts=None, tools=None, media=None, devices=None)
    s = vs.VoiceSession(services, None, None)
    sent, spoken = [], []

    async def emit(kind, **data):
        sent.append((kind, data))

    async def sound(text, lang, speed=1.0):
        return types.SimpleNamespace(text=text)

    async def piece(sp, text, first, after_break=False):
        spoken.append(text)

    s.emit, s._make_speech, s._send_piece = emit, sound, piece
    text = "Your reminder is in 5 minutes. Call Amma"
    assert asyncio.run(s.announce_notes(text, [(text, "en")], aloud=True, key="alert"))
    said = "Your reminder is in 5 minutes, sir. Call Amma"
    assert spoken == [said] and ("notice", {"key": "alert", "message": said, "reply": False}) in sent and s.state == "speaking"
    assert is_echo("Call Amma.", s.reading) and not s.note_window


# -- alarms, timers and reminders that go off -----------------------------------------------------------------------------
class Bell(Window):
    def __init__(self, device=None, **kw):
        super().__init__(**kw)
        self.device, self.shown, self.rang = device, [], []

    async def speak_notification(self, text, lang, aloud=True, shown=False, sound="notify"):
        if not shown:
            self.shown.append(text)
        if aloud:
            self.said.append(text)
            self.rang.append(sound)

    async def effect(self, name):
        self.rang.append(name)


@pytest.fixture
def bells(tmp_path, monkeypatch):
    clock = types.SimpleNamespace(now=100.0)
    monkeypatch.setattr(al, "time", types.SimpleNamespace(time=time.time, monotonic=lambda: clock.now))
    windows = types.SimpleNamespace(main=Bell(main_visible=True), overlay=Bell(overlay=True, main_visible=True), tablet=Bell(device={"id": "t"}))
    s = types.SimpleNamespace(store=Store(tmp_path / "t.db"), sessions={windows.main, windows.overlay, windows.tablet})
    return types.SimpleNamespace(clock=clock, s=s, due=al.DueReminders(s), **windows.__dict__)


def test_it_is_shown_in_every_window_and_said_once(bells):
    bells.s.store.add_reminder("drink water", time.time() - 1)
    asyncio.run(bells.due.check())
    asyncio.run(bells.due.check())

    assert bells.main.shown == bells.overlay.shown == bells.tablet.shown and len(bells.main.shown) == 1 and "drink water" in bells.main.shown[0]
    assert (bells.main.said, bells.overlay.said, bells.tablet.said) == (bells.main.shown, [], bells.main.shown)


def test_it_is_said_after_the_answer(bells):
    for text in ("one", "two"):
        bells.s.store.add_reminder(text, time.time() - 1)
    bells.main.free, bells.main.asked = False, True
    asyncio.run(bells.due.check())
    assert len(bells.main.shown) == 2 and bells.main.said == bells.overlay.said == []
    bells.main.free = True  # the answer is over; a question of KOCHERLA's is still open, but an alarm does not wait for that
    asyncio.run(bells.due.check())
    assert len(bells.main.said) == 1
    asyncio.run(bells.due.check())
    assert bells.main.said == bells.main.shown and len(bells.main.shown) == 2


def test_hours_later_it_is_not_said_any_more(bells):
    bells.main.free = False
    bells.s.store.add_reminder("one", time.time() - 1)
    asyncio.run(bells.due.check())
    bells.clock.now += al.SAY_WITHIN_S
    bells.main.free = True
    asyncio.run(bells.due.check())
    assert bells.main.said == [] and len(bells.main.shown) == 1
    assert bells.main.rang + bells.overlay.rang == ["reminder"]  # but it rings, once
    asyncio.run(bells.due.check())
    assert len(bells.main.rang + bells.overlay.rang) == 1


@pytest.mark.parametrize("kind, sound", [("alarm", "alarm"), ("timer", "alarm"), ("reminder", "reminder")])
def test_each_kind_has_its_sound(bells, kind, sound):
    bells.s.store.add_reminder("one", time.time() - 1, kind=kind)
    asyncio.run(bells.due.check())
    assert bells.main.rang == bells.tablet.rang == [sound] and bells.overlay.rang == []


def test_only_the_overlay_is_open(bells):
    bells.s.sessions = {bells.overlay}
    bells.overlay.main_visible = False
    bells.s.store.add_reminder("one", time.time() - 1)
    asyncio.run(bells.due.check())
    assert len(bells.overlay.said) == 1

"""KOCHERLA Companion (Android phone control): validation, voice commands, replies, and the live
connection over the real HTTPS/WSS listener on 127.0.0.1 with a simulated phone (no real device)."""
from __future__ import annotations

import datetime as dt
import json
import re
import socket
import threading
import time
import types

import pytest

from backend.phone.hub import PhoneError, check_command, clean_apps, clean_info
from backend.phone.intents import phone_intent
from backend.phone.phrases import phone_phrase
from backend.voice.intents import parse_intent
from test_lan import FAKE_IP, lan, ws_tls  # noqa: F401  (the live-listener fixture)

FP = "0" * 64


# -- validation ------------------------------------------------------------------------------

def test_only_listed_commands_and_arguments_are_sent():
    assert check_command("wake", {}) == {}
    assert check_command("open_app", {"package": "com.instagram.android"}) == {"package": "com.instagram.android"}
    for cmd, args in [("shell", {}), ("wake", {"x": 1}), ("open_app", {}), ("open_app", {"package": "rm -rf /"}),
                      ("open_app", {"package": "com.x; reboot"}), ("open_app", {"package": 5})]:
        with pytest.raises(PhoneError):
            check_command(cmd, args)


def test_new_commands_are_checked_too():
    for cmd, args in [("answer_call", {}), ("media", {"action": "next"}), ("torch", {"state": "off"}),
                      ("set_alarm", {"hour": 23, "minute": 59}), ("set_timer", {"seconds": 86400}),
                      ("show_clock", {"tab": "timers"})]:
        assert check_command(cmd, args) == args
    for cmd, args in [("media", {"action": "delete"}), ("media", {}), ("media", {"action": "play\n"}), ("torch", {"state": True}),
                      ("set_alarm", {"hour": 24, "minute": 0}), ("set_alarm", {"hour": 6}), ("set_alarm", {"hour": "6", "minute": 0}),
                      ("set_timer", {"seconds": 0}), ("set_timer", {"seconds": 86401}), ("show_clock", {"tab": "settings"}),
                      ("answer_call", {"number": "1"})]:
        with pytest.raises(PhoneError):
            check_command(cmd, args)


def test_levels_and_numbers_are_checked():
    assert check_command("volume", {"level": 50}) == {"level": 50}
    assert check_command("brightness", {"delta": -20}) == {"delta": -20}
    assert check_command("dial", {}) == {} and check_command("dial", {"number": "+919876543210"})
    assert check_command("call", {"number": "+919876543210"}) and check_command("end_call", {}) == {}
    for cmd, args in [("volume", {}), ("volume", {"level": 50, "delta": 10}), ("volume", {"level": 101}),
                      ("volume", {"level": "50"}), ("volume", {"level": True}), ("brightness", {"delta": -101}),
                      ("call", {}), ("call", {"number": "12"}), ("call", {"number": "*#06#"}),
                      ("call", {"number": "98765 43210"}), ("dial", {"number": "tel:123"}), ("end_call", {"x": 1})]:
        with pytest.raises(PhoneError):
            check_command(cmd, args)


def test_what_the_phone_reports_is_trimmed_to_known_fields():
    info = clean_info({"battery": 87, "charging": True, "model": "SM-A515F\x00" + "x" * 500, "evil": "run me",
                       "screen_on": "yes", "sdk": True, "can_side_lock": True})
    assert info["battery"] == 87 and info["charging"] is True and info["can_side_lock"] is True
    assert "evil" not in info and "screen_on" not in info and "sdk" not in info
    assert "\x00" not in info["model"] and len(info["model"]) <= 60
    apps = clean_apps([{"label": "Instagram", "package": "com.instagram.android"},
                       {"label": "Bad", "package": "not a package"}, {"label": "", "package": "com.a.b"},
                       {"label": "Insta again", "package": "com.instagram.android"}, "junk"])
    assert apps == [{"label": "Instagram", "package": "com.instagram.android"}]


# -- voice commands --------------------------------------------------------------------------

@pytest.mark.parametrize("text,tool,args", [
    ("unlock my phone", "phone_unlock", {}),
    ("Hey Kocherla, unlock my mobile", "phone_unlock", {}),
    ("phone unlock cheyyi", "phone_unlock", {}),
    ("ఫోన్ అన్‌లాక్ చేయి", "phone_unlock", {}),
    ("फ़ोन अनलॉक करो", "phone_unlock", {}),
    ("lock my phone", "phone_lock", {}),
    ("mobile lock karo", "phone_lock", {}),
    ("wake up my phone", "phone_wake", {}),
    ("turn on my phone screen", "phone_wake", {}),
    ("what's my phone battery", "phone_status", {}),
    ("phone battery entha", "phone_status", {}),
    ("फ़ोन की बैटरी कितनी है", "phone_status", {}),
    ("open instagram on my phone", "phone_open_app", {"app": "instagram"}),
    ("open whats app on my phone", "phone_open_app", {"app": "whatsapp"}),
    ("on my phone, open Google Maps", "phone_open_app", {"app": "Google Maps"}),
    ("phone lo youtube open cheyyi", "phone_open_app", {"app": "youtube"}),
    ("ఫోన్‌లో ఇన్‌స్టాగ్రామ్ ఓపెన్ చేయి", "phone_open_app", {"app": "instagram"}),
    ("फ़ोन पर इंस्टाग्राम खोलो", "phone_open_app", {"app": "instagram"}),
    ("close youtube on my phone", "phone_close_app", {"app": "youtube"}),
    ("on my phone, close WhatsApp", "phone_close_app", {"app": "WhatsApp"}),
    ("close the camera app on my phone", "phone_close_app", {"app": "camera"}),
    ("phone lo youtube close cheyyi", "phone_close_app", {"app": "youtube"}),
    ("mobile lo whatsapp ni moosey", "phone_close_app", {"app": "whatsapp"}),
    ("ఫోన్‌లో యూట్యూబ్ మూసేయి", "phone_close_app", {"app": "youtube"}),
    ("phone par youtube band karo", "phone_close_app", {"app": "youtube"}),
    ("मोबाइल पर व्हाट्सएप को बंद करो", "phone_close_app", {"app": "whatsapp"}),
    ("phone volume up", "phone_volume", {"delta": 10}),
    ("increase the volume on my phone", "phone_volume", {"delta": 10}),
    ("set phone volume to 50", "phone_volume", {"level": 50}),
    ("phone lo sound penchu", "phone_volume", {"delta": 10}),
    ("ఫోన్‌లో వాల్యూమ్ తగ్గించు", "phone_volume", {"delta": -10}),
    ("मोबाइल की आवाज़ कम करो", "phone_volume", {"delta": -10}),
    ("phone volume full", "phone_volume", {"level": 100}),
    ("phone brightness 40", "phone_brightness", {"level": 40}),
    ("reduce the brightness on my phone", "phone_brightness", {"delta": -20}),
    ("increase brightness on my phone", "phone_brightness", {"delta": 20}),
    ("phone screen dim cheyyi", "phone_brightness", {"delta": -20}),
    ("ఫోన్ బ్రైట్‌నెస్ తగ్గించు", "phone_brightness", {"delta": -20}),
    ("फ़ोन की ब्राइटनेस बढ़ाओ", "phone_brightness", {"delta": 20}),
    ("open the dialer", "phone_dialer", {}),
    ("open calls on my phone", "phone_dialer", {}),
    ("open the phone app", "phone_dialer", {}),
    ("phone lo dialer open cheyyi", "phone_dialer", {}),
    ("डायलर खोलो", "phone_dialer", {}),
    ("Open call on my mobile.", "phone_dialer", {}),
    ("Open phone on my mobile.", "phone_dialer", {}),
    ("dial 98765 43210", "phone_dialer", {"number": "98765 43210"}),
    ("call Amma", "phone_call", {"contact": "Amma"}),
    ("call my mom on my phone", "phone_call", {"contact": "mom"}),
    ("call 98765 43210", "phone_call", {"contact": "98765 43210"}),
    ("make a call to Ravi", "phone_call", {"contact": "Ravi"}),
    ("Amma ki call cheyyi", "phone_call", {"contact": "Amma"}),
    ("అమ్మకి కాల్ చేయి", "phone_call", {"contact": "అమ్మ"}),
    ("phone lo Ravi ki call cheyyi", "phone_call", {"contact": "Ravi"}),
    ("papa ko call karo", "phone_call", {"contact": "papa"}),
    ("मम्मी को फ़ोन लगाओ", "phone_call", {"contact": "मम्मी"}),
    ("decline the call", "phone_end_call", {}),
    ("reject the call", "phone_end_call", {}),
    ("hang up", "phone_end_call", {}),
    ("end the call on my phone", "phone_end_call", {}),
    ("call cut cheyyi", "phone_end_call", {}),
    ("కాల్ కట్ చేయి", "phone_end_call", {}),
    ("कॉल काटो", "phone_end_call", {}),
])
def test_phone_commands(text, tool, args):
    it = parse_intent(text)
    assert it is not None and (it.tool, it.args) == (tool, args), it


@pytest.mark.parametrize("text", ["my phone fell yesterday", "how do I unlock my phone", "open my phone",
                                  "I lost my mobile last week", "phone lo emundi", "call me later", "call it a day",
                                  "how do I call a function in python", "call of duty", "what is a phone call",
                                  "who called me", "I will call you back", "how to increase volume on my phone",
                                  "call center jobs in hyderabad"])
def test_talk_about_phones_stays_conversation(text):
    assert phone_intent(text) is None


def test_pc_commands_are_unchanged():
    from backend.actions.router import RouteContext, route_rules

    assert parse_intent("lock my screen").tool == "lock_pc"
    assert parse_intent("lock the computer").tool == "lock_pc"
    # volume and brightness without the phone named still change the PC
    for text, tool in [("volume up", "volume_change"), ("brightness 40", "brightness_set"),
                       ("dim the screen", "brightness_change"), ("సౌండ్ తగ్గించు", "volume_change")]:
        assert route_rules(text, RouteContext()).tool == tool, text


# -- replies ---------------------------------------------------------------------------------

def test_replies_never_claim_more_than_the_phone_said():
    ok = {"status": "ok", "result": {"state": "unlocked"}}
    assert phone_phrase("phone_unlock", ok, "en") == "Your phone is unlocked."
    pin = {"status": "unverified", "result": {"state": "needs_you"}}
    assert "PIN" in phone_phrase("phone_unlock", pin, "en")
    assert "PIN" in phone_phrase("phone_unlock", pin, "te") and "PIN" in phone_phrase("phone_unlock", pin, "hi")
    assert "did not say" in phone_phrase("phone_unlock", {"status": "unverified", "result": {"state": "?"}}, "en")
    off = {"status": "error", "code": "phone_offline", "error": "x"}
    assert "not connected" in phone_phrase("phone_wake", off, "en")
    assert phone_phrase("phone_status", {"status": "ok", "result": {"battery": 40, "charging": True}}, "te") \
        .startswith("మీ ఫోన్ బ్యాటరీ నలభై శాతం")
    # the side-key lock keeps Extend Unlock working; the admin lock means the PIN next time, and KOCHERLA says so
    side = {"status": "ok", "result": {"locked": True, "method": "side_key"}}
    assert phone_phrase("phone_lock", side, "en") == "Your phone is locked."
    admin = {"status": "ok", "result": {"locked": True, "method": "admin"}}
    for lang in ("en", "te", "hi"):
        assert "PIN" in phone_phrase("phone_lock", admin, lang)
    assert "did not lock" in phone_phrase("phone_lock", {"status": "unverified", "result": {"locked": False}}, "en")
    # closing: "closed" only when the phone saw the app leave the screen; otherwise say what happened
    def close(state):
        return phone_phrase("phone_close_app", {"status": "ok", "result": {"state": state, "app": "YouTube"}}, "en")
    assert close("closed") == "Closed YouTube on your phone."
    assert "home screen" in close("home") and "Usage access" in close("home")
    assert close("not_in_front") == "YouTube is not open on your phone's screen."
    assert "locked" in close("locked")
    assert "couldn't confirm" in close("home_failed") and "couldn't confirm" in close("unknown")
    for lang in ("te", "hi"):
        assert "YouTube" in phone_phrase("phone_close_app", {"status": "ok", "result": {"state": "closed",
                                                                                       "app": "YouTube"}}, lang)
    nf = {"status": "error", "code": "phone_app_not_found", "args": {"app": "Snapchat"}}
    assert "Snapchat" in phone_phrase("phone_open_app", nf, "en")


def test_call_volume_and_brightness_replies():
    def ph(tool, result, lang="en", status="ok"):
        return phone_phrase(tool, {"status": status, "result": result}, lang)

    assert ph("phone_volume", {"level": 40, "verified": True}) == "Your phone's media volume is 40 percent."
    assert "headphones" in ph("phone_volume", {"level": 60, "verified": False}, status="unverified")
    assert ph("phone_brightness", {"level": 30, "verified": True, "auto_off": False}) == \
        "Your phone's brightness is 30 percent."
    assert "adaptive brightness" in ph("phone_brightness", {"level": 30, "verified": True, "auto_off": True})
    assert "did not keep" in ph("phone_brightness", {"level": 30, "verified": False}, status="unverified")
    assert ph("phone_dialer", {"state": "started", "number": ""}) == "Opened the dialer on your phone."
    assert "Tap call" in ph("phone_dialer", {"state": "started", "number": "+919876543210"})
    assert "locked" in ph("phone_dialer", {"state": "locked", "number": ""})
    # a call is "calling" only when the phone reports one; a number is not read out as a huge number
    assert ph("phone_call", {"state": "calling", "name": "Amma", "names": ["Amma", "అమ్మ"], "contact": "Amma"}) == \
        "Calling Amma on your phone."
    assert "అమ్మ" in ph("phone_call", {"state": "calling", "name": "Amma", "names": ["Amma", "అమ్మ"],
                                     "contact": "Amma"}, "te")
    assert ph("phone_call", {"state": "calling", "name": "", "number": "+919876543210"}) == \
        "Calling that number on your phone."
    assert "SIM" in ph("phone_call", {"state": "not_started"}, status="unverified")
    assert "already" in ph("phone_call", {"state": "busy"}, status="unverified")
    assert ph("phone_end_call", {"state": "declined"}) == "Declined the call."
    assert ph("phone_end_call", {"state": "ended"}) == "Ended the call."
    assert "no call" in ph("phone_end_call", {"state": "no_call"}, status="unverified")
    assert "still on" in ph("phone_end_call", {"state": "?"}, status="unverified")
    for code, word in [("phone_needs_call_permission", "Phone calls"),
                       ("phone_needs_write_settings", "Modify system settings")]:
        for lang in ("en", "te", "hi"):
            assert word in phone_phrase("phone_call", {"status": "error", "code": code}, lang)
    nf = {"status": "error", "code": "phone_contact_not_found", "args": {"contact": "Ravi"}}
    assert "Ravi" in phone_phrase("phone_call", nf, "en") and "Contacts" in phone_phrase("phone_call", nf, "en")


def test_music_flashlight_alarm_and_timer_replies():
    def ph(tool, lang="en", **r):
        return phone_phrase(tool, {"status": "ok", "result": r}, lang)

    assert ph("phone_media", action="play", state="playing") == "Playing on your phone."
    assert "already playing" in ph("phone_media", action="play", state="already_playing")
    assert "nothing started" in ph("phone_media", action="play", state="not_started")
    assert ph("phone_media", action="pause", state="paused") == "Paused on your phone."
    assert "still playing" in ph("phone_media", action="pause", state="still_playing")
    # Android does not say whether the song changed, so KOCHERLA only says that it asked
    assert ph("phone_media", action="next", state="sent").startswith("I asked")
    for action in ("play", "pause", "next", "previous"):
        assert "Nothing is playing" in ph("phone_media", action=action, state="not_playing")
        assert not ph("phone_media", action=action, state="?").startswith(("Playing", "Paused"))
    assert ph("phone_flashlight", on=True, verified=True) == "Your phone's flashlight is on."
    assert ph("phone_flashlight", on=False, verified=True) == "Your phone's flashlight is off."
    assert "did not change" in ph("phone_flashlight", on=True, verified=False)
    # the time and the day are said back, so an alarm that was heard wrong is noticed
    assert ph("phone_alarm", state="set", at="06:30", day="tomorrow") == "Alarm set for 6:30 AM tomorrow on your phone."
    for state, words in (("set_unseen", "couldn't check"), ("not_seen", "check your phone"), ("?", "check your phone"),
                         ("waiting_for_unlock", "Unlock it now, and")):
        said = ph("phone_alarm", state=state, at="18:05", day="today")
        assert "6:05 PM today" in said and words in said and not said.startswith("Alarm set"), said
    assert ph("phone_timer", state="started", minutes=90) == "I asked your phone's clock to start a timer for 90 minutes."
    assert "1 minute 30 seconds" in ph("phone_timer", state="started", minutes=1.5)
    assert "Unlock it now, and" in ph("phone_timer", state="waiting_for_unlock", minutes=5)
    assert ph("phone_clock", state="started", tab="alarms", change=False) == "Opened the alarms on your phone."
    assert "can't change or stop timers" in ph("phone_clock", state="started", tab="timers", change=True)
    assert "Unlock it now, and" in ph("phone_clock", state="waiting_for_unlock", tab="alarms", change=True)
    for tool in ("phone_alarm", "phone_timer", "phone_clock"):  # the lock screen was sent away: nothing was set
        assert "stayed locked" in ph(tool, state="locked", at="06:00", day="today", minutes=5, tab="alarms")


def test_new_replies_exist_in_three_languages():
    ok = [("phone_answer_call", {"state": s}) for s in ("answered", "no_call", "already_on", "not_answered")]
    ok += [("phone_who_calling", {"state": s, "can_see": c, **who}) for s in ("ringing", "active", "idle") for c in (True, False)
           for who in ({}, {"hidden": True}, {"number": "+919876543210"}, {"name": "అమ్మ", "names": ["అమ్మ"]})]
    ok += [("phone_announce_calls", {"on": on}) for on in (True, False)]
    ok += [("phone_media", {"action": a, "state": s}) for a in ("play", "pause", "next", "previous")
           for s in ("playing", "already_playing", "not_started", "paused", "still_playing", "not_playing", "sent", "unknown")]
    ok += [("phone_flashlight", {"on": on, "verified": v}) for on in (True, False) for v in (True, False)]
    ok += [("phone_alarm", {"at": at, "day": day, "state": s}) for at in ("06:00", "18:45") for day in ("today", "tomorrow")
           for s in ("set", "set_unseen", "not_seen", "waiting_for_unlock", "locked", "unknown")]
    ok += [("phone_timer", {"minutes": m, "state": s}) for m in (0.5, 1, 1.5, 60, 95)
           for s in ("started", "waiting_for_unlock", "locked")]
    ok += [("phone_clock", {"tab": t, "change": c, "state": s}) for t in ("alarms", "timers") for c in (True, False)
           for s in ("started", "waiting_for_unlock")]
    results = [(t, {"status": "ok", "result": r}) for t, r in ok]
    results += [("phone_media", {"status": "error", "code": c, "error": "x"}) for c in (
        "phone_needs_update", "phone_needs_call_permission", "phone_media_song", "phone_no_flash", "phone_flash_busy",
        "phone_alarm_when", "phone_alarm_once", "phone_alarm_past", "phone_timer_how_long", "phone_timer_too_long",
        "phone_no_clock", "phone_needs_overlay", "phone_on_a_call")]
    names = re.compile(r"KOCHERLA|Companion|'[A-Z][a-z]+(?: [a-z]+)*'")  # what the phone itself shows in English
    for tool, res in results:
        said = {lang: phone_phrase(tool, res, lang) for lang in ("en", "te", "hi")}
        assert len({*said.values()}) == 3 and all(said.values()), (tool, res, said)
        assert said["en"].isascii() or "అమ్మ" in said["en"], said["en"]
        assert re.search(r"[\u0C00-\u0C7F]", said["te"]) and re.search(r"[\u0900-\u097F]", said["hi"])
        # the Telugu voice reads neither digits nor Latin letters well
        assert not re.search(r"[A-Za-z0-9]", names.sub("", said["te"])), said["te"]


# -- the actions, with a phone that only notes what it is asked ----------------------------------

@pytest.fixture
def actions(monkeypatch):
    """(PhoneActions, what was sent); the clock is stopped at ``at`` when a test calls set_now()."""
    from backend.phone import tools

    sent, answer = [], {"state": "set"}
    hub = types.SimpleNamespace(call_sync=lambda cmd, args=None, **kw: sent.append((cmd, args)) or answer)

    def set_now(*at):
        class Stopped(dt.datetime):
            @classmethod
            def now(cls, tz=None):
                return cls(2026, 12, 31, *at)

        monkeypatch.setattr(tools, "dt", types.SimpleNamespace(datetime=Stopped, timedelta=dt.timedelta))

    a = tools.PhoneActions(hub)
    a.sent, a.answer, a.set_now = sent, answer, set_now
    return a


def test_alarm_days(actions):
    from backend.tools.registry import ToolError

    actions.set_now(15, 0, 20)
    for at, day, want in [("06:30", "", "tomorrow"), ("06:30", "tomorrow", "tomorrow"), ("18:00", "", "today"),
                          ("18:00", "today", "today"), ("15:00", "", "tomorrow"), ("15:01", "", "today"), ("9:05", "", "tomorrow")]:
        r = actions.alarm(at, day)
        assert (r["day"], r["verified"]) == (want, True), (at, day, r)
        h, m = map(int, at.split(":"))
        assert actions.sent[-1] == ("set_alarm", {"hour": h, "minute": m})
    n = len(actions.sent)
    for at, day, code in [("06:30", "today", "phone_alarm_past"), ("18:00", "tomorrow", "phone_alarm_once"), ("", "", "phone_alarm_when"),
                          ("25:00", "", "phone_alarm_when"), ("6", "", "phone_alarm_when"), ("", "other", "phone_alarm_once"),
                          ("06:00", "other", "phone_alarm_once")]:
        with pytest.raises(ToolError) as e:
            actions.alarm(at, day)
        assert e.value.code == code, (at, day)
    assert len(actions.sent) == n  # refused before anything reached the phone
    actions.set_now(0, 30, 0)  # half past midnight: "tomorrow morning" is the morning that is coming
    assert actions.alarm("06:00", "tomorrow")["day"] == "today"


def test_timer_lengths(actions):
    from backend.tools.registry import ToolError

    actions.answer.update(state="started")
    for minutes, seconds in [(10, 600), (0.5, 30), (90.0, 5400), (1440, 86400)]:
        r = actions.timer(minutes)
        assert actions.sent[-1] == ("set_timer", {"seconds": seconds}) and not r["verified"]  # Android reports no timers
    for minutes, code in [(0, "phone_timer_how_long"), (0.001, "phone_timer_how_long"), (1441, "phone_timer_too_long")]:
        with pytest.raises(ToolError) as e:
            actions.timer(minutes)
        assert e.value.code == code
    assert len(actions.sent) == 4


def test_only_what_the_phone_reports_counts_as_done(actions):
    checks = [
        (lambda: actions.answer_call(), "answered", ("no_call", "already_on", "not_answered")),
        (lambda: actions.media("play"), "playing", ("not_started",)), (lambda: actions.media("pause"), "paused", ("still_playing", "not_playing")),
        (lambda: actions.media("next"), None, ("sent", "not_playing")),
        (lambda: actions.alarm("06:00"), "set", ("set_unseen", "not_seen", "waiting_for_unlock", "locked")),
        (lambda: actions.timer(5), None, ("started", "waiting_for_unlock", "locked")),
        (lambda: actions.clock("alarms"), None, ("started", "waiting_for_unlock", "locked")),
    ]
    for do, good, others in checks:
        known = (*others, good) if good else others
        for state in (*known, "something else", None, 5):
            actions.answer.clear()
            actions.answer.update(state=state)
            r = do()
            assert r["verified"] is (state is not None and state == good), (state, r)
            assert r["state"] == (state if state in known else "unknown") and r["verification"]
    actions.answer.update(state="started", in_front=True)
    assert actions.clock("timers", True)["verified"] is True  # with Usage access the phone sees its clock in front
    for on, reply, good in [(True, {"on": True, "set": True}, True), (False, {"on": False, "set": True}, True),
                            (True, {"on": False, "set": False}, False), (True, {"on": False, "set": True}, False), (False, {}, False)]:
        actions.answer.clear()
        actions.answer.update(reply)
        assert actions.flashlight(on)["verified"] is good, (on, reply)


def test_call_tools_are_never_picked_by_the_language_model(app_client):
    offered = json.dumps(app_client.app.app.state.services.tools.function_specs(routable_only=True))
    assert "phone_media" in offered and "phone_flashlight" in offered
    for tool in ("phone_answer_call", "phone_who_calling", "phone_announce_calls", "phone_find", "phone_stop_ringing"):
        assert tool not in offered


def test_actions_report_offline_without_a_phone(app_client):
    r = app_client.post("/api/phone/command", json={"tool": "phone_wake", "args": {}}).json()
    assert r["status"] == "error" and r["code"] == "phone_offline"
    assert app_client.post("/api/phone/command", json={"tool": "media_play", "args": {}}).status_code == 422


# -- the live connection ---------------------------------------------------------------------

class FakePhone:
    """A simulated Companion app: answers commands like the real one (apps/android/.../Commands.kt).
    ``old``: one from before 0.6.0, which knows no media, flashlight, alarm or answer commands."""

    def __init__(self, server, key: str, locked=True, trusted=True, old=False) -> None:
        from websockets.sync.client import connect

        sock = socket.create_connection(("127.0.0.1", server.port))
        self.ws = connect(f"wss://{FAKE_IP}:{server.port}/ws/phone", sock=sock, ssl=ws_tls(server),
                          additional_headers={"Cookie": f"kocherla_device={key}"}, open_timeout=10).__enter__()
        self.locked, self.trusted, self.screen = locked, trusted, False
        self.front: str | None = None  # the app in front; None = no Usage access
        self.levels = {"volume": 40, "brightness": 50}
        self.call: str | None = None  # None, "ringing" or "active"
        self.old, self.sees_caller, self.can_call = old, True, True
        self.music, self.torch, self.next_alarm = False, False, None
        self.seen: list[dict] = []
        self.closed_code = None
        self.ws.send(json.dumps({"type": "hello", "app_version": "0.5.1" if old else "0.6.0", "info": self.info()}))
        self.ws.send(json.dumps({"type": "apps", "apps": [{"label": "Instagram", "package": "com.instagram.android"},
                                                          {"label": "WhatsApp", "package": "com.whatsapp"}]}))
        self.t = threading.Thread(target=self.loop, daemon=True)
        self.t.start()

    def info(self):
        return {"battery": 64, "charging": False, "network": "wifi", "screen_on": self.screen,
                "locked": self.locked, "model": "SM-A515F", "android": "13", "can_lock": True, "can_side_lock": True, "can_wake": True,
                "can_call": self.can_call, **({} if self.old else {"can_see_caller": self.sees_caller})}

    def more(self, cmd: str, args: dict) -> dict:
        """What a newer app answers (test_phone_notes.py); {"code": ...} for an error."""
        return {}

    def set_call(self, state: str | None, **about) -> None:
        """The phone starts to ring ("ringing", number=..., hidden=..., quiet=...), is answered, or it is over."""
        self.call = state
        self.ws.send(json.dumps({"type": "call", "state": state or "idle", **about}))

    def loop(self):
        from websockets.exceptions import ConnectionClosed

        try:
            while True:
                m = json.loads(self.ws.recv(30))
                self.seen.append(m)
                cmd = m["cmd"]
                if self.old and cmd in ("answer_call", "media", "torch", "set_alarm", "set_timer", "show_clock"):
                    self.ws.send(json.dumps({"type": "result", "id": m["id"], "ok": False, "code": "bad_command",
                                             "error": f"unknown command '{cmd}'"}))
                    continue
                if cmd == "wake":
                    self.screen = True
                    res = {"screen_on": True}
                elif cmd == "unlock":
                    self.screen = True
                    state = "already_unlocked" if not self.locked else ("unlocked" if self.trusted else "needs_you")
                    self.locked = self.locked and not self.trusted
                    res = {"state": state}
                elif cmd == "lock":
                    self.locked, self.screen = True, False
                    res = {"locked": True, "method": "side_key"}
                elif cmd == "open_app":
                    res = {"state": "started", **({"in_front": True} if self.front is not None else {})}
                    if self.front is not None:
                        self.front = m["args"]["package"]
                elif cmd in ("volume", "brightness"):
                    a = m["args"]
                    before = self.levels[cmd]
                    self.levels[cmd] = a["level"] if "level" in a else max(0, min(100, before + a["delta"]))
                    res = {"before": before, "level": self.levels[cmd], "set": True,
                           **({"auto_off": False} if cmd == "brightness" else {})}
                elif cmd == "dial":
                    res = {"state": "started"}
                elif cmd == "call":
                    self.call = "active"
                    res = {"state": "calling"}
                elif cmd == "end_call":
                    res = {"state": {"ringing": "declined", "active": "ended", None: "no_call"}[self.call]}
                    self.call = None
                elif cmd == "answer_call":
                    res = {"state": {"ringing": "answered", "active": "already_on", None: "no_call"}[self.call]}
                    if self.call == "ringing":
                        self.set_call("active")
                elif cmd == "media":
                    a, was = m["args"]["action"], self.music
                    if a in ("next", "previous"):
                        res = {"state": "sent" if was else "not_playing"}
                    else:
                        self.music = a == "play"
                        res = {"state": {"play": "already_playing" if was else "playing",
                                         "pause": "paused" if was else "not_playing"}[a]}
                elif cmd == "torch":
                    self.torch = m["args"]["state"] == "on"
                    res = {"on": self.torch, "set": True}
                elif cmd == "set_alarm":
                    at = "{hour:02d}:{minute:02d}".format(**m["args"])
                    self.next_alarm = self.next_alarm or at
                    res = {"state": "waiting_for_unlock" if self.locked else "set" if self.next_alarm == at else "set_unseen"}
                elif cmd in ("set_timer", "show_clock"):
                    res = {"state": "waiting_for_unlock" if self.locked else "started",
                           **({"in_front": True} if cmd == "show_clock" and self.front is not None else {})}
                elif cmd == "shop":  # Swiggy is installed and takes the search link; Zomato has none
                    a = m["args"]
                    res = {"state": "started", "where": "app", "searched": a["store"] != "zomato" and "query" in a,
                           **({"in_front": True} if self.front is not None else {})}
                elif cmd == "close_app":
                    if self.front is None:
                        res = {"state": "home"}
                    elif self.front == m["args"]["package"]:
                        self.front, res = "launcher", {"state": "closed"}
                    else:
                        res = {"state": "not_in_front"}
                else:
                    res = self.more(cmd, m.get("args") or {})
                    if "code" in res:
                        self.ws.send(json.dumps({"type": "result", "id": m["id"], "ok": False, "error": res["code"], **res}))
                        continue
                self.ws.send(json.dumps({"type": "result", "id": m["id"], "ok": True, "result": {**res, "info": self.info()}}))
        except ConnectionClosed as e:
            self.closed_code = e.rcvd.code if e.rcvd else None


def _pair_app(pc, net):
    url = pc.post("/api/lan/pair?kind=app").json()["url"]
    assert url.startswith(f"kocherla://pair?h={FAKE_IP}&p=") and "&f=" in url
    q = dict(kv.split("=", 1) for kv in url.split("?", 1)[1].split("&"))
    assert len(q["f"]) == 64
    r = net.post("/lan/pair-app", json={"code": q["c"], "name": "Samsung SM-A515F"})
    assert r.status_code == 200, r.text
    return r.json()


def _connected(pc):
    return any(p["connected"] for p in pc.get("/api/phone/status").json()["phones"])


def _wait(cond, s=5.0):
    end = time.time() + s
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.05)
    return cond()


def test_live_phone_pairs_connects_and_runs_commands(lan):  # noqa: F811
    pc, server, net = lan
    assert net.post("/lan/pair-app", json={"code": "wrong-code-123"}).status_code == 403
    got = _pair_app(pc, net)
    assert len(got["key"]) > 30 and got["device_id"]
    phone = FakePhone(server, got["key"], locked=True, trusted=True)
    assert _wait(lambda: _connected(pc))
    st = pc.get("/api/phone/status").json()
    assert st["phones"][0]["connected"] and st["phones"][0]["info"]["battery"] == 64
    assert [a["label"] for a in st["apps"]] == ["Instagram", "WhatsApp"]

    r = pc.post("/api/phone/command", json={"tool": "phone_unlock"}).json()
    assert r["status"] == "ok" and r["result"]["state"] == "unlocked"
    r = pc.post("/api/phone/command", json={"tool": "phone_open_app", "args": {"app": "insta"}}).json()
    assert r["status"] == "unverified" and r["result"]["package"] == "com.instagram.android"
    assert phone.seen[-1]["args"] == {"package": "com.instagram.android"}
    # close: without Usage access the phone goes home and says it could not check
    r = pc.post("/api/phone/command", json={"tool": "phone_close_app", "args": {"app": "instagram"}}).json()
    assert r["status"] == "unverified" and r["result"]["state"] == "home"
    assert phone.seen[-1]["cmd"] == "close_app" and phone.seen[-1]["args"] == {"package": "com.instagram.android"}
    # with Usage access: opening is checked, and only the app in front is closed
    phone.front = "launcher"
    r = pc.post("/api/phone/command", json={"tool": "phone_open_app", "args": {"app": "insta"}}).json()
    assert r["status"] == "ok" and r["result"]["verified"] is True
    r = pc.post("/api/phone/command", json={"tool": "phone_close_app", "args": {"app": "whatsapp"}}).json()
    assert r["status"] == "unverified" and r["result"]["state"] == "not_in_front"
    r = pc.post("/api/phone/command", json={"tool": "phone_close_app", "args": {"app": "instagram"}}).json()
    assert r["status"] == "ok" and r["result"]["state"] == "closed"
    r = pc.post("/api/phone/command", json={"tool": "phone_open_app", "args": {"app": "Snapchat"}}).json()
    assert r["status"] == "error" and r["code"] == "phone_app_not_found"
    # volume and brightness: a level, or a change from what the phone reports
    r = pc.post("/api/phone/command", json={"tool": "phone_volume", "args": {"delta": 10}}).json()
    assert r["status"] == "ok" and r["result"]["level"] == 50 and phone.seen[-1]["args"] == {"delta": 10}
    r = pc.post("/api/phone/command", json={"tool": "phone_brightness", "args": {"level": 20}}).json()
    assert r["status"] == "ok" and r["result"]["level"] == 20
    r = pc.post("/api/phone/command", json={"tool": "phone_volume", "args": {}}).json()
    assert r["status"] == "error" and r["code"] == "bad_args"
    # the dialer gets the number with the country code; nothing is called
    r = pc.post("/api/phone/command", json={"tool": "phone_dialer", "args": {"number": "98765 43210"}}).json()
    assert r["result"]["state"] == "started"
    assert (phone.seen[-1]["cmd"], phone.seen[-1]["args"]) == ("dial", {"number": "+919876543210"})
    # a call to a saved contact asks first, and only "yes" sends the number to the phone
    pc.post("/api/contacts", json={"name": "Amma", "phone": "98765 43210", "aliases": "అమ్మ"})
    sent = len(phone.seen)
    r = pc.post("/api/phone/command", json={"tool": "phone_call", "args": {"contact": "amma"}}).json()
    assert r["status"] == "needs_confirmation" and "+919876543210" in r["summary"] and len(phone.seen) == sent
    assert pc.post("/api/tools/confirm", json={"action_id": r["action_id"], "approve": False}).json()["status"] \
        == "declined"
    assert len(phone.seen) == sent
    r = pc.post("/api/phone/command", json={"tool": "phone_call", "args": {"contact": "అమ్మ"}}).json()
    r = pc.post("/api/tools/confirm", json={"action_id": r["action_id"], "approve": True}).json()
    assert r["status"] == "ok" and r["result"]["state"] == "calling" and r["result"]["name"] == "Amma"
    assert phone.seen[-1]["cmd"] == "call" and phone.seen[-1]["args"] == {"number": "+919876543210"}
    # nobody to call: said at once, nothing sent
    r = pc.post("/api/phone/command", json={"tool": "phone_call", "args": {"contact": "Ravi"}}).json()
    assert r["status"] == "error" and r["code"] == "phone_contact_not_found" and phone.seen[-1]["cmd"] == "call"
    r = pc.post("/api/phone/command", json={"tool": "phone_end_call"}).json()
    assert r["status"] == "ok" and r["result"]["state"] == "ended"
    phone.call = "ringing"
    r = pc.post("/api/phone/command", json={"tool": "phone_end_call"}).json()
    assert r["status"] == "ok" and r["result"]["state"] == "declined"
    r = pc.post("/api/phone/command", json={"tool": "phone_end_call"}).json()
    assert r["status"] == "unverified" and r["result"]["state"] == "no_call"
    # a store search goes to the connected phone as a store name and words only; nothing is ordered
    r = pc.post("/api/tools/request", json={"tool": "shop_search", "args": {"store": "swiggy",
                                                                             "query": "chicken biryani"}}).json()
    assert r["status"] == "ok" and r["result"]["device"] == "phone" and r["result"]["searched"] is True
    assert (phone.seen[-1]["cmd"], phone.seen[-1]["args"]) == ("shop", {"store": "swiggy", "query": "chicken biryani"})
    r = pc.post("/api/tools/request", json={"tool": "shop_search", "args": {"store": "zomato", "query": "pizza"}}).json()
    assert r["status"] == "ok" and r["result"]["searched"] is False
    r = pc.post("/api/phone/command", json={"tool": "phone_lock"}).json()
    assert r["status"] == "ok" and r["result"]["locked"] is True and r["result"]["method"] == "side_key"
    r = pc.post("/api/phone/command", json={"tool": "phone_status"}).json()
    assert r["status"] == "ok" and r["result"]["battery"] == 64
    audit = [a["tool"] for a in pc.get("/api/tools/audit").json()]
    assert {"phone_unlock", "phone_open_app", "phone_lock", "lan_device_paired"} <= set(audit)
    assert len(pc.get("/api/phone/status").json()["history"]) >= 4

    # the phone settings are PC-only
    assert net.get("/api/phone/status").status_code == 403

    # emergency disconnect: cut off at once, and refused until turned back on
    pc.post("/api/phone/disconnect")
    assert _wait(lambda: phone.closed_code is not None) and phone.closed_code == 4403
    assert pc.post("/api/phone/command", json={"tool": "phone_wake"}).json()["code"] == "phone_off"
    pc.put("/api/phone/enabled", json={"enabled": True})


def _do(pc, tool, **args):
    return pc.post("/api/phone/command", json={"tool": tool, "args": args}).json()


def test_live_music_flashlight_alarms_and_timers(lan):  # noqa: F811
    pc, server, net = lan
    phone = FakePhone(server, _pair_app(pc, net)["key"], locked=False)
    assert _wait(lambda: _connected(pc))

    def got(tool, **args):
        r = _do(pc, tool, **args)
        return r["status"], r["result"].get("state", r["result"].get("on")), phone.seen[-1]["cmd"], phone.seen[-1]["args"]

    assert got("phone_media", action="next") == ("unverified", "not_playing", "media", {"action": "next"})
    assert got("phone_media", action="play") == ("ok", "playing", "media", {"action": "play"})
    assert got("phone_media", action="play") == ("ok", "already_playing", "media", {"action": "play"})
    assert got("phone_media", action="previous") == ("unverified", "sent", "media", {"action": "previous"})
    assert got("phone_media", action="pause") == ("ok", "paused", "media", {"action": "pause"})
    assert got("phone_flashlight", on=True) == ("ok", True, "torch", {"state": "on"}) and phone.torch
    assert got("phone_flashlight", on=False) == ("ok", False, "torch", {"state": "off"}) and not phone.torch
    first = (dt.datetime.now() + dt.timedelta(hours=1)).strftime("%H:%M")
    later = (dt.datetime.now() + dt.timedelta(hours=2)).strftime("%H:%M")
    h, m = map(int, first.split(":"))
    assert got("phone_alarm", at=first) == ("ok", "set", "set_alarm", {"hour": h, "minute": m})
    assert got("phone_alarm", at=later)[:2] == ("unverified", "set_unseen")
    assert got("phone_timer", minutes=2.5) == ("unverified", "started", "set_timer", {"seconds": 150})
    assert got("phone_clock", tab="alarms", change=True) == ("unverified", "started", "show_clock", {"tab": "alarms"})
    phone.front = "launcher"  # with Usage access
    assert got("phone_clock", tab="timers") == ("ok", "started", "show_clock", {"tab": "timers"})
    phone.locked = True
    assert got("phone_alarm", at=first)[:2] == ("unverified", "waiting_for_unlock")
    # refused here: nothing is sent to the phone
    n = len(phone.seen)
    for tool, args, code in [("phone_media", {"action": "play", "song": "believer"}, "phone_media_song"),
                             ("phone_media", {"action": "delete"}, "bad_args"), ("phone_flashlight", {}, "bad_args"),
                             ("phone_alarm", {"at": ""}, "phone_alarm_when"), ("phone_alarm", {"at": "", "day": "other"}, "phone_alarm_once"),
                             ("phone_timer", {"minutes": 0}, "phone_timer_how_long"), ("phone_timer", {"minutes": 2000}, "phone_timer_too_long")]:
        r = _do(pc, tool, **args)
        assert (r["status"], r["code"]) == ("error", code), (tool, args, r)
    assert len(phone.seen) == n


def test_live_old_companion_app_asks_for_an_update(lan):  # noqa: F811
    pc, server, net = lan
    FakePhone(server, _pair_app(pc, net)["key"], old=True)
    assert _wait(lambda: _connected(pc))
    for tool, args in [("phone_answer_call", {}), ("phone_who_calling", {}), ("phone_media", {"action": "pause"}),
                       ("phone_flashlight", {"on": True}), ("phone_alarm", {"at": "06:00"}), ("phone_timer", {"minutes": 5}),
                       ("phone_clock", {"tab": "alarms"})]:
        r = _do(pc, tool, **args)
        assert (r["status"], r["code"]) == ("error", "phone_needs_update"), (tool, r)
        assert phone_phrase(tool, r, "en").startswith("Update the KOCHERLA Companion app")
    assert _do(pc, "phone_lock")["status"] == "ok"  # what it knows still works


def test_live_call_is_announced_and_answered(lan):  # noqa: F811
    from test_phone_ringing import Voice

    pc, server, net = lan
    s = pc.app.app.state.services
    s.tts = Voice()  # the test folder has no voices
    s.store.add_contact("Amma", "919876543210", "అమ్మ")
    phone = FakePhone(server, _pair_app(pc, net)["key"])
    assert _wait(lambda: _connected(pc))
    with pc.websocket_connect("/ws/voice", headers={"host": "127.0.0.1:8765"}) as page:
        assert _wait(lambda: s.sessions)
        sess = next(iter(s.sessions))
        phone.set_call("ringing", number="+919876543210", quiet=False)
        assert _wait(lambda: sess.state == "speaking") and s.tts.said == ["Amma is calling your phone, sir."]
        page.send_json({"type": "playback_done", "seq": 1})
        assert _wait(lambda: sess.state == "listening" and sess.ring_window)
        r = _do(pc, "phone_who_calling")
        assert r["status"] == "ok" and (r["result"]["state"], r["result"]["name"]) == ("ringing", "Amma")
        page.send_json({"type": "text", "text": "answer it"})
        assert _wait(lambda: len(s.tts.said) == 2 and sess.turn_task.done())
        assert phone.seen[-1]["cmd"] == "answer_call" and phone.call == "active"
        assert s.tts.said[-1] == "Answered, sir. Talk on your phone."
        assert _wait(lambda: s.phone.call_state() == "active")
        page.send_json({"type": "playback_done", "seq": 2})
        assert _wait(lambda: sess.state == "idle")  # the user talks on the phone now: the wake phrase is needed again
        assert _do(pc, "phone_answer_call")["result"]["state"] == "already_on"
        phone.set_call(None)
        assert _wait(lambda: s.phone.call_state() == "idle")
        assert _do(pc, "phone_who_calling")["result"]["state"] == "idle"
        assert _do(pc, "phone_answer_call")["result"]["state"] == "no_call"
        # turned off, it says nothing, but still answers when asked
        assert _do(pc, "phone_announce_calls", on=False)["status"] == "ok"
        phone.set_call("ringing", number="+919876543210", quiet=False)
        assert _wait(lambda: s.phone.call_state() == "ringing") and not sess.ring_window
        assert len(s.tts.said) == 2 and _do(pc, "phone_who_calling")["result"]["name"] == "Amma"
        # "Say who is calling" alone is enough for it; with neither permission the phone cannot see a call
        for phone.can_call, phone.sees_caller, status in ((False, True, "ok"), (False, False, "error")):
            phone.ws.send(json.dumps({"type": "status", "info": phone.info()}))
            assert _wait(lambda: s.phone.phone().info["can_see_caller"] is phone.sees_caller
                         and s.phone.phone().info["can_call"] is False)
            assert _do(pc, "phone_who_calling")["status"] == status
        assert _do(pc, "phone_who_calling")["code"] == "phone_needs_call_permission"
        phone.set_call(None)
        assert _wait(lambda: s.phone.call_state() == "idle")
        # a phone that loses its connection does not ring for ever
        assert _do(pc, "phone_announce_calls", on=True)["status"] == "ok"
        phone.set_call("ringing", quiet=False)
        assert _wait(lambda: sess.state == "speaking" and sess.ring_window) and s.tts.said[-1] == "Your phone is ringing, sir."
        phone.ws.close()
        assert _wait(lambda: sess.state == "idle" and not sess.ring_window) and s.phone.call_state() == "idle"
    # who called is in neither the audit log nor the phone's history and status
    kept = json.dumps([pc.get("/api/tools/audit").json(), pc.get("/api/phone/status").json()])
    assert "phone_who_calling" in kept and "9876543210" not in kept and "Amma" not in kept


def test_live_phone_without_trust_asks_for_the_pin(lan):  # noqa: F811
    pc, server, net = lan
    phone = FakePhone(server, _pair_app(pc, net)["key"], locked=True, trusted=False)
    assert _wait(lambda: _connected(pc))
    r = pc.post("/api/phone/command", json={"tool": "phone_unlock"}).json()
    assert r["status"] == "unverified" and r["result"]["state"] == "needs_you"
    assert phone.locked


def test_live_removed_phone_is_cut_off(lan, monkeypatch):  # noqa: F811
    from backend.lan import guard

    monkeypatch.setattr(guard, "RECHECK_S", -1.0)  # always recheck: Windows' clock ticks every ~15 ms
    pc, server, net = lan
    got = _pair_app(pc, net)
    phone = FakePhone(server, got["key"])
    assert _wait(lambda: _connected(pc))
    pc.delete(f"/api/lan/devices/{got['device_id']}")
    pc.post("/api/phone/command", json={"tool": "phone_wake"})  # the next message notices the removal
    assert _wait(lambda: phone.closed_code is not None) and phone.closed_code == 4401


def test_live_browser_devices_cannot_pose_as_the_app(lan):  # noqa: F811
    from websockets.exceptions import ConnectionClosed, InvalidStatus
    from websockets.sync.client import connect

    pc, server, net = lan
    code = pc.post("/api/lan/pair").json()["url"].split("code=")[1]
    net.post("/lan/pair", data={"code": code, "name": "iPad"})
    cookie = net.cookies.get("kocherla_device")
    sock = socket.create_connection(("127.0.0.1", server.port))
    with pytest.raises((InvalidStatus, ConnectionClosed)):
        with connect(f"wss://{FAKE_IP}:{server.port}/ws/phone", sock=sock, ssl=ws_tls(server),
                     additional_headers={"Cookie": f"kocherla_device={cookie}"}, open_timeout=10) as ws:
            ws.recv(5)
    assert pc.get("/api/phone/status").json()["phones"] == []


def test_a_paired_phone_is_listed_before_it_is_back(lan):  # noqa: F811
    """After a start of KOCHERLA the phone needs a moment to come back: until then it is paired, and not connected."""
    pc, server, net = lan
    status = lambda: pc.get("/api/phone/status").json()["phones"]  # noqa: E731
    assert status() == []
    got = _pair_app(pc, net)
    net.cookies.clear()
    code = pc.post("/api/lan/pair").json()["url"].split("code=")[-1]  # an iPad is no phone
    server.pairing.redeem(code, "iPad")
    only, = status()
    assert (only["id"], only["name"], only["connected"], only["info"], only["apps"]) == (got["device_id"], "Samsung SM-A515F", False, {}, 0)
    assert abs(only["since"] - time.time()) < 60
    FakePhone(server, got["key"])
    assert _wait(lambda: _connected(pc))
    assert len(status()) == 1

""""Where's my phone?" (2027-01-01, the user: 'makes the phone ring at full volume, even on silent, through the
Companion'). No phone and no speech model: a simulated one answers as Ringer.kt does. What matters most: it is loud, so
it starts only when that is what was asked, and one word stops it."""
import asyncio
import json
import types

import pytest

from backend.actions.router import RouteContext, route_rules
from backend.phone import hub as hub_mod
from backend.phone.find import stop_without_name
from backend.phone.hub import PhoneError, check_command, clean_info
from backend.phone.phrases import P, phone_phrase
from backend.phone.tools import FIND_NOTES, PhoneActions
from test_lan import lan  # noqa: F401
from test_phone import _do, _pair_app, _wait
from test_phone_notes import NewPhone
from test_phone_ringing import home, kinds, listens, says  # noqa: F401


def tool(said, **ctx):
    it = route_rules(said, RouteContext(phone=True, **ctx))
    return it and (it.tool or it.kind)


# -- what people say ----------------------------------------------------------------------------------------------

ASKS = """Where's my phone? | Where is my phone | where is my mobile | Hey Kocherla, where is my phone? | where's my phone right now | do you know where my phone is |
can you tell me where my phone is? | I don't know where my phone is | I can't remember where I put my phone | where did I put my phone? | where did I leave my phone |
where have I kept my phone | where did my phone go | have you seen my phone | find my phone | please find my phone | can you find my phone | help me find my phone |
find my mobile phone | locate my phone | I need to find my phone | I'm looking for my phone | search for my phone | ring my phone | Call my phone. | ring my phone loudly |
make my phone ring | can you make my phone ring | play a sound on my phone | give my phone a ring | give a missed call to my phone | I can't find my phone |
I cannot find my phone. | I lost my phone | I've lost my phone | I misplaced my phone | my phone is missing | find where my phone is |
naa phone ekkada undi | phone ekkada | naa phone ekkada pettanu | phone ekkada pettano gurthu ledu | naa phone kanipinchatledu | phone dorakatledu | naa phone ring cheyyi |
naa phone ki call cheyyi | phone vethuku | నా ఫోన్ ఎక్కడ ఉంది? | నా ఫోన్ ఎక్కడుంది | ఫోన్ ఎక్కడ | నా ఫోన్ ఎక్కడ పెట్టాను | నా ఫోన్ కనిపించడం లేదు | నా ఫోన్ కనిపించట్లేదు | ఫోన్ దొరకట్లేదు |
నా ఫోన్ రింగ్ చేయి | నా ఫోన్‌కి కాల్ చేయి | నా ఫోన్ మోగించు | నా ఫోన్ వెతుకు | నా మొబైల్ ఎక్కడ ఉంది |
mera phone kahan hai | mera phone kidhar hai | phone kahan gaya | maine phone kahan rakha | mera phone nahi mil raha hai | mera phone kho gaya | mera phone dhundo | phone bajao |
phone ki ghanti bajao | mere phone par call karo | मेरा फ़ोन कहाँ है? | मेरा फोन कहां है | फ़ोन कहाँ गया | मैंने फ़ोन कहाँ रखा है | मेरा फ़ोन नहीं मिल रहा है | मेरा फ़ोन खो गया | मेरा फ़ोन ढूँढो |
मेरा फ़ोन बजाओ | फ़ोन की घंटी बजाओ | मेरे फ़ोन पर कॉल करो"""
OTHERS = """where is my phone charger | where is my phone number | where are my phone settings | where can I buy a phone | I lost my phone last year | my phone is missing a screw |
my phone is broken | my phone is ringing | why is my phone ringing | find my phone number | find my phone case on amazon | call my phone company | call my mom | call Amma | ring Ravi |
make a phone call | phone call cheyyi | phone cheyyi | Ravi ki phone cheyyi | రవికి ఫోన్ చేయి | ఫోన్ చేయి | make my phone silent | play music on my phone | play a sound | set an alarm on my phone |
start the alarm on my phone | how do I find my lost phone | how can I locate my phone without internet | what happens if I lost my phone | unlock my phone | open youtube on my phone |
where are my keys | where is my laptop | find my resume | phone par gaana bajao | फ़ोन पर गाना बजाओ | राम को फ़ोन करो | phone rakh do | phone utha lo | फ़ोन उठाओ | ఫోన్ ఎత్తు | stop the music"""
STOPS = """stop ringing | Stop ringing my phone. | stop the ringing | stop the ringing on my phone | make my phone stop ringing | stop my phone from ringing | turn off the ringing |
ring aapu | phone ring aapu | రింగ్ ఆపు | ఫోన్ రింగ్ ఆపు | ఫోన్ మోగడం ఆపు | ring band karo | phone ki ghanti band karo | रिंग बंद करो | फ़ोन की घंटी बंद करो"""
WHILE = """stop | Stop it! | stop, stop | stop, I found it | okay stop | found it | I found it | I've found it, thanks. | okay I found it thank you | I found my phone | got it | I got it, you can stop now |
there it is | that's enough | be quiet | turn it off | dorikindi | phone dorikindi | chalu | aapu | దొరికింది | నా ఫోన్ దొరికింది | చాలు | సరే ఆపు | bas karo | mil gaya | mera phone mil gaya hai | बस | मिल गया |
ठीक है, मिल गया | बंद करो"""
WHILE_OTHERS = """stop the music | pause the music | stop the timer | what time is it | thanks | okay | I found a good song | I found it interesting that you said so | I can hear it | where is it |
it's raining | tell me a joke | got a minute"""


def each(block):
    return [x.strip() for x in block.replace("\n", " ").split("|")]


@pytest.mark.parametrize("said", each(ASKS))
def test_ways_to_ask(said):
    assert tool(said) == "phone_find"


@pytest.mark.parametrize("said", each(OTHERS))
def test_it_never_rings_for_anything_else(said):
    assert tool(said) not in ("phone_find", "phone_stop_ringing")


@pytest.mark.parametrize("said", each(STOPS))
def test_ways_to_stop_it_at_any_time(said):
    assert tool(said) == tool(said, phone_rung=True) == "phone_stop_ringing" and stop_without_name(said)


@pytest.mark.parametrize("said", each(WHILE))
def test_one_word_stops_it_while_it_rings(said):
    assert tool(said, phone_rung=True, player_active=True) == "phone_stop_ringing"
    assert tool(said) != "phone_stop_ringing"


@pytest.mark.parametrize("said", each(WHILE_OTHERS))
def test_everything_else_is_heard_as_usual_while_it_rings(said):
    assert tool(said, phone_rung=True, player_active=True) == tool(said, player_active=True) != "phone_stop_ringing"


def test_a_real_call_comes_first():
    assert tool("cut it", phone_rung=True, phone_ringing=True) == "phone_end_call"
    assert tool("answer it", phone_rung=True, phone_ringing=True) == "phone_answer_call"


def test_without_the_name_the_ringing_or_the_phone_must_be_named():
    """The microphone hears all talk in the room: "stop" and "bas" there are not for KOCHERLA."""
    assert all(stop_without_name(x) for x in ("stop ringing", "I found my phone", "found it, thanks", "ఫోన్ దొరికింది", "फ़ोन मिल गया"))
    assert not any(stop_without_name(x) for x in ("stop", "bas", "chalu", "enough", "I found a song", "the phone is on the table"))


# -- the command and what the phone answers ------------------------------------------------------------------------

def test_the_command_is_checked():
    assert check_command("ring", {"state": "on"}) == {"state": "on"}
    for args in ({}, {"state": "loud"}, {"state": True}, {"state": "on", "minutes": 60}):
        with pytest.raises(PhoneError):
            check_command("ring", args)
    assert clean_info({"can_ring": True, "ringing": "yes"}) == {"can_ring": True}


def acting(answer, info=None, call="idle", error=None, last_seen=None):
    """PhoneActions with a phone that gives one answer; ``sent`` collects what it was asked."""
    sent = []

    def phone():
        if error:
            raise PhoneError("no", error)
        return types.SimpleNamespace(info=info if info is not None else {"can_ring": True, "ringing": False})

    hub = types.SimpleNamespace(call_sync=lambda cmd, args=None, **kw: sent.append((cmd, args)) or answer, phone=phone, call_state=lambda: call,
                                last_seen=last_seen or {})
    a = PhoneActions(hub)
    a.sent = sent
    return a


@pytest.mark.parametrize("answer,state,verified,said", [
    ({"state": "ringing", "level": 100, "muted": False, "lit": True}, "ringing", True, "Your phone is ringing at full volume. Say “stop ringing” when you find it."),
    ({"state": "ringing", "level": 60, "muted": False, "lit": True}, "low", False, "only let me turn it up to 60 percent"),
    ({"state": "ringing", "level": 100, "muted": True, "lit": True}, "muted", False, "Look for its screen: it is lit."),
    ({"state": "ringing", "level": 0, "muted": True, "lit": False}, "muted", False, "I can't make it heard"),
    ({"state": "in_call", "level": 40}, "in_call", False, "There is a call on your phone"),
    ({"state": "no_sound", "level": 100}, "no_sound", False, "couldn't play a sound"),
    ({"state": "ringing", "level": "loud"}, "low", False, "only let me turn it up to 0 percent"),
    ({}, "unknown", False, "did not say whether it does"),
])
def test_only_a_phone_at_full_volume_counts_as_ringing(answer, state, verified, said):
    a = acting(answer)
    r = a.find()
    assert (r["state"], r["verified"]) == (state, verified) and a.sent == [("ring", {"state": "on"})] and r["verification"]
    assert said in phone_phrase("phone_find", {"status": "ok" if verified else "unverified", "result": r}, "en")


def test_every_answer_has_words_in_three_languages():
    for state in [*FIND_NOTES, "unknown"]:
        for lang in ("en", "te", "hi"):
            said = phone_phrase("phone_find", {"status": "unverified", "result": {"state": state, "level": 60, "lit": True, "ago_s": 300}}, lang)
            assert said and "{" not in said and not (lang == "te" and any(ch.isdigit() for ch in said)), (state, lang, said)
    for state in ("stopped", "not_ringing", "call", "offline", "unknown"):
        assert all(phone_phrase("phone_stop_ringing", {"status": "unverified", "result": {"state": state}}, x) for x in ("en", "te", "hi"))


def test_a_phone_that_is_not_connected(monkeypatch):
    from backend.phone import tools

    monkeypatch.setattr(tools.time, "time", lambda: 10_000.0)
    a = acting({}, error="phone_offline", last_seen={"p1": {"at": 10_000.0 - 300}, "old": {"at": 5.0}})
    r = a.find()
    said = phone_phrase("phone_find", {"status": "unverified", "result": r}, "en")
    assert not r["verified"] and a.sent == [] and said == ("Your phone isn't connected, so I can't make it ring. It was connected until 5 minutes ago. "
                                                          "Try calling it from another phone.")
    never = phone_phrase("phone_find", {"status": "unverified", "result": acting({}, error="phone_offline").find()}, "en")
    assert "until" not in never and never.endswith("from another phone.")
    # the phone goes on by itself when the connection breaks: then only it, or the two minutes, can end it
    assert "tap “Found it”" in phone_phrase("phone_stop_ringing", {"result": acting({}, error="phone_offline").stop_ringing()}, "en")


def test_phone_control_off_and_an_old_app_are_said_as_such():
    from backend.tools.registry import ToolError

    for a, code in ((acting({}, error="phone_off"), "phone_off"), (acting({}, info={"battery": 50}), "phone_needs_update")):
        for act in (a.find, a.stop_ringing):
            with pytest.raises(ToolError) as e:
                act()
            assert e.value.code == code and a.sent == [] and code in P


def test_stopping_leaves_a_call_alone():
    a = acting({"state": "stopped"}, call="ringing")
    r = a.stop_ringing()
    assert r["state"] == "call" and not r["verified"] and a.sent == []
    assert "decline the call" in phone_phrase("phone_stop_ringing", {"result": r}, "en")
    a = acting({"state": "stopped"})
    assert a.stop_ringing()["verified"] and a.sent == [("ring", {"state": "off"})]
    assert not acting({"state": "not_ringing"}).stop_ringing()["verified"]


# -- the real connection, with a simulated Companion 0.9.0 ---------------------------------------------------------

class RingPhone(NewPhone):
    """Companion 0.9.0."""
    ringing = False
    level, muted, busy = 100, False, False

    def info(self):
        return {**super().info(), "can_reply": True, "can_ring": True, "ringing": self.ringing}

    def more(self, cmd, args):
        if cmd != "ring":
            return super().more(cmd, args)
        if args["state"] == "off":
            was, self.ringing = self.ringing, False
            return {"state": "stopped" if was else "not_ringing"}
        if self.busy:
            return {"state": "in_call", "level": 40, "muted": False, "lit": False}
        self.ringing = self.screen = True
        return {"state": "ringing", "level": self.level, "muted": self.muted, "lit": True}

    def found(self):
        """Somebody taps "Found it"."""
        self.ringing = False
        self.ws.send(json.dumps({"type": "status", "info": self.info()}))


@pytest.fixture
def live(lan):  # noqa: F811
    pc, server, net = lan
    s = pc.app.app.state.services
    s.store.set_setting(hub_mod.SETTING_NOTES, True)
    phone = RingPhone(server, _pair_app(pc, net)["key"], locked=True)
    assert _wait(lambda: pc.get("/api/phone/status").json()["phones"])
    return types.SimpleNamespace(pc=pc, s=s, phone=phone)


def test_live_it_rings_until_it_is_found(live):
    r = _do(live.pc, "phone_find")
    assert (r["status"], r["result"]["state"], live.phone.ringing) == ("ok", "ringing", True) and live.s.phone.rung()
    assert live.pc.get("/api/phone/status").json()["phones"][0]["info"]["ringing"] is True  # for the button on the Mobile page
    live.phone.found()
    assert _wait(lambda: not live.s.phone.rung())
    assert _do(live.pc, "phone_stop_ringing")["result"]["state"] == "not_ringing"
    _do(live.pc, "phone_find")
    r = _do(live.pc, "phone_stop_ringing")
    assert (r["status"], r["result"]["state"], live.phone.ringing) == ("ok", "stopped", False) and not live.s.phone.rung()


def test_live_in_a_call_it_stays_quiet(live):
    live.phone.busy = True
    r = _do(live.pc, "phone_find")
    assert (r["status"], r["result"]["state"], live.phone.ringing) == ("unverified", "in_call", False)


def test_live_the_emergency_stop_makes_it_quiet(live):
    _do(live.pc, "phone_find")
    r = live.pc.post("/api/security/stop").json()
    try:
        assert "the ringing of your phone" in r["result"]["halted"]
        assert _wait(lambda: not live.phone.ringing)
        # while everything is stopped it cannot be started, but it can always be ended
        assert _do(live.pc, "phone_find")["code"] == "automation_stopped"
        live.phone.ringing = True
        assert _do(live.pc, "phone_stop_ringing")["status"] == "ok" and not live.phone.ringing
    finally:
        live.s.security.resume()


def test_live_ask_first_asks_to_ring_but_never_to_stop(live):
    sec, tools = live.s.security, live.s.tools
    before = sec.modes()
    sec.set_modes({"phone": "ask"})
    try:
        r = tools.request("phone_find", {}, "voice")
        assert r["status"] == "needs_confirmation" and not live.phone.ringing
        assert tools.confirm(r["action_id"], True)["status"] == "ok" and live.phone.ringing
        assert tools.request("phone_stop_ringing", {}, "voice")["status"] == "ok" and not live.phone.ringing
    finally:
        sec.set_modes({"phone": before["phone"]})


def test_the_language_model_can_never_start_it(live):
    offered = json.dumps(live.s.tools.function_specs(routable_only=True))
    assert "phone_find" not in offered and "phone_stop_ringing" not in offered and "phone_flashlight" in offered


# -- the voice ------------------------------------------------------------------------------------------------------

def test_stop_ringing_needs_no_wake_phrase_while_it_rings(home):  # noqa: F811
    async def go():
        a = home.page()
        listens(home, a, "Stop ringing.", "Stop.", "Stop ringing.", "I found my phone.")
        await says(a)
        assert a.handled == [] and a.state == "idle"  # it does not ring: talk in the room
        home.conn.info["ringing"] = True
        await says(a)
        assert a.handled == []  # "stop" can be meant for anybody in the room
        for n, said in enumerate(("Stop ringing.", "I found my phone."), 1):
            a.state = "idle"
            await says(a)
            assert len(a.handled) == n and a.handled[-1] == said and route_rules(said, a._route_ctx()).tool == "phone_stop_ringing"
        assert a.models == ["base"] * 4 and kinds(a, "transcript")[0]["typed"] is False

    asyncio.run(go())

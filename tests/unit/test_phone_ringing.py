"""A call on the paired phone: KOCHERLA says who it is, then takes "answer it", "decline" or "who is it"
without the wake phrase for as long as the phone rings, and nothing else, because the microphone may be
hearing the ringtone (backend/phone/announce.py, VoiceSession.announce_call). No phone and no speech model:
the hub gets the messages a phone would send, and the session 'hears' the given texts."""
import asyncio
import json
import time
import types

import numpy as np
import pytest

from backend.actions.router import route_rules
from backend.config import Settings
from backend.memory.store import Store
from backend.phone import announce
from backend.phone.announce import CallAnnouncer
from backend.phone.hub import PhoneConn, PhoneHub, clean_call
from backend.phone.phrases import phone_phrase, ring_phrase, spoken_number
from backend.phone.tools import SETTING_ANNOUNCE, caller_of
from backend.speech.vad import FRAME, SR
from backend.voice.session import VoiceSession

NUMBER = "+919876543210"
AMMA = {"name": "Amma", "phone": "919876543210", "aliases": "అమ్మ"}  # numbers are saved in this form (contacts.py)


# -- what the phone says about a call -----------------------------------------------------------

@pytest.mark.parametrize("raw,clean", [
    ({"state": "ringing", "number": "+91 98765-43210"}, {"state": "ringing", "number": NUMBER, "quiet": False}),
    ({"state": "ringing", "number": "121", "quiet": True}, {"state": "ringing", "number": "121", "quiet": True}),
    ({"state": "ringing", "hidden": True}, {"state": "ringing", "hidden": True, "quiet": False}),
    ({"state": "ringing", "number": "call <b>me</b>", "quiet": "yes"}, {"state": "ringing", "quiet": False}),
    ({"state": "ringing", "number": 98765}, {"state": "ringing", "quiet": False}),
    ({"state": "active", "number": NUMBER}, {"state": "active"}),  # who called is kept only while it rings
    ({"state": "idle"}, {"state": "idle"}), ({"state": "exploding"}, None), ({}, None),
])
def test_only_known_call_fields_are_kept(raw, clean):
    assert clean_call(raw) == clean


def test_the_name_comes_only_from_kocherlas_own_contacts():
    saved = [{"name": "Ravi", "phone": "919000000001", "aliases": ""}, AMMA]
    for said in ("+919876543210", "09876543210", "9876543210"):
        assert caller_of({"state": "ringing", "number": said}, saved)["name"] == "Amma", said
    who = caller_of({"state": "ringing", "number": "+919876500000"}, saved)
    assert who["name"] == "" and who["number"] == "+919876500000" and not who["hidden"]
    assert caller_of({"state": "ringing", "number": "121"}, saved)["name"] == ""
    assert caller_of({"state": "ringing", "hidden": True}, saved)["hidden"] is True
    assert caller_of({"state": "ringing"}, [{"name": "No number", "phone": ""}])["name"] == ""


def test_what_is_said_when_it_rings():
    assert ring_phrase(caller_of({"number": NUMBER}, [AMMA]), "en") == "Amma is calling your phone."
    assert "అమ్మ" in ring_phrase(caller_of({"number": NUMBER}, [AMMA]), "te")
    assert ring_phrase(caller_of({"number": NUMBER}, []), "en") == "9 8 7 6 5, 4 3 2 1 0 is calling your phone."
    assert ring_phrase({"hidden": True}, "en") == "A private number is calling your phone."
    assert ring_phrase({}, "en") == "Your phone is ringing."
    assert spoken_number("18001234567", "en") == "1 8 0 0, 1 2 3 4, 5 6 7"
    assert spoken_number(NUMBER, "te").startswith("తొమ్మిది ఎనిమిది ఏడు")


# -- a hub, an announcer and voice sessions ------------------------------------------------------

class Voice:
    """Stands in for the installed voices, which a test folder does not have."""

    def __init__(self):
        self.said, self.delay = [], 0.0

    def voice_for(self, lang):
        return "test"

    def installed_voices(self):
        return []

    async def synthesize(self, text, lang="en", voice_id=None, speed=1.0):
        await asyncio.sleep(self.delay)
        self.said.append(text)
        return types.SimpleNamespace(pcm16=b"\\0\\0", sample_rate=16000, audio_s=0.1, processing_s=0.01, voice="test")


class Player:
    state, active = "idle", False

    def duck(self, on):
        pass


@pytest.fixture
def home(tmp_path, monkeypatch):
    """KOCHERLA with one connected phone; home.page() opens a page with its microphone on."""
    monkeypatch.setattr(announce, "POLL_S", 0.005)
    store = Store(tmp_path / "t.db")
    store.add_contact(AMMA["name"], AMMA["phone"], AMMA["aliases"])
    hub = PhoneHub(store)
    errors = []
    s = types.SimpleNamespace(store=store, settings=Settings(), tools=None, llm_router=None, llm_router_enabled=False,
                              devices=None, media=types.SimpleNamespace(player=Player()), phone=hub, sessions=set(), tts=Voice(),
                              monitor=types.SimpleNamespace(record_error=lambda *a: errors.append(a)))
    conn = PhoneConn(None, {"id": "p1", "name": "Phone"}, None)
    hub.conns["p1"] = conn
    announcer = CallAnnouncer(s)
    hub.on_call = announcer.on_call

    def phone(state, who=conn, **about):
        hub._on_message(who, json.dumps({"type": "call", "state": state, **about}))

    def page(heard=(), mic=0.0):
        sent, handled, texts = [], [], list(heard)

        async def send(m):
            sent.append(m)

        async def send_audio(b):
            pass

        async def transcribe(audio, turn):
            return texts.pop(0), "en"

        async def handle(text, lang, turn):
            handled.append(text)
            return True

        sess = VoiceSession(s, send, send_audio)
        sess._transcribe, sess._handle_intent, sess.last_audio = transcribe, handle, mic
        sess.sent, sess.handled = sent, handled
        s.sessions.add(sess)
        return sess

    async def done():
        """Until the announcer has finished."""
        await asyncio.wait_for(announcer.task, 5)

    return types.SimpleNamespace(s=s, hub=hub, conn=conn, phone=phone, page=page, done=done, errors=errors, voice=s.tts,
                                 announcer=announcer)


def kinds(sess, kind):
    return [m for m in sess.sent if m["type"] == kind]


async def played(sess):
    """The page reports that it has played everything."""
    await sess.on_text(json.dumps({"type": "playback_done", "seq": sess.audio_seq}))


async def hear(sess, seconds=1.0, speech_s=0.8):
    await sess._turn(np.zeros(int(seconds * SR), dtype=np.float32), speech_s=speech_s)


def test_the_caller_is_said_once_and_answer_it_needs_no_wake_phrase(home):
    async def go():
        a = home.page(["answer it"])
        home.phone("ringing")  # Android's first message has no number yet
        home.phone("ringing", number=NUMBER)
        await home.done()
        assert home.voice.said == ["Amma is calling your phone, sir."]
        assert kinds(a, "notice")[0]["message"] == "Amma is calling your phone, sir." and a.state == "speaking"
        await played(a)
        assert a.state == "listening" and a.ring_window
        a.listen_deadline = time.monotonic() - 60  # a phone rings longer than a follow-up window lasts
        await a.on_audio(np.zeros(FRAME * 2, dtype=np.int16).tobytes())
        assert a.state == "listening"
        await hear(a)
        assert a.handled == ["answer it"]

    asyncio.run(go())


def test_a_number_that_comes_after_the_announcement_is_not_a_new_call(home):
    async def go():
        a = home.page()
        home.phone("ringing")
        await home.done()
        assert home.voice.said == ["Your phone is ringing, sir."]
        await played(a)  # KOCHERLA is free again, and still does not repeat itself
        home.phone("ringing", number=NUMBER)
        await asyncio.sleep(0.05)
        assert len(home.voice.said) == 1 and len(kinds(a, "notice")) == 1
        assert caller_of(home.conn.call, home.s.store.list_contacts())["name"] == "Amma"  # "who is it" knows

    asyncio.run(go())


def test_only_call_commands_are_taken_while_it_rings(home):
    async def go():
        a = home.page(["la la la turn up the music", "open notepad", "yes", "who is it", "stop announcing calls", "decline it",
                       "stop", "Hey Kocherla, open notepad"])
        home.phone("ringing", number=NUMBER)
        await home.done()
        await played(a)
        for _ in range(8):  # the ringtone, talk in the room, then commands
            await hear(a)
            a.ring_window, a.state = True, "listening"
        assert a.handled == ["who is it", "stop announcing calls", "decline it", "stop", "open notepad"]
        assert [n["ignored"] for n in kinds(a, "notice") if "ignored" in n] == ["ringing"] * 3

    asyncio.run(go())


def test_the_name_alone_opens_it_for_any_command(home):
    async def go():
        a = home.page(["Hey Kocherla", "open notepad"])
        home.phone("ringing", number=NUMBER)
        await home.done()
        await played(a)
        await hear(a)
        assert a.state == "listening" and not a.ring_window
        await hear(a)
        assert a.handled == ["open notepad"]

    asyncio.run(go())


def test_the_button_and_typing_take_any_command_while_it_rings(home):
    async def go():
        a = home.page(["open notepad"])
        a._warm_llm = lambda: None
        home.phone("ringing", number=NUMBER)
        await home.done()
        await played(a)
        await a.on_text(json.dumps({"type": "ptt_start"}))
        assert a.state == "listening" and not a.ring_window
        a.ptt = False
        await hear(a)
        a.ring_window, a.state = True, "listening"
        await a._turn(None, typed="play music")
        assert a.handled == ["open notepad", "play music"]

    asyncio.run(go())


@pytest.mark.parametrize("answered", [True, False])
def test_when_the_ringing_stops_nothing_more_is_taken(home, answered):
    async def go():
        a = home.page(["[music]"])
        home.phone("ringing", number=NUMBER)
        await home.done()
        await played(a)
        home.phone("active" if answered else "idle")
        await home.done()
        assert a.state == "idle" and not a.ring_window
        # a sound that was being transcribed at that moment does not open a listening window either
        a.ring_window, a.state = True, "listening"
        await hear(a)
        assert a.state == "idle"

    asyncio.run(go())


def test_an_announcement_that_is_out_of_date_is_cut_short(home):
    async def go():
        a = home.page()
        home.phone("ringing", number=NUMBER)
        await home.done()
        assert a.state == "speaking"
        home.phone("active")  # picked up on the phone while KOCHERLA was still speaking
        await home.done()
        assert a.state == "idle" and [m["reason"] for m in kinds(a, "interrupted")] == ["call"]
        # picked up while the sentence was still being made: it is not said at all
        home.phone("idle")
        await home.done()
        home.voice.delay = 0.05
        home.phone("ringing", number=NUMBER)
        await asyncio.sleep(0.02)
        home.phone("idle")
        await asyncio.sleep(0.1)
        assert a.state == "idle" and not a.ring_window and len(kinds(a, "audio_meta")) == 1

    asyncio.run(go())


def test_what_the_user_begins_meanwhile_goes_first(home):
    """Making the sentence takes a moment. The talk button pressed in that moment is not talked over."""
    async def go():
        a = home.page(["open notepad"])
        a._warm_llm = lambda: None
        home.voice.delay = 0.05
        home.phone("ringing", number=NUMBER)
        await asyncio.sleep(0.02)
        await a.on_text(json.dumps({"type": "ptt_start"}))
        await a.on_audio(np.zeros(SR, dtype=np.int16).tobytes())
        await asyncio.sleep(0.1)
        assert a.ptt and a.state == "listening" and not kinds(a, "audio_meta") and not kinds(a, "notice")
        await a.on_text(json.dumps({"type": "ptt_end"}))
        await a.turn_task
        assert a.handled == ["open notepad"]
        a.state = "listening"  # it was answered, and the phone still rings: now the caller is said
        await home.done()
        assert [m["text"] for m in kinds(a, "audio_meta")] == ["Amma is calling your phone, sir."] and a.ring_window

    asyncio.run(go())


def test_the_button_pressed_as_the_announcement_goes_out_stops_it(home):
    async def go():
        a = home.page()
        a._warm_llm = lambda: None

        async def pressed_first(sound):
            await a.on_text(json.dumps({"type": "ptt_start"}))
            a.sent.append({"type": "sound"})

        a._send_bytes = pressed_first
        home.phone("ringing", number=NUMBER)
        await home.done()
        assert a.ptt and a.state == "listening" and not a.ring_window  # the recording goes on
        assert [m["type"] for m in a.sent if m["type"] in ("sound", "interrupted")][-2:] == ["sound", "interrupted"]

    asyncio.run(go())


def test_talk_on_the_phone_is_not_taken_for_commands(home):
    async def go():
        a = home.page(["(noise)"])
        home.phone("active")
        await home.done()
        a.audio_seq, a.state = 1, "speaking"  # a reply given during the call
        await played(a)
        assert a.state == "idle"
        # called by name, one command is taken, also after a cough
        a.called, a.state = True, "speaking"
        await a._after_reply()
        assert a.state == "listening"
        a.called = True
        await hear(a)
        assert a.state == "listening" and a.called

    asyncio.run(go())


def test_the_name_alone_is_listened_to_while_music_plays(home):
    """"Hey Kocherla" (reply: "Yes?") used to go straight back to waiting for the wake phrase."""
    async def go():
        a = home.page()
        home.s.media.player.state = "playing"
        a.state = "speaking"
        await a._after_reply()
        assert a.state == "idle"  # after an ordinary reply: the song's words must not become commands
        a.called, a.state = True, "speaking"
        await a._after_reply()
        assert a.state == "listening"

    asyncio.run(go())


@pytest.mark.parametrize("why", ["quiet phone", "turned off", "second call"])
def test_when_it_stays_silent(home, why):
    async def go():
        a = home.page()
        if why == "turned off":
            home.s.store.set_setting(SETTING_ANNOUNCE, False)
        if why == "second call":
            home.phone("active")
            await home.done()
        home.phone("ringing", number=NUMBER, quiet=why == "quiet phone")
        await asyncio.sleep(0.05)
        assert home.voice.said == [] and not kinds(a, "notice")
        assert home.hub.call_state() == ("active" if why == "second call" else "ringing")
        # asked for, it still answers
        assert caller_of(home.conn.call, home.s.store.list_contacts())["name"] == "Amma"

    asyncio.run(go())


def test_it_waits_for_a_quiet_moment(home):
    async def go():
        a = home.page()
        a.state = "thinking"
        home.phone("ringing", number=NUMBER)
        await asyncio.sleep(0.05)
        assert home.voice.said == []
        a.state = "listening"
        a.ep.active = True  # the user is speaking
        await asyncio.sleep(0.03)
        assert home.voice.said == []
        a.ep.active = False
        await home.done()
        assert home.voice.said == ["Amma is calling your phone, sir."]

    asyncio.run(go())


def test_it_gives_up_when_the_ringing_stops_first(home):
    async def go():
        a = home.page()
        a.state = "thinking"
        home.phone("ringing", number=NUMBER)
        await asyncio.sleep(0.02)
        home.phone("idle")
        await home.done()
        a.state = "idle"
        await asyncio.sleep(0.03)
        assert home.voice.said == []

    asyncio.run(go())


def test_one_page_speaks_the_one_last_heard(home, monkeypatch):
    async def go():
        a, b, gone = home.page(), home.page(), home.page(mic=30.0)
        gone.closed = True
        for old, new in ((a, b), (b, a)):  # whatever the order they were opened in
            old.last_audio, new.last_audio = 10.0, 20.0
            old.sent.clear(), new.sent.clear(), home.voice.said.clear()
            home.phone("ringing", number=NUMBER)
            await home.done()
            assert len(home.voice.said) == 1 and kinds(new, "notice") and not kinds(old, "notice") and not old.ring_window
            home.phone("idle")
            await home.done()
        # another page is busy: it is waited for, but not for ever
        old.state = "speaking"
        monkeypatch.setattr(announce, "ALL_QUIET_S", 0.05)
        home.phone("ringing", number=NUMBER)
        await asyncio.sleep(0.02)
        assert len(home.voice.said) == 1
        await home.done()
        assert len(home.voice.said) == 2

    asyncio.run(go())


def test_the_language_and_no_voice(home):
    async def go():
        a = home.page()
        a.cfg.language = "te"
        home.phone("ringing", number=NUMBER)
        await home.done()
        assert "అమ్మ" in home.voice.said[0]
        home.phone("idle")
        await home.done()
        home.voice.voice_for = lambda lang: None  # no Telugu voice installed: shown, not said
        home.phone("ringing", number=NUMBER)
        await home.done()
        assert len(home.voice.said) == 1 and not a.ring_window and a.state == "idle"
        assert "అమ్మ" in [n for n in kinds(a, "notice") if n.get("key") == "call"][-1]["message"]

    asyncio.run(go())


def test_an_error_is_recorded_without_the_caller(home):
    async def go():
        a = home.page()

        async def broken(text, lang):
            raise RuntimeError(f"could not say: {text}")

        a.announce_call = broken
        home.phone("ringing", number=NUMBER)
        await home.done()
        assert home.errors == [("phone_call", "RuntimeError")]

    asyncio.run(go())


def test_a_lost_connection_ends_the_ringing(home):
    async def go():
        a = home.page()
        home.phone("ringing", number=NUMBER)
        await home.done()
        await played(a)
        del home.hub.conns["p1"]  # as PhoneHub.serve does when the phone is gone
        home.hub._call_changed(home.conn, {"state": "idle"})
        await home.done()
        assert a.state == "idle" and home.hub.call_state() == "idle"

    asyncio.run(go())


# -- replies about calls ---------------------------------------------------------------------------


# -- "end the call" without the wake phrase, while a call rings or is on ------------------------

def listens(home, page, *texts):
    """What the light wake-check model writes for the next things said."""
    texts = list(texts)

    async def transcribe(audio, model, language=None, initial_prompt=None):
        page.models.append(model)
        return types.SimpleNamespace(text=texts.pop(0), processing_s=0.1)

    page.models = []
    home.s.stt = types.SimpleNamespace(available=lambda m: True, transcribe=transcribe)


async def says(page, seconds=1.0):
    page.turn_task = None
    await page._check_wake(np.zeros(int(seconds * SR), dtype=np.float32))
    if page.turn_task is not None:
        await page.turn_task


def test_a_call_that_is_on_is_ended_without_the_wake_phrase(home):
    async def go():
        a = home.page()
        home.phone("active")
        await home.done()
        listens(home, a, "Okay, I will call you later.", "In the call.", "Cut it.")
        await says(a)  # talk to the person on the phone
        assert a.handled == [] and a.state == "idle" and not kinds(a, "transcript")
        await says(a)  # how the model writes "End the call."
        assert a.handled == ["In the call."] and route_rules("In the call.", a._route_ctx()).tool == "phone_end_call"
        assert kinds(a, "transcript")[0]["typed"] is False
        a.state = "idle"
        await says(a)  # "it" may be anything in talk on the phone
        assert len(a.handled) == 1 and a.models == ["base"] * 3  # the main model was never needed

    asyncio.run(go())


def test_the_same_words_do_nothing_without_a_call(home):
    async def go():
        a = home.page()
        listens(home, a, "End the call.", "In the call.")
        await says(a)
        await says(a)
        assert a.handled == [] and a.state == "idle"
        # the other person hung up while it was being heard: nothing is left to end, and nothing is said
        await a._turn(None, heard="In the call.")
        assert a.handled == [] and a.state == "idle" and home.voice.said == []

    asyncio.run(go())


def test_a_ringing_call_that_was_not_announced_takes_call_commands(home):
    async def go():
        a = home.page()
        home.phone("ringing", quiet=True)  # the phone is silent, so KOCHERLA is too
        assert not a.ring_window
        listens(home, a, "Yes.", "Decline the call.", "Answer the call.")
        for _ in range(3):
            a.state = "idle"
            await says(a)
        assert a.handled == ["Decline the call.", "Answer the call."]

    asyncio.run(go())


def test_long_talk_and_a_busy_page_are_left_alone(home):
    async def go():
        a = home.page()
        home.phone("active")
        await home.done()
        listens(home, a, "End the call.", "End the call.")
        await says(a, seconds=6)  # only its first seconds were heard: more was said than these words
        a.state = "speaking"
        await says(a)
        assert a.handled == []

    asyncio.run(go())


def test_answers_about_calls():
    def ph(tool, lang="en", status="ok", **r):
        return phone_phrase(tool, {"status": status, "result": r}, lang)

    assert ph("phone_answer_call", state="answered") == "Answered. Talk on your phone."
    assert "no call" in ph("phone_answer_call", status="unverified", state="no_call")
    assert "did not start" in ph("phone_answer_call", status="unverified", state="not_answered")
    assert "did not start" in ph("phone_answer_call", status="unverified", state="?")
    assert ph("phone_who_calling", state="ringing", can_see=True, name="Amma", names=["Amma"]) == "Amma is calling your phone."
    assert ph("phone_who_calling", state="ringing", can_see=False).startswith("Your phone is ringing. To hear who it is")
    assert ph("phone_who_calling", state="idle", can_see=True) == "No one is calling your phone right now."
    assert "already on a call" in ph("phone_who_calling", state="active", can_see=True)
    assert "won't" in ph("phone_announce_calls", on=False) and "won't" not in ph("phone_announce_calls", on=True)

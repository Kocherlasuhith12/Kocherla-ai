"""Called by name, KOCHERLA listens on until "take rest" (2027-01-01, the user: "If I say hey kocherla
it should stay awake, until I say okay now you can rest, you can sleep, take rest, sleep mode activate")."""
import asyncio
import json
import time
import types

import numpy as np
import pytest

from backend.phone.chats import Chats
from backend.voice import session as vs
from backend.voice.app_commands import rest_command
from backend.voice.intents import parse_intent


@pytest.mark.parametrize("text", [
    "okay now you can rest", "Okay, now you can rest.", "you can sleep", "You can sleep now.", "take rest", "Take rest.",
    "sleep mode activate", "Sleep mode, activate.", "activate sleep mode", "sleep mode on", "turn on sleep mode",
    "go to sleep", "you can go to sleep now", "Take a rest, Kocherla.", "Okay Kocherla, you can take rest now",
    "now you may rest", "please take some rest", "go and take rest", "That's all for now, you can rest. Thank you.",
    "stop listening", "you can stop listening now", "rest mode", "go into sleep mode", "just rest", "Hey, Kachua, take rest.", "hey you can rest",
    "టేక్ రెస్ట్", "రెస్ట్ తీసుకో", "ఇక నువ్వు పడుకో.", "स्लीप मोड ऑन करो", "अब आराम करो", "सो जाओ।"])
def test_rest(text):
    assert rest_command(text)


@pytest.mark.parametrize("text", [
    "put my laptop to sleep", "put the computer to sleep", "lock my phone", "I want to go to sleep", "I'm going to sleep",
    "how much sleep do I need", "play sleep music", "set a sleep timer for 10 minutes", "can you sleep", "do you ever rest",
    "take a note", "take a screenshot", "the rest of the story", "don't sleep", "wake me up at 6", "read the rest",
    "stop", "stop the music", "what is sleep mode", "how do I turn on sleep mode in Windows", "remind me to take rest at 5",
    "good night", "okay", "", "..."])
def test_not_rest(text):
    assert not rest_command(text)


def test_only_a_named_computer_is_put_to_sleep():
    assert parse_intent("put my laptop to sleep").tool == "power"
    assert parse_intent("laptop sleep mode").tool == "power"
    for text in ("sleep mode", "sleep mode on", "turn on sleep mode"):
        it = parse_intent(text)
        assert it is None or it.tool != "power"


# -- the session -----------------------------------------------------------------------------

@pytest.fixture
def world(tmp_path, monkeypatch):
    """Two or more voice sessions of one computer, with everything around them made up. ``w.heard`` is what the
    speech models write next; ``w.peak`` how loud the computer plays."""
    from backend.config import Settings
    from backend.memory.store import Store

    w = types.SimpleNamespace(heard=[], peak=0.0, call="idle", answered=[], sessions=set())

    async def transcribe(audio, model, language=None, initial_prompt=None, hint=None):
        text = w.heard.pop(0)
        return types.SimpleNamespace(text=text, language="en", processing_s=0.1, rtf=0.1, audio_s=1.0,
                                     language_probability=1.0, language_model="base", to_dict=lambda: {"text": text})

    w.player = types.SimpleNamespace(duck=lambda on: None, active=False, state="stopped")
    w.services = types.SimpleNamespace(
        store=Store(tmp_path / "t.db"), settings=Settings(warm_llm=False), tools=None, llm_router=None, llm_router_enabled=False,
        devices=None, media=types.SimpleNamespace(player=w.player), sessions=w.sessions, quit_at=None,
        phone=types.SimpleNamespace(call_state=lambda: w.call, conns={}, last_seen={}, rung=lambda: [], chats=Chats()),
        monitor=types.SimpleNamespace(record_error=lambda *a: w.answered.append(("error", a))),
        stt=types.SimpleNamespace(available=lambda m: True, transcribe=transcribe))
    monkeypatch.setattr(vs.system, "output_peak", lambda: w.peak)

    def window(device=None):
        s = vs.VoiceSession(w.services, None, None, device=device)
        s.sent, s.said = [], []

        async def emit(kind, **data):
            s.sent.append((kind, data))

        async def speak(text, lang, turn=None):
            s.said.append(text)
            await s.set_state("speaking")
            s.audio_seq += 1

        async def handle(text, lang, turn):
            w.answered.append((s, text))
            await s._speak_short("Done.", lang)
            return True

        s.emit, s._speak_short, s._handle_intent = emit, speak, handle
        w.sessions.add(s)
        return s

    w.window = window
    return w


AUDIO = np.zeros(16000, dtype=np.float32)
QUIET = np.zeros(vs.FRAME, dtype=np.int16).tobytes()


async def mic(s, on=True, **more):
    await s.on_text(json.dumps({"type": "mic", "on": on, **more}))
    await s.on_audio(QUIET)


async def played(s):
    """The page has played everything."""
    await s.on_text(json.dumps({"type": "playback_done", "seq": s.audio_seq}))


async def call_by_name(w, s, text="Hey Kocherla."):
    w.heard.append(text)
    await s._check_wake(AUDIO)
    if s.turn_task:
        await s.turn_task


async def say(w, s, text):
    w.heard.append(text)
    s._start_turn(AUDIO, speech_s=1.0, can_hold=True)
    await s.turn_task


async def later(s, seconds=60.0):
    """Nobody says anything for a long time."""
    s.listen_deadline = time.monotonic() - seconds
    await s.on_audio(QUIET)


def test_awake_until_told_to_rest(world):
    async def go():
        s = world.window()
        await mic(s)
        await call_by_name(world, s)
        await played(s)
        assert s.awake and s.state == "listening"
        for _ in range(3):
            await later(s)
            assert s.state == "listening"  # it does not fall asleep by itself
        await say(world, s, "What time is it?")
        await played(s)
        await later(s)
        assert world.answered == [(s, "What time is it?")] and s.state == "listening"
        assert [d["awake"] for k, d in s.sent if k == "state"][-1] is True

        await say(world, s, "Okay, now you can rest.")
        assert "rest" in s.said[-1] and "kocherla" not in s.said[-1].lower()  # it would call itself
        assert s.state == "speaking" and not s.awake
        await played(s)
        assert s.state == "idle" and len(world.answered) == 1
        assert [d for k, d in s.sent if k == "state"][-1] == {"state": "idle", "wake": True, "awake": False}
        await later(s)
        assert s.state == "idle"
    asyncio.run(go())


def test_a_command_in_the_same_breath_wakes_it_too(world):
    async def go():
        s = world.window()
        await mic(s)
        world.heard.append("Hey Kocherla, open notepad")  # the wake check, then the whole sentence again
        await call_by_name(world, s, "Hey Kocherla, open notepad")
        assert world.answered == [(s, "open notepad")]
        await played(s)
        await later(s)
        assert s.awake and s.state == "listening"
        world.heard.clear()
        await say(world, s, "Hey Kocherla, take rest.")
        await played(s)
        assert s.state == "idle" and not s.awake
    asyncio.run(go())


@pytest.mark.parametrize("again,command", [
    ("Hey, Kachua, how are you?", "how are you?"), ("Kachua how are you", "how are you"), ("How are you?", "How are you?"),
    ("Hey, who are you?", "Hey, who are you?"),  # other words than the first time: nothing is cut off
])
def test_the_name_spelled_beyond_recognition_the_second_time_is_taken_off(world, again, command):
    async def go():
        s = world.window()
        await mic(s)
        world.heard.append("Hey Kocherla, how are you?")  # the wake check; then the main model writes the whole sentence
        world.heard.append(again)
        await s._check_wake(AUDIO)
        await s.turn_task
        assert world.answered == [(s, command)]
    asyncio.run(go())


def test_without_the_name_it_still_goes_back_after_a_while(world):
    async def go():
        s = world.window()
        await mic(s)
        await s.on_text(json.dumps({"type": "listen"}))  # the microphone button on Home
        assert s.state == "listening"
        await say(world, s, "Hey Kocherla, what time is it?")
        assert world.answered == [(s, "what time is it")]
        await played(s)
        await later(s)
        assert s.state == "idle" and not s.awake
    asyncio.run(go())


def test_its_name_in_a_conversation(world):
    async def go():
        s = world.window()
        await mic(s)
        await s.set_state("listening")  # after an answer to push-to-talk
        await say(world, s, "Hey Kocherla.")
        assert s.said and s.said[-1].startswith("Yes") and s.awake
        await played(s)
        await later(s)
        assert s.state == "listening" and not world.answered
    asyncio.run(go())


def test_stop_and_microphone_off(world):
    async def go():
        s = world.window()
        await mic(s)
        await call_by_name(world, s)
        await s.on_text(json.dumps({"type": "interrupt"}))  # the Stop button: quiet, but still awake
        assert s.awake and s.state == "listening"
        await mic(s, on=False)
        assert not s.awake and s.state == "idle"
    asyncio.run(go())


def test_it_steps_back_while_the_laptop_plays_something(world):
    async def go():
        s = world.window()
        await mic(s)
        await call_by_name(world, s)
        await played(s)

        async def seconds(n):
            for _ in range(n):
                s._sound_next = 0.0
                await s.on_audio(QUIET)

        world.peak = 0.3
        await seconds(1)
        assert s.state == "listening"  # one ding is nothing
        await seconds(1)
        assert s.state == "idle" and s.awake  # a song: wait for the name
        world.peak = 0.0
        await seconds(3)
        assert s.state == "idle"  # a quiet moment in it
        await seconds(3)
        assert s.state == "listening"  # over: it listens on by itself

        world.peak = 0.3
        await seconds(2)
        await call_by_name(world, s)  # called during the song: the command may follow
        await played(s)
        assert s.state == "listening"
        await seconds(1)
        assert s.state == "listening"
        await say(world, s, "Pause the video.")
        await played(s)
        assert s.state == "idle" and s.awake
    asyncio.run(go())


def test_it_steps_back_during_a_phone_call_and_its_own_music(world):
    async def go():
        s = world.window()
        await mic(s)
        await call_by_name(world, s)
        await played(s)
        world.call = "active"
        await s.call_over(active=True)
        assert s.state == "idle"
        await s.on_audio(QUIET)
        assert s.state == "idle"
        world.call = "idle"
        await s.on_audio(QUIET)
        assert s.state == "listening"
        world.player.state = "playing"
        await say(world, s, "Tell me a joke.")
        await played(s)
        assert s.state == "idle"
        world.player.state = "paused"
        await s.on_audio(QUIET)
        assert s.state == "listening"
    asyncio.run(go())


def test_two_windows_never_answer_the_same_words(world):
    async def go():
        main, overlay = world.window(), world.window()
        await mic(main)
        await mic(overlay, front=True)  # the main window is minimised
        await call_by_name(world, main)
        assert not main.awake and main.state == "idle"  # the overlay is there to answer
        await call_by_name(world, overlay)
        await played(overlay)
        assert overlay.awake and overlay.state == "listening"

        await overlay.on_text(json.dumps({"type": "hand_over"}))  # the main window is opened again
        assert main.awake and main.state == "listening" and not overlay.awake and overlay.state == "idle"
        await mic(overlay, front=True)  # minimised again
        assert overlay.awake and overlay.state == "listening" and not main.awake and main.state == "idle"

        await mic(main, on=False)
        await overlay.on_text(json.dumps({"type": "hand_over"}))  # nobody there to go on
        assert overlay.awake and overlay.state == "listening"

        # a question typed in the main window: the overlay does not take the spoken answer for a command
        await main.on_text(json.dumps({"type": "text", "text": "What time is it?"}))
        await main.turn_task
        assert main.state == "speaking" and overlay.state == "idle" and overlay.awake
        await played(main)
        await overlay.on_audio(QUIET)
        assert overlay.state == "listening"
        # and "take rest" typed there is meant for both
        await main.on_text(json.dumps({"type": "text", "text": "take rest"}))
        await main.turn_task
        await played(main)
        assert main.state == overlay.state == "idle" and not overlay.awake
    asyncio.run(go())


def test_a_paired_device_is_on_its_own(world):
    async def go():
        here, ipad = world.window(), world.window(device={"id": "x"})
        await mic(here)
        await call_by_name(world, here)
        await played(here)
        await mic(ipad)
        assert here.awake and not ipad.awake
        world.peak = 0.5
        await call_by_name(world, ipad)
        await played(ipad)
        for _ in range(4):
            ipad._sound_next = 0.0
            await ipad.on_audio(QUIET)
        assert ipad.awake and ipad.state == "listening" and here.awake  # the laptop's sound is not in its room
    asyncio.run(go())


def test_a_late_yes_confirms_nothing(world):
    async def go():
        s = world.window()
        del s._handle_intent  # the real one
        s.pending_action, s.asked_at = "old", time.monotonic() - vs.CONFIRM_S - 1
        world.services.tools = types.SimpleNamespace(confirm=lambda *a: pytest.fail("confirmed"))
        turn = vs.Turn()
        assert await s._handle_intent("yes", "en", turn) is False and s.pending_action is None

        def gone(*a):
            raise vs.ToolError("no such pending action (it may have expired)")

        world.services.tools.confirm = gone
        s.pending_action, s.asked_at, s.state = "x", time.monotonic(), "thinking"
        await s._handle_intent("yes", "en", turn)
        assert s.state == "idle"  # not left thinking for ever
    asyncio.run(go())

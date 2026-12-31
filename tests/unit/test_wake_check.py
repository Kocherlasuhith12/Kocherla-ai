"""The voice session's wake check: only the opening seconds are heard, a near miss gets a
second listen with the main model, and a phrase said during a running check waits its turn."""
import asyncio
import types

import numpy as np

from backend.voice.session import WAKE_HEAD_S, VoiceConfig, VoiceSession

SR = 16000


def session(heard: dict[str, str], gate: asyncio.Event | None = None):
    """heard: model name -> what that model 'transcribes'."""
    s = VoiceSession.__new__(VoiceSession)
    s.cfg = VoiceConfig(stt_model="small", wake_model="base")
    s.state, s.language, s.played_seq, s.audio_seq, s.turn_task, s.wake_task = "idle", "en", 0, 0, None, None
    s.events, s.spoken, s.calls, s.turns = [], [], [], []

    async def transcribe(audio, model, language=None, initial_prompt=None):
        s.calls.append((model, len(audio)))
        if gate is not None:
            await gate.wait()
        return types.SimpleNamespace(text=heard.get(model, ""), processing_s=0.1)

    s.s = types.SimpleNamespace(stt=types.SimpleNamespace(available=lambda m: True, transcribe=transcribe),
                              settings=types.SimpleNamespace(address_user=""))

    async def emit(kind, **kw):
        s.events.append((kind, kw))

    async def set_state(st):
        s.state = st

    async def speak(text, lang, turn=None):
        s.spoken.append(text)

    s.emit, s.set_state, s._speak_short = emit, set_state, speak
    s._warm_llm = lambda: None
    s._start_language = lambda: "en"
    s._start_turn = lambda audio, strip_wake=False: s.turns.append((len(audio), strip_wake))
    return s


def woke(s):
    return any(k == "wake" for k, _ in s.events)


def test_only_the_opening_seconds_are_checked_and_long_speech_becomes_a_command():
    s = session({"base": "Hey Kocherla, what is the weather"})
    audio = np.zeros(12 * SR, np.float32)
    asyncio.run(s._check_wake(audio))
    assert s.calls == [("base", int(WAKE_HEAD_S * SR))]
    assert woke(s) and s.turns == [(12 * SR, True)]  # the whole utterance is transcribed as the command


def test_a_near_miss_gets_a_second_listen_with_the_main_model():
    s = session({"base": "Hey Karla.", "small": "Hey Kocherla."})
    asyncio.run(s._check_wake(np.zeros(SR, np.float32)))
    assert [m for m, _ in s.calls] == ["base", "small"] and woke(s)
    s = session({"base": "Hey Karla.", "small": "Hey Karla."})
    asyncio.run(s._check_wake(np.zeros(SR, np.float32)))
    assert [m for m, _ in s.calls] == ["base", "small"] and not woke(s)


def test_ordinary_speech_gets_no_second_listen():
    s = session({"base": "What time is it?"})
    asyncio.run(s._check_wake(np.zeros(SR, np.float32)))
    assert [m for m, _ in s.calls] == ["base"] and not woke(s)


def test_a_phrase_said_during_a_running_check_is_checked_next():
    async def run():
        gate = asyncio.Event()
        s = session({}, gate)
        texts = iter(["What time is it?", "Hey Kocherla."])  # the first check hears other talk

        async def transcribe(audio, model, language=None, initial_prompt=None):
            s.calls.append((model, len(audio)))
            await gate.wait()
            return types.SimpleNamespace(text=next(texts), processing_s=0.1)

        s.s.stt.transcribe = transcribe
        s.wake_task = asyncio.create_task(s._check_wake(np.zeros(SR, np.float32)))
        await asyncio.sleep(0)
        s.wake_next = np.ones(SR // 2, np.float32)  # what _on_frame does while a check runs
        gate.set()
        for _ in range(100):
            await asyncio.sleep(0.01)
            if woke(s):
                break
        assert [n for _, n in s.calls] == [SR, SR // 2] and woke(s)

    asyncio.run(run())


def test_a_queued_phrase_is_dropped_once_the_first_check_woke_it():
    async def run():
        s = session({"base": "Hey Kocherla."})
        s.wake_next = np.ones(SR // 2, np.float32)
        await s._check_wake(np.zeros(SR, np.float32))
        await asyncio.sleep(0.01)
        assert len(s.calls) == 1 and woke(s)

    asyncio.run(run())

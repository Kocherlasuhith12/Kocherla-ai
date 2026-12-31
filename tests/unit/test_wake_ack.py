"""After "Hey Kocherla" alone: a spoken acknowledgement, or the page's wake sound in its place.
With the sound, nothing is spoken (it would talk over the intro) and the session stays in
"speaking" until the page reports the intro finished, so the mic does not hear the intro."""
import asyncio
import json
import types

import numpy as np

from backend.voice.session import VoiceConfig, VoiceSession


def session(wake_sound: bool):
    s = VoiceSession.__new__(VoiceSession)
    s.cfg = VoiceConfig(wake_sound=wake_sound)
    s.state, s.language, s.played_seq, s.audio_seq, s.turn_task, s.wake_task = "idle", "en", 0, 0, None, None
    s.events, s.spoken, s.states = [], [], []

    async def transcribe(audio, model, language=None, initial_prompt=None):
        return types.SimpleNamespace(text="Hey Kocherla.", processing_s=0.1)

    s.s = types.SimpleNamespace(stt=types.SimpleNamespace(available=lambda m: True, transcribe=transcribe),
                              settings=types.SimpleNamespace(address_user=""))

    async def emit(kind, **kw):
        s.events.append((kind, kw))

    async def set_state(st):
        s.state = st
        s.states.append(st)

    async def speak(text, lang, turn=None):
        s.spoken.append(text)

    async def after_reply():
        await set_state("listening")

    s.emit, s.set_state, s._speak_short, s._after_reply = emit, set_state, speak, after_reply
    s._warm_llm = lambda: None
    return s


AUDIO = np.zeros(16000, dtype=np.float32)


def test_without_a_wake_sound_the_acknowledgement_is_spoken():
    s = session(False)
    asyncio.run(s._check_wake(AUDIO))
    wake = [kw for k, kw in s.events if k == "wake"]
    assert wake and wake[0]["ack"] == "voice" and len(s.spoken) == 1


def test_the_wake_sound_replaces_the_spoken_acknowledgement():
    async def run():
        s = session(True)
        await s._check_wake(AUDIO)
        assert [kw["ack"] for k, kw in s.events if k == "wake"] == ["sound"]
        assert s.spoken == [] and s.state == "speaking"  # the mic is not open during the intro
        s.wake_task.cancel()
        # The page never reports the intro finished: the listening window opens anyway.
        await s._wake_sound_timeout(wait_s=0.01)
        assert s.state == "listening"

    asyncio.run(run())


def test_after_the_intro_a_greeting_is_spoken_then_it_listens():
    async def run():
        s = session(True)
        s.audio_seq_after = 0

        async def speak(text, lang, turn=None):
            s.spoken.append(text)
            s.audio_seq += 1  # audio was sent

        s._speak_short = speak
        await s._check_wake(AUDIO)
        s.wake_task.cancel()
        await s.on_text(json.dumps({"type": "playback_done", "seq": 0}))  # the page: the intro finished
        assert len(s.spoken) == 1 and [k for k, _ in s.events].count("greeting") == 1
        assert s.state == "speaking"  # the greeting is playing
        s.played_seq = s.audio_seq
        await s.on_text(json.dumps({"type": "playback_done", "seq": s.audio_seq}))
        assert s.state == "listening"

    asyncio.run(run())


def test_greetings_vary_and_follow_the_language_and_time():
    import random
    from datetime import datetime

    from backend.voice.greetings import GENERAL, greeting

    rng = random.Random(1)
    picks = [greeting("te", datetime(2026, 1, 1, 9), rng) for _ in range(30)]
    assert all(any("\u0c00" <= c <= "\u0c7f" for c in p) for p in picks)  # Telugu script
    assert all(a != b for a, b in zip(picks, picks[1:]))  # never the same twice in a row
    assert len(set(picks)) >= 8
    assert any(p.startswith("శుభోదయం") for p in picks)  # some match the morning
    assert greeting("xx", rng=rng).isascii()  # an unknown language gets English
    assert all(len(GENERAL[l]) >= 12 for l in ("en", "te", "hi"))

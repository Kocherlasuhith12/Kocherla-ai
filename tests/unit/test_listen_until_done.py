"""Listening until the speaker has finished, and ignoring background sound (2026-12-31 transcripts:
"Can you...", "My mobile." cut off mid-sentence; "[music]", "[inaudible]" answered as commands;
"Log my phone", "Player <song> on YouTube"). Speaker-independent: nothing is trained on one voice."""
import asyncio
import time
import types

import numpy as np
import pytest

from backend.speech.vad import FRAME, SR, EndpointConfig, Endpointer
from backend.voice.hearing import clean_transcript, ends_joined, fix_mishearings, is_noise_phrase, looks_unfinished


# -- the rules -------------------------------------------------------------------------------

@pytest.mark.parametrize("heard,clean", [("[music]", ""), ("[Inaudible]", ""), ("(fan noise)", ""), ("♪ ♪", ""),
                                         ("*cough*", ""), ("[Music] play a song", "play a song"),
                                         ("Lock my phone.", "Lock my phone."), ("...", "")])
def test_non_speech_tags_are_dropped(heard, clean):
    assert clean_transcript(heard) == clean


def test_phrases_made_up_from_noise():
    assert is_noise_phrase("Thanks for watching!", 0.5) and is_noise_phrase("you", 0.4)
    assert is_noise_phrase("Subtitles by the Amara.org community", 0.8)
    assert not is_noise_phrase("you", 2.0)  # said with plenty of real speech: kept
    for real in ("Thank you.", "Bye.", "Okay.", "Lock my phone.", "100%"):
        assert not is_noise_phrase(real, 0.5), real


@pytest.mark.parametrize("text", ["Can you...", "Can you", "Open.", "Open YouTube and", "Wake my phone,",
                                  "search the web for", "Amma ki", "phone lo", "मम्मी को", "tell me"])
def test_unfinished_sentences(text):
    assert looks_unfinished(text)


@pytest.mark.parametrize("text", ["what is this?", "turn it on", "I think so", "Where are you from?",
                                  "Play Believer song on YouTube.", "Can you?", "What's my phone battery?",
                                  "గుడ్ నైట్", "Lock my phone.", "Thank you."])
def test_finished_sentences(text):
    assert not looks_unfinished(text)


def test_joined_sentences_wait_even_after_a_command():
    assert ends_joined("Open YouTube and") and ends_joined("Can you...") and ends_joined("phone lo youtube mariyu")
    assert not ends_joined("Open") and not ends_joined("Open YouTube") and not ends_joined("Can you")


def test_command_words_whisper_confuses():
    assert fix_mishearings("Log my phone.") == "Lock my phone."
    assert fix_mishearings("hey kocherla, log my mobile") == "hey kocherla, lock my mobile"
    assert fix_mishearings("Player Believer Song on YouTube.") == "Play Believer Song on YouTube."
    for same in ("Player one is ready", "log the call", "I logged my phone hours"):
        assert fix_mishearings(same) == same


# -- the voice detector ------------------------------------------------------------------------

def _push(ep, probs):
    out = []
    for p in probs:
        out += ep.push(np.zeros(FRAME, dtype=np.float32), p)
    return out


def test_a_pause_to_think_does_not_end_the_sentence():
    ep = Endpointer(EndpointConfig())
    frames_per_s = SR / FRAME
    assert EndpointConfig().end_silence_ms >= 1000
    # 1 s of speech, a 0.8 s pause (ended the sentence at the old 700 ms), then more speech
    events = _push(ep, [0.9] * int(frames_per_s) + [0.1] * int(0.8 * frames_per_s) + [0.9] * 10)
    assert [k for k, _ in events] == ["start"]
    events = _push(ep, [0.1] * int(1.1 * frames_per_s))
    assert [k for k, _ in events] == ["end"]
    # the speech heard, not the recording's length (which includes the pre-roll and the pauses)
    assert 1.2 < ep.last_speech_s < 1.5


def test_speech_is_counted_not_noise():
    ep = Endpointer(EndpointConfig())
    events = _push(ep, [0.6, 0.6, 0.6] + [0.4] * 3 + [0.1] * 40)  # a short bump the detector half-believes
    assert [k for k, _ in events] == ["start", "end"]
    assert ep.last_speech_s < 0.3


# -- the voice session -----------------------------------------------------------------------

def _session(tmp_path, heard):
    """A voice session whose speech model 'hears' the given texts in turn."""
    from backend.config import Settings
    from backend.memory.store import Store
    from backend.voice.session import VoiceSession

    s = VoiceSession(types.SimpleNamespace(store=Store(tmp_path / "t.db"), settings=Settings(), tools=None,
                                           llm_router=None, llm_router_enabled=False, devices=None, media=None),
                     None, None)
    notices, got, lengths = [], [], []

    async def emit(kind, **data):
        if kind == "notice":
            notices.append(data)

    async def transcribe(audio, turn):
        lengths.append(len(audio))
        return heard.pop(0), "en"

    async def handle(text, lang, turn):
        got.append(text)
        return True

    s.emit = emit
    s._transcribe = transcribe
    s._handle_intent = handle
    return s, notices, got, lengths


def _audio(seconds):
    return np.zeros(int(seconds * SR), dtype=np.float32)


def test_noise_is_not_answered(tmp_path):
    s, notices, got, _ = _session(tmp_path, ["[music]", "Thanks for watching!", "Log my phone."])

    async def go():
        await s._turn(_audio(1.5), speech_s=0.2)  # almost no speech: not even transcribed
        await s._turn(_audio(1.5), speech_s=0.8)
        await s._turn(_audio(1.5), speech_s=0.6)
        await s._turn(_audio(1.5), speech_s=0.9)

    asyncio.run(go())
    assert [n.get("ignored") for n in notices] == ["noise", "noise", "noise"]
    assert got == ["Lock my phone."]


def test_a_quick_no_is_heard_but_a_click_never_says_yes(tmp_path):
    s, notices, got, lengths = _session(tmp_path, ["Yes.", "you", "No."])

    async def go():
        s.pending_action = object()  # KOCHERLA asked "Shall I send it?"
        for speech in (0.05, 0.2, 0.2, 0.2):  # the first is not even transcribed
            await s._turn(_audio(1.5), speech_s=speech)
        s.pending_action = None
        await s._turn(_audio(1.5), speech_s=0.2)  # nothing was asked: no speech

    asyncio.run(go())
    assert got == ["No."] and len(lengths) == 3
    assert [n.get("ignored") for n in notices] == ["noise"] * 4


def test_an_unfinished_sentence_waits_for_the_rest(tmp_path):
    s, notices, got, lengths = _session(tmp_path, ["Can you...", "Can you open YouTube on my phone?"])

    async def go():
        await s._turn(_audio(1.5), speech_s=0.8)
        assert got == [] and s.held is not None and s.state == "listening"
        assert notices[-1].get("held") is True
        assert s.listen_deadline - time.monotonic() <= 3.0
        s._start_turn(_audio(2.0), speech_s=1.2)  # the rest: both parts are transcribed together
        await s.turn_task

    asyncio.run(go())
    assert got == ["Can you open YouTube on my phone?"]
    assert lengths[-1] == int(1.5 * SR) + SR // 4 + int(2.0 * SR) and s.held is None


def test_if_nothing_more_comes_it_answers_what_was_said(tmp_path):
    # "Open YouTube and" is a complete command so far, but the "and" says more is coming
    s, _, got, _ = _session(tmp_path, ["Open YouTube and", "Open YouTube and"])

    async def go():
        await s._turn(_audio(1.5), speech_s=0.9)
        assert s.held is not None
        s.listen_deadline = time.monotonic() - 1  # the hold ran out
        await s.on_audio(np.zeros(FRAME * 2, dtype=np.int16).tobytes())
        await s.turn_task

    asyncio.run(go())
    assert got == ["Open YouTube and"] and s.held is None


def test_known_commands_and_typed_text_are_not_held(tmp_path):
    s, _, got, _ = _session(tmp_path, ["Play", "Lock my phone and"])

    async def go():
        await s._turn(None, typed="Can you")  # typed: the user pressed Enter, so it is finished
        await s._turn(_audio(1.5), speech_s=1.0)  # "Play" alone is a command (resume the music)
        assert s.held is None
        await s._turn(_audio(1.5), speech_s=1.0)

    asyncio.run(go())
    assert got == ["Can you", "Play"] and s.held is not None  # "... and": the rest is coming
    asyncio.run(s.set_state("idle"))
    assert s.held is None  # going idle drops a held sentence


def test_the_microphone_button_on_home_needs_no_wake_phrase(tmp_path):
    s, _, got, _ = _session(tmp_path, ["Lock my phone."])
    s._warm_llm = lambda: None

    async def go():
        await s.on_text('{"type": "listen"}')
        assert s.state == "listening" and 7 < s.listen_deadline - time.monotonic() <= s.cfg.follow_up_s
        s._start_turn(_audio(1.5), speech_s=1.0)
        await s.turn_task
        assert got == ["Lock my phone."]

        s.state = "speaking"  # pressed during an answer: the answer stops
        s.listen_deadline = 0.0
        await s.on_text('{"type": "listen"}')
        assert s.state == "listening" and s.listen_deadline > time.monotonic()

        s.listen_deadline = time.monotonic() - 1  # nothing was said: it stops listening by itself
        await s.on_audio(np.zeros(FRAME * 2, dtype=np.int16).tobytes())
        assert s.state == "idle" and not s.called

    asyncio.run(go())

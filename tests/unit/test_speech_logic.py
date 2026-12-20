import numpy as np
import pytest

from backend.speech.segmenter import SentenceSegmenter
from backend.speech.tts.piper_tts import clean_for_speech, script_language
from backend.speech.vad import FRAME, EndpointConfig, Endpointer
from backend.speech.wakeword import match_wake


@pytest.mark.parametrize("heard,remainder", [
    ("Hey Kocherla.", ""),
    ("Hey, Kocherla, what time is it?", "what time is it"),
    ("hey kocharla open notes", "open notes"),
    ("Hi Kocherala.", ""),
    ("Heykocherla", ""),
    ("హే కొచ్చెర్ల ఈరోజు వాతావరణం", "ఈరోజు వాతావరణం"),
    ("हे कोचेर्ला समय क्या है", "समय क्या है"),
])
def test_wake_positive(heard, remainder):
    m = match_wake(heard)
    assert m.matched, m
    assert m.remainder == remainder


@pytest.mark.parametrize("heard", [
    "Hello there.", "I went to the market", "Hey Google", "Okay, let's talk about Kerala",
    "Thank you.", "Hey Charlie", "",
])
def test_wake_negative(heard):
    assert not match_wake(heard).matched


def _run(parts):
    s = SentenceSegmenter()
    out = []
    for p in parts:
        out += s.feed(p)
    tail = s.flush()
    return out + ([tail] if tail else [])


def test_segments_english_stream():
    out = _run(["Hello there, ", "how are you", " today? I am fine. Pi is 3", ".14 roughly."])
    # "I am fine." is under min_chars, so it is merged with the next sentence on purpose:
    # very short TTS clips sound choppy.
    assert out == ["Hello there, how are you today?", "I am fine. Pi is 3.14 roughly."]


def test_segments_hindi_danda_and_telugu():
    assert _run(["नमस्ते, आप कैसे हैं। ", "मैं ठीक हूँ।"]) == ["नमस्ते, आप कैसे हैं।", "मैं ठीक हूँ।"]
    out = _run(["కృత్రిమ మేధస్సు అనేది కంప్యూటర్లు ఆలోచించే సామర్థ్యం. ", "ఇది చాలా ఉపయోగకరం."])
    assert len(out) == 2


def test_long_clause_is_split_early():
    s = SentenceSegmenter(clause_after_chars=60)
    text = "This is a deliberately long opening clause that keeps going, and then it continues further"
    out = s.feed(text)
    assert out and out[0].endswith(",")


def test_clean_for_speech_and_script():
    assert clean_for_speech("**Bold** [link](http://x) 😀 `code`") == "Bold link code"
    assert script_language("నమస్తే") == "te"
    assert script_language("नमस्ते") == "hi"
    assert script_language("hello") == "en"


def test_endpointer_detects_utterance_and_short_noise():
    ep = Endpointer(EndpointConfig(end_silence_ms=200, min_utterance_ms=100))
    f = np.zeros(FRAME, dtype=np.float32)
    events = []
    for p in [0.9] * 10 + [0.1] * 10:
        events += ep.push(f, p)
    kinds = [e[0] for e in events]
    assert kinds == ["start", "end"]
    assert events[1][1] is not None and len(events[1][1]) >= 10 * FRAME


def test_endpointer_push_to_talk_ignores_silence():
    ep = Endpointer(EndpointConfig(end_silence_ms=100))
    f = np.zeros(FRAME, dtype=np.float32)
    ep.force_start()
    for _ in range(30):
        assert ep.push(f, 0.0) == []
    audio = ep.force_end()
    assert audio is not None and len(audio) == 30 * FRAME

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
    # "Kocherla" alone, as a call
    ("Kocherla.", ""),
    ("Kocherla, play some music.", "play some music"),
    # how Whisper misspells the name: same k-ch-r-l sound
    ("Hey Kochela.", ""), ("Hey Kosherla", ""), ("Hey Kucherla.", ""), ("Hey Coach Ella.", ""),
    ("Hey Koch Della", ""), ("Okay Kocherla, stop", "stop"), ("Um, hey Kocherla.", ""),
])
def test_wake_positive(heard, remainder):
    m = match_wake(heard)
    assert m.matched, m
    assert m.remainder == remainder


@pytest.mark.parametrize("heard", [
    "Hello there.", "I went to the market", "Hey Google", "Okay, let's talk about Kerala",
    "Thank you.", "Hey Charlie", "",
    # look-alikes that the old rules accepted: a different sound pattern
    "Hey Karla.", "Hey Kerala.", "Hey Carla", "Hey Kochi.", "Hey cholera.", "Hey Kamala.", "Hey Cortana.",
    "Hey Coach.", "Hey Kitchen", "Hey Mitchell",
    # the name is not a call in the middle of a sentence
    "I told Kocherla about it.", "Where is Kocherla now?", "నేను కొచ్చెర్ల గురించి చెప్పాను",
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


def _tone(freqs, sr=22050, secs=1.0, amp=0.3):
    t = np.arange(int(sr * secs)) / sr
    return (amp * sum(np.sin(2 * np.pi * f * t) for f in freqs) / len(freqs)).astype(np.float32)


def _peak_hz(x, sr):
    spec = np.abs(np.fft.rfft(x))
    return float(np.fft.rfftfreq(len(x), 1 / sr)[int(np.argmax(spec))])


def _pcm(x):
    return (x * 32767).astype(np.int16).tobytes()


def _arr(pcm):
    return np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768


def test_deepen_off_returns_same_audio():
    from backend.speech.tts.piper_tts import deepen
    x = _tone([200])
    assert np.allclose(_arr(deepen(_pcm(x), 22050, 1.0, 0.0)), _arr(_pcm(x)), atol=1e-4)


def test_deepen_lowers_pitch_and_stretches_by_the_factor():
    from backend.speech.tts.piper_tts import deepen
    sr, x = 22050, _tone([200])
    y = _arr(deepen(_pcm(x), sr, 0.8, 0.0))
    assert len(y) == round(len(x) / 0.8)  # the caller synthesised 1/0.8 faster, so length ends normal
    assert abs(_peak_hz(y, sr) - 160) < 3


def test_bass_boost_raises_lows_keeps_highs_and_never_clips():
    from backend.speech.tts.piper_tts import bass_boost
    sr, x = 22050, _tone([120, 2000], amp=0.9)
    y = bass_boost(x, sr, 9.0)
    spec_x, spec_y = np.abs(np.fft.rfft(x)), np.abs(np.fft.rfft(y))
    f = np.fft.rfftfreq(len(x), 1 / sr)
    lo, hi = np.argmin(abs(f - 120)), np.argmin(abs(f - 2000))
    assert spec_y[lo] / spec_y[hi] > 2.5 * spec_x[lo] / spec_x[hi]  # ~9 dB more low end relative to highs
    assert np.max(np.abs(y)) <= np.max(np.abs(x)) + 1e-6


def test_tts_depth_settings_are_clamped(tmp_path):
    from backend.speech.tts.piper_tts import PiperTTS
    t = PiperTTS(tmp_path, {}, pitch=0.3, bass_db=40)
    assert (t.pitch, t.bass_db) == (0.75, 12.0)
    t = PiperTTS(tmp_path, {}, pitch=1.4, bass_db=-3)
    assert (t.pitch, t.bass_db) == (1.0, 0.0)


def _profiles():
    return {
        "male": {"voices": {"en": "en_US-joe-medium", "te": "syspin-te-male"}, "pitch": 0.9, "bass_db": 6},
        "female": {"voices": {"en": "en_US-lessac-medium", "te": "syspin-te-female"}, "pitch": 1.0, "bass_db": 0},
    }


def test_voice_profiles_switch_voices_and_depth(tmp_path):
    from backend.speech.tts.piper_tts import PiperTTS
    t = PiperTTS(tmp_path, {}, profiles=_profiles(), gender="male")
    assert t.voices["en"] == "en_US-joe-medium"
    assert t.depth_for("en_US-joe-medium") == (0.9, 6.0)
    t.set_gender("female")
    assert t.voices["en"] == "en_US-lessac-medium"
    # depth follows the voice's own profile, so a female voice is never deepened
    assert t.depth_for("en_US-lessac-medium") == (1.0, 0.0)
    assert t.depth_for("en_US-joe-medium") == (0.9, 6.0)
    assert t.depth_for("en_US-ryan-medium") == (1.0, 0.0)  # in no profile: as trained
    with pytest.raises(ValueError):
        t.set_gender("robot")


def test_unknown_saved_gender_falls_back_to_first_profile(tmp_path):
    from backend.speech.tts.piper_tts import PiperTTS
    assert PiperTTS(tmp_path, {}, profiles=_profiles(), gender="robot").gender == "male"


def test_voice_gender_api_switches_and_is_saved(app_client):
    r = app_client.get("/api/speech/voices").json()
    assert r["gender"] == "male"  # default
    assert r["voices"] == {"en": "en_US-joe-medium", "te": "syspin-te-male", "hi": "hi_IN-rohan-medium"}
    assert r["profiles"]["male"]["pitch"] == 0.9 and r["profiles"]["male"]["bass_db"] == 6.0
    assert r["profiles"]["male"]["installed"]["en"] is False  # temp data dir has no models
    r = app_client.put("/api/speech/gender", json={"gender": "female"}).json()
    assert r["gender"] == "female" and r["voices"]["en"] == "en_US-lessac-medium"
    from backend.config import get_settings
    from backend.memory.store import Store
    assert Store(get_settings().db_path).get_setting("voice_gender") == "female"  # kept for the next start
    assert app_client.put("/api/speech/gender", json={"gender": "robot"}).status_code == 400
    # a per-language pick is stored for the active profile only
    assert app_client.put("/api/speech/voices", json={"en": "en_US-norman-medium"}).status_code == 200
    app_client.put("/api/speech/gender", json={"gender": "male"})
    assert app_client.get("/api/speech/voices").json()["voices"]["en"] == "en_US-joe-medium"


def test_synthesize_applies_the_voice_profiles_depth(tmp_path):
    """End to end through synthesize_sync with a fake engine (no model files needed)."""
    from backend.speech.tts.piper_tts import PiperTTS

    class FakeVits:
        tokenizer = object()
        sample_rate = 22050

        def __init__(self):
            self.speeds = []

        def synthesize(self, text, speed=1.0):
            self.speeds.append(speed)
            return _pcm(_tone([200], secs=1.0 / speed))

    t = PiperTTS(tmp_path, {}, profiles=_profiles(), gender="male")
    male, female = FakeVits(), FakeVits()
    t._loaded = {"syspin-te-male": male, "syspin-te-female": female}
    sp = t.synthesize_sync("నమస్కారం", lang="te", voice_id="syspin-te-male")
    assert male.speeds == [pytest.approx(1 / 0.9)]  # synthesised faster ...
    assert sp.audio_s == pytest.approx(1.0, abs=0.01)  # ... and stretched back to normal length
    assert abs(_peak_hz(_arr(sp.pcm16), 22050) - 180) < 3  # 200 Hz lowered by 0.9
    t.set_gender("female")
    sp = t.synthesize_sync("నమస్కారం", lang="te", voice_id="syspin-te-female")
    assert female.speeds == [1.0] and abs(_peak_hz(_arr(sp.pcm16), 22050) - 200) < 3


def test_wake_near_miss_marks_partly_similar_openings():
    assert match_wake("Hey Karla.").near_miss  # worth a second, more careful listen
    assert not match_wake("What time is it?").near_miss
    assert not match_wake("Hey Kocherla.").near_miss  # a match is not a near miss

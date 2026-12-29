"""The fast language check (whisper_stt._detect) and the language a new session starts in."""
import types

from backend.speech.stt.whisper_stt import WhisperSTT


def stt_with(answers: dict, unsure: str) -> tuple[WhisperSTT, list]:
    """A WhisperSTT whose models return fixed language rankings; records which models were asked."""
    asked = []
    s = WhisperSTT.__new__(WhisperSTT)
    s.allowed, s.lid_model, s.lid_threshold = ["en", "te", "hi"], "base", 0.9
    s.lid_languages, s.lid_trusted, s.lid_unsure = ("en", "hi"), ("te",), unsure
    s.lid_leave_threshold, s.lid_sticky = 0.98, ("te", "hi")
    s.cpp = None
    s.available = lambda size: True
    s._get = lambda size: size
    s.catalog_id = WhisperSTT.catalog_id

    def rank(model, audio):
        asked.append(model)
        lang, p = answers[model]
        return lang, p, {lang: p, **{k: round((1 - p) / 2, 3) for k in ("en", "te", "hi") if k != lang}}

    s._rank = rank
    return s, asked


def test_unsure_keeps_the_conversation_language_without_the_slow_check():
    s, asked = stt_with({"base": ("en", 0.6), "small": ("en", 0.7)}, "hint")
    lang, _p, _c, decided_by = s._detect(None, "small", hint="te")
    assert (lang, decided_by, asked) == ("te", "hint", ["base"])


def test_a_sure_switch_to_english_or_hindi_still_wins():
    s, asked = stt_with({"base": ("en", 0.99)}, "hint")
    assert s._detect(None, "small", hint="te")[0] == "en" and asked == ["base"]
    s, _ = stt_with({"base": ("hi", 0.95)}, "hint")
    assert s._detect(None, "small", hint="en")[0] == "hi"


def test_hindi_with_english_names_stays_hindi():
    # "नोटपैड खोलो": whisper-base said English with p 0.19-0.97 over 8 takes of the same phrase.
    for p in (0.76, 0.9, 0.966):
        s, asked = stt_with({"base": ("en", p)}, "hint")
        assert s._detect(None, "small", hint="hi")[0] == "hi" and asked == ["base"]
        s, _ = stt_with({"base": ("en", p)}, "hint")
        assert s._detect(None, "small", hint="te")[0] == "te"
    # Telugu heard as Hindi (p 0.944 on one command) stays Telugu too.
    s, _ = stt_with({"base": ("hi", 0.944)}, "hint")
    assert s._detect(None, "small", hint="te")[0] == "te"
    # From English, a switch into Hindi keeps the usual 0.9 bar.
    s, _ = stt_with({"base": ("hi", 0.92)}, "hint")
    assert s._detect(None, "small", hint="en")[0] == "hi"


def test_telugu_ranked_first_is_kept_and_no_hint_falls_back_to_the_model():
    s, _ = stt_with({"base": ("te", 0.4)}, "hint")
    assert s._detect(None, "small", hint="en")[0] == "te"
    s, asked = stt_with({"base": ("en", 0.6), "small": ("hi", 0.8)}, "hint")
    assert s._detect(None, "small", hint=None)[0] == "hi" and asked == ["base", "small"]


def test_the_old_rule_still_asks_the_transcription_model():
    s, asked = stt_with({"base": ("en", 0.6), "small": ("en", 0.7)}, "model")
    assert s._detect(None, "small", hint="te")[0] == "en" and asked == ["base", "small"]


def test_a_new_session_starts_in_english_by_default(tmp_path):
    from backend.config import Settings
    from backend.memory.store import Store
    from backend.voice.session import VoiceSession

    store = Store(tmp_path / "t.db")
    fake = types.SimpleNamespace(store=store, settings=Settings())
    assert VoiceSession(fake, None, None).language == "en"
    store.set_setting("last_language", "te")  # Telugu spoken last time: still English
    assert VoiceSession(fake, None, None).language == "en"
    store.set_setting("default_language", "fr")  # anything else: English
    assert VoiceSession(fake, None, None).language == "en"
    store.set_setting("default_language", "hi")
    assert VoiceSession(fake, None, None).language == "hi"
    store.set_setting("language_lock", "te")  # a spoken lock wins
    assert VoiceSession(fake, None, None).language == "te"


def test_each_wake_starts_in_the_default_language(tmp_path):
    from backend.config import Settings
    from backend.memory.store import Store
    from backend.voice.session import VoiceSession

    store = Store(tmp_path / "t.db")
    s = VoiceSession(types.SimpleNamespace(store=store, settings=Settings()), None, None)
    s.language = "te"  # the last conversation was in Telugu
    assert s._start_language() == "en"

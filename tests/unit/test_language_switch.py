"""Spoken requests to change the language for good, in any script Whisper may write them in."""
import asyncio
import types

import pytest

from backend.voice.language_switch import language_command
from backend.voice.session import VoiceConfig, VoiceSession


@pytest.mark.parametrize("text,want", [
    ("speak in English", "en"),
    ("स्पीक इन इंग्लिश", "en"),  # English heard by the Hindi model, as seen 2026-12-29
    ("इंग्लिश लैंग्वेज नॉर्थ हिंदी तेलुगु", "en"),  # "English language, not Hindi, Telugu"
    ("ఇంగ్లీష్ ఇంగ్లీష్", "en"),
    ("Just talk in English. Don't talk in Telugu.", "en"),
    ("Don't talk in Telugu, talk in English", "en"),
    ("ఇంగ్లీష్ లో మాట్లాడు", "en"),
    ("Telugu lo matladu", "te"),
    ("తెలుగులో చెప్పండి", "te"),
    ("हिंदी में बोलो", "hi"),
    ("English mein bolo", "en"),
    ("Hindi please", "hi"),
    ("English", "en"),
    ("not Hindi, English", "en"),
    ("Hindi nahi English", "en"),
    ("హిందీ వద్దు ఇంగ్లీష్", "en"),
    ("हिंदी नहीं इंग्लिश", "en"),
    ("auto language", "auto"),
    # requests that only mention a language
    ("play Telugu songs", None),
    ("talk about Hindi movies", None),
    ("explain photosynthesis in Hindi", None),
    ("what is the Telugu word for apple", None),
    ("translate this to Hindi", None),
    ("not English", None),
    ("నేడో హిందీ", None),  # unclear: better to stay than to guess
])
def test_language_command(text, want):
    assert language_command(text) == want


def test_a_language_request_locks_it_for_speech_and_replies():
    settings = {}
    s = VoiceSession.__new__(VoiceSession)
    s.cfg = VoiceConfig()
    s.language, s.pinned, s.audio_seq, s.state = "hi", None, 0, "thinking"
    s.s = types.SimpleNamespace(store=types.SimpleNamespace(set_setting=settings.__setitem__),
                              settings=types.SimpleNamespace(address_user=""))
    said = []

    async def emit(kind, **kw):
        pass

    async def speak(text, lang, turn=None):
        said.append((lang, text))
        s.audio_seq += 1

    async def after():
        pass

    s.emit, s._speak_short, s._after_reply = emit, speak, after
    asyncio.run(s._switch_language("en", "स्पीक इन इंग्लिश", False))
    assert s.pinned == s.language == "en" and settings["language_lock"] == "en"
    assert said and said[0][0] == "en"
    assert s._preferred() == "en"
    asyncio.run(s._switch_language("auto", "auto language", False))
    assert s.pinned is None and settings["language_lock"] is None and s._preferred() == "auto"

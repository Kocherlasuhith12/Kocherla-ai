"""Fixes for words KOCHERLA misheard (2026-12-29 transcripts): contact names written as other
words, the start of a command cut off, and the WhatsApp message asked for but not taken."""
import asyncio
import time
import types

import pytest

from backend.actions.contacts import find_contact, sounds_like
from backend.speech.stt.whisper_stt import PROMPTS, WhisperSTT
from backend.speech.vad import EndpointConfig

CONTACTS = [{"name": "AMMA", "aliases": ""}, {"name": "Nanna", "aliases": ""}]


@pytest.mark.parametrize("heard,name", [("Aama", "AMMA"), ("mama", "AMMA"), ("Ama", "AMMA"), ("amma", "AMMA"),
                                        ("Nana", "Nanna"), ("Naana", "Nanna")])
def test_names_that_sound_alike_find_the_contact(heard, name):
    c, _ = find_contact(CONTACTS, heard)
    assert c is not None and c["name"] == name


@pytest.mark.parametrize("heard", ["Ravi", "Amalat", "Mummy"])
def test_other_names_do_not(heard):
    assert find_contact(CONTACTS, heard)[0] is None


def test_sound_key():
    assert sounds_like("aama") == sounds_like("amma") == "ama"
    assert sounds_like("radhika") == "radika"


def test_english_prompt_lists_the_contact_names(tmp_path):
    stt = WhisperSTT(tmp_path, 1, ["en", "te", "hi"])
    assert stt._prompt("en") == PROMPTS["en"]
    stt.vocab = ["Amma", "Nanna"]
    assert stt._prompt("en").endswith("Contacts: Amma, Nanna.")
    assert stt._prompt("te") == PROMPTS["te"]  # the Telugu / Hindi prompts are unchanged


def test_the_start_of_a_command_is_kept():
    assert EndpointConfig().preroll_ms >= 600


def _session(tmp_path, results):
    from backend.config import Settings
    from backend.memory.store import Store
    from backend.voice.session import Turn, VoiceSession

    sent = []

    class Tools:
        def request(self, tool, args, origin):
            sent.append((tool, dict(args)))
            return results.pop(0)

    s = VoiceSession(types.SimpleNamespace(store=Store(tmp_path / "t.db"), settings=Settings(), tools=Tools(),
                                           llm_router=None, llm_router_enabled=False, devices=None, media=None),
                     None, None)
    spoken = []

    async def reply(text, lang, turn, user_text):
        spoken.append(text)

    s._reply_fixed = reply
    s.emit = lambda *a, **k: asyncio.sleep(0)
    return s, sent, spoken, Turn


@pytest.mark.parametrize("words", ["I'll be late to home", "Hi", "Thank you"])  # a greeting is a message here, not small talk
def test_the_answer_to_what_should_the_message_say_is_the_message(tmp_path, words):
    s, sent, spoken, Turn = _session(tmp_path, [
        {"status": "error", "tool": "whatsapp_send", "code": "wa_no_message", "error": "what should the message say?"},
        {"status": "needs_confirmation", "action_id": "a1", "summary": "send", "risk": "sensitive",
         "tool": "whatsapp_send", "args": {}}])

    async def go():
        assert await s._handle_intent("send a whatsapp message to amma", "en", Turn())
        assert await s._handle_intent(words, "en", Turn())

    asyncio.run(go())
    assert sent[1] == ("whatsapp_send", {"contact": "amma", "message": words})
    assert s.pending_action == "a1"  # it still asks "Shall I send ...?" before sending


def test_a_new_command_cancels_the_message_question(tmp_path):
    s, sent, spoken, Turn = _session(tmp_path, [
        {"status": "error", "tool": "whatsapp_send", "code": "wa_no_message", "error": "?"},
        {"status": "ok", "tool": "volume_set", "result": {"level": 50, "verified": True}}])

    async def go():
        await s._handle_intent("send a whatsapp message to amma", "en", Turn())
        await s._handle_intent("set the volume to 50", "en", Turn())

    asyncio.run(go())
    assert sent[1][0] == "volume_set" and s.pending_wa is None


def test_the_message_question_expires(tmp_path):
    s, sent, spoken, Turn = _session(tmp_path, [])
    s.pending_wa = {"contact": "amma", "until": time.monotonic() - 1}
    s._auto_search = lambda *a: asyncio.sleep(0, result=False)
    assert asyncio.run(s._handle_intent("I'll be late to home", "en", Turn())) is False
    assert sent == []

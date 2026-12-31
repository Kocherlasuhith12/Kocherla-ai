"""Regression tests for problems found in real voice sessions on 2026-12-20."""
import datetime as dt

import pytest

from backend.multilingual.policy import build_system_prompt, time_note
from backend.voice.intents import parse_intent
from backend.voice.session import is_fragment


@pytest.mark.parametrize("text", [
    "ఇప్పుడు టైమ్ ఎంత టాక్",  # the transcript that went to the LLM, which invented a time
    "టైం ఎంత అయింది?", "సమయం ఎంత", "ఎన్ని గంటలు అయింది", "time enthaindi",
    "अभी टाइम क्या हुआ", "समय क्या है", "कितने बजे हैं", "what time is it",
])
def test_time_questions_use_the_clock_not_the_llm(text):
    i = parse_intent(text)
    assert i is not None and i.tool == "get_time"


@pytest.mark.parametrize("text", [
    "ఎంత టైమ్ పడుతుంది?", "how much time will it take", "Python lo time module ela use cheyali",
])
def test_other_time_words_are_not_clock_questions(text):
    i = parse_intent(text)
    assert i is None or i.tool != "get_time"


@pytest.mark.parametrize("text", ["ఓ", "స్ ఎ", "a", "  ", "అ ఆ"])
def test_noise_fragments_are_ignored(text):
    assert is_fragment(text) or not text.strip()


@pytest.mark.parametrize("text", ["హా", "ఆపు", "ok", "హాయ్", "em chestunnav?", "నమస్తే", "हाँ"])
def test_short_real_speech_is_kept(text):
    assert not is_fragment(text)


def test_prompt_contains_the_date_last():
    now = dt.datetime(2026, 12, 20, 14, 31)
    p = build_system_prompt("te", "native", voice=True, now=now)
    assert "Sunday, 20 December 2026, and it is afternoon." in p
    assert p.rstrip().endswith("never guess.)")  # last, for prompt caching
    assert "Do not mention the date or time unless" in p
    # the minute would make the engine read everything again: it comes with the questions that need it
    assert "31 PM" not in p and "2:31 PM" in time_note("What should I do now?", now)


@pytest.mark.parametrize("text,lang", [
    ("bus miss ayyanu, office ki late avtundi", "te"),  # was detected as English
    ("repu meeting ki veltunnanu", "te"),
    ("mera code nahi chal raha", "hi"),
    ("kal hum film dekhenge", "hi"),
    ("I was attending a meeting", "en"),
    ("understanding attention mechanisms", "en"),
])
def test_romanised_verb_endings(text, lang):
    from backend.multilingual.detect import detect_language
    assert detect_language(text).language == lang


def test_telugu_voice_prompt_asks_for_spoken_register_in_script():
    p = build_system_prompt("te", "native", voice=True)
    assert "వాడుక భాష" in p and "నువ్వు" in p
    assert "ఎర్రర్" in p  # voice examples write English loanwords in Telugu script for the TTS
    assert "Kannada" in p


def test_telugu_voice_prompt_uses_the_short_guide_and_text_keeps_the_full_one():
    from backend.multilingual import policy as P

    voice = build_system_prompt("te", "native", voice=True)
    text = build_system_prompt("te", "native", voice=False)
    assert P.TE_VOICE_STYLE in voice and P.TE_STYLE not in voice and P.TE_EXAMPLES_SCRIPT not in voice
    assert P.TE_STYLE in text
    assert len(voice) < len(text)  # every voice turn reads the whole prompt, so length is latency


def test_telugu_text_prompt_keeps_english_terms_in_latin():
    p = build_system_prompt("te", "mixed", voice=False)
    assert "నీ code పంపించు" in p
    roman = build_system_prompt("te", "transliterated", voice=False)
    assert "Em ledu! Cheppu" in roman


def test_english_prompt_has_no_telugu_style_guide():
    p = build_system_prompt("en", "native", voice=True)
    assert "వాడుక" not in p and "Reply in English." in p

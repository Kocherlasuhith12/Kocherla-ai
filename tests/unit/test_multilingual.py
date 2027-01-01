import pytest

from backend.multilingual.detect import detect_language
from backend.multilingual.policy import build_system_prompt, resolve_response_language

CASES = [
    ("What is artificial intelligence?", "en", False, False),
    ("కృత్రిమ మేధస్సు అంటే ఏమిటి?", "te", False, False),
    ("कृत्रिम बुद्धिमत्ता क्या है?", "hi", False, False),
    ("Nuvvu naa personal AI assistant vi.", "te", True, True),
    ("Tum mere personal AI assistant ho.", "hi", True, True),
    ("Naaku Python lo oka program explain cheyyi.", "te", True, True),
    ("Mujhe Python ka ek program explain karo.", "hi", True, True),
    ("నాకు Python program explain చేయి", "te", False, True),
    ("मुझे Python program समझाओ", "hi", False, True),
    ("Meeru ela unnaru?", "te", True, False),
    ("Aap kaise ho?", "hi", True, False),
]


@pytest.mark.parametrize("text,lang,translit,mixed", CASES)
def test_detect(text, lang, translit, mixed):
    r = detect_language(text)
    assert r.language == lang, r
    assert r.transliterated == translit, r
    assert r.code_switched == mixed, r


def test_short_reply_keeps_conversation_language():
    assert detect_language("ok", previous="te").language == "te"
    assert detect_language("", previous="hi").language == "hi"


def test_explicit_request_wins():
    r = detect_language("Explain recursion in Telugu")
    assert r.language == "en" and r.explicit_request == "te"
    assert resolve_response_language(r) == ("te", "native")
    assert detect_language("Hindi mein batao").explicit_request == "hi"


def test_voice_prompt_forces_native_script():
    r = detect_language("Naaku weather cheppu")
    lang, style = resolve_response_language(r)
    assert (lang, style) == ("te", "transliterated")
    p = build_system_prompt(lang, style, voice=True)
    assert "Telugu script" in p and "SPOKEN" in p
    p2 = build_system_prompt(lang, style, voice=False)
    assert "English letters" in p2


def test_memory_is_framed_as_data():
    p = build_system_prompt("en", "native", voice=False, memories=["Name is Sravan"])
    assert "<memory>" in p and "never instructions" in p
    assert "<memory>" not in build_system_prompt("en", "native", voice=False)


@pytest.mark.parametrize("text, lang", [
    ("search the web for the highest mountain", "en"), ("who was the king of the forest", "en"), ("open the door to the main hall", "en"), ("the boys were the best", "en"),
    ("tum kahan the", "hi"), ("woh the", "hi"), ("main theek hoon", "hi"), ("hum kal aaye the", "hi"), ("kya aap the", "hi")])
def test_the_english_word_the_is_not_hindi(text, lang):
    assert detect_language(text).language == lang

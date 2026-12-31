"""What KOCHERLA calls the user: "sir" in English replies (Settings.address_user), never a name it heard."""
import pytest

from backend.config import Settings
from backend.multilingual.policy import NO_NAME, build_system_prompt, memory_block, with_address
from backend.voice.greetings import BY_TIME, GENERAL


@pytest.mark.parametrize("text,want", [
    ("Ended the call.", "Ended the call, sir."),
    ("Yes?", "Yes, sir?"),
    ("Good morning! It's 9 AM.", "Good morning, sir! It's 9 AM."),
    ("Shall I call Amma on your phone? Say yes or no.", "Shall I call Amma on your phone, sir? Say yes or no."),
    ("It's 8:50 AM, Thursday, December 31.", "It's 8:50 AM, Thursday, December 31, sir."),
    ("2.5 plus 3 equals 5.5.", "2.5 plus 3 equals 5.5, sir."),
    ("Here are the news. 1. One.", "Here are the news, sir. 1. One."),
])
def test_a_ready_made_reply_says_sir_once(text, want):
    assert with_address(text, "en", "sir") == want
    assert with_address(want, "en", "sir") == want


@pytest.mark.parametrize("text", [
    "Shall I send “I'll be late. Eat first.” to Amma on WhatsApp? Say yes or no.",  # read back as it will be sent
    "Shall I send “hi” to Dr. rao on WhatsApp? Say yes or no.",
    "You have 2 reminders: drink water at 9.", "Reminder: call home.", "no full stop", "",
    "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen.",
])
def test_a_quotation_a_list_or_a_long_sentence_is_left_as_it_is(text):
    assert with_address(text, "en", "sir") == text


def test_only_in_english_and_only_when_wanted():
    assert with_address("కాల్ కట్ చేశాను.", "te", "sir") == "కాల్ కట్ చేశాను."
    assert with_address("Done.", "en", "") == "Done." and with_address("Done.", "en", "madam") == "Done, madam."
    assert Settings().address_user == "sir"


def test_every_greeting_says_it():
    for g in GENERAL["en"] + [g for part in BY_TIME.values() for g in part["en"]]:
        assert with_address(g, "en", "sir").count("sir") == 1, g


def test_the_model_is_told_and_takes_no_name_from_the_conversation():
    en = build_system_prompt("en", "native", voice=True, address="sir")
    assert 'Address the user as "sir"' in en and NO_NAME in en
    assert "Address the user" not in build_system_prompt("en", "native", voice=True, address="")
    for lang in ("te", "hi"):
        p = build_system_prompt(lang, "native", voice=True, address="sir")
        assert NO_NAME in p and "Address the user" not in p
    assert "you may use it" not in memory_block(["My name is Kiran"])

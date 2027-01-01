"""Greetings (backend/voice/greetings.py): the wake greeting and instant replies to small talk."""
import random
from datetime import datetime

import pytest

from backend.actions.router import RouteContext, route_rules
from backend.actions.routines import DEFAULT_ROUTINES
from backend.voice import greetings as g

CTX = RouteContext(routines=DEFAULT_ROUTINES)


@pytest.fixture(autouse=True)
def fresh():
    g._last.clear()
    g._occasion_wished.clear()


def test_every_small_talk_kind_has_replies_in_all_three_languages():
    for kind, langs in g.SMALL_TALK.items():
        assert set(langs) == {"en", "te", "hi"} and all(langs.values()), kind
    for lang in ("en", "te", "hi"):
        assert len(g.GENERAL[lang]) >= 20


def test_hindi_lines_avoid_gendered_verbs():
    hindi = [x for lines in [g.GENERAL["hi"], *(v["hi"] for v in g.SMALL_TALK.values()),
                             *(v["hi"] for v in g.BY_TIME.values())] for x in lines]
    for line in hindi:
        for gendered in ("करता हूँ", "करती हूँ", "रहा हूँ", "रही हूँ", "सकता हूँ", "सकती हूँ"):
            assert gendered not in line, line


@pytest.mark.parametrize("text, kind", [
    ("hi", "hello"), ("Hello Kocherla!", "hello"), ("namaskaram", "hello"), ("నమస్తే", "hello"), ("नमस्ते जी", "hello"),
    ("hi kocherla, how are you?", "how_are_you"), ("what's up", "how_are_you"), ("ela unnav", "how_are_you"),
    ("kya haal hai", "how_are_you"), ("ఎలా ఉన్నారు", "how_are_you"), ("आप कैसे हैं", "how_are_you"),
    ("I'm fine, thank you", "fine"), ("I'm good, and you?", "fine_and_you"),
    ("thank you so much", "thanks"), ("ok thanks", "thanks"), ("shukriya", "thanks"), ("ధన్యవాదాలు", "thanks"),
    ("thank you, bye", "bye"), ("see you later", "bye"), ("फिर मिलेंगे", "bye"),
    ("I'm back", "welcome_back"), ("good job", "compliment"), ("you're the best", "compliment"),
    ("I love you", "love"), ("sorry", "sorry"), ("who are you", "who_are_you"), ("nice to meet you", "nice_to_meet"),
    ("happy new year", "new_year"), ("Happy Diwali Kocherla", "diwali"), ("సంక్రాంతి శుభాకాంక్షలు", "sankranti"),
    ("eid mubarak", "eid"), ("merry christmas", "christmas"), ("it's my birthday", "birthday"),
    ("happy onam", "festival"),
    ("Goodbye, KOTRLA.", "bye"), ("Goodbye, KOTRULA.", "bye"), ("Thank you, Coachella", "thanks"),  # the name, as the speech model spells it at times
])
def test_small_talk_is_recognised(text, kind):
    it = route_rules(text, CTX)
    assert it is not None and it.kind == "smalltalk" and it.args["kind"] == kind


@pytest.mark.parametrize("text", [
    "hi open notepad", "thank you for the music, play it again", "hello world program in python",
    "hello kerala", "send hi to amma on whatsapp", "type hello", "i am happy", "happy", "super mario",
])
def test_more_than_a_greeting_is_not_small_talk(text):
    it = route_rules(text, CTX)
    assert it is None or it.kind != "smalltalk"


def test_routines_and_commands_keep_their_meaning():
    assert route_rules("good morning", CTX).tool == "run_routine"
    assert route_rules("good night", CTX).tool == "run_routine"
    assert route_rules("ok", CTX).kind == "confirm"


def test_festival_replies_name_the_festival():
    assert g.small_talk_reply("festival", "en", "teachers day") == "Thank you! Happy Teachers Day to you too!"
    assert g.small_talk_reply("festival", "te", "onam") == "ధన్యవాదాలు! మీకు కూడా శుభాకాంక్షలు!"


def test_replies_do_not_repeat_back_to_back():
    rng = random.Random(1)
    said = [g.small_talk_reply("thanks", "en", now=datetime(2027, 3, 3, 10), rng=rng) for _ in range(30)]
    assert all(a != b for a, b in zip(said, said[1:]))


def test_fixed_date_occasions_are_wished_once_a_day():
    new_year = datetime(2027, 1, 1, 9)
    first = g.greeting("en", now=new_year, rng=random.Random(3))
    assert first.startswith("Happy New Year! ")
    assert not g.greeting("en", now=new_year, rng=random.Random(3)).startswith("Happy New Year")
    assert g.greeting("te", now=new_year).startswith("నూతన సంవత్సర శుభాకాంక్షలు!")
    assert not g.greeting("en", now=datetime(2027, 3, 3, 9)).startswith("Happy")

"""The word of the day, the vocabulary quiz and the pronunciation coach (backend/learning). The dictionary here is a small
made-up copy with a few real meanings; the installed one is checked by test_every_word_has_its_meaning when it is there."""
import asyncio
import itertools
import json
import os
import random
import time
import types
from pathlib import Path

import numpy as np
import pytest

from backend.actions.phrases import phrase
from backend.actions.router import RouteContext, route_rules
from backend.learning import Learning, learning_intent, register_learning_actions
from backend.learning.coach import Coach
from backend.learning.quiz import Quiz
from backend.learning.sounds import Sounds
from backend.learning.wordlist import CLOSE, WORDS
from backend.learning.words import ORDER, Question, WordBook, plain, question_meaning
from backend.memory.store import Store
from backend.phone.chats import Chats
from backend.security.center import SecurityCenter
from backend.tools.registry import ToolRegistry
from backend.voice import session as vs

ADJ = {"candid": "openly straightforward and direct without reserve or secretiveness", "frugal": "avoiding waste",
       "brittle": "having little elasticity; hence easily cracked or fractured or snapped",
       "ominous": "threatening or foreshadowing evil or tragic developments", "ecstatic": "feeling great rapture or delight",
       "humid": "containing or characterized by a great deal of water vapor", "verbose": "using or containing too many words",
       "jovial": "full of or showing high-spirited merriment", "punctual": "acting or arriving or performed exactly at the time appointed",
       "fragile": "easily broken or damaged or destroyed", "sincere": "open and genuine; not deceitful",
       "whimsical": "determined by chance or impulse or whim rather than by necessity or reason"}
NOUN = {"gratitude": "a feeling of thankfulness and appreciation"}


class Words:
    """What backend/dictionary gives, for a handful of words."""
    def __init__(self):
        self.extra = {"entrepreneur": "someone who organizes a business venture and assumes the risk for it"}

    def meanings(self, word, limit=5):
        d, pos = (ADJ[word], "adjective") if word in ADJ else (NOUN[word], "noun") if word in NOUN else (self.extra.get(word), "noun")
        if not d:
            return {"word": word, "found": False, "meanings": []}
        out = [{"lemma": word, "pos": pos, "definition": d, "example": "his blunt answer", "synonyms": [],
                "examples": ["his blunt answer", f"a {word} answer"]}]
        if word == "candid":  # the first meaning of the real dictionary, too, is not the everyday one
            out.insert(0, {**out[0], "definition": "characterized by directness in manner or speech; without subtlety or evasion"})
        return {"word": word, "base": word, "found": True, "meanings": out[:limit]}

    def is_word(self, w):
        return w in ADJ or w in NOUN or w in self.extra

    def base_form(self, w):
        return w if self.is_word(w) else None

    def suggest(self, w, limit=3):
        return ["entrepreneur"] if w == "enterpreneur" else []


@pytest.fixture
def book(tmp_path):
    return WordBook(Store(tmp_path / "t.db"), lambda d=Words(): d)


# -- the words --------------------------------------------------------------------------------------

def test_enough_words_for_a_year():
    assert len(WORDS) > 400 and sorted(ORDER) == sorted(WORDS)
    assert all(w.isascii() and w.isalpha() and w.islower() for w in WORDS)
    assert set(CLOSE) <= set(WORDS)


def test_every_word_has_its_meaning():
    """With the real dictionary, where it is installed."""
    from backend.dictionary import Dictionary
    from backend.dictionary.build import db_path

    path = db_path(Path(os.environ.get("LOCALAPPDATA", "/nowhere")) / "KocherlaAI" / "data")
    if not path.is_file():
        pytest.skip("the dictionary is not installed here")
    d = Dictionary(path)
    try:
        real = WordBook(types.SimpleNamespace(english_words=dict), lambda: d)
        for w, sense in WORDS.items():
            m = d.meanings(w, 60)
            assert m["found"] and m["base"] == w, w
            fits = [x["definition"] for x in m["meanings"] if x["definition"].startswith(sense)]
            assert not sense or len(fits) == 1 or sense in fits, (w, sense, fits)
            assert real.entry(w)["meaning"], w
        qs = real.questions(40, random.Random(3))
        assert len(qs) == 40 and all(q.word not in q.meaning and len(set(q.options)) == 3 for q in qs)
        assert not any(o in CLOSE.get(q.word, ()) for q in qs for o in q.options if o != q.word)
    finally:
        d.close()


def test_the_meaning_is_one_that_can_be_said():
    assert plain("(of information) make known; pass on") == "make known; pass on"
    assert plain("use up (resources or materials)") == "use up resources or materials"
    assert question_meaning("candid", ADJ["candid"]) == ADJ["candid"]
    assert question_meaning("whimsical", ADJ["whimsical"]) == ""  # "whim" gives it away
    assert question_meaning("confide", "reveal in private; tell confidentially") == "reveal in private"


def test_the_word_of_the_day_stays_all_day(book):
    at = time.mktime((2027, 3, 1, 7, 0, 0, 0, 0, -1))
    first = book.today(now=at)
    assert first["word"] in WORDS and first == book.today(now=at + 3600 * 12)
    more = book.today(another=True, now=at + 60)
    assert more["word"] != first["word"] and book.today(now=at + 120) == first
    assert book.today(now=at + 86400)["word"] not in (first["word"], more["word"])


def test_when_all_words_were_shown_it_begins_again(book):
    at, known = time.mktime((2027, 3, 1, 7, 0, 0, 0, 0, -1)), len(ADJ) + len(NOUN)
    days = [book.today(now=at + 86400 * i)["word"] for i in range(known + 1)]
    assert len(set(days)) == known and days[-1] == days[0]


def test_the_everyday_meaning_and_an_example_with_the_word(book):
    e = book.entry("candid")
    assert e["meaning"] == ADJ["candid"] and e["example"] == "a candid answer"


def test_quiz_questions(book):
    qs = book.questions(rng=random.Random(1))
    assert len({q.word for q in qs}) == 5 and "whimsical" not in {q.word for q in qs} | {"x"}
    for q in qs:
        assert q.word in q.options and len(set(q.options)) == 3 and q.word not in q.meaning
        assert q.word in ADJ and all(o in ADJ for o in q.options)  # "gratitude" would stand out: another kind of word


def test_wrong_words_come_back_until_right_twice(book, monkeypatch):
    clock = itertools.count(1_800_000_000, 5)  # the answers come one after the other, not within one tick of the clock
    monkeypatch.setattr("backend.memory.store._now", lambda: float(next(clock)))

    def asked():
        return {q.word for q in book.questions(rng=random.Random(5))}

    for w in ("candid", "frugal", "brittle", "humid"):
        book.answered(w, False)
    assert len(asked() & {"candid", "frugal", "brittle", "humid"}) == 3  # there is always something new as well
    assert book.progress()["coming_back"] == ["humid", "brittle", "frugal", "candid"]
    for w in ("frugal", "brittle", "humid"):
        book.answered(w, True)
        book.answered(w, True)
    book.answered("candid", True)
    assert book.progress() == {"words": 4, "asked": 11, "correct": 7, "coming_back": ["candid"]} and "candid" in asked()
    book.answered("candid", True)
    assert book.progress()["coming_back"] == []


def test_erase_and_export(tmp_path):
    store = Store(tmp_path / "e.db")
    WordBook(store, lambda d=Words(): d).answered("candid", False)
    assert store.export_all()["english_words"][0]["word"] == "candid"
    store.erase_all()
    assert store.english_words() == {}


# -- the quiz ---------------------------------------------------------------------------------------

QS = [Question("candid", ADJ["candid"], ["brittle", "candid", "ominous"]), Question("frugal", ADJ["frugal"], ["frugal", "humid", "ecstatic"]),
      Question("verbose", ADJ["verbose"], ["jovial", "punctual", "verbose"])]


def no():
    return False


@pytest.fixture
def quiz(book):
    q = Quiz(list(QS), book, Sounds())
    q.begin()
    return q


def test_quiz_begins_with_a_meaning_and_three_words(book):
    out = Quiz(list(QS), book, Sounds()).begin()
    assert out.shown.startswith("Three questions. Say the word, or first, second or third.\n\nQuestion 1 of 3\nWhich word means “openly")
    assert out.shown.endswith("1. brittle\n2. candid\n3. ominous") and not out.over
    assert out.said[-1][0] == "Brittle, candid, or ominous?"


@pytest.mark.parametrize("text", ["Candid.", "candid", "The second one.", "second", "two", "number 2", "2.", "I think it's candid", "option two",
                                  "Brittle... no, candid.", "Second, second,", "the answer is candid", "Candied.", "Can did.", "It's the second", "to", "rendu"])
def test_right_answers(quiz, text):
    out = quiz.answer(text, no)
    assert quiz.right == 1 and out.said[0][0] == "Right." and "Question 2 of 3" in out.shown


@pytest.mark.parametrize("text", ["ominous", "first", "the last one", "Brittle?", "one", "Brittel"])
def test_wrong_answers(quiz, book, text):
    out = quiz.answer(text, no)
    assert quiz.right == 0 and out.said[0][0] == "Not quite. It's candid." and book.progress()["coming_back"] == ["candid"]


def test_score_at_the_end(quiz, book):
    quiz.answer("candid", no)
    quiz.answer("ecstatic", no)
    out = quiz.answer("verbose", no)
    assert out.over and out.shown == "Right. You got 2 out of 3. Frugal will come back next time."
    assert book.progress()["correct"] == 2


def test_all_right(quiz):
    for w in ("second", "first", "third"):
        out = quiz.answer(w, no)
    assert out.over and out.shown == "Right. You got 3 out of 3, all of them right."


@pytest.mark.parametrize("text", ["I don't know", "skip", "no idea", "pass", "next one", "teliyadu", "pata nahi", "tell me"])
def test_not_known(quiz, book, text):
    out = quiz.answer(text, no)
    assert out.said[0][0] == "It's candid." and quiz.i == 1 and book.progress()["coming_back"] == ["candid"]


@pytest.mark.parametrize("text", ["repeat", "say it again", "once more please", "what was the question", "can you repeat that?", "sorry?"])
def test_again(quiz, text):
    out = quiz.answer(text, no)
    assert quiz.i == 0 and out.said[-1][0] == "Brittle, candid, or ominous?" and "Question 1 of 3" in out.shown


@pytest.mark.parametrize("text", ["stop", "stop the quiz", "that's enough", "okay stop it", "end quiz", "I'm done", "no more", "aapu", "bas"])
def test_stop(quiz, text):
    assert quiz.answer(text, no).shown == "Okay, no quiz now."
    quiz.i, quiz.right = 2, 1
    out = quiz.answer(text, no)
    assert out.over and out.shown == "You got 1 out of 2."


def test_unclear_answers_are_asked_for_twice(quiz):
    for _ in range(2):
        out = quiz.answer("the weather was nice in the mountains", no)
        assert not out.over and out.said[0][0] == "I didn't catch that." and quiz.i == 0
    assert quiz.answer("blah", no).over


def test_hearing_the_question_again_is_no_answer(quiz):
    assert quiz._said("Brittle, candid or ominous?") is None and not quiz.wants("brittle candid ominous")


def test_a_command_in_between_is_left_alone(quiz):
    assert quiz.answer("set the volume to 30", lambda: True) is None and quiz.i == 0
    assert quiz.answer("candid", lambda: True).said[0][0] == "Right."  # an answer, even if it sounds like a command


def test_silence(quiz):
    out = quiz.silence()
    assert not out.over and out.said == [("Take your time.", 1.0), ("Brittle, candid, or ominous?", 0.9)]
    assert quiz.silence().over


# -- the pronunciation coach ----------------------------------------------------------------------------

SAID = {"flour": "flaʊɚ", "flower": "flˈaʊɚ", "entrepreneur": "ˌɑːntɹɪpɹənˈʊɹ", "enter pruner": "ˈɛntɚ prjˈuːnɚ", "halayv": "hˈæleɪv",
        "entrepreneurs": "ˌɑːntɹɪpɹənˈʊɹz"}


def coach(word="entrepreneur", **kw):
    return Coach(word, Sounds(SAID.get), **kw)


def test_coach_says_it_normally_and_slowly():
    out = coach().begin()
    assert [s for s in out.said if s[0] == "Entrepreneur."] == [("Entrepreneur.", 1.0), ("Entrepreneur.", 0.6)]
    assert out.shown == "You say it like this.\n\nentrepreneur\n\nListen, then say it."


@pytest.mark.parametrize("text", ["Entrepreneur.", "entrepreneur entrepreneur", "It's entrepreneur", "The word is entrepreneur!", "entre preneur"])
def test_the_right_word(text):
    out = coach().answer(text, no)
    assert out.over and out.shown == "Well said. I heard entrepreneur."


def test_a_word_that_sounds_the_same_is_right():
    assert coach("flour").answer("Flower.", no).over


def test_three_tries_and_what_was_heard():
    c = coach()
    assert c.answer("Entrepreneurs.", no).said[0][0] == "Almost. I heard “Entrepreneurs”. Listen again."
    out = c.answer("Halayv.", no)
    assert not out.over and out.said == [("I heard “Halayv”. Listen again.", 1.0), ("Entrepreneur.", 0.6), ("Your turn.", 1.0)]
    last = c.answer("Halayv.", no)
    assert last.over and "I can only tell which word I hear" in last.shown


def test_coach_other_words():
    assert coach().answer("stop", no).shown == "Okay." and coach().answer("it's too hard", no).over
    assert coach().answer("say it again", no).said[1] == ("Entrepreneur.", 0.6)
    assert coach(meaning="someone who starts a business").answer("What does it mean?", no).said[0][0] == "It means: someone who starts a business."
    assert coach().answer("open notepad", lambda: True) is None
    c = coach()
    assert not c.silence().over and c.silence().over


def test_a_misspelled_word_is_looked_up(tmp_path):
    learning = Learning(Store(tmp_path / "c.db"), SAID.get, lambda d=Words(): d)
    c = learning.start("pronounce", {"word": "enterpreneur"})
    assert c.word == "entrepreneur" and c.begin().shown.startswith("I think you mean entrepreneur.") and c.meaning.startswith("someone who")
    unknown = learning.start("pronounce", {"word": "xyzzy"})
    assert unknown.word == "xyzzy" and "isn't in my dictionary" in unknown.note


# -- asking for them ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("text, kind, tool", [(t, k, tool) for k, tool, line in [
    ("tool", "word_of_day", "word of the day|What's the word of the day?|today's word|tell me the word of the day please|teach me a new word|another word|"
                            "one more word|ఈరోజు పదం ఏమిటి|ఈ రోజు కొత్త ఇంగ్లీష్ పదం చెప్పు|aaj ka word kya hai|नया शब्द बताओ"),
    ("quiz", None, "Quiz me.|quiz me again|test my vocabulary|start a quiz|let's play a word quiz|vocabulary quiz|can you quiz me please|"
                   "క్విజ్ మొదలుపెట్టు|quiz adugu|क्विज़ शुरू करो"),
    ("tool", "word_progress", "what's my quiz score|which words did I get wrong|how many words have I learned"),
    ("pronounce", None, "How do I say entrepreneur?|how do you pronounce entrepreneur|how is entrepreneur pronounced|pronounce entrepreneur|"
                        "what's the right pronunciation of entrepreneur|teach me to say entrepreneur|entrepreneur ela palakali|"
                        "entrepreneur ఎలా పలకాలి|entrepreneur kaise bolte hain|entrepreneur का उच्चारण क्या है")] for t in line.split("|")])
def test_requests(text, kind, tool):
    it = route_rules(text, RouteContext())
    assert it is not None and (it.kind, it.tool) == (kind, tool)
    assert kind != "pronounce" or it.args == {"word": "entrepreneur"}


@pytest.mark.parametrize("text", [
    "another word for big", "how do I say no", "how do I say sorry", "how do I say hello in Telugu", "how do you say water in Hindi",
    "how do I say this", "what's the word", "quiz me on history", "what is a quiz", "how do I say that to my boss", "open word", "say hello",
    "test the microphone", "next song", "new note", "ask me anything", "how do I pronounce it", "give me your word"])
def test_not_requests(text):
    assert learning_intent(text) is None


@pytest.fixture
def reg(tmp_path):
    store = Store(tmp_path / "r.db")
    r = ToolRegistry(store)
    r.security = SecurityCenter(store)
    register_learning_actions(r, store).book._lookup = lambda d=Words(): d
    return r


def test_word_of_day_tool_and_what_is_said(reg):
    res = reg.request("word_of_day", {})
    w = res["result"]["word"]
    assert phrase("word_of_day", res, "te").startswith(f"Today's word is {w}. It means: ")
    assert phrase("word_of_day", reg.request("word_of_day", {"another": True}), "en").startswith("Here's another word: ")
    assert phrase("word_progress", reg.request("word_progress", {}), "en") == "You haven't taken a quiz yet. Say: quiz me."


def test_without_the_dictionary_it_says_so(tmp_path):
    store = Store(tmp_path / "n.db")
    r = ToolRegistry(store)
    register_learning_actions(r, store).book._lookup = lambda: None
    res = r.request("word_of_day", {})
    assert res["code"] == "dictionary_missing" and phrase("word_of_day", res, "en") == "The English dictionary isn't installed on this computer yet."


# -- the morning briefing ----------------------------------------------------------------------------------------

def test_the_briefing_has_the_word_of_the_day(reg, monkeypatch):
    from backend.actions import system
    from backend.actions.catalog import register_device_actions
    from backend.actions.media import LocalPlayer, MediaActions, MusicLibrary

    monkeypatch.setattr(system, "set_volume", lambda level: {"level": level, "verified": True, "verification": ""})
    register_device_actions(reg, MediaActions(MusicLibrary(lambda: []), LocalPlayer()))
    word = reg.request("word_of_day", {})["result"]["word"]
    out = reg.request("run_routine", {"routine": "good_morning", "lang": "te"})
    said = phrase("run_routine", out, "te")
    assert out["status"] == "ok" and said.count(f"Today's word is {word}. It means: ") == 1
    parts = vs.by_voice(said, "te")
    assert [v for _, v in parts] == ["te", "en", "te"]  # the English sentences, and only they, in the English voice
    assert parts[1][0].startswith(f"Today's word is {word}.") and " ".join(x for x, _ in parts) == said


def test_the_briefing_without_the_dictionary(tmp_path, monkeypatch):
    from backend.actions import system
    from backend.actions.catalog import register_device_actions
    from backend.actions.media import LocalPlayer, MediaActions, MusicLibrary

    monkeypatch.setattr(system, "set_volume", lambda level: {"level": level, "verified": True, "verification": ""})
    store = Store(tmp_path / "b.db")
    r = ToolRegistry(store)
    register_device_actions(r, MediaActions(MusicLibrary(lambda: []), LocalPlayer()))
    register_learning_actions(r, store).book._lookup = lambda: None
    out = r.request("run_routine", {"routine": "good_morning"})
    assert out["status"] == "ok" and "word" not in phrase("run_routine", out, "en")


@pytest.mark.parametrize("text, lang, want", [
    ("Good morning! It's nine.", "en", ["en"]),
    ("శుభోదయం! Chrome తెరిచాను.", "te", ["te"]),  # an English name inside a Telugu sentence stays with it
    ("शुभ प्रभात! 5. Today's word is candid. सुप्रभात।", "hi", ["hi", "en", "hi"])])
def test_each_sentence_gets_the_voice_of_its_script(text, lang, want):
    parts = vs.by_voice(text, lang)
    assert [v for _, v in parts] == want and " ".join(x for x, _ in parts) == text


def test_a_mixed_reply_is_one_reply(world):
    async def go():
        s = world.window()
        s.s.tts = types.SimpleNamespace(voice_for=lambda lang: "v")
        await s._speak_short("శుభోదయం! Today's word is candid. మంచి రోజు.", "te")
        assert [x for x, _ in s.said] == ["శుభోదయం!", "Today's word is candid.", "మంచి రోజు."] and s.state == "speaking"
    asyncio.run(go())


# -- in a conversation ------------------------------------------------------------------------------------------

QUIET = np.zeros(vs.FRAME, dtype=np.int16).tobytes()


@pytest.fixture
def world(tmp_path, monkeypatch):
    """One window of KOCHERLA with everything around it made up; ``w.heard``: what speech recognition writes next."""
    from backend.config import Settings

    store = Store(tmp_path / "w.db")
    tools = ToolRegistry(store)
    tools.security = SecurityCenter(store)
    learning = register_learning_actions(tools, store, SAID.get)
    learning.book._lookup = learning._lookup = lambda d=Words(): d
    w = types.SimpleNamespace(heard=[], hints=[], sessions=set(), learning=learning, llm=[], phone="idle")

    async def transcribe(audio, model, language=None, initial_prompt=None, hint=None):
        w.hints.append((language, initial_prompt))
        text = w.heard.pop(0)
        return types.SimpleNamespace(text=text, language="en", processing_s=0.1, rtf=0.1, audio_s=1.0,
                                     language_probability=1.0, language_model="base", to_dict=lambda: {"text": text})

    services = types.SimpleNamespace(
        store=store, settings=Settings(warm_llm=False), tools=tools, llm_router=None, llm_router_enabled=False, devices=None, security=None,
        media=types.SimpleNamespace(player=types.SimpleNamespace(duck=lambda on: None, active=False, state="stopped")), sessions=w.sessions,
        memory_enabled=False, quit_at=None, learning=learning,
        phone=types.SimpleNamespace(call_state=lambda: w.phone, conns={}, last_seen={}, rung=lambda: [], chats=Chats()),
        monitor=types.SimpleNamespace(record_error=lambda *a: w.llm.append(a)),
        stt=types.SimpleNamespace(available=lambda m: True, transcribe=transcribe, vocab=["Amma"]))
    monkeypatch.setattr(vs.system, "output_peak", lambda: 0.0)

    def window():
        s = vs.VoiceSession(services, None, None)
        s.sent, s.said = [], []

        async def emit(kind, **data):
            s.sent.append((kind, data))

        async def sound(text, lang, speed=1.0):
            return types.SimpleNamespace(text=text, speed=speed, processing_s=0.1, audio_s=1.0, sample_rate=16000, voice="v", pcm16=b"\0\0" * 1600)

        async def piece(sp, text, first, after_break=False):
            s.said.append((text, sp.speed))
            s.audio_seq += 1

        async def llm(text, *a, **k):
            w.llm.append(text)
            await s._finish_if_silent()

        s.emit, s._make_speech, s._send_piece, s._llm_reply = emit, sound, piece, llm
        w.sessions.add(s)
        return s

    async def say(s, text, speech_s=1.0):
        w.heard.append(text)
        s._start_turn(np.zeros(16000, dtype=np.float32), speech_s=speech_s)
        await s.turn_task
        await s.on_text(json.dumps({"type": "playback_done", "seq": s.audio_seq}))

    async def quiet(s):
        s.listen_deadline = time.monotonic() - 1
        await s.on_audio(QUIET)
        if s.turn_task:
            await s.turn_task
        await s.on_text(json.dumps({"type": "playback_done", "seq": s.audio_seq}))

    w.window, w.say, w.quiet, w.services = window, say, quiet, services
    return w


def shown(s):
    return [d["text"] for k, d in s.sent if k in ("assistant_delta", "greeting")]


def test_a_quiz_from_beginning_to_end(world):
    async def go():
        s = world.window()
        await world.say(s, "Quiz me.")
        assert s.state == "listening" and s.practising() and shown(s)[-1].startswith("Five questions, sir. Say the word")
        assert s.listen_deadline - time.monotonic() > 14  # longer than for any other answer
        for i in range(5):
            q = s.practice.q
            wrong = next(o for o in q.options if o != q.word)
            await world.say(s, (wrong if i == 2 else q.word).title() + ".")
            assert world.hints[-1][0] == "en" and q.word in world.hints[-1][1].lower()
        assert shown(s)[-1].startswith("Right, sir. You got 4 out of 5.") and "will come back next time." in shown(s)[-1]
        assert s.practice is None and world.services.stt.vocab == [] and world.llm == []
        await world.say(s, "Tell me a story.")
        assert world.llm == ["Tell me a story."]  # the quiz is over: this is for the model again
    asyncio.run(go())


def test_short_answers_count_but_clicks_do_not(world):
    async def go():
        s = world.window()
        await world.say(s, "Quiz me.")
        await world.say(s, "Second.", speech_s=0.2)
        assert s.practice.i == 1
        before = len(world.hints)
        world.heard.append("Second.")
        s._start_turn(np.zeros(16000, dtype=np.float32), speech_s=0.1)
        await s.turn_task
        assert s.practice.i == 1 and len(world.hints) == before  # not even looked at
        world.heard.clear()
        await world.say(s, "Thank you.", speech_s=0.2)
        assert s.practice.i == 1 and s.practice.unclear == 0
    asyncio.run(go())


def test_a_command_in_the_middle_is_done_and_the_question_stays(world):
    async def go():
        s = world.window()
        await world.say(s, "Quiz me.")
        await world.say(s, "What time is it?")
        assert s.practising() and s.practice.i == 0 and s.practice.unclear == 0
        assert [d["request"]["tool"] for k, d in s.sent if k == "tool"] == ["get_time"] and world.llm == []
        await world.say(s, s.practice.q.word)
        assert s.practice.right == 1
    asyncio.run(go())


def test_nobody_answers(world):
    async def go():
        s = world.window()
        await world.say(s, "Quiz me.")
        await world.quiet(s)
        assert s.state == "listening" and shown(s)[-1].startswith("Take your time.")
        await world.quiet(s)
        assert s.practice is None and shown(s)[-1] == "Okay, no quiz now, sir."
    asyncio.run(go())


def test_pronouncing_a_word(world):
    async def go():
        s = world.window()
        await world.say(s, "How do I say entrepreneur?")
        assert ("Entrepreneur.", 0.6) in s.said
        await world.say(s, "Halayv.")
        assert world.hints[-1] == ("en", None) and world.services.stt.vocab == []  # never told what to hear
        assert shown(s)[-1].startswith("I heard “Halayv”. Listen again.")
        await world.say(s, "Entrepreneur.")
        assert shown(s)[-1] == "Well said, sir. I heard entrepreneur." and s.practice is None
    asyncio.run(go())


def test_it_ends_with_everything_that_ends_a_conversation(world):
    async def go():
        for how in ("rest", "stop button", "call", "emergency stop", "new conversation"):
            s = world.window()
            await world.say(s, "Quiz me.")
            assert s.practising() and not s.may_read_notes()  # no notification in the middle of it
            if how == "rest":
                await world.say(s, "Take rest.")
            elif how == "stop button":
                await s.on_text(json.dumps({"type": "interrupt"}))
            elif how == "call":
                await s.announce_call("Amma is calling", "en")
            elif how == "emergency stop":
                await s.halt()
            else:
                await s.on_text(json.dumps({"type": "new_conversation"}))
            assert s.practice is None, how
            world.sessions.clear()
    asyncio.run(go())


def test_long_afterwards_it_is_not_the_answer(world):
    async def go():
        s = world.window()
        await world.say(s, "Quiz me.")
        s.practice_at -= vs.PRACTICE_OPEN_S + 1
        await world.say(s, "Tell me about candid photos.")
        assert world.llm == ["Tell me about candid photos."] and s.practice is None
    asyncio.run(go())


def test_it_goes_on_in_the_window_that_listens_now(world):
    async def go():
        a, b = world.window(), world.window()
        await world.say(a, "Quiz me.")
        await b._stay_awake()
        assert b.practising() and a.practice is None
    asyncio.run(go())


def test_typed_answers(world):
    async def go():
        s = world.window()
        await s.on_text(json.dumps({"type": "text", "text": "quiz me"}))
        await s.turn_task
        await s.on_text(json.dumps({"type": "text", "text": str(s.practice.q.options.index(s.practice.q.word) + 1)}))
        await s.turn_task
        assert s.practice.right == 1
    asyncio.run(go())

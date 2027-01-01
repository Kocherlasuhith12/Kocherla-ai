"""The offline English dictionary (backend/dictionary): built from a small WordNet-format file here, so no
download is needed. The real data is installed with scripts/download_dictionary.py."""
import gzip

import pytest

from backend import dictionary as D
from backend.actions.phrases import phrase
from backend.actions.router import RouteContext, route_rules
from backend.dictionary.build import build, db_path
from backend.memory.store import Store
from backend.tools.registry import ToolRegistry

MINI_WORDNET = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE LexicalResource SYSTEM "http://globalwordnet.github.io/schemas/WN-LMF-1.3.dtd">
<LexicalResource xmlns:dc="https://globalwordnet.github.io/schemas/dc/">
  <Lexicon id="oewn" label="Open English Wordnet" language="en" email="x@example.org"
           license="https://creativecommons.org/licenses/by/4.0" version="2024" url="https://example.org">
    <LexicalEntry id="oewn-CAT-n">
      <Lemma writtenForm="CAT" partOfSpeech="n"/>
      <Sense id="oewn-cat__scan" synset="oewn-9-n"/>
    </LexicalEntry>
    <LexicalEntry id="oewn-cat-n">
      <Lemma writtenForm="cat" partOfSpeech="n"/>
      <Sense id="oewn-cat__1" synset="oewn-1-n"/>
    </LexicalEntry>
    <LexicalEntry id="oewn-glad-a">
      <Lemma writtenForm="glad" partOfSpeech="a"/>
      <Sense id="oewn-glad__1" synset="oewn-2-a"/>
    </LexicalEntry>
    <LexicalEntry id="oewn-happy-a">
      <Lemma writtenForm="happy" partOfSpeech="a"/>
      <Sense id="oewn-happy__1" synset="oewn-2-a">
        <SenseRelation relType="antonym" target="oewn-unhappy__1"/>
      </Sense>
      <Sense id="oewn-happy__2" synset="oewn-3-a"/>
    </LexicalEntry>
    <LexicalEntry id="oewn-felicitous-a">
      <Lemma writtenForm="felicitous" partOfSpeech="a"/>
      <Sense id="oewn-felicitous__1" synset="oewn-3-a"/>
    </LexicalEntry>
    <LexicalEntry id="oewn-unhappy-a">
      <Lemma writtenForm="unhappy" partOfSpeech="a"/>
      <Sense id="oewn-unhappy__1" synset="oewn-4-a"/>
    </LexicalEntry>
    <LexicalEntry id="oewn-run-v">
      <Lemma writtenForm="run" partOfSpeech="v"/>
      <Sense id="oewn-run__1" synset="oewn-5-v"/>
    </LexicalEntry>
    <LexicalEntry id="oewn-wolf-n">
      <Lemma writtenForm="wolf" partOfSpeech="n"/>
      <Sense id="oewn-wolf__1" synset="oewn-6-n"/>
    </LexicalEntry>
    <LexicalEntry id="oewn-serendipity-n">
      <Lemma writtenForm="serendipity" partOfSpeech="n"/>
      <Sense id="oewn-serendipity__1" synset="oewn-7-n"/>
    </LexicalEntry>
    <LexicalEntry id="oewn-receive-v">
      <Lemma writtenForm="receive" partOfSpeech="v"/>
      <Sense id="oewn-receive__1" synset="oewn-8-v"/>
    </LexicalEntry>
    <Synset id="oewn-1-n" members="oewn-cat-n" partOfSpeech="n">
      <Definition>feline mammal usually having thick soft fur</Definition>
      <Example>the cat sat on the mat</Example>
    </Synset>
    <Synset id="oewn-9-n" members="oewn-CAT-n" partOfSpeech="n">
      <Definition>a method of examining body organs by scanning them with X rays</Definition>
    </Synset>
    <Synset id="oewn-2-a" members="oewn-happy-a oewn-glad-a" partOfSpeech="a">
      <Definition>enjoying or showing or marked by joy or pleasure</Definition>
      <Example>a happy smile</Example>
    </Synset>
    <Synset id="oewn-3-a" members="oewn-felicitous-a oewn-happy-a" partOfSpeech="a">
      <Definition>marked by good fortune</Definition>
    </Synset>
    <Synset id="oewn-4-a" members="oewn-unhappy-a" partOfSpeech="a">
      <Definition>experiencing or marked by or causing sadness or sorrow or discontent</Definition>
    </Synset>
    <Synset id="oewn-5-v" members="oewn-run-v" partOfSpeech="v">
      <Definition>move fast by using one's feet</Definition>
    </Synset>
    <Synset id="oewn-6-n" members="oewn-wolf-n" partOfSpeech="n">
      <Definition>any of various predatory carnivorous canine mammals</Definition>
    </Synset>
    <Synset id="oewn-7-n" members="oewn-serendipity-n" partOfSpeech="n">
      <Definition>good luck in making unexpected and fortunate discoveries</Definition>
    </Synset>
    <Synset id="oewn-8-v" members="oewn-receive-v" partOfSpeech="v">
      <Definition>get something; come into possession of</Definition>
    </Synset>
  </Lexicon>
</LexicalResource>
"""
WORDS = "a\r\ncat\r\ncats\r\nnecessary\r\nrhythm\r\nirregardless\r\nreceive\r\nrelieve\r\n"


@pytest.fixture
def mini(tmp_path):
    xml = tmp_path / "wn.xml.gz"
    xml.write_bytes(gzip.compress(MINI_WORDNET.encode()))
    words = tmp_path / "words.txt"
    words.write_text(WORDS)
    data = tmp_path / "data"
    stats = build(xml, words, db_path(data), log=lambda *_: None)
    d = D.configure(data)
    yield d, stats
    d.close()
    D._dict = None


def test_build_counts_words_and_meanings(mini):
    d, stats = mini
    assert stats["meanings"] == 9 and stats["words"] >= 15
    assert d.info()["installed"] is True


def test_meaning_prefers_the_common_word_and_gives_an_example(mini):
    d, _ = mini
    r = d.lookup("cat")
    assert r["meanings"][0]["definition"].startswith("feline")  # not the "CAT scan" entry
    said = phrase("word_lookup", {"status": "ok", "result": r}, "en")
    assert said.startswith("Cat, a noun: feline mammal") and "For example: the cat sat on the mat." in said


def test_forms_of_a_word_find_their_base(mini):
    d, _ = mini
    assert d.base_form("running") == "run"
    assert d.base_form("wolves") == "wolf"
    said = D.word_phrase({"result": d.lookup("wolves")})
    assert said.startswith("Wolves is a form of wolf. Wolf, a noun:")


def test_synonyms_opposites_spelling_and_check(mini):
    d, _ = mini
    assert d.synonyms("happy") == ["glad", "felicitous"]
    assert d.antonyms("happy") == ["unhappy"]
    assert D.word_phrase({"result": d.lookup("happy", "antonyms")}) == "The opposite of happy is unhappy."
    assert D.word_phrase({"result": d.lookup("rhythm", "spell")}) == "Rhythm is spelled R, H, Y, T, H, M."
    assert D.word_phrase({"result": d.lookup("irregardless", "check")}) == "Yes, irregardless is an English word."
    no = D.word_phrase({"result": d.lookup("recieve", "check")})
    assert no.startswith("I couldn't find recieve") and "receive" in no


def test_a_misspelling_is_answered_with_the_closest_word(mini):
    d, _ = mini
    assert d.suggest("recieve")[0] == "receive"  # a word with a meaning before a list-only word
    said = D.word_phrase({"result": d.lookup("recieve", "spell")})
    assert said == "I couldn't find recieve. The closest word is receive, spelled R, E, C, E, I, V, E."


@pytest.mark.parametrize("text, mode, word", [
    ("what does serendipity mean", "meaning", "serendipity"),
    ("Hey Kocherla, what's the meaning of the word serendipity?", "meaning", "serendipity"),
    ("define cat", "meaning", "cat"),
    ("define a cat", "meaning", "cat"),
    ("serendipity meaning", "meaning", "serendipity"),
    ("serendipity ante enti", "meaning", "serendipity"),
    ("serendipity ka matlab kya hai", "meaning", "serendipity"),
    ("serendipity అంటే ఏమిటి", "meaning", "serendipity"),
    ("serendipity का मतलब क्या है", "meaning", "serendipity"),
    ("synonyms for happy", "synonyms", "happy"),
    ("another word for happy", "synonyms", "happy"),
    ("opposite of happy", "antonyms", "happy"),
    ("how do you spell rhythm", "spell", "rhythm"),
    ("spell necessary please", "spell", "necessary"),
    ("is irregardless a real word", "check", "irregardless"),
])
def test_spoken_dictionary_commands(mini, text, mode, word):
    it = route_rules(text, RouteContext())
    assert (it.kind, it.tool, it.args) == ("tool", "word_lookup", {"word": word, "mode": mode})


@pytest.mark.parametrize("text", [
    "what does it mean", "what is the meaning of life", "what does ROI mean",  # left to the local model
    "opposite of serendipity",  # no opposite in the dictionary: the local model may know one
    "what is python", "type define cat",
])
def test_not_dictionary_commands(mini, text):
    it = route_rules(text, RouteContext())
    assert it is None or it.tool != "word_lookup"


def test_without_the_dictionary_nothing_changes(tmp_path):
    D.configure(tmp_path)  # nothing installed here
    try:
        assert route_rules("what does serendipity mean", RouteContext()) is None
    finally:
        D._dict = None


def test_the_tool_is_registered_and_says_when_it_is_missing(tmp_path):
    reg = ToolRegistry(Store(tmp_path / "k.db"))
    D.register_dictionary_actions(reg, tmp_path)
    try:
        assert "word_lookup" in reg.tools and not reg.tools["word_lookup"].routable
        res = reg.request("word_lookup", {"word": "cat", "mode": "meaning"}, "voice")
        assert res["status"] == "error" and "download_dictionary.py" in res["error"]
    finally:
        D._dict = None

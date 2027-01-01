"""Learning English words: the word of the day, a spoken vocabulary quiz and a pronunciation coach. All of it works offline:
the meanings come from the installed dictionary (backend/dictionary), the answers are heard by the local speech recognition,
and what was asked and answered stays in the local database.

  words.py    which word is today's, and which words the quiz asks
  quiz.py     five questions, three words to choose from; wrong ones come back
  coach.py    "How do I say entrepreneur?": says it slowly, listens, tells what it heard
  intents.py  the spoken requests for them
"""
from __future__ import annotations

from .. import dictionary
from .coach import Coach
from .exercise import Exercise, Out
from .intents import learning_intent
from .quiz import Quiz
from .sounds import Sounds
from .words import WordBook, plain

__all__ = ["Exercise", "Learning", "Out", "learning_intent", "learning_phrase", "register_learning_actions"]


class Learning:
    def __init__(self, store, phonemes=None, lookup=dictionary.get) -> None:
        self.book = WordBook(store, lookup)
        self._lookup = lookup
        self.sounds = Sounds(phonemes)

    def start(self, kind: str, args: dict) -> Exercise:
        """A new "quiz", or the exercise for one word ("pronounce"). ToolError when the dictionary is missing."""
        return self._coach(args["word"]) if kind == "pronounce" else self._quiz()

    def _quiz(self) -> Quiz:
        if not (questions := self.book.questions() if self.book.ready() else []):
            raise _missing()
        return Quiz(questions, self.book, self.sounds)

    def _coach(self, word: str) -> Coach:
        d, note, meaning = self._lookup(), "", ""
        if d is not None:
            known = all(d.is_word(w) or d.base_form(w) for w in word.split()) or d.base_form(word)
            if not known:
                near = d.suggest(word)
                note = (f"I think you mean {near[0]}." if near else
                        "That word isn't in my dictionary, so this is only how I would say it.")
                word = near[0] if near else word
            entry = self.book.entry(word) or next(iter(d.meanings(word, 1)["meanings"]), None)
            if entry:
                meaning = entry.get("meaning") or plain(entry["definition"])
        return Coach(word, self.sounds, note, meaning)


def _missing():
    from ..tools.registry import ToolError

    return ToolError("The English dictionary isn't installed. Run: python scripts/download_dictionary.py", code="dictionary_missing")


def register_learning_actions(reg, store, phonemes=None) -> Learning:
    from ..tools.registry import Tool

    learning = Learning(store, phonemes)

    def word_of_day(another: bool = False) -> dict:
        word = learning.book.today(another) if learning.book.ready() else None
        if word is None:
            raise _missing()
        return {**{k: word[k] for k in ("word", "pos", "meaning", "example")}, "another": bool(another)}

    def word_progress() -> dict:
        return learning.book.progress()

    reg.register(Tool(
        "word_of_day", "Tell the English word of the day with its meaning, from the offline dictionary (another=true: a further new word)",
        {"another": {"type": "boolean"}}, word_of_day, category="info", routable=False))
    reg.register(Tool(
        "word_progress", "How many vocabulary quiz questions were answered right, and which words are coming back",
        {}, word_progress, category="productivity", routable=False))
    return learning


# -- spoken answers (English, like the dictionary's) ------------------------------------------------------

def learning_phrase(tool: str, res: dict) -> str:
    r = res.get("result") or {}
    if tool == "word_of_day":
        lead = f"Here's another word: {r['word']}" if r.get("another") else f"Today's word is {r['word']}"
        said = f"{lead}. It means: {r['meaning']}."
        return said + (f" For example: {r['example']}." if r.get("example") else "")
    if not r.get("asked"):
        return "You haven't taken a quiz yet. Say: quiz me."
    back = r["coming_back"]
    said = f"You have answered {r['correct']} of {r['asked']} question{'s' if r['asked'] > 1 else ''} right, about {r['words']} " \
           f"word{'s' if r['words'] > 1 else ''}."
    if back:
        names = back[:5] + ([f"{len(back) - 5} more"] if len(back) > 5 else [])
        said += f" Coming back: {names[0] if len(names) == 1 else ', '.join(names[:-1]) + ' and ' + names[-1]}."
    return said

"""The pronunciation coach: says an English word, then slowly, listens to the user say it, and tells which word it heard.

It checks one thing only: does speech recognition hear the right word? It cannot judge an accent, and says so when it gives up."""
from __future__ import annotations

import re
from collections.abc import Callable

from .exercise import AGAIN, STOP, Exercise, Out
from .sounds import Sounds

SLOW = 0.6  # of the usual speed
TRIES = 3
NEAR = 0.7
_MEANING = re.compile(r"^\W*what (?:does (?:it|that|this(?: word)?) mean|is (?:the|its) meaning(?: of (?:it|that|this word))?)\W*$", re.I)
_SKIP = re.compile(r"^\W*(?:no|skip(?: it)?|pass|next|(?:i )?(?:can'?t|cannot|give up)(?: (?:say|do) (?:it|that))?|it'?s (?:too )?(?:hard|difficult))\W*$", re.I)
_LEAD = re.compile(r"^(?:\W*\b(?:the word is|i said|it'?s|it is|is it|um+|uh+|okay|ok|like this|so)\b\W*)+", re.I)


class Coach(Exercise):
    """``note``: said first ("I think you mean entrepreneur."); ``meaning``: what the word means, if it is known."""

    def __init__(self, word: str, sounds: Sounds, note: str = "", meaning: str = "") -> None:
        self.word, self.sounds, self.note, self.meaning = word, sounds, note, meaning
        self.tries = self.quiet = 0

    def begin(self) -> Out:
        lead = self.note or "You say it like this."
        w = self._word()
        return Out(f"{lead}\n\n{self.word}\n\nListen, then say it.",
                   [(lead, 1.0), (w, 1.0), ("Slowly.", 1.0), (w, SLOW), ("Now you say it.", 1.0)], sir=not self.note)

    def _word(self) -> str:
        return f"{self.word[0].upper()}{self.word[1:]}."

    def _again(self, before: str, after: str) -> Out:
        return Out(f"{before}\n\n{self.word}\n\n{after}", [(before, 1.0), (self._word(), SLOW), (after, 1.0)])

    def wants(self, text: str) -> bool:
        return self._right(text)

    def _right(self, text: str) -> bool:
        said = _LEAD.sub("", text)
        low, word = (" ".join(re.findall(r"[a-z']+", x.lower())) for x in (said, self.word))
        return bool(re.search(rf"(?<![\w']){re.escape(word)}(?![\w'])", low)) or self.sounds.same(said, self.word)

    def answer(self, text: str, command: Callable[[], bool]) -> Out | None:
        if self._right(text):
            line = f"Well said. I heard {self.word}."
            return Out(line, [(line, 1.0)], over=True, sir=True)
        if STOP.match(text) or _SKIP.match(text):
            return Out("Okay.", [("Okay.", 1.0)], over=True, sir=True)
        if AGAIN.match(text):
            return self._again("Once more, slowly.", "Now you say it.")
        if _MEANING.match(text) and self.meaning:
            return self._again(f"It means: {self.meaning}.", "Now you say it.")
        like = self.sounds.alike(_LEAD.sub("", text), self.word)
        if like < NEAR and command():
            return None
        self.tries += 1
        self.quiet = 0
        heard = re.sub(r"\s+", " ", text).strip(" .!?,")
        if self.tries >= TRIES:
            line = (f"This time I heard “{heard}”. Let's leave it for now. I can only tell which word I hear, and a good accent may "
                    "still sound like another word to me.")
            return Out(line, [(line, 1.0)], over=True)
        return self._again(f"{'Almost. ' if like >= NEAR else ''}I heard “{heard}”. Listen again.", "Your turn.")

    def silence(self) -> Out:
        self.quiet += 1
        if self.quiet > 1:
            return Out("Okay, another time.", [("Okay, another time.", 1.0)], over=True, sir=True)
        return self._again("Take your time.", "Now you say it.")

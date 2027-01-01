"""The vocabulary quiz: a meaning, three words to choose from, five times. What was wrong comes back in the next one."""
from __future__ import annotations

import re
from collections.abc import Callable

from .exercise import AGAIN, STOP, Exercise, Out, one_of
from .sounds import Sounds
from .words import Question, WordBook

SKIP = re.compile(r"^\W*(?:(?:hmm+|um+|uh+|well|sorry|no)\W+)*(?:(?:i )?(?:really )?(?:don'?t|do not) know(?: (?:it|that|this(?: one)?))?|(?:i have )?no idea|"
                  r"skip(?: (?:it|this|that)(?: one)?)?|pass|next(?: (?:one|question|word))?|(?:i )?give up|(?:i'?m )?not sure|tell me(?: the answer)?|"
                  r"what(?:'s| is) the answer|(?:naaku )?teliyad[hu]*|(?:mujhe )?(?:nahi )?pata nahi[n]?|తెలియదు|पता नहीं|नहीं पता)\W*$", re.I)
_LEAD = r"(?:(?:i think|i say|i guess|maybe|it'?s|it is|is it|the answer is|my answer is|answer|option|number|the|word|no)\W+)*"
_TAIL = r"(?:\W+(?:one|option|word|please|answer))*"
NUMBERS = [re.compile(rf"^\W*{_LEAD}(?:{x})(?:\W+(?:{x}))*{_TAIL}\W*$", re.I) for x in (
    r"1|1st|one|won|first|okati|modatidi|ek|pehla|pahla|ఒకటి|మొదటిది|एक|पहला",
    r"2|2nd|two|too|to|second|middle|rendu|rendodi|do|doosra|dusra|రెండు|రెండోది|రెండవది|दो|दूसरा",
    r"3|3rd|three|tree|third|last|moodu|mudu|moododi|teen|teesra|tisra|మూడు|మూడోది|మూడవది|तीन|तीसरा")]
_FILLER = {"i", "think", "it's", "its", "it", "is", "the", "answer", "word", "maybe", "say", "um", "uh", "hmm", "my", "that's", "that",
           "would", "be", "a", "an", "probably", "so", "okay", "ok", "well", "guess", "sir", "please", "should", "must", "means"}
LIKE = 0.6  # how alike what was heard must be to one of the words ...
LEAD = 0.12  # ... and how much more than to the next one


class Quiz(Exercise):
    def __init__(self, questions: list[Question], book: WordBook, sounds: Sounds) -> None:
        self.questions, self.book, self.sounds = questions, book, sounds
        self.i = self.right = self.unclear = self.quiet = 0
        self.missed: list[str] = []

    @property
    def q(self) -> Question:
        return self.questions[self.i]

    @property
    def prompt(self) -> str:
        # as if the question had just been read out: that is what the hint is for speech recognition
        return f"{one_of(self.q.options)} First, second, third. Repeat. Skip. Stop."

    # -- what KOCHERLA says --------------------------------------------------------------------------
    def begin(self) -> Out:
        n = len(self.questions)
        return self._ask(f"{_COUNT.get(n, str(n))} question{'s' if n > 1 else ''}.", "Say the word, or first, second or third.", sir=True)

    def _ask(self, *before: str, sir: bool = False) -> Out:
        q, n = self.q, len(self.questions)
        shown = (f"{' '.join(before)}\n\n" if before else "") + (
            f"Question {self.i + 1} of {n}\nWhich word means “{q.meaning}”?\n\n" + "\n".join(f"{k}. {o}" for k, o in enumerate(q.options, 1)))
        number = f"Question {self.i + 1}. " if self.i else ""
        return Out(shown, [(x, 1.0) for x in (" ".join(before),) if x]
                   + [(f"{number}Which word means: {q.meaning}?", 1.0), (one_of(q.options), 0.9)], sir=sir)

    def _options(self, before: str) -> Out:
        q = self.q
        return Out(f"{before}\n\nWhich word means “{q.meaning}”?\n\n" + "\n".join(f"{k}. {o}" for k, o in enumerate(q.options, 1)),
                   [(before, 1.0), (one_of(q.options), 0.9)])

    def _next(self, verdict: str) -> Out:
        self.i += 1
        self.unclear = self.quiet = 0
        if self.i < len(self.questions):
            return self._ask(verdict)
        return self._end(verdict)

    def _end(self, *before: str, asked: int | None = None) -> Out:
        asked = self.i if asked is None else asked
        if not asked:
            return Out("Okay, no quiz now.", [("Okay, no quiz now.", 1.0)], over=True, sir=True)
        lines = [*before, f"You got {self.right} out of {asked}{'' if self.right < asked else ', all of them right'}."]
        if self.missed:
            back = self.missed if len(self.missed) < 3 else self.missed[:2] + [f"{len(self.missed) - 2} more"]
            lines.append(f"{' and '.join(back) if len(back) < 3 else ', '.join(back[:-1]) + ' and ' + back[-1]} will come back next time.".capitalize())
        line = " ".join(lines)
        return Out(line, [(line, 1.0)], over=True, sir=True)

    # -- what the user says ---------------------------------------------------------------------------
    def wants(self, text: str) -> bool:
        return self._said(text) is not None

    def _said(self, text: str) -> int | None:
        """One of the words, or its number, said clearly."""
        low = " ".join(re.findall(r"[\w']+", text.lower()))
        hits = [(m.start(), k) for k, o in enumerate(self.q.options) for m in re.finditer(rf"\b{re.escape(o)}\b", low)]
        if hits:
            if len({k for _, k in hits}) == len(self.q.options) and len(low.split()) <= len(hits) + 2:
                return None  # all three in a row: the question again, not an answer
            return max(hits)[1]  # "sincere, no, brittle": the last one counts
        return next((k for k, rx in enumerate(NUMBERS) if rx.match(text)), None)

    def _meant(self, text: str) -> int | None:
        """The word that sounds most like what was heard, if one clearly does."""
        rest = " ".join(w for w in re.findall(r"[a-z']+", text.lower()) if w not in _FILLER)
        if not rest or len(rest.split()) > 4:
            return None
        like = sorted(((self.sounds.alike(rest, o), k) for k, o in enumerate(self.q.options)), reverse=True)
        return like[0][1] if like[0][0] >= LIKE and like[0][0] - like[1][0] >= LEAD else None

    def answer(self, text: str, command: Callable[[], bool]) -> Out | None:
        k = self._said(text)
        if k is None:
            if STOP.match(text):
                return self._end()
            if AGAIN.match(text):
                self.unclear = 0
                return self._ask()
            if SKIP.match(text):
                self._note(False)
                return self._next(f"It's {self.q.word}.")
            if command():
                return None
            k = self._meant(text)
        if k is None:
            self.unclear += 1
            if self.unclear > 2:
                return self._end("I still can't make it out, so let's stop here.")
            return self._options("I didn't catch that.")
        right = self.q.options[k] == self.q.word
        self._note(right)
        return self._next("Right." if right else f"Not quite. It's {self.q.word}.")

    def _note(self, right: bool) -> None:
        self.book.answered(self.q.word, right)
        if right:
            self.right += 1
        else:
            self.missed.append(self.q.word)

    def silence(self) -> Out:
        self.quiet += 1
        if self.quiet > 1:
            return self._end(*(["Let's stop here."] if self.i else []))
        return self._options("Take your time.")


_COUNT = {1: "One", 2: "Two", 3: "Three", 4: "Four", 5: "Five"}

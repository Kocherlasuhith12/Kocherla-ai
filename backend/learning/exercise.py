"""What the vocabulary quiz (quiz.py) and the pronunciation coach (coach.py) share. The voice session asks them what to
say and hands them what was answered; they know nothing of microphones."""
from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field

# Speech recognition writes English while an exercise is on, so the Telugu and Hindi words stand here in Latin letters too
STOP = re.compile(r"^\W*(?:(?:ok(?:ay)?|no|please|now|let'?s|can we|i want to)\W+)*(?:stop|enough|that'?s (?:enough|all|it)|cancel|quit|exit|end|"
                  r"finish|(?:i'?m )?done|leave it|never\s?mind|no more|not now|aapu|aapey|aagu|chaalu|chalu|bas|ruko|band karo|"
                  r"ఆపు|ఆగు|చాలు|बस|रुको|बंद करो)"
                  r"(?:\W+(?:it|this|that|the|my|now|here|please|quiz|test|game|practi[cs]e|practi[cs]ing|for (?:now|today)|kocherla))*\W*$", re.I)
AGAIN = re.compile(r"^\W*(?:(?:can|could|would) you\W+|please\W+|sorry\W+)*(?:repeat|again|once more|one more time|pardon|sorry|what|"
                   r"(?:say|ask|read)(?:\s+(?:it|that|them|the (?:question|words?|options)))?\s+(?:again|once more|one more time|slowly|slower)|"
                   r"slowly|slower|(?:more\s+)?slow(?:ly)?|what (?:was|is) (?:it|that|the question)|what did you say|come again|"
                   r"(?:what are )?(?:the )?(?:options|choices|words)|i (?:didn'?t|did not|couldn'?t) (?:hear|catch|get)(?: (?:it|that|you))?|"
                   r"malli(?: cheppu)?|phir se(?: bolo)?|dobara|మళ్ళీ(?: చెప్పు)?|फिर से(?: बोलो)?|दोबारा)"
                   r"(?:\W+(?:please|it|that|the (?:question|words?)|kocherla))*\W*$", re.I)


@dataclass
class Out:
    """What to say next. ``said``: (sentence, how fast, 1.0 = the usual speed)."""
    shown: str
    said: list[tuple[str, float]] = field(default_factory=list)
    over: bool = False  # the exercise has ended
    sir: bool = False  # the first sentence may take the form of address


class Exercise:
    prompt: str | None = None  # a hint for speech recognition; None: no hint about the answer

    def begin(self) -> Out:
        raise NotImplementedError

    def wants(self, text: str) -> bool:
        """Certainly an answer, however short it was."""
        raise NotImplementedError

    def answer(self, text: str, command: Callable[[], bool]) -> Out | None:
        """None: not for the exercise, but a command of its own (``command`` tells)."""
        raise NotImplementedError

    def silence(self) -> Out:
        """Nobody has answered for a while."""
        raise NotImplementedError


def one_of(words: list[str]) -> str:
    """"Sincere, brittle, or ominous?\""""
    line = ", ".join(words[:-1]) + ", or " + words[-1] + "?"
    return line[0].upper() + line[1:]

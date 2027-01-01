"""The word of the day, and which words the quiz asks. Words: wordlist.py; meanings: the offline dictionary; what was
shown, asked and answered: the local database (english_words)."""
from __future__ import annotations

import hashlib
import random
import re
import time
from collections.abc import Callable
from dataclasses import dataclass

from .. import dictionary
from .wordlist import CLOSE, WORDS

AGAIN = 2  # a word answered wrong comes back until it has been right this many times
QUESTIONS = 5
RETURNING = 3  # of them, at most this many that were wrong before (more only when nothing else is left)
# Mixed once and for all: the order must not change when a word is added to the list
ORDER = sorted(WORDS, key=lambda w: hashlib.sha256(w.encode()).hexdigest())
_PLAIN = {"having", "being", "showing", "marked", "characterized", "someone", "something", "somebody", "especially", "their",
          "without", "which", "another", "other", "causing", "capable", "cause", "manner", "quality", "state", "feeling",
          "feelings", "person", "people", "things", "thing", "often", "using", "usually", "about", "extremely", "extreme",
          "things", "great", "given", "giving", "making", "power", "where", "whose", "particular"}


def plain(definition: str) -> str:
    """A dictionary meaning as one would say it: "(of ideas) make known" -> "make known", "use up (resources)" -> "use up resources"."""
    t = re.sub(r"^\s*\([^)]*\)\s*", "", definition)
    t = re.sub(r"\s*\(also[^)]*\)", "", t).replace("(", "").replace(")", "")
    return re.sub(r"\s+", " ", t).strip().rstrip(".") or definition


def _names(word: str, clause: str) -> bool:
    """Does this meaning give the word away? "whimsical": "determined by chance or whim"."""
    for w in re.findall(r"[a-z]+", clause.lower()):
        if w[:4] == word[:4] or len(w) > 5 and (w in word or word in w):
            return True
    return False


def question_meaning(word: str, meaning: str) -> str:
    """The meaning as the quiz asks it: short, and without the word itself; "" when nothing is left of it."""
    kept = [c.strip() for c in meaning.split(";") if c.strip() and not _names(word, c)]
    if not kept:
        return ""
    return "; ".join(kept[:2]) if len("; ".join(kept[:2])) <= 90 else kept[0] if len(kept[0]) <= 125 else ""


def _content(text: str) -> set[str]:
    return {w[:6] for w in re.findall(r"[a-z]{5,}", text.lower())} - {w[:6] for w in _PLAIN}


@dataclass
class Question:
    word: str
    meaning: str
    options: list[str]


class WordBook:
    def __init__(self, store, lookup: Callable[[], dictionary.Dictionary | None] = dictionary.get) -> None:
        self.store = store
        self._lookup = lookup

    def ready(self) -> bool:
        return self._lookup() is not None

    def entry(self, word: str) -> dict | None:
        """{"word", "pos", "meaning", "example", "same": other words for it}, or None when the dictionary lacks it."""
        d = self._lookup()
        got = d.meanings(word, 60) if d is not None else {"found": False}
        if not got["found"] or got["base"] != word:
            return None
        sense, all_ = WORDS.get(word, ""), got["meanings"]
        m = (next((x for x in all_ if x["definition"] == sense), None)
             or next((x for x in all_ if x["definition"].startswith(sense)), all_[0]))
        example = next((e for e in m.get("examples") or [m["example"]] if e and re.search(rf"\b{word[:-1]}", e, re.I)), "")
        return {"word": word, "pos": m["pos"], "meaning": plain(m["definition"]), "example": example.strip().rstrip("."),
                "same": [s.lower() for s in m["synonyms"]]}

    # -- the word of the day ------------------------------------------------------------------------
    def today(self, another: bool = False, now: float | None = None) -> dict | None:
        """Today's word, the same all day; ``another``: a new one right now."""
        now = time.time() if now is None else now
        rows = self.store.english_words()
        day = time.localtime(now)[:3]
        shown = [r for r in rows.values() if r["shown_at"] and time.localtime(r["shown_at"])[:3] == day]
        if shown and not another and (e := self.entry(min(shown, key=lambda r: r["shown_at"])["word"])):
            return e
        fresh = [w for w in ORDER if w not in rows]
        # all of them seen: begin again with the one shown longest ago
        seen = sorted((w for w in ORDER if w in rows), key=lambda w: rows[w]["shown_at"] or 0)
        for w in fresh + seen:
            if e := self.entry(w):
                self.store.english_word_shown(w, now)
                return e
        return None

    # -- the quiz -----------------------------------------------------------------------------------
    def questions(self, n: int = QUESTIONS, rng: random.Random | None = None) -> list[Question]:
        rng = rng or random.Random()
        rows = self.store.english_words()
        wrong = sorted((w for w, r in rows.items() if r["again"] > 0), key=lambda w: rows[w]["last_at"] or 0)
        shown = sorted((w for w, r in rows.items() if r["shown_at"] and not r["asked"]), key=lambda w: -rows[w]["shown_at"])
        new = [w for w in ORDER if w not in rows]
        rng.shuffle(new)
        known = sorted((w for w, r in rows.items() if r["asked"] and not r["again"]), key=lambda w: rows[w]["last_at"] or 0)
        out: list[Question] = []
        for w in wrong[:RETURNING] + shown[:2] + new + known + shown[2:] + wrong[RETURNING:]:
            if len(out) == n:
                break
            if (q := self._question(w, rng)) is not None:
                out.append(q)
        rng.shuffle(out)
        return out

    def _question(self, word: str, rng: random.Random) -> Question | None:
        e = self.entry(word)
        meaning = question_meaning(word, e["meaning"]) if e else ""
        if not meaning:
            return None
        others: list[str] = []
        for o in rng.sample(ORDER, len(ORDER)):
            if len(others) == 2:
                break
            if o != word and all(_apart(o, x) for x in [word, *others]) and self._clearly_wrong(o, e, meaning):
                others.append(o)
        if len(others) < 2:
            return None
        options = [word, *others]
        rng.shuffle(options)
        return Question(word, meaning, options)

    def _clearly_wrong(self, other: str, e: dict, meaning: str) -> bool:
        """The same kind of word, but nobody could defend it as the answer."""
        o = self.entry(other)
        if (o is None or o["pos"] != e["pos"] or other in CLOSE.get(e["word"], ()) or other in e["same"] or e["word"] in o["same"]
                or _names(other, meaning)):
            return False
        d = self._lookup()
        asked = _content(meaning) | {s[:6] for s in e["same"]}
        return not any(asked & (_content(m["definition"]) | {s.lower()[:6] for s in m["synonyms"]})
                       for m in d.meanings(other, 60)["meanings"])

    def answered(self, word: str, right: bool) -> None:
        self.store.english_word_answered(word, right, AGAIN)

    def progress(self) -> dict:
        rows = [r for r in self.store.english_words().values() if r["asked"]]
        back = sorted((r for r in rows if r["again"] > 0), key=lambda r: -(r["last_at"] or 0))
        return {"words": len(rows), "asked": sum(r["asked"] for r in rows), "correct": sum(r["correct"] for r in rows),
                "coming_back": [r["word"] for r in back]}


def _apart(a: str, b: str) -> bool:
    """Different enough to be told apart when spoken."""
    import difflib

    return a[:2] != b[:2] and difflib.SequenceMatcher(None, a, b, autojunk=False).ratio() < 0.5

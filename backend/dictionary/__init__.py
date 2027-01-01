"""The offline English dictionary: meanings, synonyms, opposites, spelling, and "is X a word?".

The data (Open English WordNet 2024 and a 370,000-word English list, about 450,000 words in all) is
downloaded once by ``python scripts/download_dictionary.py`` and read from one SQLite file
(backend/dictionary/build.py). Until it is installed, none of these commands match, and such questions go
to the local model as before.

Spoken commands (English, romanised Telugu/Hindi, and an English word inside a Telugu/Hindi sentence):
  "what does serendipity mean", "define resilience", "meaning of ubiquitous", "serendipity meaning"
  "synonyms for happy", "another word for big", "opposite of ancient"
  "spell necessary", "how do you spell rhythm", "is irregardless a word"
  "serendipity ante enti", "resilience ka matlab kya hai", "serendipity అంటే ఏమిటి", "resilience का मतलब क्या है"

A meaning, synonym or opposite the dictionary does not have (an acronym, slang, a name) is left to the local
model, which may know it. Answers are spoken in English, because the meanings are English text.
"""
from __future__ import annotations

import difflib
import re
import sqlite3
import string
import threading
from pathlib import Path

from .build import POS, db_path

__all__ = ["Dictionary", "configure", "get", "word_intent", "word_phrase", "register_dictionary_actions"]

MODES = ("meaning", "synonyms", "antonyms", "spell", "check")
MEANINGS_SPOKEN = 2  # a voice answer reads the two most common meanings; the chat shows up to five
MEANINGS_SHOWN = 5


class Dictionary:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self._con: sqlite3.Connection | None = None
        self._lock = threading.Lock()

    def available(self) -> bool:
        return self.path.is_file()

    def _db(self) -> sqlite3.Connection:
        if self._con is None:
            self._con = sqlite3.connect(f"file:{self.path.as_posix()}?mode=ro", uri=True, check_same_thread=False)
        return self._con

    def _q(self, sql: str, args=()) -> list[tuple]:
        with self._lock:
            return self._db().execute(sql, args).fetchall()

    def close(self) -> None:
        if self._con is not None:
            self._con.close()
            self._con = None

    def info(self) -> dict:
        if not self.available():
            return {"installed": False, "path": str(self.path)}
        return {"installed": True, "path": str(self.path), **dict(self._q("SELECT key, value FROM meta"))}

    # -- words -------------------------------------------------------------------------------------
    def is_word(self, word: str) -> bool:
        w = _key(word)
        return bool(w) and bool(self._q("SELECT 1 FROM words WHERE word=?", (w,)) or self._has_senses(w))

    def _has_senses(self, key: str) -> bool:
        return bool(self._q("SELECT 1 FROM senses WHERE word=? LIMIT 1", (key,)))

    def base_form(self, word: str) -> str | None:
        """The dictionary entry for a word as written, or its base form ("running" -> "run", "wolves" -> "wolf")."""
        w = _key(word)
        if not w:
            return None
        if self._has_senses(w):
            return w
        for cand in _base_candidates(w):
            if self._has_senses(cand):
                return cand
        return None

    def meanings(self, word: str, limit: int = MEANINGS_SHOWN) -> dict:
        base = self.base_form(word)
        if base is None:
            return {"word": _key(word), "found": False, "meanings": []}
        rows = self._q("SELECT s.lemma, s.pos, y.definition, y.examples, y.members FROM senses s "
                       "JOIN synsets y ON y.id = s.synset WHERE s.word=? "
                       "ORDER BY s.lemma = s.word DESC, s.rank, s.rowid", (base,))
        out, seen = [], set()
        for lemma, pos, definition, examples, members in rows:
            if not definition or definition in seen:
                continue
            seen.add(definition)
            ex = [x for x in (examples or "").split("\n") if x]
            syn = [m for m in (members or "").split("|") if m and _key(m) != base]
            out.append({"lemma": lemma, "pos": POS.get(pos, pos), "definition": definition, "example": ex[0] if ex else "",
                        "examples": ex, "synonyms": syn})
        # the part of speech with the most meanings first ("big": adjective before adverb); WordNet's
        # order (most common first) within each
        count: dict[str, int] = {}
        for m in out:
            count[m["pos"]] = count.get(m["pos"], 0) + 1
        out.sort(key=lambda m: -count[m["pos"]])
        return {"word": _key(word), "base": base, "found": bool(out), "meanings": out[:limit]}

    def synonyms(self, word: str, limit: int = 10) -> list[str]:
        base = self.base_form(word)
        if base is None:
            return []
        rows = self._q("SELECT s.pos, y.members FROM senses s JOIN synsets y ON y.id = s.synset WHERE s.word=? "
                       "ORDER BY s.lemma = s.word DESC, s.rank, s.rowid", (base,))
        count: dict[str, int] = {}
        for pos, _ in rows:
            count[POS.get(pos, pos)] = count.get(POS.get(pos, pos), 0) + 1
        rows.sort(key=lambda r: -count[POS.get(r[0], r[0])])  # stable: WordNet's order within each
        out: list[str] = []
        for _, members in rows:
            for m in (members or "").split("|"):
                if m and _key(m) != base and m.lower() not in (o.lower() for o in out):
                    out.append(m)
        return out[:limit]

    def antonyms(self, word: str, limit: int = 6) -> list[str]:
        base = self.base_form(word)
        if base is None:
            return []
        rows = self._q("SELECT a.antonym FROM senses s JOIN antonym_words a ON a.sense = s.sense WHERE s.word=? "
                       "ORDER BY s.lemma = s.word DESC, s.rank, s.rowid", (base,))
        return list(dict.fromkeys(r[0] for r in rows))[:limit]

    def suggest(self, word: str, limit: int = 3) -> list[str]:
        """Words spelled like this one: one letter off first, then similar words with the same start."""
        w = _key(word)
        if not w or " " in w:
            return []
        cands = sorted(_edits1(w) - {w})
        found: set[str] = set()
        for i in range(0, len(cands), 400):
            chunk = cands[i:i + 400]
            found.update(r[0] for r in self._q(
                f"SELECT word FROM words WHERE word IN ({','.join('?' * len(chunk))})", chunk))
        if not found and len(w) > 2:
            lo, hi = w[:2], w[:1] + chr(ord(w[1]) + 1)
            pool = [r[0] for r in self._q("SELECT word FROM words WHERE word >= ? AND word < ? AND "
                                          "length(word) BETWEEN ? AND ?", (lo, hi, len(w) - 2, len(w) + 2))]
            found = set(difflib.get_close_matches(w, pool, n=limit * 3, cutoff=0.75))
        # words with a meaning (common words) before rare list-only words, then the closest spelling
        ranked = sorted(found, key=lambda c: (not self._has_senses(c),
                                               -difflib.SequenceMatcher(None, w, c).ratio(), c))
        return ranked[:limit]

    # -- one call for the voice tool ----------------------------------------------------------------
    def lookup(self, word: str, mode: str = "meaning") -> dict:
        w = _key(word)
        if mode == "spell":
            return {"mode": mode, "word": w, "letters": [c.upper() for c in w if c.isalpha()],
                    "is_word": self.is_word(w), "suggestions": [] if self.is_word(w) else self.suggest(w)}
        if mode == "check":
            ok = self.is_word(w)
            return {"mode": mode, "word": w, "is_word": ok, "suggestions": [] if ok else self.suggest(w)}
        if mode == "synonyms":
            syn = self.synonyms(w)
            return {"mode": mode, "word": w, "words": syn, "found": bool(syn),
                    "suggestions": [] if syn or self.is_word(w) else self.suggest(w)}
        if mode == "antonyms":
            ant = self.antonyms(w)
            return {"mode": mode, "word": w, "words": ant, "found": bool(ant),
                    "suggestions": [] if ant or self.is_word(w) else self.suggest(w)}
        res = self.meanings(w)
        res["mode"] = "meaning"
        res["suggestions"] = [] if res["found"] else self.suggest(w)
        return res


def _key(word: str) -> str:
    return " ".join(str(word).replace("_", " ").strip(" \t\n\"'“”‘’.,!?").split()).lower()


_NOUN = [("ses", "s"), ("xes", "x"), ("zes", "z"), ("ches", "ch"), ("shes", "sh"), ("men", "man"), ("ies", "y"),
         ("ves", "f"), ("ves", "fe"), ("s", "")]
_VERB = [("ies", "y"), ("es", "e"), ("es", ""), ("ed", "e"), ("ed", ""), ("ing", "e"), ("ing", ""), ("s", "")]
_ADJ = [("iest", "y"), ("ier", "y"), ("est", "e"), ("est", ""), ("er", "e"), ("er", "")]


def _base_candidates(w: str) -> list[str]:
    out: list[str] = []
    for suf, rep in _NOUN + _VERB + _ADJ:
        if w.endswith(suf) and len(w) > len(suf) + 1:
            stem = w[: -len(suf)] + rep
            out.append(stem)
            # "running" -> "runn" -> "run", "bigger" -> "bigg" -> "big"
            if not rep and len(stem) > 2 and stem[-1] == stem[-2] and stem[-1] not in "aeiouls":
                out.append(stem[:-1])
    return list(dict.fromkeys(out))


def _edits1(w: str) -> set[str]:
    letters = string.ascii_lowercase
    splits = [(w[:i], w[i:]) for i in range(len(w) + 1)]
    return ({a + b[1:] for a, b in splits if b}
            | {a + b[1] + b[0] + b[2:] for a, b in splits if len(b) > 1}
            | {a + c + b[1:] for a, b in splits if b for c in letters}
            | {a + c + b for a, b in splits for c in letters})


# -- the shared instance --------------------------------------------------------------------------

_dict: Dictionary | None = None


def configure(data_dir: Path) -> Dictionary:
    global _dict
    if _dict is not None:
        _dict.close()
    _dict = Dictionary(db_path(data_dir))
    return _dict


def get() -> Dictionary | None:
    return _dict if _dict is not None and _dict.available() else None


# -- voice commands --------------------------------------------------------------------------------

_W = r"(?P<w>[a-z][a-z'\-]*(?:\s+[a-z][a-z'\-]*){0,2})"
_THE_WORD = r"(?:the\s+)?(?:word\s+|term\s+)?"
_ASK = r"(?:(?:can|could)\s+you\s+)?(?:please\s+)?(?:(?:tell|give)\s+me\s+)?"
_PATTERNS: list[tuple[str, re.Pattern]] = [(mode, re.compile(p, re.I)) for mode, p in [
    ("meaning", rf"^{_ASK}(?:what(?:'s|\s+is)\s+)?(?:the\s+)?(?:meaning|definition|dictionary meaning)\s+(?:of|for)\s+"
                rf"{_THE_WORD}{_W}$"),
    ("meaning", rf"^what\s+(?:does|do)\s+{_THE_WORD}{_W}\s+mean$"),
    ("meaning", rf"^{_ASK}(?:define|explain the word|look up(?: the word)?)\s+{_THE_WORD}{_W}$"),
    ("meaning", rf"^{_THE_WORD}{_W}\s+(?:meaning|definition)(?:\s+(?:please|cheppu|cheppandi|batao|bataiye))?$"),
    ("meaning", rf"^{_W}\s+(?:ante|antey|anty|ante\s+enti\s+ante)\s+(?:enti|emiti|yenti|ento|entidi|artham\s+enti)$"),
    ("meaning", rf"^{_W}\s+(?:ki\s+)?(?:meaning|artham|ardham)\s+(?:enti|emiti|yenti|cheppu|cheppandi)$"),
    ("meaning", rf"^{_W}\s+(?:ka|ki)\s+(?:matlab|arth|meaning)\s+(?:kya\s+(?:hai|hota\s+hai)|batao|bataiye|bolo)$"),
    ("meaning", rf"^{_W}\s*(?:అంటే|అర్థం|అర్ధం|మీనింగ్)\s*(?:ఏమిటి|ఏంటి|ఎంటి|చెప్పు|చెప్పండి)$"),
    ("meaning", rf"^{_W}\s*(?:का|की)\s*(?:मतलब|अर्थ|मीनिंग)\s*(?:क्या\s*है|क्या\s*होता\s*है|बताओ|बताइए|बताइये)$"),
    ("synonyms", rf"^{_ASK}(?:what\s+(?:is|are)\s+)?(?:(?:a|an|some|the)\s+)?(?:synonyms?|other\s+words?|another\s+word|"
                 rf"similar\s+words?|words?\s+(?:similar\s+to|like))\s+(?:of|for|to)?\s*{_THE_WORD}{_W}$"),
    ("synonyms", rf"^{_W}\s+(?:synonyms?)(?:\s+(?:please|cheppu|batao))?$"),
    ("antonyms", rf"^{_ASK}(?:what\s+(?:is|are)\s+)?(?:the\s+)?(?:opposites?|antonyms?|opposite\s+words?)\s+(?:of|for|to)\s+"
                 rf"{_THE_WORD}{_W}$"),
    ("antonyms", rf"^{_W}\s+(?:opposite|antonym)(?:\s+(?:word|enti|kya\s+hai|cheppu|batao))?$"),
    ("spell", rf"^{_ASK}(?:how\s+(?:do|would|should)\s+(?:you|i|we)\s+spell|how\s+(?:to|is)\s+spell|spell|"
              rf"(?:what\s+is\s+)?the\s+spelling\s+(?:of|for)|spelling\s+of)\s+{_THE_WORD}{_W}"
              rf"(?:\s+(?:spelled|spelt))?$"),
    ("spell", rf"^{_THE_WORD}{_W}\s+(?:ki\s+|ka\s+)?spelling(?:\s+(?:enti|cheppu|cheppandi|kya\s+hai|batao))?$"),
    ("check", rf"^(?:is|are)\s+{_THE_WORD}{_W}\s+(?:a|an)\s+(?:real\s+|proper\s+|valid\s+|english\s+|actual\s+)*word$"),
    ("check", rf"^is\s+there\s+(?:a|an)\s+(?:english\s+)?word\s+(?:called\s+)?{_W}$"),
]]
_LEAD = re.compile(r"^(?:(?:hey|hi|ok|okay|o\s*k)\s+)?(?:kocherla|కొచ్చెర్ల|कोचेर्ला)\s*[,!]?\s*", re.I)
_TAIL = re.compile(r"[\s,]+(?:please|plz|kocherla)$", re.I)
# "what does it mean", "meaning of life", "define yourself": not dictionary questions
_NOT_WORDS = {"it", "that", "this", "these", "those", "he", "she", "they", "you", "your", "yourself", "i", "me",
              "we", "us", "him", "her", "them", "life", "my name", "your name", "the same"}


def parse_word_command(text: str) -> tuple[str, str] | None:
    """(mode, word) for a dictionary command, whether or not the dictionary is installed."""
    t = _LEAD.sub("", text.strip()).strip().rstrip("?.!।").strip()
    t = _TAIL.sub("", t).strip()
    t = re.sub(r"[\"“”‘’]|(?<![a-z])'|'(?![a-z])", "", t, flags=re.I)
    for mode, pat in _PATTERNS:
        if m := pat.match(t):
            w = re.sub(r"^(?:a|an|the)\s+", "", _key(m.group("w")))  # "define a cat": the word is "cat"
            return (mode, w) if w and w not in _NOT_WORDS else None
    return None


def word_intent(text: str):
    """An Intent for the "word_lookup" tool, or None (not a dictionary command, or nothing to find)."""
    from ..voice.intents import Intent

    if (cmd := parse_word_command(text)) is None:
        return None
    d = get()
    if d is None:
        return None  # not installed: the local model answers as before
    mode, w = cmd
    try:
        # a meaning, synonym or opposite the dictionary lacks ("what does ROI mean") is for the local model
        if mode == "meaning" and d.base_form(w) is None and (d.is_word(w) or not d.suggest(w)):
            return None
        if mode in ("synonyms", "antonyms") and not (d.synonyms(w) if mode == "synonyms" else d.antonyms(w)):
            return None
    except sqlite3.Error:
        return None
    return Intent("tool", "word_lookup", {"word": w, "mode": mode})


# -- spoken answers (English: the meanings are English text) ------------------------------------------

def _article(pos: str) -> str:
    return "an" if pos[:1] in "aeiou" else "a"


def _join(words: list[str]) -> str:
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def _did_you_mean(r: dict) -> str:
    s = r.get("suggestions") or []
    return f" Did you mean {_join(s[:3]).replace(' and ', ' or ')}?" if s else ""


def word_phrase(res: dict, lang: str = "en") -> str:
    """The spoken reply for a word_lookup result (always English)."""
    r = res.get("result") or {}
    w, mode = r.get("word", ""), r.get("mode", "meaning")
    if mode == "spell":
        letters = ", ".join(r.get("letters") or [])
        if r.get("is_word"):
            return f"{w.capitalize()} is spelled {letters}."
        if s := r.get("suggestions"):
            # the word heard is not in the dictionary: spell the closest real word
            return f"I couldn't find {w}. The closest word is {s[0]}, spelled " \
                   f"{', '.join(c.upper() for c in s[0] if c.isalpha())}."
        return f"I couldn't find {w} in the dictionary. As I heard it, it is spelled {letters}."
    if mode == "check":
        if r.get("is_word"):
            return f"Yes, {w} is an English word."
        return f"I couldn't find {w} in the English dictionary." + _did_you_mean(r)
    if mode in ("synonyms", "antonyms"):
        words = r.get("words") or []
        if not words:
            return f"I couldn't find {'other words for' if mode == 'synonyms' else 'an opposite of'} {w}." \
                + _did_you_mean(r)
        if mode == "synonyms":
            return f"Other words for {w}: {_join(words[:8])}."
        return f"The opposite of {w} is {_join(words[:3]).replace(' and ', ' or ')}."
    ms = r.get("meanings") or []
    if not ms:
        return f"I couldn't find {w} in the dictionary." + _did_you_mean(r)
    base = r.get("base") or w
    lead = f"{w.capitalize()} is a form of {base}. " if base != w else ""
    first = ms[0]
    name = first["lemma"] if first["lemma"] != first["lemma"].lower() else base.capitalize()  # "ROI", "Paris"
    out = f"{lead}{name}, {_article(first['pos'])} {first['pos']}: {first['definition']}."
    if first.get("example"):
        out += f" For example: {first['example']}."
    for m in ms[1:MEANINGS_SPOKEN]:
        same = m["pos"] == first["pos"]
        out += f" It can also mean: {m['definition']}." if same else \
            f" As {_article(m['pos'])} {m['pos']}, it means: {m['definition']}."
    return out


# -- the tool ------------------------------------------------------------------------------------------

def register_dictionary_actions(reg, data_dir: Path) -> Dictionary:
    from ..tools.registry import Tool, ToolError

    d = configure(data_dir)

    def word_lookup(word: str, mode: str = "meaning") -> dict:
        if not d.available():
            raise ToolError("The English dictionary isn't installed. Run: python scripts/download_dictionary.py",
                            code="dictionary_missing")
        if mode not in MODES:
            raise ToolError(f"mode must be one of {', '.join(MODES)}")
        return d.lookup(word, mode)

    reg.register(Tool(
        "word_lookup", "Look up an English word in the offline dictionary (Open English WordNet): its meaning, "
        "synonyms, opposite (antonyms), spelling, or whether it is an English word (check)",
        {"word": {"type": "string", "maxLength": 60},
         "mode": {"type": "string", "enum": list(MODES)}}, word_lookup, category="info", routable=False))
    return d

"""Wake-phrase matching: "Hey Kocherla" or "Kocherla", said as a call.

Short VAD-gated utterances are transcribed by a small Whisper model biased with
the wake phrase (backend/voice/session.py), then matched here.

Rules (the owner's: "it should only wake when we call hey kocherla or kocherla"):

* The name must open what was said: "Kocherla, ..." or a greeting first,
  "Hey / Hi / Okay / Hello Kocherla, ...". A filler ("um", "oh") may come first.
  The name in the middle of a sentence ("I told Kocherla") is not a call.
* The name is compared by how it sounds, not by spelling. Whisper writes the
  unusual name many ways ("Kochela", "Kosherla", "Kucherla", "Coach Ella"), and
  all of them keep the consonant pattern k-ch-(r)-l. Look-alike words do not:
  "Karla" and "Kerala" are k-r-l, "Kochi" is k-ch, "cholera" is ch-l-r, "Kamala"
  is k-m-l. A word must have that pattern AND be close overall.
* Telugu and Hindi spellings (కొచ్చెర్ల, कोचेर्ला) count in the same places.

``near_miss`` says when a second, more careful transcription is worth it: the
opening words sound partly like the name but did not match.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher

GREETINGS = {"hey", "hi", "hai", "hay", "he", "hei", "heya", "hello", "hallo", "ok", "okay", "a", "ay", "e", "yo"}
FILLERS = {"um", "uh", "oh", "ah", "so", "and", "hmm", "mm"}
NATIVE_NAME = re.compile(r"(కొచ్చెర్ల|కోచెర్ల|కొచెర్ల|కోచర్ల|కొచ్చర్ల|कोचेर्ला|कोचर्ला|कोचरला|कोचेरला|कोचेर्ल)")
NATIVE_GREETING = re.compile(r"^(హే|హాయ్|హలో|ఏయ్|हे|हाय|हैलो|अरे)$")

# The hint for the speech model. With "Hey Kocherla." alone it at times took the call as already written and left it
# out: "Hey Kocherla, open notepad" -> "Open notepad." Measured 2027-01-01 with the base model and 10 artificial voices
# (English, Telugu, Hindi): this one heard 45 of 50 calls instead of 37, and both woke wrongly on the same 6 of 98
# other sentences and noises (look-alikes such as "Hey Kochi").
WAKE_PROMPT = "Talking to Kocherla, the assistant. Hey Kocherla, hello."
NAME = "kocherla"
# k-ch-r-l; Whisper often loses the r ("kochela"), hears a d ("koch della") or swaps r and l
# ("kochler"). A cut-off "kocher" is NOT accepted: Whisper also writes "hey Kochi" that way.
NAME_SHAPE = re.compile(r"^[kg]C(?:[rdt]?l|lr)$")
MIN_CLOSENESS = 0.6  # overall similarity of the sound, once the pattern fits


@dataclass
class WakeMatch:
    matched: bool
    score: float
    remainder: str  # words spoken after the wake phrase (a command), may be empty
    heard: str
    near_miss: bool = False


def _words(text: str) -> list[str]:
    text = unicodedata.normalize("NFKC", text).lower()
    return re.findall(r"[a-z']+|[\u0900-\u097F\u0C00-\u0C7F]+", text)


def sound(word: str) -> str:
    """A rough sound spelling: ch/tch/sh -> C, c/q -> k, doubled letters once."""
    w = re.sub(r"[^a-z]", "", word.lower())
    w = re.sub(r"t?ch|sh|zh", "C", w)
    w = re.sub(r"ck|q", "k", w)
    w = re.sub(r"c(?=[eiy])", "s", w)
    w = w.replace("c", "k")
    w = re.sub(r"([a-zC])\1+", r"\1", w)
    return w


def shape(word: str) -> str:
    """The consonants of the sound spelling, h and y left out ("kocherla" -> "kCrl")."""
    return re.sub(r"[aeiouhyw]", "", sound(word))


NAME_SOUND = sound(NAME)


def name_score(word: str) -> float:
    """How much a written word sounds like "Kocherla" (0..1); 0 unless the k-ch-r-l pattern fits."""
    if not NAME_SHAPE.match(shape(word)):
        return 0.0
    return round(SequenceMatcher(None, sound(word), NAME_SOUND).ratio(), 3)


def _strip_greeting_prefix(word: str) -> str:
    """Whisper sometimes writes "heykocherla" as one word."""
    for g in ("hey", "hi", "hai", "okay", "ok", "hello"):
        if word.startswith(g) and len(word) > len(g) + 3:
            return word[len(g):]
    return word


def _openings(words: list[str]) -> list[tuple[int, int]]:
    """(first, last) word positions where a call's name may stand: the first word, or the
    word after a greeting; after one optional filler. Two words may be the name together
    ("coach ella")."""
    i = 0
    if words and words[0] in FILLERS:
        i = 1
    spots = [i]
    if i < len(words) and (words[i] in GREETINGS or NATIVE_GREETING.match(words[i])):
        spots.append(i + 1)
    out = []
    for s in spots:
        if s < len(words):
            out.append((s, s))
            if s + 1 < len(words):
                out.append((s, s + 1))
    return out


def match_wake(text: str, threshold: float = MIN_CLOSENESS) -> WakeMatch:
    raw = text.split()
    words = _words(text)
    if not words:
        return WakeMatch(False, 0.0, "", text)
    best, best_end, partial = 0.0, -1, 0.0
    for first, last in _openings(words):
        cand = "".join(words[first:last + 1])
        if NATIVE_NAME.search(cand) and last == first:
            best, best_end = 1.0, last
            break
        if first == last:
            cand = _strip_greeting_prefix(cand)
        sc = name_score(cand)
        # A lone first word must be the name itself, closely ("Kocherla, play music").
        if sc > best:
            best, best_end = sc, last
        sh = shape(cand)
        if sh[:1] in ("k", "g") or "C" in sh:  # starts like the name, or has its "ch"
            partial = max(partial, SequenceMatcher(None, sound(cand), NAME_SOUND).ratio())
    if best >= threshold:
        remainder = _remainder(raw, words, best_end)
        return WakeMatch(True, best, remainder, text)
    return WakeMatch(False, best, "", text, near_miss=partial >= 0.55)


def drop_name(text: str, after: str) -> str:
    """A sentence that is known to open with the name, without it, when a second model spelled the name beyond
    recognition: "Hey, Kachua, how are you?". ``after``: what the first model heard after the name ("how are you")."""
    first = _words(after)[:1]
    raw = text.split()
    for i, tok in enumerate(raw[:5] if first else []):
        if _words(tok)[:1] == first:
            return " ".join(raw[i:])
    return text


def _remainder(raw: list[str], words: list[str], end: int) -> str:
    """The raw words after the matched name (punctuation kept as spoken text)."""
    # Count normalised words through the raw tokens to find where the name ends.
    seen = 0
    for i, tok in enumerate(raw):
        seen += len(_words(tok))
        if seen > end:
            return " ".join(raw[i + 1:]).strip(" ,.!?")
    return ""

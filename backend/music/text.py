"""Text helpers for finding songs: script-to-Latin transliteration and a loose spelling key.

Song names reach KOCHERLA in three ways: as tags in Telugu or Devanagari script, as tags in
romanised Latin letters ("Naatu Naatu"), and as speech recognised in either form. To match
them, both the index and the query are reduced to the same *loose key*:

1. Telugu and Devanagari letters are transliterated to Latin (a rough, rule-based scheme; it
   is not a standard romanisation, only a matching aid).
2. Spelling variants that people use interchangeably are folded: long vowels (aa/a, ee/i,
   oo/u), aspirates (th/t, dh/d, bh/b, kh/k ...), doubled letters, a trailing "a".

So "నాటు నాటు", "Naatu Naatu" and "natu natu" all have the key "natu natu".
"""
from __future__ import annotations

import re
import unicodedata

# Offsets inside the Telugu (U+0C00) and Devanagari (U+0900) blocks. The Indic blocks share one
# layout (from ISCII), so one table serves both scripts.
_CONS = {
    0x15: "k", 0x16: "kh", 0x17: "g", 0x18: "gh", 0x19: "ng", 0x1A: "ch", 0x1B: "chh", 0x1C: "j", 0x1D: "jh",
    0x1E: "ny", 0x1F: "t", 0x20: "th", 0x21: "d", 0x22: "dh", 0x23: "n", 0x24: "t", 0x25: "th", 0x26: "d",
    0x27: "dh", 0x28: "n", 0x29: "n", 0x2A: "p", 0x2B: "ph", 0x2C: "b", 0x2D: "bh", 0x2E: "m", 0x2F: "y",
    0x30: "r", 0x31: "r", 0x32: "l", 0x33: "l", 0x34: "zh", 0x35: "v", 0x36: "sh", 0x37: "sh", 0x38: "s",
    0x39: "h",
    # Devanagari nukta letters (क़ ख़ ग़ ज़ ड़ ढ़ फ़ य़)
    0x58: "q", 0x59: "kh", 0x5A: "gh", 0x5B: "z", 0x5C: "r", 0x5D: "rh", 0x5E: "f", 0x5F: "y",
}
_VOWELS = {0x05: "a", 0x06: "aa", 0x07: "i", 0x08: "ii", 0x09: "u", 0x0A: "uu", 0x0B: "ru", 0x0C: "lu",
           0x0E: "e", 0x0F: "e", 0x10: "ai", 0x12: "o", 0x13: "o", 0x14: "au", 0x60: "ru", 0x61: "lu"}
_SIGNS = {0x3E: "aa", 0x3F: "i", 0x40: "ii", 0x41: "u", 0x42: "uu", 0x43: "ru", 0x44: "ru", 0x46: "e",
          0x47: "e", 0x48: "ai", 0x4A: "o", 0x4B: "o", 0x4C: "au", 0x62: "lu", 0x63: "lu"}
_MARKS = {0x01: "n", 0x02: "m", 0x03: "h"}  # candrabindu, anusvara, visarga
_VIRAMA = 0x4D
_BLOCKS = ((0x0C00, "te"), (0x0900, "hi"))


def _block(ch: str) -> tuple[int, str] | None:
    o = ord(ch)
    for base, lang in _BLOCKS:
        if base <= o < base + 0x80:
            return o - base, lang
    return None


def to_latin(text: str) -> str:
    """Rough Latin spelling of Telugu/Devanagari text; other characters pass through."""
    out: list[str] = []
    pending_a = False  # a consonant was written and its inherent "a" is not yet decided
    hindi_word = False

    def flush(final: bool = False) -> None:
        nonlocal pending_a
        if pending_a and not (final and hindi_word):  # Hindi drops a word-final "a": दिल -> dil
            out.append("a")
        pending_a = False

    for ch in text:
        b = _block(ch)
        if b is None:
            flush(final=True)
            hindi_word = False
            out.append(ch)
            continue
        off, lang = b
        hindi_word = lang == "hi"
        if off in _CONS:
            flush()
            out.append(_CONS[off])
            pending_a = True
        elif off in _SIGNS:
            pending_a = False
            out.append(_SIGNS[off])
        elif off == _VIRAMA:
            pending_a = False
        elif off in _VOWELS:
            flush()
            out.append(_VOWELS[off])
        elif off in _MARKS:
            flush()
            out.append(_MARKS[off])
        elif off == 0x3C:  # nukta: ignore
            continue
        elif 0x66 <= off <= 0x6F:  # digits
            flush()
            out.append(str(off - 0x66))
        else:
            flush()
    flush(final=True)
    return "".join(out)


_FOLD = (("chh", "c"), ("ch", "c"), ("sh", "s"), ("th", "t"), ("dh", "d"), ("bh", "b"), ("ph", "f"),
         ("kh", "k"), ("gh", "g"), ("jh", "j"), ("zh", "l"), ("aa", "a"), ("ee", "i"), ("ii", "i"),
         ("oo", "u"), ("uu", "u"), ("w", "v"), ("z", "j"), ("q", "k"), ("x", "ks"), ("y", "i"))


def plain(text: str) -> str:
    """Lower case, accents removed, punctuation turned into spaces (scripts are kept)."""
    t = unicodedata.normalize("NFKD", text or "")
    t = "".join(c for c in t if not unicodedata.combining(c) or _block(c))
    # \w does not cover Indic vowel signs and viramas (categories Mn/Mc), so keep those blocks explicitly
    return re.sub(r"(?:[^\w\u0900-\u0D7F]|_)+", " ", t.lower()).strip()


def loose_word(w: str) -> str:
    for a, b in _FOLD:
        w = w.replace(a, b)
    w = re.sub(r"m(?=[tdcjkgsn])", "n", w)  # anusvara before a non-labial is said "n": అంటావా -> antava
    w = re.sub(r"(.)\1+", r"\1", w)
    if len(w) > 3 and w.endswith(("a", "h")):
        w = w[:-1]
    return w


def loose(text: str) -> str:
    """The matching key: Latin letters, spelling variants folded."""
    words = plain(to_latin(plain(text))).split()
    return " ".join(loose_word(w) for w in words)


def script_language(text: str) -> str:
    """'te' or 'hi' when the text is written in that script, else ''."""
    if re.search(r"[\u0C00-\u0C7F]", text or ""):
        return "te"
    if re.search(r"[\u0900-\u097F]", text or ""):
        return "hi"
    return ""


# Words that name a language of songs, in the ways people say and tag them
LANGUAGE_WORDS = {
    "te": ("telugu", "tollywood", "telugu songs", "తెలుగు", "तेलुगु"),
    "hi": ("hindi", "bollywood", "హిందీ", "हिंदी", "हिन्दी"),
    "en": ("english", "ఇంగ్లీష్", "ఇంగ్లిష్", "अंग्रेज़ी", "अंग्रेजी", "इंग्लिश"),
    "ta": ("tamil", "kollywood", "తమిళ్", "तमिल"),
}
TAG_LANGUAGES = {"te": "te", "tel": "te", "telugu": "te", "hi": "hi", "hin": "hi", "hindi": "hi",
                 "en": "en", "eng": "en", "english": "en", "ta": "ta", "tam": "ta", "tamil": "ta"}


def language_word(word: str) -> str:
    w = plain(word)
    for lang, names in LANGUAGE_WORDS.items():
        if w in names:
            return lang
    return ""


def guess_language(tag_language: str, *texts: str) -> str:
    """A track's language: its language tag; else a language word in its genre/album/folder;
    else the script of its title. '' when nothing says."""
    tag = plain(tag_language).split(" ")[0] if tag_language else ""
    if tag in TAG_LANGUAGES:
        return TAG_LANGUAGES[tag]
    joined = " ".join(plain(t) for t in texts if t)
    for lang, names in LANGUAGE_WORDS.items():
        if any(re.search(rf"(?<!\w){re.escape(n)}(?!\w)", joined) for n in names):
            return lang
    for t in texts:
        if s := script_language(t):
            return s
    return ""

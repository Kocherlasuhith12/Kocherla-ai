"""Incremental sentence segmentation for streaming TTS.

Text arrives token by token from the LLM. A sentence is spoken as soon as it is complete.
While the listener would otherwise wait in silence (``hurry``: nothing has been said yet, or
the sound is about to run out), a part of a sentence is enough: up to a comma, or up to a word
that starts a new part ("The sea is salty | because rivers ..."), or, once it is long enough, up to the
end of a phrase ("The moon is slowly moving away from Earth | at a rate of ...").
"""
from __future__ import annotations

import re

# Sentence enders: Latin, Devanagari danda (। ॥), plus newline.
_END = re.compile(r"([.!?।॥]+[\"')\]]*)(\s+|$)|\n+")
_CLAUSE = re.compile(r"([,;:،])\s+")
# In a hurry: after a comma or a dash, or before a word that starts a new part of the sentence...
_PART = re.compile(
    r"[,;:،]\s+|\s[–—-]\s+|\s+(?=(?:because|but|and|while|although|whereas|unless|when|if|"
    r"ఎందుకంటే|కానీ|అందుకే|అందువల్ల|మరియు|"
    r"क्योंकि|लेकिन|मगर|इसलिए|ताकि|जब|और)\s)", re.I)
# ... unless the word before belongs to it ("even if", "for a while", "mainly because").
_TIED = {"a", "an", "the", "even", "just", "only", "mainly", "mostly", "partly", "largely", "simply", "probably",
         "especially", "particularly", "as", "what", "and", "but", "or", "not", "is", "are", "was", "were", "of",
         "to", "in", "on", "for", "with", "that", "than", "say", "all", "once", "whether", "at", "by", "from", "so",
         "such", "how", "about", "away", "far", "apart", "along", "together", "up", "out", "down", "off", "more"}
# The end of a phrase, for a piece of at least PHRASE_CHARS letters (about 2 s of speech). English only: the
# places for Hindi and Telugu need a native listener first.
PHRASE_CHARS = 28
_PHRASE = re.compile(
    r"\s+(?=(?:with|without|at|by|from|through|during|after|before|until|since|within|across|around|between|into|"
    r"under|over|including|such as|that|which|who|where)\s)", re.I)
_SENTENCE_END = re.compile(r"[.!?।॥…]+[\"')\]]*$")
# The last word's full stop needs no look at what follows: not "3.", "Dr." or "U.S."
_SURE_END = re.compile(r"(?:(?:^|\s)[^\s\d.]{4,}\.|[!?।॥])$")


def ends_sentence(text: str) -> bool:
    """False for a piece that breaks off inside a sentence (see ``hurry``)."""
    return bool(_SENTENCE_END.search(text.strip()))


class SentenceSegmenter:
    def __init__(self, min_chars: int = 12, clause_after_chars: int = 90, max_chars: int = 220) -> None:
        self.buf = ""
        self.min_chars = min_chars
        self.clause_after = clause_after_chars
        self.max_chars = max_chars

    def feed(self, text: str, hurry: bool = False) -> list[str]:
        self.buf += text
        out: list[str] = []
        while True:
            piece = self._take(hurry and not out)
            if piece is None:
                break
            out.append(piece)
        return out

    def _take(self, hurry: bool = False) -> str | None:
        b = self.buf
        for m in _END.finditer(b):
            end = m.end()
            sent = b[:end].strip()
            # Avoid very short fragments and decimal numbers such as "3.14".
            if len(sent) < self.min_chars or _looks_like_number_split(b, m.start()):
                continue
            # A terminator at the very end of the buffer may still grow ("..." or "3.");
            # wait for the following whitespace before cutting.
            if m.group(2) == "" and end == len(b) and not m.group(0).startswith("\n") and not (
                    hurry and _SURE_END.search(b)):
                continue
            self.buf = b[end:]
            return sent
        if hurry:
            for ends, chars in ((_PART, self.min_chars), (_PHRASE, PHRASE_CHARS)):
                for m in ends.finditer(b):
                    part = b[:m.end()].strip()
                    if len(part) >= chars and not (m.group().isspace() and part.split()[-1].lower() in _TIED):
                        self.buf = b[m.end():]
                        return part
        if len(b) >= self.clause_after:
            cm = None
            for cm in _CLAUSE.finditer(b):
                if cm.end() >= self.clause_after // 2:
                    break
            if cm is not None and cm.end() >= self.min_chars:
                self.buf = b[cm.end():]
                return b[:cm.end()].strip()
        if len(b) >= self.max_chars:
            cut = b.rfind(" ", 0, self.max_chars)
            cut = cut if cut > self.min_chars else self.max_chars
            self.buf = b[cut:]
            return b[:cut].strip()
        return None

    def flush(self) -> str | None:
        rest = self.buf.strip()
        self.buf = ""
        return rest or None


def _looks_like_number_split(b: str, dot_idx: int) -> bool:
    return dot_idx > 0 and dot_idx + 1 < len(b) and b[dot_idx] == "." and b[dot_idx - 1].isdigit() and b[dot_idx + 1].isdigit()

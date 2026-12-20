"""Incremental sentence segmentation for streaming TTS.

Text arrives token by token from the LLM. Speech starts as soon as the first
complete sentence (or, for long Indic sentences, a clause) is available, which
keeps the time-to-first-audio low on a CPU-only machine.
"""
from __future__ import annotations

import re

# Sentence enders: Latin, Devanagari danda (। ॥), plus newline.
_END = re.compile(r"([.!?।॥]+[\"')\]]*)(\s+|$)|\n+")
_CLAUSE = re.compile(r"([,;:،])\s+")


class SentenceSegmenter:
    def __init__(self, min_chars: int = 12, clause_after_chars: int = 90, max_chars: int = 220) -> None:
        self.buf = ""
        self.min_chars = min_chars
        self.clause_after = clause_after_chars
        self.max_chars = max_chars

    def feed(self, text: str) -> list[str]:
        self.buf += text
        out: list[str] = []
        while True:
            piece = self._take()
            if piece is None:
                break
            out.append(piece)
        return out

    def _take(self) -> str | None:
        b = self.buf
        for m in _END.finditer(b):
            end = m.end()
            sent = b[:end].strip()
            # Avoid very short fragments and decimal numbers such as "3.14".
            if len(sent) < self.min_chars or _looks_like_number_split(b, m.start()):
                continue
            # A terminator at the very end of the buffer may still grow ("..." or "3.");
            # wait for the following whitespace before cutting.
            if m.group(2) == "" and end == len(b) and not m.group(0).startswith("\n"):
                continue
            self.buf = b[end:]
            return sent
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

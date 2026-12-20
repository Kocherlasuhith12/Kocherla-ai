"""Streaming removal of ``<think>...</think>`` reasoning blocks.

Some models (e.g. Qwen3 thinking variants) emit reasoning inline. A voice
assistant must never speak it, so it is stripped incrementally while keeping
latency low: text is released as soon as it cannot be part of a tag.
"""
from __future__ import annotations

OPEN, CLOSE = "<think>", "</think>"


class ThinkStripper:
    def __init__(self) -> None:
        self._buf = ""
        self._inside = False
        self.thinking_chars = 0

    def feed(self, text: str) -> str:
        self._buf += text
        out: list[str] = []
        while self._buf:
            if self._inside:
                idx = self._buf.find(CLOSE)
                if idx == -1:
                    keep = _partial_suffix(self._buf, CLOSE)
                    self.thinking_chars += len(self._buf) - keep
                    self._buf = self._buf[len(self._buf) - keep:] if keep else ""
                    break
                self.thinking_chars += idx
                self._buf = self._buf[idx + len(CLOSE):].lstrip()
                self._inside = False
            else:
                idx = self._buf.find(OPEN)
                if idx == -1:
                    keep = _partial_suffix(self._buf, OPEN)
                    out.append(self._buf[: len(self._buf) - keep])
                    self._buf = self._buf[len(self._buf) - keep:]
                    break
                out.append(self._buf[:idx])
                self._buf = self._buf[idx + len(OPEN):]
                self._inside = True
        return "".join(out)

    def flush(self) -> str:
        rest = "" if self._inside else self._buf
        self._buf = ""
        return rest


def _partial_suffix(s: str, tag: str) -> int:
    """Length of the longest suffix of ``s`` that is a proper prefix of ``tag``."""
    for n in range(min(len(tag) - 1, len(s)), 0, -1):
        if s.endswith(tag[:n]):
            return n
    return 0

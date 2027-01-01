"""How alike two English words sound. Speech recognition may write "flower" for "flour": that is no mistake of the speaker."""
from __future__ import annotations

import difflib
import re
from collections.abc import Callable

_MARKS = re.compile(r"[ˈˌːˑ.\s]")
_SAME = str.maketrans({"ᵻ": "ɪ", "ɐ": "ə", "ɾ": "t", "ɚ": "ə", "ɝ": "ɜ"})  # written differently, hardly heard


def letters(text: str) -> str:
    return re.sub(r"[^a-z]", "", text.lower())


class Sounds:
    """``phonemes``: how the English voice pronounces a text (PiperTTS.phonemes), or None when it cannot tell."""

    def __init__(self, phonemes: Callable[[str], str | None] | None = None) -> None:
        self._phonemes = phonemes
        self._known: dict[str, str] = {}

    def of(self, text: str) -> str:
        key = " ".join(re.findall(r"[a-z']+", text.lower()))
        if key not in self._known:
            try:
                said = self._phonemes(key) if self._phonemes and key else None
            except Exception:  # noqa: BLE001 - the letters have to do
                said = None
            if len(self._known) > 500:
                self._known.clear()
            self._known[key] = _MARKS.sub("", said or "").translate(_SAME)
        return self._known[key]

    def same(self, a: str, b: str) -> bool:
        """Spelled the same ("entre preneur") or pronounced the same ("flower", "flour")."""
        x, y = self.of(a), self.of(b)
        return bool(letters(a)) and (letters(a) == letters(b) or bool(x) and x == y)

    def alike(self, a: str, b: str) -> float:
        """0 (nothing in common) to 1 (the same), by spelling or by sound, whichever is closer."""
        x, y = self.of(a), self.of(b)
        by_sound = difflib.SequenceMatcher(None, x, y, autojunk=False).ratio() if x and y else 0.0
        return max(by_sound, difflib.SequenceMatcher(None, letters(a), letters(b), autojunk=False).ratio())

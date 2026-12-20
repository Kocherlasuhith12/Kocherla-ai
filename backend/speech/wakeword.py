"""ASR-based "Hey Kocherla" wake-phrase detection.

No pretrained keyword model exists for "Kocherla", and training one (e.g. with
openWakeWord) needs a few hundred recorded samples. Until those exist, short
VAD-gated utterances are transcribed by a small Whisper model biased with the
wake phrase, then matched with fuzzy string comparison.

Trade-offs (documented in docs/adr/0004-wake-word.md):
* Costs one small-model transcription per short utterance while idle, and
  only runs while the user has the assistant switched on (mic consent).
* False accept / reject rates must be measured with
  ``scripts/eval_wakeword.py`` on real recordings before claiming accuracy.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher

GREETINGS = {"hey", "hi", "hai", "hay", "he", "a", "ay", "ok", "okay", "hello", "hei", "heya", "e"}
NAME_FORMS = ["kocherla", "kocharla", "kocherala", "kotcherla", "kochela", "kocherlah", "kocherlaa"]
NATIVE_NAME = re.compile(r"(కొచ్చెర్ల|కోచెర్ల|కొచెర్ల|కోచర్ల|कोचेर्ला|कोचर्ला|कोचरला|कोचेरला)")

WAKE_PROMPT = "Hey Kocherla."


@dataclass
class WakeMatch:
    matched: bool
    score: float
    remainder: str  # words spoken after the wake phrase (a command), may be empty
    heard: str


def _norm(text: str) -> list[str]:
    text = unicodedata.normalize("NFKC", text).lower()
    return re.findall(r"[a-z']+|[\u0900-\u097F\u0C00-\u0C7F]+", text)


def match_wake(text: str, threshold: float = 0.78, max_offset: int = 2) -> WakeMatch:
    """Look for "<greeting> kocherla" within the first few words."""
    raw_words = text.split()
    words = _norm(text)
    if NATIVE_NAME.search(text):
        idx = next((i for i, w in enumerate(raw_words) if NATIVE_NAME.search(w)), 0)
        return WakeMatch(True, 1.0, " ".join(raw_words[idx + 1:]).strip(" ,.!?"), text)
    best = (0.0, -1)
    for i, w in enumerate(words[: max_offset + 2]):
        score = max(SequenceMatcher(None, w, form).ratio() for form in NAME_FORMS)
        # A greeting right before the name raises confidence; "kocherla" alone is enough
        # only when it is the first word and matches closely.
        if i > 0 and words[i - 1] in GREETINGS:
            score = min(1.0, score + 0.08)
        elif i == 0:
            score -= 0.05
        # Whisper sometimes merges "hey kocherla" into one token, e.g. "heykocherla".
        merged = max(SequenceMatcher(None, w, "hey" + form).ratio() for form in NAME_FORMS)
        score = max(score, merged)
        if score > best[0]:
            best = (score, i)
    score, idx = best
    if score >= threshold and idx >= 0:
        # Map the normalised index back onto the raw words for the remainder.
        remainder = " ".join(raw_words[idx + 1:]) if idx + 1 < len(raw_words) else ""
        return WakeMatch(True, round(score, 3), remainder.strip(" ,.!?"), text)
    return WakeMatch(False, round(max(score, 0.0), 3), "", text)

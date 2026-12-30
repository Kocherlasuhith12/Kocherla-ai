"""What KOCHERLA does with a transcript before acting on it.

Speaker-independent rules (anyone in the house can talk to it; nothing is trained on one voice):

* ``clean_transcript``: drops the tags Whisper writes for non-speech ("[music]", "(fan noise)",
  "*cough*", "♪"); a transcript made only of them is background sound, not a command.
* ``is_noise_phrase``: phrases Whisper is known to invent from noise or music ("Thanks for
  watching!", "Subtitles by ...", a lone "you"), ignored when there was little real speech.
* ``looks_unfinished`` / ``ends_joined``: "Can you...", "open", "Amma ki", "Open YouTube and": the
  speaker paused mid-sentence, so the session keeps listening for the rest instead of answering
  half a sentence.
* ``fix_mishearings``: command words Whisper confuses in Indian-English speech, seen in real use
  ("Log my phone" for "Lock my phone", "Player <song> on YouTube" for "Play ...").
"""
from __future__ import annotations

import re

# Non-speech tags: [music], [inaudible], (fan whirring), *coughs*, ♪ ... ♪
_TAG = re.compile(r"\[[^\]]{0,40}\]|\([^)]{0,40}\)|\*[^*]{0,40}\*|[♪♫♬]+")
_PUNCT_ONLY = re.compile(r"^[\s\W_]*$")

# Said by Whisper over silence, noise or music, not by people giving commands.
_NOISE = re.compile(
    r"^(?:thanks? (?:you )?for watching|thank you (?:so much )?for watching|please subscribe|"
    r"(?:like and )?subscribe(?: to (?:my|the|our) channel)?|subtitles? (?:by|created by)\b.*|"
    r"captions? by\b.*|transcribed by\b.*|you|hmm+|mm+|uh+|um+)[\s.!?,…]*$", re.I)
# A phrase above counts as noise only when the voice detector heard less than this much speech.
NOISE_SPEECH_S = 1.2

# The sentence stops on a word that needs more after it. Only words that rarely end a sentence:
# "what is this", "turn it on", "I think so" and "where are you from" are complete.
_UNFINISHED_EN = (r"and|or|but|because|the|a|an|my|your|to|can you|could you|will you|would you|can i|"
                  r"for|open|play|call|send|tell me|show me|search|give me|i want to|i need to|let me")
_UNFINISHED_IN = (r"aur|ya|lekin|ki|ko|ka|ke|mein|se|par|lo|ku|mariyu|kani|inka|"
                  r"और|या|लेकिन|को|का|की|के|में|से|पर|లో|కి|కు|మరియు|కానీ|ఇంకా")
_UNFINISHED = re.compile(rf"(?:\.\.\.|…|,|-|–)\s*$|(?<![\w\u0900-\u0D7F])(?:{_UNFINISHED_EN}|{_UNFINISHED_IN})"
                         r"[\s.!।]*$", re.I)

_FIXES = [
    # "Log my phone" / "log my mobile": nobody logs a phone; it is "lock"
    (re.compile(r"^(\W*(?:hey\s+kocherla\W*)?)(log)(?=\s+(?:my|the)\s+(?:phone|mobile)\b)", re.I), "lock"),
    # "Player Believer song on YouTube" -> "Play Believer song on YouTube"
    (re.compile(r"^(\W*(?:hey\s+kocherla\W*)?)(player)(?=\s+.+\b(?:song|songs|music|on\s+youtube|on\s+spotify)\b)",
                re.I), "play"),
]


def clean_transcript(text: str) -> str:
    """The transcript without non-speech tags; "" when nothing but tags and punctuation is left."""
    t = re.sub(r"\s+", " ", _TAG.sub(" ", text or "")).strip()
    return "" if _PUNCT_ONLY.match(t) else t


def is_noise_phrase(text: str, speech_s: float | None) -> bool:
    """A phrase Whisper invents from noise, said with little real speech behind it."""
    return bool(_NOISE.match((text or "").strip())) and (speech_s is None or speech_s < NOISE_SPEECH_S)


# Ends on a joining word or a trailing comma / "...": more is coming even after a complete command
# ("Open YouTube and ..." must not open YouTube and drop the rest).
_JOINED = re.compile(r"(?:\.\.\.|…|,|-|–)\s*$|(?<![\w\u0900-\u0D7F])(?:and|or|but|because|aur|ya|lekin|mariyu|kani|"
                     r"और|या|लेकिन|మరియు|కానీ)[\s.!।]*$", re.I)


def looks_unfinished(text: str) -> bool:
    t = (text or "").strip()
    return bool(t) and bool(_UNFINISHED.search(t))


def ends_joined(text: str) -> bool:
    """Unfinished even if the words so far make a command: "Open YouTube and", "Can you..."."""
    t = (text or "").strip()
    return bool(t) and bool(_JOINED.search(t))


def fix_mishearings(text: str) -> str:
    for rx, word in _FIXES:
        text = rx.sub(lambda m, w=word: m.group(1) + (w.capitalize() if m.group(2)[0].isupper() else w), text, count=1)
    return text

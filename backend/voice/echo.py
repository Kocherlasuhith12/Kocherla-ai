"""Is what the microphone heard only KOCHERLA reading somebody's message aloud?

The browser's echo cancelling takes KOCHERLA's own voice out of the microphone's sound, but not always all of
it. A message may hold words that are a command ("open ...", "call ..."), and whoever wrote it is not the user.
So while a notification or the phone's screen is read out, and a few seconds after, words that stand in the text
being read are not taken as a command. "Stop" and "take rest" always are.
"""
from __future__ import annotations

import re
from difflib import SequenceMatcher

from .app_commands import rest_command


def _words(text: str) -> list[str]:
    return re.findall(r"[^\W_]+", text.lower())


def is_echo(heard: str, read: str) -> bool:
    h, r = _words(heard), _words(read)
    if len(h) < 2 or not r or rest_command(heard) or h[0] in ("stop", "ఆపు", "रुको"):
        return False
    if len(joined := "".join(h)) >= 8 and joined in "".join(r):  # "note pad" for "notepad"
        return True
    # the longest stretch that both share, with a word misheard here and there
    at = SequenceMatcher(None, h, r, autojunk=False).find_longest_match(0, len(h), 0, len(r))
    start = max(0, at.b - at.a - 1)
    near = r[start:start + len(h) + 3]
    same = sum(b.size for b in SequenceMatcher(None, h, near, autojunk=False).get_matching_blocks())
    return same >= max(2, 0.7 * len(h))

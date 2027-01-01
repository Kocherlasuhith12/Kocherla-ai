"""Listens for two things besides speech: a doorbell and the whistle of a pressure cooker.

Pure arithmetic on 16 kHz sound in half-second pieces, so that the tests can feed it recordings. The last seconds are
kept in memory only, and nothing is ever written down here. How well it does: docs/sound-sense.md."""
from __future__ import annotations

from collections import deque
from typing import Callable

import numpy as np

from . import prints as fp

SR = fp.SR
PIECE = SR // 2  # one call of hear(): half a second
PART = SR // 4  # the loudness is followed in quarters of a second

# a doorbell
BELL_SURE = 0.12  # the model hears a doorbell ...
BELL_SURE_STRICT = 0.35  # ... while the laptop plays something itself (it may be in the film), or once yours is learned
MATCH = 0.58  # the learned doorbell: how well the tones must fit
BELL_AGAIN_S = 20.0  # somebody who rings three times is told once

# the cooker's whistle: a jet of steam, most of it in the high tones, that starts at once and ends at once
RISE_DB, HOLD_DB = 10.0, 6.0  # above what the room sounded like before
STEAM = ("Steam", "Hiss", "Steam whistle")
STEAM_SURE = 0.15
SHORTEST_S, CONFIRM_S, LONGEST_S = 0.75, 8.0, 60.0
APART_S = 3.0  # after a shorter pause it is still the same whistle
QUIETEST_DB = -62.0

TALK = ("Speech", "Music", "Television", "Radio", "Computer keyboard", "Typing")


class Lesson:
    """Learning the doorbell: two rings that sound the same. What sounds while somebody talks does not count."""

    RING = 60.0  # about three clear tones 20 dB above the room
    SAME = 0.5

    def __init__(self) -> None:
        self.rows = np.zeros((0, fp.BANDS), np.float32)
        self.talk = np.zeros(0, bool)
        self.rings: list[np.ndarray] = []
        self.next = 0  # the first row that was not part of a ring yet
        self.same: list[np.ndarray] = []  # the two that agreed: learned

    def hear(self, new: np.ndarray, talking: bool) -> bool:
        """True when this completed a ring (see ``rings`` and ``same``)."""
        self.rows = np.concatenate([self.rows, new])
        self.talk = np.concatenate([self.talk, np.full(len(new), talking)])
        if len(self.rows) < 2 * fp.FPS:
            return False  # the room has to be known first
        s = fp.standing_out(self.rows, fp.room_floor(self.rows))
        loud = np.convolve(s.sum(1), np.ones(3) / 3, "same")
        on = np.flatnonzero(loud[self.next:] > self.RING)
        if not len(on):
            return False
        start = self.next + int(on[0])
        part = loud[start:start + fp.LENGTH]
        quiet = np.convolve(part > max(20.0, part.max() * 0.12), np.ones(20), "valid") == 0  # 0.6 s of nothing
        if len(part) < fp.LENGTH and not quiet.any():
            return False  # it is still ringing
        end = start + (int(quiet.argmax()) if quiet.any() else len(part))
        talked = bool(self.talk[start:end].any())
        self.next = max(end, start + 1)
        if end - start < fp.SHORTEST or talked:
            return False
        ring = s[start:end]
        for known in self.rings:
            fit, _ = fp.match([known], s[max(0, start - 16):start + len(known) + 16], 33)[0]
            if fit >= self.SAME:
                self.same = [known, ring]
        self.rings.append(ring)
        return True


class Ear:
    def __init__(self, tagger, prints: list[np.ndarray] | tuple = ()) -> None:
        self.tagger = tagger
        self.prints = list(prints)
        self.lesson: Lesson | None = None
        self.clock = 0.0  # seconds of sound heard
        self.sound = np.zeros(0, np.float32)  # the last two seconds
        self.rest = np.zeros(0, np.float32)
        self.rows = np.zeros((0, fp.BANDS), np.float32)  # the last ten seconds as fingerprints see them
        self.levels: deque[float] = deque(maxlen=120)  # the high tones, over the last 30 s
        self.bell_at = self.steam_end = self.talk_at = -1e9
        self.burst: dict | None = None  # a jet of steam going on, perhaps

    def hear(self, piece: np.ndarray, need: Callable[[], float] = lambda: BELL_SURE) -> list[tuple[str, float]]:
        """Half a second of sound. What was recognised in it: ("bell" | "my bell" | "whistle" | "ring", how sure).
        ``need``: how sure the model must be of a doorbell now; asked only when it hears one."""
        self.clock += len(piece) / SR
        self.sound = np.concatenate([self.sound, piece])[-2 * SR:]
        joined = np.concatenate([self.rest, piece])
        new = fp.spectrum(joined)
        self.rest = joined[len(new) * fp.HOP:]
        self.rows = np.concatenate([self.rows, new])[-320:]
        steam = self._steam(piece)
        tones = fp.standing_out(self.rows[-fp.LENGTH - 48:], fp.room_floor(self.rows))
        said: np.ndarray | None = None
        if len(self.sound) == 2 * SR and (steam or tones[-48:].sum(1).max(initial=0) > 40):
            said = self.tagger(self.sound)
            if self.tagger.most(said, "Speech") >= 0.5:
                self.talk_at = self.clock
        out = []
        if steam and said is not None and (sure := self.tagger.most(said, *STEAM)) >= STEAM_SURE:
            self.burst["told"] = True
            out.append(("whistle", sure))
        if self.lesson is not None:
            if self.lesson.hear(new, self.clock - self.talk_at < 1.0):
                out.append(("ring", 1.0))
            return out  # what rings now is the lesson
        bell = self._bell(tones, len(new), said, need)
        if bell:
            if self.clock - self.bell_at >= BELL_AGAIN_S:
                out.append(bell)
            self.bell_at = self.clock
        return out

    def others(self) -> float:
        """How sure the model is that somebody talks, types, or that music or a television plays in the last two seconds."""
        return self.tagger.most(self.tagger(self.sound), *TALK) if len(self.sound) == 2 * SR else 1.0

    def _bell(self, tones: np.ndarray, newest: int, said, need: Callable[[], float]) -> tuple[str, float] | None:
        fit = max((score for score, _ in fp.match(self.prints, tones, newest)), default=0.0)
        if fit >= MATCH:
            return "my bell", fit
        sure = self.tagger.most(said, "Doorbell", "Ding-dong") if said is not None else 0.0
        if sure < (BELL_SURE_STRICT if self.prints else BELL_SURE) or sure < need():
            return None
        return "bell", sure

    def _steam(self, piece: np.ndarray) -> bool:
        """Is a jet of steam possibly going on that was not told yet?"""
        for i in range(0, len(piece) - PART + 1, PART):
            high, low = band_levels(piece[i:i + PART])
            now = self.clock - (len(piece) - i - PART) / SR
            b = self.burst
            if b is None:
                floor = float(np.percentile(self.levels, 30)) if len(self.levels) >= 8 else None
                self.levels.append(high)
                if floor is not None and high >= max(floor + RISE_DB, QUIETEST_DB) and high >= low + 2:
                    self.burst = {"from": now - 0.25, "last": now, "floor": floor, "peak": high,
                                  "told": now - self.steam_end < APART_S}
                continue
            b["peak"] = max(b["peak"], high)
            if high >= max(b["floor"] + HOLD_DB, b["peak"] - 18):
                b["last"] = now
            if now - b["last"] >= 0.75 or now - b["from"] > LONGEST_S:
                if b["told"]:
                    self.steam_end = b["last"]
                if now - b["from"] > LONGEST_S:
                    self.levels.clear()  # it does not stop: a tap or a mixer, part of the room from now on
                self.burst = None
        b = self.burst
        return b is not None and not b["told"] and SHORTEST_S <= b["last"] - b["from"] <= CONFIRM_S


_HANN = np.hanning(PART).astype(np.float32)


def band_levels(x: np.ndarray) -> tuple[float, float]:
    """(high, low): loudness in dB above and below 1.5 kHz of a quarter of a second."""
    p = np.abs(np.fft.rfft(x * _HANN)) ** 2 / (len(x) ** 2 * 0.19)
    return float(10 * np.log10(p[375:1975].sum() + 1e-12)), float(10 * np.log10(p[20:375].sum() + 1e-12))

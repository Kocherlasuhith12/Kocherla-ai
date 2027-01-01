"""The laptop's fan (experimental): has its steady sound clearly changed, and is the laptop too hot?

Every ten quiet seconds become three numbers: how loud it is, how far a steady tone stands out (a whine) and how much
the sound flutters at the speed of a fan (a rattle). The first ten minutes are learned as normal, and so is the tone of a
fan that is switched on later or runs faster. Only a clear change that stays is told: simple measures like these cannot
hear small damage (docs/sound-sense.md says how that was tested). The temperature comes from Windows."""
from __future__ import annotations

from collections import deque

import numpy as np

SR = 16000
LOOK_S = 10  # seconds of steady sound for one look
LEARN = 60  # looks: ten minutes of steady sound are learned as normal
WHINE_DB, RATTLE_DB = 10.0, 8.0  # this much more than the loudest 5% of what was learned
LAST, MOST = 30, 24  # told when 24 of the last 30 looks (five minutes) were like that
NEAR_DB = 3.0  # a whine is judged by looks that were about as loud: a fan that is switched on or runs faster has its own tone
ENOUGH, KEEP = 12, 240  # ... once there are this many; looks kept in all
STEADY_DB = 5.0  # louder and softer by less than this, or somebody is doing something
HOT_C, HOT_S = 95.0, 180.0  # a working fan keeps a busy laptop below this after the first minute


def look(x: np.ndarray) -> dict | None:
    """The three numbers of ten seconds of sound, or None when it was not steady."""
    parts = x[:len(x) // 4000 * 4000].reshape(-1, 4000)
    loud = 10 * np.log10((parts ** 2).mean(1) + 1e-12)
    if np.percentile(loud, 90) - np.percentile(loud, 10) > STEADY_DB:
        return None
    half = parts.reshape(-1, 8000) * np.hanning(8000)
    db = 10 * np.log10(np.median(np.abs(np.fft.rfft(half, axis=1)) ** 2, axis=0) + 1e-9)[150:3500]  # 300 to 7000 Hz, every 2 Hz
    around = np.median(np.lib.stride_tricks.sliding_window_view(np.pad(db, 30, mode="edge"), 61), axis=1)
    whine = float(np.sort(db - around)[-3:].mean())
    return {"level": float(around.mean()), "whine": whine, "rattle": flutter(x)}


def flutter(x: np.ndarray) -> float:
    """How far the strongest beat between 25 and 130 Hz stands out, in the loudness of the tones above 900 Hz.
    The mains (50 and 100 Hz) are left out."""
    n = len(x) // 32000 * 32000
    f = np.fft.rfftfreq(n, 1 / SR)
    y = np.fft.rfft(x[:n])
    y[(f < 900) | (f > 7000)] = 0
    loud = np.abs(np.fft.irfft(y, n)).reshape(-1, 32).mean(1).reshape(-1, 1000)  # 500 times a second, 2 s each
    beat = (np.abs(np.fft.rfft((loud / loud.mean() - 1) * np.hanning(1000), axis=1)) ** 2).mean(0)
    hz = np.fft.rfftfreq(1000, 1 / 500)
    db = 10 * np.log10(beat + 1e-9)
    fan = (hz >= 25) & (hz <= 130) & (np.abs(hz - 50) > 1.5) & (np.abs(hz - 100) > 1.5)
    return float(db[fan].max() - np.median(db[(hz > 15) & (hz < 200)]))


class FanWatch:
    """What is normal for this laptop, and whether the last minutes were different."""

    def __init__(self, learned: list[list[float]] | None = None) -> None:
        self.learned = [list(x) for x in learned or []]  # [whine, rattle, level] of each look
        self.last: deque[str] = deque(maxlen=LAST)
        self.now: dict | None = None

    @property
    def ready(self) -> bool:
        return len(self.learned) >= LEARN

    def add(self, seen: dict) -> str | None:
        """One look. "whine" or "rattle" when the fan has clearly sounded like that for minutes."""
        self.now = seen
        ready, kind = self.ready, self.judge(seen)
        if not ready or (not kind and len(self._like(seen)) < ENOUGH and len(self.learned) < KEEP):
            self.learned.append([round(seen[k], 1) for k in ("whine", "rattle", "level")])
        if not ready:
            return None
        self.last.append(kind)
        for k in ("rattle", "whine"):
            if self.last.count(k) >= MOST:
                self.last.clear()
                return k
        return None

    def _like(self, seen: dict) -> list[list[float]]:
        return [x for x in self.learned if abs(x[2] - seen["level"]) <= NEAR_DB]

    def judge(self, seen: dict) -> str:
        """"rattle", "whine" or "" (as usual, or not learned yet)."""
        if not self.ready:
            return ""
        like = self._like(seen)
        rattle = np.percentile([x[1] for x in self.learned], 95)
        whine = np.percentile([x[0] for x in like], 95) if len(like) >= ENOUGH else np.inf
        if seen["rattle"] > rattle + RATTLE_DB:
            return "rattle"
        return "whine" if seen["whine"] > whine + WHINE_DB else ""


def temperature() -> float | None:
    """The hottest place inside the computer that Windows reports, in degrees Celsius; None when it reports none.
    Needs no administrator rights."""
    import ctypes
    import sys
    from ctypes import wintypes

    if sys.platform != "win32":
        return None

    class Value(ctypes.Structure):
        _fields_ = [("status", wintypes.DWORD), ("number", ctypes.c_double)]

    class Item(ctypes.Structure):
        _fields_ = [("name", wintypes.LPWSTR), ("value", Value)]

    pdh = ctypes.WinDLL("pdh")
    query, counter = ctypes.c_void_p(), ctypes.c_void_p()
    if pdh.PdhOpenQueryW(None, None, ctypes.byref(query)):
        return None
    try:
        if (pdh.PdhAddEnglishCounterW(query, r"\Thermal Zone Information(*)\High Precision Temperature", None, ctypes.byref(counter))
                or pdh.PdhCollectQueryData(query)):
            return None
        size, n = wintypes.DWORD(0), wintypes.DWORD(0)
        pdh.PdhGetFormattedCounterArrayW(counter, 0x200, ctypes.byref(size), ctypes.byref(n), None)  # 0x200: as a double
        room = ctypes.create_string_buffer(size.value or 1)
        if pdh.PdhGetFormattedCounterArrayW(counter, 0x200, ctypes.byref(size), ctypes.byref(n), room):
            return None
        items = ctypes.cast(room, ctypes.POINTER(Item))
        zones = [items[i].value.number / 10 - 273.15 for i in range(n.value) if items[i].value.status in (0, 1)]
        return max((t for t in zones if 1 < t < 130), default=None)  # an empty zone says 0 kelvin
    finally:
        pdh.PdhCloseQuery(query)

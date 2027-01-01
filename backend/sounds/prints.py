"""The fingerprint of a doorbell: which tones it plays and when (numbers; no sound is kept).

A doorbell plays the same tones each time. The first 2.5 seconds of a ring are kept as a small picture (time x pitch) of
what stands out above the room; ``match`` looks for that picture in what was just heard. Measured with 68 recorded
doorbells: docs/sound-sense.md."""
from __future__ import annotations

import base64

import numpy as np

SR = 16000
FRAME, HOP = 1024, 512  # 64 ms of sound every 32 ms
BANDS, LOW, HIGH = 84, 350.0, 6500.0  # about half a semitone each
LENGTH = 80  # frames: 2.56 s
SHORTEST = 7  # 0.2 s: less than that is a click
FPS = SR / HOP


def _bank() -> np.ndarray:
    f = np.fft.rfftfreq(FRAME, 1 / SR)
    edges = np.geomspace(LOW, HIGH, BANDS + 2)
    out = np.zeros((BANDS, len(f)), np.float32)
    for i in range(BANDS):
        lo, mid, hi = edges[i:i + 3]
        out[i] = np.clip(np.minimum((f - lo) / (mid - lo), (hi - f) / (hi - mid)), 0, None)
        out[i, np.abs(f - mid).argmin()] = 1.0  # low bands are narrower than one line of the spectrum
    return out


_BANK, _WIN = _bank().T, np.hanning(FRAME).astype(np.float32)


def spectrum(x: np.ndarray) -> np.ndarray:
    """Loudness in dB of each band (frames x bands) of 16 kHz samples in -1..1."""
    n = (len(x) - FRAME) // HOP + 1
    if n <= 0:
        return np.zeros((0, BANDS), np.float32)
    frames = np.lib.stride_tricks.sliding_window_view(x, FRAME)[::HOP][:n]
    power = np.abs(np.fft.rfft(frames * _WIN, axis=1)) ** 2
    return (10 * np.log10(power @ _BANK + 1e-7)).astype(np.float32)


def standing_out(db: np.ndarray, floor: np.ndarray) -> np.ndarray:
    """How far each tone stands out of the room's usual sound and of its neighbours (0..30 dB)."""
    s = np.clip(db - floor - 6, 0, 30)
    pad = np.pad(s, ((0, 0), (6, 6)), mode="edge")
    c = np.cumsum(np.pad(pad, ((0, 0), (1, 0))), axis=1)
    return np.clip(s - (c[:, 13:] - c[:, :-13]) / 13, 0, None).astype(np.float32)


def room_floor(db: np.ndarray) -> np.ndarray:
    return np.percentile(db, 25, axis=0).astype(np.float32)


def match(prints: list[np.ndarray], s: np.ndarray, newest: int) -> list[tuple[float, int]]:
    """For each fingerprint: how well it fits (0..1) at its best place among the last ``newest`` frames of ``s`` where
    its end may lie, and that place (the frame where it begins)."""
    out = []
    energy = np.concatenate([[0.0], np.cumsum((s.astype(np.float64) ** 2).sum(1))])
    for p in prints:
        m = len(p)
        first = max(0, len(s) - m - newest + 1)
        best = (0.0, 0)
        if len(s) >= m:
            norm = float(np.sqrt((p ** 2).sum()))
            for i in range(first, len(s) - m + 1):
                e = energy[i + m] - energy[i]
                score = float((p * s[i:i + m]).sum() / (norm * np.sqrt(e) + 1e-6)) if e > 0 else 0.0
                if score > best[0]:
                    best = (score, i)
        out.append(best)
    return out


def pack(p: np.ndarray) -> dict:
    """A fingerprint for the settings, in eighths of a dB."""
    return {"frames": len(p), "data": base64.b64encode(np.clip(p * 8, 0, 255).astype(np.uint8).tobytes()).decode()}


def unpack(d: dict) -> np.ndarray:
    return np.frombuffer(base64.b64decode(d["data"]), np.uint8).reshape(int(d["frames"]), BANDS).astype(np.float32) / 8

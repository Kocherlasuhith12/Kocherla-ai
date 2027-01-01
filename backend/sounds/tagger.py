"""The sound model: which of 527 everyday sounds are in two seconds of audio (CED-tiny, 6 MB, runs on the processor).

numpy does the front end the model was trained with: 32 ms windows every 10 ms, 64 mel bands, loudness in dB. Checked
against the 13 example sounds that come with the model (docs/sound-sense.md)."""
from __future__ import annotations

import csv
from pathlib import Path

import numpy as np

SR, FRAME, HOP, MELS = 16000, 512, 160, 64
MODEL, LABELS = "model.int8.onnx", "class_labels_indices.csv"


def _mel(f):
    return 1127.0 * np.log(1.0 + f / 700.0)


def _filters(low: float = 20.0, high: float = 8000.0) -> np.ndarray:
    """Triangles on the mel scale, as Kaldi makes them."""
    line = _mel(np.arange(FRAME // 2 + 1) * SR / FRAME)
    edges = np.linspace(_mel(low), _mel(high), MELS + 2)
    left, mid, right = edges[:-2, None], edges[1:-1, None], edges[2:, None]
    out = np.clip(np.minimum((line - left) / (mid - left), (right - line) / (right - mid)), 0, None)
    out[:, -1] = 0
    return out.astype(np.float32)


_BANK = _filters().T
_WIN = (0.5 - 0.5 * np.cos(2 * np.pi * np.arange(FRAME) / FRAME)).astype(np.float32)
_PAD = (FRAME - HOP) // 2


def log_mel(x: np.ndarray) -> np.ndarray:
    """What the model reads: (64, frames) in dB, from 16 kHz samples in -1..1."""
    n = (len(x) + HOP // 2) // HOP
    y = np.pad(x, (_PAD, FRAME), mode="reflect" if len(x) > FRAME else "constant")
    frames = np.lib.stride_tricks.sliding_window_view(y, FRAME)[::HOP][:n]
    power = np.abs(np.fft.rfft(frames * _WIN, axis=1)) ** 2
    db = 10 * np.log10(np.maximum(power @ _BANK, 1e-10))
    return np.maximum(db, db.max() - 120.0).T.astype(np.float32)


class Tagger:
    def __init__(self, folder: Path) -> None:
        import onnxruntime as ort

        so = ort.SessionOptions()
        so.intra_op_num_threads = so.inter_op_num_threads = 1
        self.session = ort.InferenceSession(str(folder / MODEL), so, providers=["CPUExecutionProvider"])
        self.input = self.session.get_inputs()[0].name
        with (folder / LABELS).open(encoding="utf-8") as f:
            names = [r["display_name"] for r in csv.DictReader(f)]
        self.index = {n: i for i, n in enumerate(names)}

    def __call__(self, x: np.ndarray) -> np.ndarray:
        return self.session.run(None, {self.input: log_mel(x)[None]})[0][0]

    def most(self, p: np.ndarray, *names: str) -> float:
        """How sure it is of the surest of these sounds (0..1)."""
        return float(max(p[self.index[n]] for n in names))

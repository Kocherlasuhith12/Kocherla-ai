"""Character-based VITS voices exported from Coqui TTS to ONNX (e.g. SYSPIN Telugu).

Only onnxruntime and numpy are needed at runtime. The tokenizer reproduces Coqui's
``multilingual_cleaners`` + character vocabulary exactly; ``tokenizer.json`` carries Coqui's
own token ids for reference sentences, and ``verify()`` checks this implementation
against them (also covered by a unit test).
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

import numpy as np

_AUX = re.compile(r"[\<\>\(\)\[\]\"]+")
_WS = re.compile(r"\s+")
# Split long input into sentence-sized pieces: VITS cost grows with length and a very long
# input gives flat prosody. The voice pipeline already sends one sentence at a time.
_SENT = re.compile(r"(?<=[.!?।॥])\s+")
MAX_CHARS = 300


def multilingual_clean(text: str) -> str:
    """Coqui TTS ``multilingual_cleaners`` with language=None."""
    text = unicodedata.normalize("NFC", text)
    text = text.lower()
    text = text.replace(";", ",").replace("-", " ").replace(":", ",")
    text = _AUX.sub("", text)
    return _WS.sub(" ", text).strip()


class VitsTokenizer:
    def __init__(self, spec: dict) -> None:
        if spec.get("format") != "coqui-vits-characters-v1" or spec.get("cleaner") != "multilingual_cleaners":
            raise ValueError(f"unsupported tokenizer spec: {spec.get('format')}/{spec.get('cleaner')}")
        self.vocab: list[str] = spec["vocab"]
        self.char_to_id = {c: i for i, c in enumerate(self.vocab)}
        self.add_blank = bool(spec["add_blank"])
        self.blank_id = spec["blank_id"]
        self.use_eos_bos = bool(spec["use_eos_bos"])
        self.bos_id, self.eos_id = spec["bos_id"], spec["eos_id"]
        self.tests: list[dict] = spec.get("tests", [])

    def ids(self, text: str) -> list[int]:
        out = [self.char_to_id[c] for c in multilingual_clean(text) if c in self.char_to_id]
        if self.add_blank:
            seq = [self.blank_id] * (len(out) * 2 + 1)
            seq[1::2] = out
            out = seq
        if self.use_eos_bos:
            out = [self.bos_id, *out, self.eos_id]
        return out

    def verify(self) -> list[str]:
        """Texts whose ids differ from Coqui's reference ids (empty list = exact match)."""
        return [t["text"] for t in self.tests if self.ids(t["text"]) != t["ids"]]


class VitsOnnxVoice:
    def __init__(self, directory: Path, threads: int = 4) -> None:
        import onnxruntime as ort

        spec = json.loads((directory / "tokenizer.json").read_text(encoding="utf-8"))
        self.tokenizer = VitsTokenizer(spec)
        bad = self.tokenizer.verify()
        if bad:
            raise RuntimeError(f"VITS tokenizer does not match the exported reference for: {bad[:3]}")
        self.sample_rate = int(spec["sample_rate"])
        sc = spec["scales"]
        self.noise, self.length, self.noise_dp = float(sc["noise"]), float(sc["length"]), float(sc["noise_dp"])
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = threads
        opts.inter_op_num_threads = 1
        self.session = ort.InferenceSession(str(directory / "model.onnx"), sess_options=opts,
                                            providers=["CPUExecutionProvider"])

    def _pieces(self, text: str) -> list[str]:
        parts, cur = [], ""
        for s in _SENT.split(text):
            if cur and len(cur) + len(s) > MAX_CHARS:
                parts.append(cur)
                cur = s
            else:
                cur = f"{cur} {s}".strip()
        if cur:
            parts.append(cur)
        return parts

    def synthesize(self, text: str, speed: float = 1.0) -> bytes:
        """Return mono int16 PCM at ``self.sample_rate``."""
        length = self.length / max(0.5, min(speed, 2.0))
        scales = np.array([self.noise, length, self.noise_dp], dtype=np.float32)
        gap = np.zeros(int(0.12 * self.sample_rate), dtype=np.float32)  # pause between pieces
        audio: list[np.ndarray] = []
        for piece in self._pieces(text):
            ids = self.tokenizer.ids(piece)
            if len(ids) < 3:
                continue
            x = np.array([ids], dtype=np.int64)
            wav = self.session.run(None, {"input": x, "input_lengths": np.array([x.shape[1]], dtype=np.int64),
                                          "scales": scales})[0].reshape(-1)
            if audio:
                audio.append(gap)
            audio.append(wav)
        if not audio:
            return b""
        out = np.clip(np.concatenate(audio), -1.0, 1.0)
        return (out * 32767.0).astype(np.int16).tobytes()

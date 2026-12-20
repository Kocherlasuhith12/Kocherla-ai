"""Offline text-to-speech with Piper (ONNX, CPU)."""
from __future__ import annotations

import asyncio
import re
import threading
import time
import warnings
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from ..catalog import CATALOG, is_installed, model_dir, tts_engine

_MD = re.compile(r"[*_`#>|~]+")
_LINK = re.compile(r"\[([^\]]+)\]\([^)]+\)")
_EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]")
_TE = re.compile("[\u0C00-\u0C7F]")
_HI = re.compile("[\u0900-\u097F]")


class TTSUnavailable(RuntimeError):
    pass


@dataclass
class Speech:
    pcm16: bytes
    sample_rate: int
    audio_s: float
    processing_s: float
    voice: str


def clean_for_speech(text: str) -> str:
    text = _LINK.sub(r"\1", text)
    text = _EMOJI.sub("", text)
    text = _MD.sub("", text)
    return re.sub(r"\s+", " ", text).strip()


def script_language(text: str, fallback: str = "en") -> str:
    te, hi = len(_TE.findall(text)), len(_HI.findall(text))
    if te == hi == 0:
        return "en" if re.search(r"[A-Za-z]", text) else fallback
    return "te" if te >= hi else "hi"


class PiperTTS:
    """Offline TTS with per-language voices. Engines: Piper and VITS-ONNX (see catalog.engine)."""

    def __init__(self, models_root: Path, voices: dict[str, str], threads: int = 4) -> None:
        self.models_root = models_root
        self.threads = threads
        self.voices = dict(voices)  # language -> voice id
        self._loaded: dict[str, object] = {}
        self._lock = threading.Lock()

    def voice_available(self, voice_id: str) -> bool:
        m = CATALOG.get(voice_id)
        return bool(m and m.kind == "tts" and is_installed(self.models_root, m))

    def installed_voices(self) -> list[dict]:
        return [{"id": m.id, "languages": list(m.languages), "license": m.license}
                for m in CATALOG.values() if m.kind == "tts" and is_installed(self.models_root, m)]

    def voice_for(self, lang: str) -> str | None:
        v = self.voices.get(lang)
        if v and self.voice_available(v):
            return v
        # Any installed voice for that language.
        for m in CATALOG.values():
            if m.kind == "tts" and lang in m.languages and is_installed(self.models_root, m):
                return m.id
        return None

    def _voice(self, voice_id: str):
        if voice_id not in self._loaded:
            m = CATALOG.get(voice_id)
            if m is None or not is_installed(self.models_root, m):
                raise TTSUnavailable(f"voice '{voice_id}' is not installed")
            if tts_engine(m) == "vits":
                from .vits_onnx import VitsOnnxVoice
                self._loaded[voice_id] = VitsOnnxVoice(model_dir(self.models_root, m), threads=self.threads)
            else:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", DeprecationWarning)
                    from piper import PiperVoice
                self._loaded[voice_id] = PiperVoice.load(model_dir(self.models_root, m) / f"{voice_id}.onnx")
        return self._loaded[voice_id]

    def synthesize_sync(self, text: str, lang: str | None = None, voice_id: str | None = None,
                        speed: float = 1.0) -> Speech:
        text = clean_for_speech(text)
        if not text:
            raise TTSUnavailable("nothing to speak")
        lang = lang or script_language(text)
        voice_id = voice_id or self.voice_for(lang)
        if voice_id is None:
            raise TTSUnavailable(f"no installed voice for language '{lang}'")
        with self._lock:
            v = self._voice(voice_id)
            t0 = time.perf_counter()
            if hasattr(v, "tokenizer"):  # VITS (ONNX)
                pcm, sr = v.synthesize(text, speed=speed), v.sample_rate
            else:  # Piper
                from piper import SynthesisConfig
                cfg = SynthesisConfig(length_scale=1.0 / max(0.5, min(speed, 2.0)))
                chunks = list(v.synthesize(text, syn_config=cfg))
                pcm = b"".join(c.audio_int16_bytes for c in chunks)
                sr = chunks[0].sample_rate if chunks else 22050
            dt = time.perf_counter() - t0
        if not pcm:
            raise TTSUnavailable("voice produced no audio")
        return Speech(pcm, sr, round(len(pcm) / 2 / sr, 3), round(dt, 3), voice_id)

    async def synthesize(self, text: str, **kw) -> Speech:
        return await asyncio.to_thread(self.synthesize_sync, text, **kw)

    def unload_all(self) -> None:
        self._loaded.clear()


def pcm16_to_wav(pcm: bytes, sample_rate: int) -> bytes:
    import io
    import wave

    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sample_rate)
        w.writeframes(pcm)
    return buf.getvalue()


def resample_pcm16(pcm: bytes, src: int, dst: int) -> np.ndarray:
    x = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768.0
    if src == dst:
        return x
    n = int(len(x) * dst / src)
    return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)

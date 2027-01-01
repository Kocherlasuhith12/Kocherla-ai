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


def bass_boost(x: np.ndarray, sr: int, gain_db: float, corner_hz: float = 220.0) -> np.ndarray:
    """Low-shelf boost below ``corner_hz`` (smooth cosine roll-off up to 2x the corner).

    Done in the frequency domain over one sentence, which is how replies are synthesised.
    The result is scaled back to the input's peak so the boost never clips."""
    if gain_db <= 0 or len(x) < 16:
        return x
    spec = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1.0 / sr)
    g = 10 ** (gain_db / 20)
    t = np.clip((f - corner_hz) / corner_hz, 0.0, 1.0)  # 0 below the corner, 1 at 2x the corner
    gain = 1 + (g - 1) * 0.5 * (1 + np.cos(np.pi * t))
    gain[f < 40] = 1.0  # leave rumble below 40 Hz alone; laptop speakers cannot play it
    y = np.fft.irfft(spec * gain, n=len(x)).astype(np.float32)
    peak_in, peak_out = float(np.max(np.abs(x))), float(np.max(np.abs(y)))
    return y * (peak_in / peak_out) if peak_out > 0 else y


def _clamp_depth(pitch, bass_db) -> tuple[float, float]:
    return max(0.75, min(float(pitch), 1.0)), max(0.0, min(float(bass_db), 12.0))


def deepen(pcm: bytes, sr: int, pitch: float, bass_db: float) -> bytes:
    """Lower the pitch by ``pitch`` (0.75..1.0) and add ``bass_db`` of low-shelf boost.

    The caller synthesises ``1/pitch`` times faster; stretching the audio back to its normal
    length lowers pitch and formants together, which sounds like a larger, deeper speaker."""
    x = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768.0
    if pitch < 1.0:
        n = int(round(len(x) / pitch))
        x = np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)
    x = bass_boost(x, sr, bass_db)
    return (np.clip(x, -1.0, 1.0) * 32767).astype(np.int16).tobytes()


def trim_silence(pcm: bytes, sr: int, lead_s: float | None = None, tail_s: float | None = None) -> bytes:
    """Shorten the silence before (``lead_s``) or after (``tail_s``) the speech to at most this long.
    Measured 2026-12-31: the Piper voices put 0.22-0.26 s of silence before every piece and 0.23-0.34 s
    after it, which a listener waits through (0.07 s for the SYSPIN Telugu voices)."""
    x = np.frombuffer(pcm, dtype=np.int16)
    level = np.abs(x.astype(np.int32))
    loud = np.flatnonzero(level > max(100, int(level.max(initial=0)) // 100))
    if not len(loud):
        return pcm
    start = 0 if lead_s is None else max(0, int(loud[0]) - int(lead_s * sr))
    end = len(x) if tail_s is None else min(len(x), int(loud[-1]) + 1 + int(tail_s * sr))
    return x[start:end].tobytes()


class PiperTTS:
    """Offline TTS with per-language voices. Engines: Piper and VITS-ONNX (see catalog.engine)."""

    def __init__(self, models_root: Path, voices: dict[str, str], threads: int = 4,
                 pitch: float = 1.0, bass_db: float = 0.0,
                 profiles: dict[str, dict] | None = None, gender: str | None = None) -> None:
        self.models_root = models_root
        self.threads = threads
        self.voices = dict(voices)  # language -> voice id (the active set)
        self._loaded: dict[str, object] = {}
        self._lock = threading.Lock()
        # Depth used when no voice profiles are given: 1.0 / 0.0 = the voice as trained.
        self.pitch, self.bass_db = _clamp_depth(pitch, bass_db)
        # Voice profiles, e.g. {"male": {"voices": {...}, "pitch": 0.9, "bass_db": 6}, "female": {...}}.
        # Each profile has its own voices and depth; set_gender() switches the active one.
        self.profiles = {g: {"voices": dict(p.get("voices", {})),
                             "pitch": _clamp_depth(p.get("pitch", 1.0), 0)[0],
                             "bass_db": _clamp_depth(1.0, p.get("bass_db", 0.0))[1]}
                         for g, p in (profiles or {}).items()}
        self.gender: str | None = None
        if self.profiles:
            self.set_gender(gender if gender in self.profiles else next(iter(self.profiles)))

    def set_gender(self, gender: str) -> None:
        if gender not in self.profiles:
            raise ValueError(f"unknown voice profile '{gender}'")
        self.gender = gender
        self.voices = self.profiles[gender]["voices"]

    def depth_for(self, voice_id: str) -> tuple[float, float]:
        """(pitch, bass_db) for a voice: from the profile that lists it (the active one first)."""
        if not self.profiles:
            return self.pitch, self.bass_db
        order = [self.gender] + [g for g in self.profiles if g != self.gender]
        for g in order:
            p = self.profiles[g]
            if voice_id in p["voices"].values():
                return p["pitch"], p["bass_db"]
        return 1.0, 0.0

    def profile_status(self) -> dict:
        return {g: {"voices": dict(p["voices"]), "pitch": p["pitch"], "bass_db": p["bass_db"],
                    "installed": {lang: self.voice_available(v) for lang, v in p["voices"].items()}}
                for g, p in self.profiles.items()}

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
            speed = max(0.5, min(speed, 2.0))
            pitch, bass_db = self.depth_for(voice_id)
            syn_speed = speed / pitch  # faster here, stretched back by deepen()
            if hasattr(v, "tokenizer"):  # VITS (ONNX)
                pcm, sr = v.synthesize(text, speed=syn_speed), v.sample_rate
            else:  # Piper
                from piper import SynthesisConfig
                cfg = SynthesisConfig(length_scale=1.0 / syn_speed)
                chunks = list(v.synthesize(text, syn_config=cfg))
                pcm = b"".join(c.audio_int16_bytes for c in chunks)
                sr = chunks[0].sample_rate if chunks else 22050
            if pcm and (pitch < 1.0 or bass_db > 0):
                pcm = deepen(pcm, sr, pitch, bass_db)
            dt = time.perf_counter() - t0
        if not pcm:
            raise TTSUnavailable("voice produced no audio")
        return Speech(pcm, sr, round(len(pcm) / 2 / sr, 3), round(dt, 3), voice_id)

    def phonemes(self, text: str, lang: str = "en") -> str | None:
        """How the voice for this language pronounces the text, in the phonetic alphabet; None when it cannot tell."""
        voice_id = self.voice_for(lang)
        if voice_id is None:
            return None
        with self._lock:  # shared with synthesize_sync: the phoneme engine is not made for two threads
            v = self._voice(voice_id)
            return " ".join("".join(s) for s in v.phonemize(clean_for_speech(text))) if hasattr(v, "phonemize") else None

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

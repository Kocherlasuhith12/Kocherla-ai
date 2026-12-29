"""Offline speech-to-text with whisper.cpp (MIT), used for transcription when it is installed.

Why: CTranslate2 (faster-whisper) always encodes a full 30 s window, about 1.2-1.4 s for
whisper-small on an i5-1340P even for a 1 s command. whisper.cpp can shrink that window
(``-ac``, audio context) to the clip's length, which made commands about 3x faster in
benchmarks/results/whispercpp-commands-2026-12-29.md with the same or better accuracy.

Nothing is downloaded here. The engine and models are installed by hand (see docs/speech.md):

  <data>/engines/whisper.cpp/<build>/whisper-cli.exe (or <build>/Release/whisper-cli.exe)
  <data>/models/whisper-ggml/ggml-<size>-q8_0.bin, ggml-te-small-q8_0.bin, ggml-hi-small-q8_0.bin

Each utterance runs whisper-cli once (the model loads in about 0.3 s from the OS file cache);
whisper-server cannot change the audio window per request. Any failure raises, and the caller
falls back to faster-whisper.
"""
from __future__ import annotations

import math
import os
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np

SR = 16000
FULL_CTX = 1500  # 30 s: 50 encoder frames per second
NO_WINDOW = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW: no console flash


class WhisperCppError(RuntimeError):
    pass


def audio_ctx(seconds: float, min_ctx: int = 384) -> int:
    """Encoder frames for a clip: its length plus 2 s of margin, in steps of 64, at least min_ctx.
    384 frames cover 7.7 s; a longer clip gets a longer window, up to the full 30 s."""
    if min_ctx <= 0:
        return FULL_CTX
    need = int(math.ceil((seconds + 2.0) * 50 / 64) * 64)
    return min(FULL_CTX, max(min_ctx, need))


def find_cli(engines_dir: Path) -> Path | None:
    """The newest installed whisper-cli (CPU build), or None."""
    root = engines_dir / "whisper.cpp"
    if not root.is_dir():
        return None
    found = sorted(list(root.glob("*/whisper-cli.exe")) + list(root.glob("*/Release/whisper-cli.exe"))
                   + list(root.glob("*/whisper-cli")), key=lambda p: p.stat().st_mtime, reverse=True)
    # The plain CPU build measured as fast as the BLAS one; prefer it when both exist.
    found.sort(key=lambda p: "blas" in str(p).lower())
    return found[0] if found else None


class WhisperCpp:
    def __init__(self, cli: Path, models_dir: Path, threads: int = 4, min_ctx: int = 384) -> None:
        self.cli = cli
        self.models_dir = models_dir  # <data>/models/whisper-ggml
        self.threads = threads
        self.min_ctx = min_ctx

    @classmethod
    def discover(cls, data_models_root: Path, threads: int = 4, min_ctx: int = 384) -> "WhisperCpp | None":
        cli = find_cli(data_models_root.parent / "engines")
        ggml = data_models_root / "whisper-ggml"
        if cli is None or not ggml.is_dir():
            return None
        return cls(cli, ggml, threads, min_ctx)

    def model_path(self, name: str) -> Path | None:
        """name: a size ("small", "base") or a language model ("te-small", "hi-small")."""
        p = self.models_dir / f"ggml-{name}-q8_0.bin"
        return p if p.is_file() else None

    def transcribe(self, audio: np.ndarray, language: str, model: Path, prompt: str | None = None) -> str:
        dur = len(audio) / SR
        pcm = (np.clip(audio, -1.0, 1.0) * 32767).astype("<i2").tobytes()
        fd, wav = tempfile.mkstemp(prefix="kocherla-stt-", suffix=".wav")
        os.close(fd)
        try:
            with wave.open(wav, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(SR)
                w.writeframes(pcm)
            cmd = [str(self.cli), "-m", str(model), "-f", wav, "-l", language, "-t", str(self.threads),
                   "-bs", "1", "-bo", "1", "-nt", "-np", "-ac", str(audio_ctx(dur, self.min_ctx))]
            if prompt:
                cmd += ["--prompt", prompt]
            try:
                p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                                   timeout=max(15.0, dur * 4), creationflags=NO_WINDOW)
            except (OSError, subprocess.TimeoutExpired) as e:
                raise WhisperCppError(f"whisper-cli did not run: {e}") from e
            if p.returncode != 0:
                raise WhisperCppError(f"whisper-cli exit {p.returncode}: {p.stderr.strip()[-300:]}")
            return " ".join(line.strip() for line in p.stdout.splitlines() if line.strip()).strip()
        finally:
            try:
                os.unlink(wav)
            except OSError:
                pass

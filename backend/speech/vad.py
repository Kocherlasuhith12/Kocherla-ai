"""Streaming voice activity detection and utterance end-pointing.

Uses the Silero VAD v6 ONNX model bundled with faster-whisper (no extra
download). Audio is 16 kHz mono float32, processed in 512-sample (32 ms) frames.
"""
from __future__ import annotations

import os
from collections import deque
from dataclasses import dataclass

import numpy as np

SR = 16000
FRAME = 512  # 32 ms at 16 kHz
CONTEXT = 64


class StreamingVAD:
    def __init__(self) -> None:
        import onnxruntime
        from faster_whisper.vad import get_assets_path

        opts = onnxruntime.SessionOptions()
        opts.inter_op_num_threads = 1
        opts.intra_op_num_threads = 1
        opts.log_severity_level = 4
        self.session = onnxruntime.InferenceSession(
            os.path.join(get_assets_path(), "silero_vad_v6.onnx"),
            providers=["CPUExecutionProvider"], sess_options=opts)
        self.reset()

    def reset(self) -> None:
        self.h = np.zeros((1, 1, 128), dtype=np.float32)
        self.c = np.zeros((1, 1, 128), dtype=np.float32)
        self.context = np.zeros(CONTEXT, dtype=np.float32)

    def __call__(self, frame: np.ndarray) -> float:
        """Speech probability for one 512-sample float32 frame."""
        x = np.concatenate([self.context, frame]).reshape(1, -1).astype(np.float32)
        prob, self.h, self.c = self.session.run(None, {"input": x, "h": self.h, "c": self.c})
        self.context = frame[-CONTEXT:]
        return float(np.asarray(prob).reshape(-1)[0])


@dataclass
class EndpointConfig:
    start_threshold: float = 0.5
    end_threshold: float = 0.35
    start_frames: int = 3  # ~96 ms of speech to open an utterance
    # Silence that closes an utterance. 700 ms cut people off while they paused to think ("Can
    # you...", "My mobile." in real use, 2026-12-31); 1000 ms costs 0.3 s per reply. A sentence that
    # still sounds unfinished gets more time in the voice session (backend/voice/hearing.py).
    end_silence_ms: int = 1000
    # A pause this long gives a "pause" event with the recording so far, so that speech-to-text can start
    # before the turn is over (0 = no such event). It ends nothing: only end_silence_ms does.
    pause_ms: int = 0
    preroll_ms: int = 600  # speech just before VAD is sure (and words said as a reply ends) is kept
    max_utterance_s: float = 20.0
    min_utterance_ms: int = 250


class Endpointer:
    """Turns a stream of (frame, prob) into complete utterances.

    ``push`` returns a list of events: ("start", None) when speech begins, ("pause", audio so far) when
    ``pause_ms`` is set and the speaker pauses, and ("end", audio) when an utterance is complete.
    """

    def __init__(self, cfg: EndpointConfig | None = None) -> None:
        self.cfg = cfg or EndpointConfig()
        self.preroll: deque[np.ndarray] = deque(maxlen=max(1, self.cfg.preroll_ms * SR // 1000 // FRAME))
        self.active = False
        self.frames: list[np.ndarray] = []
        self.speech_run = 0
        self.silence_run = 0
        self.forced = False  # push-to-talk: ignore VAD end-pointing
        self.speech_frames = 0
        self.last_speech_s = 0.0  # seconds of clear speech in the utterance just finished (not noise)
        self.last_silence_s = 0.0  # seconds of silence it ended with
        self.paused = False  # it ended in a pause that gave a "pause" event (not by being too long)

    @property
    def _end_frames(self) -> int:
        return max(1, self.cfg.end_silence_ms * SR // 1000 // FRAME)

    @property
    def _pause_frames(self) -> int:
        return max(1, self.cfg.pause_ms * SR // 1000 // FRAME) if self.cfg.pause_ms else 0

    def force_start(self) -> None:
        self.forced = True
        if not self.active:
            self.active = True
            self.frames = list(self.preroll)

    def force_end(self) -> np.ndarray | None:
        self.forced = False
        return self._finish()

    def cancel(self) -> None:
        self.active = False
        self.forced = False
        self.frames = []
        self.speech_run = self.silence_run = 0
        self.speech_frames = 0

    def _finish(self) -> np.ndarray | None:
        audio = np.concatenate(self.frames) if self.frames else None
        self.last_speech_s = self.speech_frames * FRAME / SR
        self.last_silence_s = self.silence_run * FRAME / SR
        self.paused = 0 < self._pause_frames <= self.silence_run
        self.cancel()
        if audio is None or len(audio) < self.cfg.min_utterance_ms * SR // 1000:
            return None
        return audio

    def push(self, frame: np.ndarray, prob: float) -> list[tuple[str, np.ndarray | None]]:
        events: list[tuple[str, np.ndarray | None]] = []
        if not self.active:
            self.preroll.append(frame)
            self.speech_run = self.speech_run + 1 if prob >= self.cfg.start_threshold else 0
            if self.speech_run >= self.cfg.start_frames:
                self.active = True
                self.frames = list(self.preroll)
                self.silence_run = 0
                self.speech_frames = self.speech_run
                events.append(("start", None))
            return events
        self.frames.append(frame)
        if prob >= self.cfg.start_threshold:
            self.speech_frames += 1
        if self.forced:
            if len(self.frames) * FRAME / SR >= self.cfg.max_utterance_s * 3:
                events.append(("end", self.force_end()))
            return events
        self.silence_run = self.silence_run + 1 if prob < self.cfg.end_threshold else 0
        too_long = len(self.frames) * FRAME / SR >= self.cfg.max_utterance_s
        if self.silence_run >= self._end_frames or too_long:
            audio = self._finish()
            events.append(("end", audio))
        elif self.silence_run and self.silence_run == self._pause_frames:
            events.append(("pause", np.concatenate(self.frames)))
        return events


def pcm16_to_float(buf: bytes) -> np.ndarray:
    return np.frombuffer(buf, dtype=np.int16).astype(np.float32) / 32768.0


def float_to_pcm16(x: np.ndarray) -> bytes:
    return (np.clip(x, -1.0, 1.0) * 32767.0).astype(np.int16).tobytes()

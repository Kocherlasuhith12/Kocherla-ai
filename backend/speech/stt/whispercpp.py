"""Offline speech-to-text with whisper.cpp (MIT), used for transcription when it is installed.

Why: CTranslate2 (faster-whisper) always encodes a full 30 s window, about 1.2-1.4 s for
whisper-small on an i5-1340P even for a 1 s command. whisper.cpp can shrink that window
(``-ac``, audio context) to the clip's length, which made commands about 3x faster in
benchmarks/results/whispercpp-commands-2026-12-29.md with the same or better accuracy.

Nothing is downloaded here. The engine and models are installed by hand (see docs/speech.md):

  <data>/engines/whisper.cpp/<build>/whisper-cli.exe (or <build>/Release/whisper-cli.exe)
  <data>/models/whisper-ggml/ggml-<size>-q8_0.bin, ggml-te-small-q8_0.bin, ggml-hi-small-q8_0.bin

Short clips go to resident whisper-server processes (one per model, bound to 127.0.0.1 on a free
port; the everyday model is started by warm() when the app starts, the Telugu / Hindi ones on first
use, and stop_idle() stops those again after idle minutes) whose window is fixed at ``min_ctx``: no process start
or model load per utterance. whisper-server cannot change the window per request, so a clip too
long for it runs whisper-cli once with a larger window. The base server also answers the language
check (language=auto, no temperature fallback). The servers are tied to a Windows job object, so
they end with the backend even if it is killed. Any failure raises, and the caller falls back to
faster-whisper.
"""
from __future__ import annotations

import http.client
import io
import json
import logging
import math
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import uuid
import wave
from pathlib import Path

import numpy as np

SR = 16000
FULL_CTX = 1500  # 30 s: 50 encoder frames per second
NO_WINDOW = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW: no console flash


log = logging.getLogger("kocherla.stt")


class WhisperCppError(RuntimeError):
    pass


def wav_bytes(audio: np.ndarray) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(audio, -1.0, 1.0) * 32767).astype("<i2").tobytes())
    return buf.getvalue()


_job_handle = None


def _tie_to_backend(proc: subprocess.Popen) -> None:
    """Windows: put the child in a job object that is closed when this process ends, however it
    ends, so no whisper-server is left running after the backend."""
    global _job_handle
    if os.name != "nt":
        return
    import ctypes
    from ctypes import wintypes as wt

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    if _job_handle is None:
        class Basic(ctypes.Structure):
            _fields_ = [("a", ctypes.c_int64), ("b", ctypes.c_int64), ("LimitFlags", wt.DWORD),
                        ("c", ctypes.c_size_t), ("d", ctypes.c_size_t), ("e", wt.DWORD),
                        ("f", ctypes.c_size_t), ("g", wt.DWORD), ("h", wt.DWORD)]

        class Extended(ctypes.Structure):
            _fields_ = [("basic", Basic), ("io", ctypes.c_uint64 * 6), ("i", ctypes.c_size_t),
                        ("j", ctypes.c_size_t), ("k", ctypes.c_size_t), ("l", ctypes.c_size_t)]

        k32.CreateJobObjectW.restype = wt.HANDLE
        job = k32.CreateJobObjectW(None, None)
        info = Extended()
        info.basic.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not job or not k32.SetInformationJobObject(wt.HANDLE(job), 9, ctypes.byref(info), ctypes.sizeof(info)):
            log.warning("whisper.cpp: no job object; servers are stopped on a clean exit only")
            return
        _job_handle = job
    k32.AssignProcessToJobObject(wt.HANDLE(_job_handle), wt.HANDLE(int(proc._handle)))  # type: ignore[attr-defined]


def _free_port() -> int:
    with socket.socket() as sk:
        sk.bind(("127.0.0.1", 0))
        return sk.getsockname()[1]


class WhisperServer:
    """One whisper-server with one model loaded, listening on 127.0.0.1 only."""

    def __init__(self, exe: Path, model: Path, threads: int, ctx: int, extra: tuple[str, ...] = ()) -> None:
        self.exe, self.model, self.threads, self.ctx, self.extra = exe, model, threads, ctx, extra
        self.proc: subprocess.Popen | None = None
        self.port = 0
        self.last_used = time.monotonic()
        self._lock = threading.Lock()

    def alive(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def start(self, wait_s: float = 30.0) -> None:
        with self._lock:
            if self.alive():
                return
            self.port = _free_port()
            cmd = [str(self.exe), "-m", str(self.model), "-t", str(self.threads), "-ac", str(self.ctx),
                   "-bs", "1", "-bo", "1", "--host", "127.0.0.1", "--port", str(self.port), *self.extra]
            self.proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                         stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)
            _tie_to_backend(self.proc)
            end = time.monotonic() + wait_s
            while time.monotonic() < end:
                if self.proc.poll() is not None:
                    raise WhisperCppError(f"whisper-server exited ({self.proc.returncode}) for {self.model.name}")
                try:
                    with socket.create_connection(("127.0.0.1", self.port), timeout=0.2):
                        return
                except OSError:
                    time.sleep(0.05)
            self.stop()
            raise WhisperCppError(f"whisper-server did not start for {self.model.name}")

    def infer(self, wav: bytes, language: str, prompt: str | None = None, timeout: float = 15.0,
              probabilities: bool = False) -> dict:
        """probabilities: ask for verbose_json, which adds language_probabilities but costs ~0.5 s
        (an extra language pass), so only the language check asks for it."""
        self.last_used = time.monotonic()
        if not self.alive():
            self.start()
        b = uuid.uuid4().hex
        fields = {"language": language, "response_format": "verbose_json" if probabilities else "json",
                  "temperature": "0"}
        if prompt:
            fields["prompt"] = prompt
        body = b"".join(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
                        for k, v in fields.items())
        body += (f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="a.wav"\r\n'
                 f"Content-Type: audio/wav\r\n\r\n").encode() + wav + f"\r\n--{b}--\r\n".encode()
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        try:
            conn.connect()
            # Headers and body go out as separate writes; without TCP_NODELAY, Nagle's algorithm and
            # the server's delayed ACK added ~0.5 s to every request (measured against curl).
            conn.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            conn.request("POST", "/inference", body, {"Content-Type": f"multipart/form-data; boundary={b}"})
            r = conn.getresponse()
            raw = r.read().decode("utf-8", "replace")
            if r.status != 200:
                raise WhisperCppError(f"whisper-server HTTP {r.status}: {raw[:200]}")
        except OSError as e:
            raise WhisperCppError(f"whisper-server request failed: {e}") from e
        finally:
            conn.close()
            self.last_used = time.monotonic()
        try:
            return json.loads(raw[: raw.rfind("}") + 1])
        except ValueError as e:
            raise WhisperCppError(f"whisper-server answer not JSON: {raw[:200]}") from e

    def stop(self) -> None:
        p, self.proc = self.proc, None
        if p is not None and p.poll() is None:
            p.terminate()
            try:
                p.wait(5)
            except subprocess.TimeoutExpired:
                p.kill()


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
    def __init__(self, cli: Path, models_dir: Path, threads: int = 6, min_ctx: int = 384,
                 use_servers: bool = True, lid_threads: int = 4) -> None:
        self.cli = cli
        self.models_dir = models_dir  # <data>/models/whisper-ggml
        self.threads = threads
        self.min_ctx = min_ctx
        # Transcription and the language check run side by side: measured 2026-12-29 on an
        # i5-1340P, 6 + 4 threads gave 0.80-0.99 s per command, 4 + 4 0.84-1.11 s, 6/8 + 2 1.1-1.3 s.
        self.lid_threads = lid_threads
        exe = cli.with_name("whisper-server.exe" if cli.suffix == ".exe" else "whisper-server")
        self.server_exe = exe if use_servers and exe.is_file() and min_ctx > 0 else None
        self._servers: dict[str, WhisperServer] = {}
        self._slock = threading.Lock()

    def _server(self, name: str, lid: bool = False) -> WhisperServer | None:
        if self.server_exe is None:
            return None
        key = name + (":lid" if lid else "")
        with self._slock:
            srv = self._servers.get(key)
            if srv is None:
                path = self.model_path(name)
                if path is None:
                    return None
                srv = self._servers[key] = WhisperServer(self.server_exe, path,
                                                         self.lid_threads if lid else self.threads, self.min_ctx,
                                                         ("-nt", "-nf") if lid else ("-nt",))
        return srv

    def warm(self, names: list[str], lid: str | None = "base") -> None:
        """Start the servers ahead of the first command (each loads its model once)."""
        for name, is_lid in [(lid, True)] * bool(lid) + [(n, False) for n in names]:
            srv = self._server(name, is_lid) if name else None
            if srv is not None:
                try:
                    srv.start()
                except (OSError, WhisperCppError) as e:
                    log.warning("whisper.cpp server for %s not started: %s", name, e)

    def stop_idle(self, idle_s: float, keep: set[str]) -> list[str]:
        """Stop servers unused for idle_s seconds to free their memory, except the models in keep
        (the everyday ones). A stopped server starts again on its next request (about 1-2 s)."""
        now = time.monotonic()
        with self._slock:
            idle = [(k, s) for k, s in self._servers.items()
                    if k.split(":")[0] not in keep and s.alive() and now - s.last_used > idle_s]
        for _k, srv in idle:
            srv.stop()
        return [k for k, _s in idle]

    def running(self) -> list[str]:
        with self._slock:
            return [k for k, s in self._servers.items() if s.alive()]

    def close(self) -> None:
        with self._slock:
            servers, self._servers = list(self._servers.values()), {}
        for srv in servers:
            srv.stop()

    def fits_server(self, seconds: float) -> bool:
        return audio_ctx(seconds, self.min_ctx) <= self.min_ctx

    def detect(self, audio: np.ndarray, allowed: list[str], model: str = "base") -> tuple[str, float, dict] | None:
        """Language ID on the base server: (language, probability, candidates), restricted to the
        allowed languages and renormalised like the faster-whisper ranking; None if unavailable."""
        srv = self._server(model, lid=True)
        if srv is None or not self.fits_server(len(audio) / SR):
            return None
        probs = srv.infer(wav_bytes(audio), "auto", probabilities=True).get("language_probabilities") or {}
        cands = {k: float(probs.get(k, 0.0)) for k in allowed}
        total = sum(cands.values())
        if total <= 0:
            return None
        cands = {k: round(v / total, 4) for k, v in sorted(cands.items(), key=lambda kv: -kv[1])}
        lang = next(iter(cands))
        return lang, cands[lang], cands

    @classmethod
    def discover(cls, data_models_root: Path, threads: int = 6, min_ctx: int = 384,
                 use_servers: bool = True, lid_threads: int = 4) -> "WhisperCpp | None":
        cli = find_cli(data_models_root.parent / "engines")
        ggml = data_models_root / "whisper-ggml"
        if cli is None or not ggml.is_dir():
            return None
        return cls(cli, ggml, threads, min_ctx, use_servers, lid_threads)

    def model_path(self, name: str) -> Path | None:
        """name: a size ("small", "base") or a language model ("te-small", "hi-small")."""
        p = self.models_dir / f"ggml-{name}-q8_0.bin"
        return p if p.is_file() else None

    def transcribe(self, audio: np.ndarray, language: str, model: Path, prompt: str | None = None) -> str:
        dur = len(audio) / SR
        name = model.name.removeprefix("ggml-").removesuffix("-q8_0.bin") if isinstance(model, Path) else None
        srv = self._server(name) if name and self.fits_server(dur) else None
        if srv is not None:
            return srv.infer(wav_bytes(audio), language, prompt, timeout=max(15.0, dur * 4)).get("text", "").strip()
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

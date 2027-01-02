"""Start and stop llama.cpp's llama-server for the "llamacpp" engine (optional, off by default).

With ``KOCHERLA_LLAMACPP_MANAGED=true`` the backend starts llama-server when it starts and stops
it when it stops. Nothing is downloaded here: the engine must already be installed with
``scripts/llama_server.py install`` (official GitHub release, SHA-256 checked), under
``<data_dir>/engines/llama.cpp/<build>-<variant>/``. The server binds to a loopback address only.

``llamacpp_model`` is a GGUF path or ``ollama:NAME:TAG``, which reuses the GGUF that Ollama
already stored, so no second copy of the model is downloaded. Measured on this laptop
(docs/engines.md): the "vulkan" build on the Intel iGPU reads KOCHERLA's voice prompt about
twice as fast as the CPU, with the same decode speed.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

import httpx

log = logging.getLogger("kocherla.llamacpp")
LOOPBACK = {"127.0.0.1", "localhost", "::1"}
VARIANTS = ("cpu", "vulkan")


def engines_dir(data_dir: Path) -> Path:
    return data_dir / "engines" / "llama.cpp"


def ollama_gguf(ref: str) -> Path:
    """The GGUF file Ollama stored for NAME:TAG (its 'model' layer)."""
    name, _, tag = ref.partition(":")
    base = Path(os.environ.get("OLLAMA_MODELS") or Path.home() / ".ollama" / "models")
    manifest = base / "manifests" / "registry.ollama.ai" / "library" / name / (tag or "latest")
    layers = json.loads(manifest.read_text(encoding="utf-8"))["layers"]
    digest = next(lay["digest"] for lay in layers if lay["mediaType"] == "application/vnd.ollama.image.model")
    return base / "blobs" / digest.replace(":", "-")


def resolve_model(model: str) -> Path:
    return ollama_gguf(model[len("ollama:"):]) if model.startswith("ollama:") else Path(model)


def model_alias(model: str) -> str:
    """The model id llama-server reports, which KOCHERLA's Models page lists."""
    return model[len("ollama:"):] if model.startswith("ollama:") else Path(model).stem


def find_server(data_dir: Path, variant: str) -> Path | None:
    hits = sorted(engines_dir(data_dir).glob(f"*-{variant}/llama-server.exe"))
    return hits[-1] if hits else None


KV_CACHE_TYPES = ("f16", "q8_0")


def build_command(server: Path, gguf: Path, alias: str, host: str, port: int, *, variant: str,
                  threads: int, ctx: int, kv_cache: str = "f16") -> list[str]:
    if host not in LOOPBACK:
        raise ValueError("llama-server is only started on a loopback address")
    if variant not in VARIANTS:
        raise ValueError(f"variant must be one of {VARIANTS}")
    if kv_cache not in KV_CACHE_TYPES:
        raise ValueError(f"kv_cache must be one of {KV_CACHE_TYPES}")
    cmd = [str(server), "-m", str(gguf), "--host", host, "--port", str(port), "-c", str(ctx),
           "-t", str(threads), "--alias", alias, "--jinja"]
    if variant != "cpu":
        cmd += ["-ngl", "999"]  # every layer on the GPU
    if kv_cache != "f16":
        # The conversation memory (KV cache) stored at 8 bits instead of 16: about half its size.
        # A quantized V cache needs flash attention.
        cmd += ["-fa", "on", "-ctk", kv_cache, "-ctv", kv_cache]
    # Text the model has read once is not read again. Without --swa-full, gemma3 keeps only a sliding
    # window of it, and the engine read KOCHERLA's instructions and the whole conversation again for
    # most questions. Measured 2026-12-31 (docs/voice-latency.md): first word of a new question
    # 2.5-4 s -> 0.4 s, with the same graphics memory.
    # --cache-ram 0: no second copy of old prompts in RAM; with one, every new question would empty
    # the other slots. -sps 0.5: a prompt takes over a slot only when half of it is already there, so
    # the English, Telugu and Hindi instructions each keep their own slot.
    cmd += ["--swa-full", "--cache-ram", "0", "-sps", "0.5"]
    # Web pages open in a browser on this computer get a 403 (by default any page may use the server).
    cmd += ["--cors-origins", "localhost"]
    return cmd


def _kill_with_parent(proc: subprocess.Popen) -> object | None:
    """Windows: put the child in a job object that is closed when this process ends, however it
    ends (a hard kill, or uvicorn --reload replacing the worker), so llama-server is never left
    running on its own. Returns the job handle, which must stay open while the child runs."""
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateJobObjectW.restype = wintypes.HANDLE
    k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    k32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]

    class BasicLimits(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                    ("SchedulingClass", wintypes.DWORD)]

    class IoCounters(ctypes.Structure):
        _fields_ = [(n, ctypes.c_uint64) for n in ("ReadOps", "WriteOps", "OtherOps",
                                                   "ReadBytes", "WriteBytes", "OtherBytes")]

    class ExtendedLimits(ctypes.Structure):
        _fields_ = [("Basic", BasicLimits), ("Io", IoCounters), ("ProcessMemoryLimit", ctypes.c_size_t),
                    ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                    ("PeakJobMemoryUsed", ctypes.c_size_t)]

    job = k32.CreateJobObjectW(None, None)
    if not job:
        return None
    info = ExtendedLimits()
    info.Basic.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    ok = k32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info))  # 9 = extended limits
    handle = k32.OpenProcess(0x0101, False, proc.pid)  # PROCESS_SET_QUOTA | PROCESS_TERMINATE
    if ok and handle:
        ok = k32.AssignProcessToJobObject(job, handle)
    if handle:
        k32.CloseHandle(handle)
    if not ok:
        log.warning("could not tie llama-server to the backend's lifetime (error %s)", ctypes.get_last_error())
        k32.CloseHandle(job)
        return None
    return job


LOADING_S = 180.0  # a server that still does not answer after this long is not "getting ready" any more


class ManagedLlamaServer:
    """One llama-server child process owned by the backend."""

    def __init__(self, settings) -> None:
        self.settings = settings
        self.proc: subprocess.Popen | None = None
        self.error: str | None = None
        self._job = None  # Windows job handle; closing it (or this process ending) ends the child
        # Idle sleep (Settings > "Free AI model memory when idle"): stopped to free its RAM, started
        # again by wake() on the next question.
        self.asleep_idle = False
        self.last_used = time.monotonic()
        self.started_at = 0.0
        self._wake_lock: asyncio.Lock | None = None

    @property
    def alias(self) -> str:
        return model_alias(self.settings.llamacpp_model)

    def running(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    @property
    def asleep(self) -> bool:
        """It was started, and is not running now: stopped while idle, or it ended by itself (a graphics driver that
        was reset, no memory left). The next question starts it again."""
        return self.asleep_idle or self.proc is not None and self.proc.poll() is not None

    @property
    def loading(self) -> bool:
        """Started a moment ago: no answer yet means that the model is still being read, not that something is wrong."""
        return self.running() and time.monotonic() - self.started_at < LOADING_S

    def touch(self) -> None:
        self.last_used = time.monotonic()

    def idle_s(self) -> float:
        return time.monotonic() - self.last_used

    def sleep(self) -> bool:
        """Stop the server to free its memory; wake() starts it again. False if it was not running."""
        if self.asleep or not self.running():
            return False
        self.stop()
        self.asleep_idle = True
        log.info("llama-server stopped after %.0f idle minutes (frees its memory)", self.idle_s() / 60)
        return True

    async def wake(self, timeout_s: float = 120.0) -> bool:
        """Start a sleeping server and wait until its model is loaded. True if it was woken."""
        self.touch()
        if not self.asleep:
            return False
        if self._wake_lock is None:
            self._wake_lock = asyncio.Lock()
        async with self._wake_lock:
            if not self.asleep:  # another request woke it meanwhile
                return False
            t0 = time.monotonic()
            if not self.asleep_idle:
                log.warning("llama-server ended by itself (exit code %s); starting it again", self.proc.poll())
                self.asleep_idle = True  # other questions wait for it too
            if not await asyncio.to_thread(self.start):
                raise RuntimeError(self.error or "llama-server did not start")
            if await self.wait_ready(timeout_s):
                self.asleep_idle = False
                self.touch()
                log.info("llama-server woken in %.1f s", time.monotonic() - t0)
                return True
            self.stop()
            raise RuntimeError(f"llama-server did not load the model within {timeout_s:.0f} s")

    async def wait_ready(self, timeout_s: float = 120.0) -> bool:
        """Wait until the started server has loaded its model; False if it takes longer than that."""
        t0 = time.monotonic()
        base = self.settings.llamacpp_url.rstrip("/").removesuffix("/v1")
        async with httpx.AsyncClient(timeout=2.0) as c:
            while time.monotonic() - t0 < timeout_s:
                if not self.running():
                    raise RuntimeError("llama-server exited while loading the model")
                try:
                    if (await c.get(base + "/health")).status_code == 200:  # 503 while loading
                        return True
                except httpx.HTTPError:
                    pass
                await asyncio.sleep(0.25)
        return False

    def command(self) -> list[str]:
        s = self.settings
        url = urlparse(s.llamacpp_url)
        server = find_server(s.data_dir, s.llamacpp_variant)
        if server is None:
            raise FileNotFoundError(f"llama.cpp ({s.llamacpp_variant}) is not installed; run "
                                    f"python scripts/llama_server.py install --variant {s.llamacpp_variant}")
        gguf = resolve_model(s.llamacpp_model)
        if not gguf.exists():
            raise FileNotFoundError(f"model file not found: {gguf}")
        return build_command(server, gguf, model_alias(s.llamacpp_model), url.hostname or "", url.port or 8080,
                             variant=s.llamacpp_variant, threads=s.num_threads, ctx=s.num_ctx,
                             kv_cache=s.llamacpp_kv_cache)

    def start(self) -> bool:
        try:
            cmd = self.command()
        except (OSError, ValueError, KeyError, StopIteration) as e:
            self.error = str(e)
            log.warning("managed llama-server not started: %s", e)
            return False
        logs = self.settings.data_dir.parent / "logs"
        logs.mkdir(parents=True, exist_ok=True)
        out = open(logs / "llama-server.log", "wb")  # noqa: SIM115 (kept open for the child)
        flags = 0x0800_0000 if sys.platform == "win32" else 0  # CREATE_NO_WINDOW
        self.proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
                                     creationflags=flags)
        self.started_at = time.monotonic()
        out.close()
        self._job = _kill_with_parent(self.proc)
        log.info("started llama-server (pid %s): %s", self.proc.pid, " ".join(cmd))
        return True

    def stop(self) -> None:
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None
        if self._job:
            import ctypes

            from ctypes import wintypes

            close = ctypes.WinDLL("kernel32").CloseHandle
            close.argtypes = [wintypes.HANDLE]
            close(self._job)
            self._job = None

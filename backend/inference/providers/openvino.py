"""Intel OpenVINO GenAI adapter (EXPERIMENTAL, optional).

Runs OpenVINO IR text models on the CPU or the Intel iGPU ("GPU"). Needs the optional
``openvino-genai`` package (requirements-openvino.txt) and a model folder
``<data_dir>/models/openvino/<model>/openvino_model.xml``. Image+text (VLM) exports, which put
their weights in ``openvino_language_model.xml``, are not supported by this adapter.
Measured speed against Ollama is in docs/engines.md (scripts/bench_llm.py).
"""
from __future__ import annotations

import asyncio
import gc
import threading
import time
from pathlib import Path
from typing import AsyncIterator

from ..base import (
    Capabilities,
    ChatMessage,
    merge_system,
    GenerationOptions,
    HealthStatus,
    InferenceError,
    InferenceProvider,
    ModelInfo,
    StreamChunk,
)
from ..textfilter import ThinkStripper

DEVICES = ("CPU", "GPU", "AUTO")


class OpenVINOProvider(InferenceProvider):
    name = "openvino"
    capabilities = Capabilities(
        streaming=True, load_unload=True, list_models=True, cancel=True, metrics=True,
        platforms=("windows", "linux"),
        notes="Experimental. Optional `openvino-genai` package and OpenVINO IR text models. "
              "Runs on the CPU or the Intel iGPU (setting openvino_device).",
    )

    def __init__(self, models_dir: Path, device: str = "CPU", cache_dir: Path | None = None) -> None:
        super().__init__()
        device = device.upper()
        if device not in DEVICES:
            raise ValueError(f"openvino device must be one of {DEVICES}, got {device!r}")
        self.models_dir = models_dir / "openvino"
        self.device = device
        self.cache_dir = cache_dir
        self._pipes: dict[str, object] = {}
        self._locks: dict[str, threading.Lock] = {}

    def _genai(self):
        try:
            import openvino_genai  # type: ignore
        except ImportError:
            return None
        return openvino_genai

    def _model_dirs(self) -> list[Path]:
        if not self.models_dir.exists():
            return []
        return sorted(p.parent for p in self.models_dir.glob("*/openvino_model.xml"))

    async def health_check(self) -> HealthStatus:
        mod = self._genai()
        if mod is None:
            return HealthStatus(self.name, False, "openvino-genai is not installed (optional engine)")
        n = len(self._model_dirs())
        return HealthStatus(self.name, n > 0, f"{n} OpenVINO model(s) in {self.models_dir}, device {self.device}",
                            getattr(mod, "__version__", None))

    async def list_models(self) -> list[ModelInfo]:
        return [ModelInfo(id=d.name, provider=self.name, loaded=d.name in self._pipes,
                          size_bytes=sum(f.stat().st_size for f in d.glob("*.bin")))
                for d in self._model_dirs()]

    async def load_model(self, model: str) -> dict:
        mod = self._genai()
        if mod is None:
            raise InferenceError(self.name, "openvino-genai is not installed")
        path = (self.models_dir / model).resolve()
        if self.models_dir.resolve() not in path.parents or not (path / "openvino_model.xml").exists():
            raise InferenceError(self.name, f"no OpenVINO text model named {model!r} in {self.models_dir}")
        props = {}
        if self.cache_dir is not None:  # compiled-model cache: later GPU loads skip compilation
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            props["CACHE_DIR"] = str(self.cache_dir)
        t0 = time.perf_counter()
        self._pipes[model] = await asyncio.to_thread(mod.LLMPipeline, str(path), self.device, **props)
        self._locks.setdefault(model, threading.Lock())
        return {"model": model, "device": self.device, "load_time_s": round(time.perf_counter() - t0, 3)}

    async def unload_model(self, model: str) -> dict:
        lock = self._locks.get(model)
        if lock is not None:
            await asyncio.to_thread(lock.acquire)  # never free a pipeline mid-generation
            try:
                self._pipes.pop(model, None)
            finally:
                lock.release()
        gc.collect()
        return {"model": model, "unloaded": True}

    async def stream_generate(
        self, model: str, messages: list[ChatMessage], options: GenerationOptions, request_id: str
    ) -> AsyncIterator[StreamChunk]:
        if model not in self._pipes:
            await self.load_model(model)
        pipe, lock = self._pipes[model], self._locks[model]
        mod = self._genai()
        cancel = self._cancel_event(request_id)
        loop = asyncio.get_running_loop()
        q: asyncio.Queue = asyncio.Queue()
        result: dict = {}

        def streamer(sub: str) -> bool:
            loop.call_soon_threadsafe(q.put_nowait, sub)
            return cancel.is_set()  # True tells OpenVINO to stop

        def run() -> None:
            try:
                cfg = mod.GenerationConfig()
                cfg.max_new_tokens = options.max_tokens
                cfg.do_sample = options.temperature > 0
                if cfg.do_sample:
                    cfg.temperature = options.temperature
                    cfg.top_p = options.top_p
                cfg.repetition_penalty = options.repeat_penalty
                if options.stop:
                    cfg.stop_strings = set(options.stop)
                history = mod.ChatHistory([{"role": m.role, "content": m.content} for m in merge_system(messages)])
                # Chat templates with a thinking switch (Qwen3) read this; others ignore it.
                history.set_extra_context({"enable_thinking": bool(options.think)})
                with lock:  # one generation at a time per loaded model
                    res = pipe.generate(history, cfg, streamer)
                pm = res.perf_metrics
                result.update(prompt_tokens=pm.get_num_input_tokens(),
                              completion_tokens=pm.get_num_generated_tokens(),
                              engine_ttft_s=round(pm.get_ttft().mean / 1000, 3),
                              tokens_per_s=round(pm.get_throughput().mean, 2))
                loop.call_soon_threadsafe(q.put_nowait, None)
            except Exception as e:  # noqa: BLE001
                loop.call_soon_threadsafe(q.put_nowait, e)

        stripper = ThinkStripper()
        t0 = time.perf_counter()
        ttft = None
        threading.Thread(target=run, daemon=True, name=f"openvino-{request_id[:8]}").start()
        try:
            while True:
                item = await q.get()
                if item is None:
                    break
                if isinstance(item, Exception):
                    raise InferenceError(self.name, str(item))
                text = stripper.feed(item)
                if text:
                    if ttft is None:
                        ttft = time.perf_counter() - t0
                    yield StreamChunk(text=text)
        finally:
            self._release(request_id)
        tail = stripper.flush()
        if tail:
            yield StreamChunk(text=tail)
        if cancel.is_set():
            yield StreamChunk(done=True, metrics={"cancelled": True, "provider": self.name})
            return
        yield StreamChunk(done=True, metrics={"provider": self.name, "model": model, "device": self.device,
                                              "ttft_s": round(ttft, 3) if ttft else None,
                                              "wall_s": round(time.perf_counter() - t0, 3), **result})

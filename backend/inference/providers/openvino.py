"""Intel OpenVINO GenAI adapter (EXPERIMENTAL, not yet benchmarked).

OpenVINO can target the Iris Xe iGPU, but no acceleration is claimed until
``scripts/bench_llm.py`` has compared it against Ollama on this machine.
The adapter works only if ``openvino-genai`` is installed and an OpenVINO IR
model directory exists under ``<data_dir>/models/openvino/<model>``.
"""
from __future__ import annotations

import asyncio
import threading
import time
from pathlib import Path
from typing import AsyncIterator

from ..base import (
    Capabilities,
    ChatMessage,
    GenerationOptions,
    HealthStatus,
    InferenceError,
    InferenceProvider,
    ModelInfo,
    StreamChunk,
)


class OpenVINOProvider(InferenceProvider):
    name = "openvino"
    capabilities = Capabilities(
        streaming=True, load_unload=True, list_models=True, cancel=True, metrics=False,
        platforms=("windows", "linux"),
        notes="Experimental. Requires `pip install openvino-genai` and converted IR models. Not benchmarked yet.",
    )

    def __init__(self, models_dir: Path, device: str = "CPU") -> None:
        super().__init__()
        self.models_dir = models_dir / "openvino"
        self.device = device
        self._pipes: dict[str, object] = {}

    def _genai(self):
        try:
            import openvino_genai  # type: ignore
        except ImportError:
            return None
        return openvino_genai

    async def health_check(self) -> HealthStatus:
        mod = self._genai()
        if mod is None:
            return HealthStatus(self.name, False, "openvino-genai is not installed")
        n = len(list(self.models_dir.glob("*/openvino_model.xml"))) if self.models_dir.exists() else 0
        return HealthStatus(self.name, n > 0, f"{n} OpenVINO IR model(s) in {self.models_dir}",
                            getattr(mod, "__version__", None))

    async def list_models(self) -> list[ModelInfo]:
        if not self.models_dir.exists():
            return []
        return [ModelInfo(id=p.parent.name, provider=self.name, loaded=p.parent.name in self._pipes)
                for p in self.models_dir.glob("*/openvino_model.xml")]

    async def load_model(self, model: str) -> dict:
        mod = self._genai()
        if mod is None:
            raise InferenceError(self.name, "openvino-genai is not installed")
        path = self.models_dir / model
        if not (path / "openvino_model.xml").exists():
            raise InferenceError(self.name, f"no IR model at {path}")
        t0 = time.perf_counter()
        self._pipes[model] = await asyncio.to_thread(mod.LLMPipeline, str(path), self.device)
        return {"model": model, "load_time_s": round(time.perf_counter() - t0, 3)}

    async def unload_model(self, model: str) -> dict:
        self._pipes.pop(model, None)
        return {"model": model, "unloaded": True}

    async def stream_generate(
        self, model: str, messages: list[ChatMessage], options: GenerationOptions, request_id: str
    ) -> AsyncIterator[StreamChunk]:
        if model not in self._pipes:
            await self.load_model(model)
        pipe = self._pipes[model]
        cancel = self._cancel_event(request_id)
        loop = asyncio.get_running_loop()
        q: asyncio.Queue = asyncio.Queue()
        stop = threading.Event()

        def streamer(sub: str) -> bool:
            loop.call_soon_threadsafe(q.put_nowait, sub)
            return stop.is_set()  # True tells OpenVINO to stop

        def run() -> None:
            try:
                mod = self._genai()
                cfg = mod.GenerationConfig()
                cfg.max_new_tokens = options.max_tokens
                cfg.temperature = options.temperature
                cfg.top_p = options.top_p
                cfg.do_sample = options.temperature > 0
                history = mod.ChatHistory([{"role": m.role, "content": m.content} for m in messages]) \
                    if hasattr(mod, "ChatHistory") else "\n".join(f"{m.role}: {m.content}" for m in messages)
                pipe.generate(history, cfg, streamer)
                loop.call_soon_threadsafe(q.put_nowait, None)
            except Exception as e:  # noqa: BLE001
                loop.call_soon_threadsafe(q.put_nowait, e)

        t0 = time.perf_counter()
        ttft = None
        threading.Thread(target=run, daemon=True).start()
        try:
            while True:
                item = await q.get()
                if cancel.is_set():
                    stop.set()
                if item is None:
                    break
                if isinstance(item, Exception):
                    raise InferenceError(self.name, str(item))
                if ttft is None:
                    ttft = time.perf_counter() - t0
                yield StreamChunk(text=item)
        finally:
            self._release(request_id)
        yield StreamChunk(done=True, metrics={"provider": self.name, "model": model,
                                              "ttft_s": round(ttft, 3) if ttft else None,
                                              "wall_s": round(time.perf_counter() - t0, 3)})

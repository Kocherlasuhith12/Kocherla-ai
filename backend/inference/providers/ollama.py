"""Ollama adapter (default desktop engine) using the native /api endpoints."""
from __future__ import annotations

import json
import time
from typing import AsyncIterator

import httpx

from ..base import (
    shared_ssl_context,
    Capabilities,
    ChatMessage,
    GenerationOptions,
    HealthStatus,
    InferenceError,
    InferenceProvider,
    ModelInfo,
    ProviderUnavailable,
    StreamChunk,
)
from ..textfilter import ThinkStripper


class OllamaProvider(InferenceProvider):
    name = "ollama"
    capabilities = Capabilities(
        streaming=True, load_unload=True, list_models=True, cancel=True, metrics=True,
        embeddings=True, platforms=("windows", "macos", "linux"),
        notes="Native Ollama API. Reports engine-measured token counts and durations.",
    )

    def __init__(self, base_url: str, keep_alive: str = "10m", timeout_s: float = 180.0,
                 num_ctx: int | None = None, num_threads: int | None = None) -> None:
        super().__init__()
        self.base_url = base_url.rstrip("/")
        self.keep_alive = keep_alive
        # Runtime options used whenever a request does not set its own. Ollama reloads the
        # model when num_ctx or num_thread differ from the loaded runner's (measured
        # 2026-12-29, gemma3:4b: 6.5 s per reload), so every request and every preload
        # must send the same values.
        self.runtime: dict = {**({"num_ctx": num_ctx} if num_ctx else {}),
                              **({"num_thread": num_threads} if num_threads else {})}
        self.timeout = httpx.Timeout(timeout_s, connect=3.0)
        self._model_caps: dict[str, list[str]] = {}
        # Models observed emitting reasoning even with think=false (orphan
        # "</think>" in content). For these we request think=true so Ollama moves
        # the reasoning into a separate field that is discarded.
        self.always_think: set[str] = set()

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(base_url=self.base_url, timeout=self.timeout, verify=shared_ssl_context())

    async def health_check(self) -> HealthStatus:
        try:
            async with self._client() as c:
                r = await c.get("/api/version", timeout=3.0)
                r.raise_for_status()
                return HealthStatus(self.name, True, "running", r.json().get("version"))
        except Exception as e:  # noqa: BLE001 - any failure means unavailable
            return HealthStatus(self.name, False, f"not reachable at {self.base_url}: {type(e).__name__}")

    async def list_models(self) -> list[ModelInfo]:
        try:
            async with self._client() as c:
                tags = (await c.get("/api/tags")).json().get("models", [])
                running = {m["name"] for m in (await c.get("/api/ps")).json().get("models", [])}
        except httpx.HTTPError as e:
            raise ProviderUnavailable(self.name, str(e)) from e
        out = []
        for m in tags:
            d = m.get("details", {})
            out.append(ModelInfo(
                id=m["name"], provider=self.name, family=d.get("family"),
                parameters=d.get("parameter_size"), quantization=d.get("quantization_level"),
                size_bytes=m.get("size"), loaded=m["name"] in running,
            ))
        return out

    async def show(self, model: str) -> dict:
        async with self._client() as c:
            r = await c.post("/api/show", json={"model": model})
            if r.status_code == 404:
                raise InferenceError(self.name, f"model '{model}' is not installed")
            r.raise_for_status()
            data = r.json()
        self._model_caps[model] = data.get("capabilities", [])
        ctx = next((v for k, v in data.get("model_info", {}).items() if k.endswith("context_length")), None)
        lic = (data.get("license") or "").strip().splitlines()
        return {"details": data.get("details", {}), "capabilities": data.get("capabilities", []),
                "context_length": ctx, "license_first_line": lic[0].strip() if lic else None}

    async def load_model(self, model: str) -> dict:
        t0 = time.perf_counter()
        async with self._client() as c:
            r = await c.post("/api/generate", json={"model": model, "keep_alive": self.keep_alive,
                                                    **({"options": self.runtime} if self.runtime else {})})
            if r.status_code >= 400:
                raise InferenceError(self.name, f"load failed: {r.text[:300]}")
        return {"model": model, "load_time_s": round(time.perf_counter() - t0, 3)}

    async def unload_model(self, model: str) -> dict:
        async with self._client() as c:
            r = await c.post("/api/generate", json={"model": model, "keep_alive": 0})
            if r.status_code >= 400:
                raise InferenceError(self.name, f"unload failed: {r.text[:300]}")
        return {"model": model, "unloaded": True}

    async def stream_generate(
        self, model: str, messages: list[ChatMessage], options: GenerationOptions, request_id: str
    ) -> AsyncIterator[StreamChunk]:
        cancel = self._cancel_event(request_id)
        if model not in self._model_caps:
            try:
                await self.show(model)
            except httpx.HTTPError as e:
                self._release(request_id)
                raise ProviderUnavailable(self.name, str(e)) from e
        supports_think = "thinking" in self._model_caps.get(model, [])
        body: dict = {
            "model": model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": True,
            "keep_alive": self.keep_alive,
            "options": {
                "temperature": options.temperature, "top_p": options.top_p,
                "num_predict": options.max_tokens, "repeat_penalty": options.repeat_penalty,
                **self.runtime,
                **({"num_ctx": options.num_ctx} if options.num_ctx else {}),
                **({"num_thread": options.num_threads} if options.num_threads else {}),
                **({"stop": options.stop} if options.stop else {}),
            },
        }
        if supports_think:
            # Thinking-capable models: ask Ollama to separate reasoning into its own
            # field (or disable it). Separated thinking is counted, never returned.
            body["think"] = options.think or model in self.always_think
        stripper = ThinkStripper()
        t0 = time.perf_counter()
        ttft = None
        thinking_chars = 0
        try:
            async with self._client() as c:
                async with c.stream("POST", "/api/chat", json=body) as r:
                    if r.status_code >= 400:
                        detail = (await r.aread()).decode(errors="replace")[:300]
                        raise InferenceError(self.name, f"HTTP {r.status_code}: {detail}")
                    async for line in r.aiter_lines():
                        if cancel.is_set():
                            yield StreamChunk(done=True, metrics={"cancelled": True,
                                              "wall_s": round(time.perf_counter() - t0, 3)})
                            return
                        if not line:
                            continue
                        d = json.loads(line)
                        if d.get("error"):
                            raise InferenceError(self.name, d["error"])
                        msg = d.get("message", {})
                        thinking_chars += len(msg.get("thinking") or "")
                        if "</think>" in (msg.get("content") or "") and not stripper._inside:
                            self.always_think.add(model)
                        text = stripper.feed(msg.get("content") or "")
                        if text:
                            if ttft is None:
                                ttft = time.perf_counter() - t0
                            yield StreamChunk(text=text)
                        if d.get("done"):
                            tail = stripper.flush()
                            if tail:
                                yield StreamChunk(text=tail)
                            ev_n, ev_d = d.get("eval_count", 0), d.get("eval_duration", 0)
                            yield StreamChunk(done=True, metrics={
                                "provider": self.name, "model": model,
                                "ttft_s": round(ttft, 3) if ttft is not None else None,
                                "wall_s": round(time.perf_counter() - t0, 3),
                                "load_s": round(d.get("load_duration", 0) / 1e9, 3),
                                "prompt_tokens": d.get("prompt_eval_count"),
                                "completion_tokens": ev_n,
                                "tokens_per_s": round(ev_n / (ev_d / 1e9), 2) if ev_d else None,
                                "done_reason": d.get("done_reason"),
                                "thinking_chars_discarded": thinking_chars + stripper.thinking_chars,
                            })
                            return
        except httpx.ConnectError as e:
            raise ProviderUnavailable(self.name, f"cannot connect to {self.base_url}") from e
        except httpx.TimeoutException as e:
            raise InferenceError(self.name, "generation timed out", retryable=True) from e
        finally:
            self._release(request_id)

    async def embed(self, model: str, texts: list[str]) -> list[list[float]]:
        async with self._client() as c:
            r = await c.post("/api/embed", json={"model": model, "input": texts})
            r.raise_for_status()
            return r.json()["embeddings"]

    async def get_metrics(self) -> dict:
        try:
            async with self._client() as c:
                ps = (await c.get("/api/ps")).json().get("models", [])
        except httpx.HTTPError:
            return {"provider": self.name, "available": False}
        return {"provider": self.name, "available": True, "loaded": [
            {"model": m["name"], "size_bytes": m.get("size"), "vram_bytes": m.get("size_vram"),
             "context": m.get("context_length"), "expires_at": m.get("expires_at")} for m in ps]}

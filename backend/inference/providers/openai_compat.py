"""Adapter for local engines exposing an OpenAI-compatible HTTP API.

Covers llama.cpp ``llama-server``, LM Studio, Jan, GPT4All (local server mode)
and LocalAI. Only loopback URLs are accepted: this adapter is never used to
reach a cloud API.
"""
from __future__ import annotations

import json
import time
from typing import AsyncIterator
from urllib.parse import urlparse

import httpx

from ..base import (
    shared_ssl_context,
    Capabilities,
    ChatMessage,
    merge_system,
    GenerationOptions,
    HealthStatus,
    InferenceError,
    InferenceProvider,
    ModelInfo,
    ProviderUnavailable,
    StreamChunk,
)
from ..textfilter import ThinkStripper

LOOPBACK = {"127.0.0.1", "localhost", "::1"}


class OpenAICompatProvider(InferenceProvider):
    def __init__(self, name: str, base_url: str, *, notes: str = "", timeout_s: float = 180.0,
                 load_unload: bool = False) -> None:
        super().__init__()
        host = urlparse(base_url).hostname
        if host not in LOOPBACK:
            raise ValueError(f"{name}: only loopback URLs are allowed, got {base_url!r}")
        self.name = name
        self.base_url = base_url.rstrip("/")
        self.timeout = httpx.Timeout(timeout_s, connect=3.0)
        self.capabilities = Capabilities(
            streaming=True, load_unload=load_unload, list_models=True, cancel=True,
            metrics=False, platforms=("windows", "macos", "linux"), notes=notes,
        )
        # The backend-managed llama-server (ManagedLlamaServer) when it may be put to sleep while
        # idle; set by the app at startup. None for engines KOCHERLA does not start itself.
        self.sleeper = None

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(base_url=self.base_url, timeout=self.timeout, verify=shared_ssl_context())

    def _asleep(self) -> bool:
        return bool(self.sleeper is not None and self.sleeper.asleep)

    async def wake(self) -> bool:
        if self.sleeper is None:
            return False
        try:
            return await self.sleeper.wake()
        except RuntimeError as e:
            raise ProviderUnavailable(self.name, f"could not start again after idle: {e}") from e

    async def health_check(self) -> HealthStatus:
        if self._asleep():
            return HealthStatus(self.name, True, "asleep to save memory; loads again on the next question")
        try:
            async with self._client() as c:
                r = await c.get("/models", timeout=3.0)
                r.raise_for_status()
            return HealthStatus(self.name, True, "running")
        except Exception as e:  # noqa: BLE001
            return HealthStatus(self.name, False, f"not running at {self.base_url} ({type(e).__name__})")

    async def list_models(self) -> list[ModelInfo]:
        if self._asleep():
            return [ModelInfo(id=self.sleeper.alias, provider=self.name, loaded=False)]
        try:
            async with self._client() as c:
                data = (await c.get("/models")).json().get("data", [])
        except httpx.HTTPError as e:
            raise ProviderUnavailable(self.name, str(e)) from e
        return [ModelInfo(id=m["id"], provider=self.name) for m in data]

    async def stream_generate(
        self, model: str, messages: list[ChatMessage], options: GenerationOptions, request_id: str
    ) -> AsyncIterator[StreamChunk]:
        await self.wake()
        cancel = self._cancel_event(request_id)
        body = {
            "model": model,
            "messages": [{"role": m.role, "content": m.content} for m in merge_system(messages)],
            "stream": True,
            "temperature": options.temperature,
            "top_p": options.top_p,
            "max_tokens": options.max_tokens,
            **({"stop": options.stop} if options.stop else {}),
            # Ask for token counts in the last chunk (OpenAI streaming option; llama-server and
            # LM Studio honour it), so tokens/s comes from the engine, not from chunk counts.
            "stream_options": {"include_usage": True},
            # Templates with a thinking switch (Qwen3) read this; others ignore it.
            "chat_template_kwargs": {"enable_thinking": bool(options.think)},
        }
        stripper = ThinkStripper()
        t0 = time.perf_counter()
        ttft = None
        n_chunks = 0
        usage: dict = {}
        try:
            async with self._client() as c:
                async with c.stream("POST", "/chat/completions", json=body) as r:
                    if r.status_code >= 400:
                        detail = (await r.aread()).decode(errors="replace")[:300]
                        raise InferenceError(self.name, f"HTTP {r.status_code}: {detail}")
                    async for line in r.aiter_lines():
                        if cancel.is_set():
                            yield StreamChunk(done=True, metrics={"cancelled": True})
                            return
                        if not line.startswith("data:"):
                            continue
                        payload = line[5:].strip()
                        if payload == "[DONE]":
                            break
                        d = json.loads(payload)
                        usage = d.get("usage") or usage
                        for ch in d.get("choices", []):
                            text = stripper.feed((ch.get("delta") or {}).get("content") or "")
                            if text:
                                n_chunks += 1
                                if ttft is None:
                                    ttft = time.perf_counter() - t0
                                yield StreamChunk(text=text)
        except httpx.ConnectError as e:
            raise ProviderUnavailable(self.name, f"cannot connect to {self.base_url}") from e
        except httpx.TimeoutException as e:
            raise InferenceError(self.name, "generation timed out", retryable=True) from e
        finally:
            self._release(request_id)
            if self.sleeper is not None:
                self.sleeper.touch()  # idle time counts from the end of a reply
        tail = stripper.flush()
        if tail:
            yield StreamChunk(text=tail)
        wall = time.perf_counter() - t0
        comp = usage.get("completion_tokens")
        yield StreamChunk(done=True, metrics={
            "provider": self.name, "model": model,
            "ttft_s": round(ttft, 3) if ttft is not None else None,
            "wall_s": round(wall, 3),
            "prompt_tokens": usage.get("prompt_tokens"),
            "completion_tokens": comp,
            # Only computed from engine-reported token counts; stream chunk counts
            # are not tokens, so no tokens/s is claimed without usage data.
            "tokens_per_s": round(comp / (wall - (ttft or 0)), 2) if comp and wall > (ttft or 0) else None,
            "stream_chunks": n_chunks,
        })


def build_openai_compat_providers(settings) -> list[OpenAICompatProvider]:
    t = settings.request_timeout_s
    return [
        OpenAICompatProvider("llamacpp", settings.llamacpp_url, timeout_s=t,
                             notes="llama.cpp llama-server (GGUF). Preferred engine for a self-contained build."),
        OpenAICompatProvider("lmstudio", settings.lmstudio_url, timeout_s=t,
                             notes="LM Studio local server. Model load/unload is managed in LM Studio."),
        OpenAICompatProvider("jan", settings.jan_url, timeout_s=t, notes="Jan local API server."),
        OpenAICompatProvider("gpt4all", settings.gpt4all_url, timeout_s=t,
                             notes="GPT4All desktop 'local API server' option."),
        OpenAICompatProvider("localai", settings.localai_url, timeout_s=t,
                             notes="LocalAI. Default port moved to 8081 to avoid clashing with llama-server."),
    ]

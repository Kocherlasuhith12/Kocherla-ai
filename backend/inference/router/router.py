"""Inference router: chooses a local provider + model and streams from it.

Policy
------
1. If the caller names a provider, only that provider is used (no silent
   switching), unless ``allow_fallback`` is set.
2. ``provider="auto"`` tries the configured default, then the configured
   fallback list, skipping providers that are unhealthy or lack the model.
3. Before loading a model that is not resident, available RAM is compared with
   the model file size (+20 % overhead); generation is refused rather than
   pushing the laptop into heavy swapping.
4. Only providers registered here are used; all of them are loopback-only.
   There is no cloud fallback.
"""
from __future__ import annotations

import asyncio
import time
import uuid
from dataclasses import dataclass, field
from typing import AsyncIterator

import psutil

from ..base import (
    ChatMessage,
    GenerationOptions,
    HealthStatus,
    InferenceError,
    InferenceProvider,
    ModelInfo,
    ProviderUnavailable,
    StreamChunk,
)

HEALTH_TTL_S = 10.0
STARTING_TTL_S = 1.0  # while an engine loads its model, so that the page shows soon that it is ready
MODELS_TTL_S = 15.0


class RoutingError(InferenceError):
    pass


@dataclass
class RouteDecision:
    provider: str
    model: str
    reason: str
    tried: list[dict] = field(default_factory=list)


class InferenceRouter:
    def __init__(self, providers: list[InferenceProvider], default_provider: str, default_model: str,
                 fallback: list[str] | None = None, min_free_ram_gb: float = 1.0,
                 first_token_timeout_s: float = 120.0) -> None:
        self.providers = {p.name: p for p in providers}
        self.default_provider = default_provider
        self.default_model = default_model
        self.fallback = fallback or []
        self.min_free_ram_gb = min_free_ram_gb
        self.first_token_timeout_s = first_token_timeout_s
        self._health: dict[str, tuple[float, HealthStatus]] = {}
        self._health_tasks: dict[str, asyncio.Task] = {}
        self._models: dict[str, tuple[float, list[ModelInfo]]] = {}
        self._active: dict[str, str] = {}  # request_id -> provider
        self.last_metrics: dict | None = None
        self.last_warning: str | None = None

    # -- discovery ----------------------------------------------------------
    async def health(self, name: str, force: bool = False) -> HealthStatus:
        """Cached provider health.

        On Windows, a refused connection to a closed localhost port takes ~2 s (SYN retries),
        so engines that are not running would make every status call slow. Once a result is
        cached, a stale result is returned immediately and refreshed in the background.
        """
        cached = self._health.get(name)
        if cached and not force:
            if time.monotonic() - cached[0] >= (STARTING_TTL_S if cached[1].starting else HEALTH_TTL_S):
                self._refresh_health(name)
            return cached[1]
        return await self._check_health(name)

    async def _check_health(self, name: str) -> HealthStatus:
        task = self._health_tasks.get(name)
        if task is None:  # share one in-flight check per provider
            task = asyncio.create_task(self.providers[name].health_check())
            self._health_tasks[name] = task
            task.add_done_callback(lambda t, n=name: self._health_done(n, t))
        return await asyncio.shield(task)

    def _health_done(self, name: str, task: asyncio.Task) -> None:
        self._health_tasks.pop(name, None)
        if not task.cancelled() and task.exception() is None:
            self._health[name] = (time.monotonic(), task.result())

    def _refresh_health(self, name: str) -> None:
        if name not in self._health_tasks:
            task = asyncio.create_task(self.providers[name].health_check())
            self._health_tasks[name] = task
            task.add_done_callback(lambda t, n=name: self._health_done(n, t))

    async def health_all(self, force: bool = False) -> list[HealthStatus]:
        return list(await asyncio.gather(*(self.health(n, force) for n in self.providers)))

    async def models(self, name: str, force: bool = False) -> list[ModelInfo]:
        cached = self._models.get(name)
        if cached and not force and time.monotonic() - cached[0] < MODELS_TTL_S:
            return cached[1]
        if not (await self.health(name)).available:
            return []
        try:
            ms = await self.providers[name].list_models()
        except InferenceError:
            ms = []
        self._models[name] = (time.monotonic(), ms)
        return ms

    async def all_models(self) -> list[ModelInfo]:
        out: list[ModelInfo] = []
        for n in self.providers:
            out.extend(await self.models(n))
        return out

    # -- selection ----------------------------------------------------------
    def _memory_ok(self, info: ModelInfo | None) -> tuple[bool, str]:
        """Two levels: refuse when the model cannot fit even with the page file;
        warn (but allow) when free RAM is below file size + headroom, because
        Windows memory compression/paging then makes loading slow, not impossible."""
        if info is None or info.loaded or not info.size_bytes:
            return True, "resident or size unknown"
        gb = 1024**3
        avail = psutil.virtual_memory().available
        swap_free = psutil.swap_memory().free
        need = info.size_bytes + self.min_free_ram_gb * gb
        if avail + swap_free < need:
            return False, (f"needs ~{need / gb:.1f} GB, only {avail / gb:.1f} GB RAM + "
                           f"{swap_free / gb:.1f} GB page file free; close other apps or pick a smaller model")
        if avail < need:
            self.last_warning = (f"low memory: {avail / gb:.1f} GB RAM free for a {info.size_bytes / gb:.1f} GB "
                                 "model; first load may be slow")
            return True, self.last_warning
        return True, f"{avail / gb:.1f} GB available"

    async def decide(self, provider: str | None, model: str | None,
                     allow_fallback: bool = False) -> RouteDecision:
        model = model or self.default_model
        if provider and provider != "auto":
            if provider not in self.providers:
                raise RoutingError("router", f"unknown provider '{provider}'")
            order = [provider] + (self.fallback if allow_fallback else [])
        else:
            order = [self.default_provider] + [p for p in self.fallback if p != self.default_provider]
        tried: list[dict] = []
        for name in order:
            if name not in self.providers:
                continue
            st = await self.health(name)
            if not st.available:  # cached "down" may be stale: the user may have just started it
                st = await self.health(name, force=True)
            if not st.available:
                tried.append({"provider": name, "skipped": st.detail})
                continue
            ms = await self.models(name)
            info = next((m for m in ms if m.id == model or m.id == f"{model}:latest"), None)
            if info is None and ms:
                tried.append({"provider": name, "skipped": f"model '{model}' not installed"})
                continue
            ok, why = self._memory_ok(info)
            if not ok:
                tried.append({"provider": name, "skipped": why})
                continue
            reason = "requested" if name == provider else ("default" if name == self.default_provider else "fallback")
            if why.startswith("low memory"):
                reason += f" ({why})"
            return RouteDecision(name, info.id if info else model, reason, tried)
        raise RoutingError("router", "no local provider can serve this request: " +
                           "; ".join(f"{t['provider']}: {t['skipped']}" for t in tried))

    # -- generation ---------------------------------------------------------
    async def stream(self, messages: list[ChatMessage], options: GenerationOptions,
                     provider: str | None = None, model: str | None = None,
                     request_id: str | None = None, allow_fallback: bool = False
                     ) -> AsyncIterator[tuple[RouteDecision, StreamChunk]]:
        request_id = request_id or uuid.uuid4().hex
        decision = await self.decide(provider, model, allow_fallback)
        p = self.providers[decision.provider]
        self._active[request_id] = decision.provider
        gen = p.stream_generate(decision.model, messages, options, request_id)
        first = True
        try:
            while True:
                try:
                    if first:
                        chunk = await asyncio.wait_for(gen.__anext__(), self.first_token_timeout_s)
                        first = False
                    else:
                        chunk = await gen.__anext__()
                except StopAsyncIteration:
                    break
                except asyncio.TimeoutError as e:
                    p.cancel_generation(request_id)
                    raise InferenceError(decision.provider,
                                         f"no output within {self.first_token_timeout_s:.0f}s", retryable=True) from e
                if chunk.done and chunk.metrics is not None:
                    chunk.metrics["route_reason"] = decision.reason
                    self.last_metrics = chunk.metrics
                yield decision, chunk
        finally:
            self._active.pop(request_id, None)
            await gen.aclose()

    async def warm(self, provider: str | None = None, model: str | None = None) -> dict:
        """Load the model a reply would use, ahead of the reply (e.g. while the user speaks).

        Goes through ``decide``, so the same health, installed-model and free-RAM checks
        apply as for a real request. Does nothing for an already-loaded model beyond
        renewing its keep-alive, or for providers that cannot load on demand.
        """
        decision = await self.decide(provider, model)
        p = self.providers[decision.provider]
        if await p.wake():  # an engine stopped while idle: started again while the user speaks
            self._health.pop(decision.provider, None)
            self._models.pop(decision.provider, None)
            return {"provider": decision.provider, "model": decision.model, "warmed": True}
        if not p.capabilities.load_unload:
            return {"provider": decision.provider, "model": decision.model, "warmed": False}
        info = next((m for m in await self.models(decision.provider) if m.id == decision.model), None)
        if info is not None and info.loaded:
            return {"provider": decision.provider, "model": decision.model, "warmed": False, "loaded": True}
        res = await p.load_model(decision.model)
        self._models.pop(decision.provider, None)  # "loaded" changed
        return {"provider": decision.provider, **res, "warmed": True}

    async def prime(self, messages: list[ChatMessage], provider: str | None = None,
                    model: str | None = None) -> bool:
        """Have the engine a reply would use read ``messages`` (the instructions and the conversation so
        far) ahead of the next question. False if that engine gains nothing from it."""
        decision = await self.decide(provider, model)
        return await self.providers[decision.provider].prime(decision.model, messages)

    def cancel(self, request_id: str) -> bool:
        name = self._active.get(request_id)
        return bool(name and self.providers[name].cancel_generation(request_id))

    def describe(self) -> dict:
        return {"default_provider": self.default_provider, "default_model": self.default_model,
                "fallback": self.fallback, "providers": [p.describe() for p in self.providers.values()]}


__all__ = ["InferenceRouter", "RouteDecision", "RoutingError", "ProviderUnavailable"]

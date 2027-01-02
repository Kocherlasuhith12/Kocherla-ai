"""Provider-neutral inference interface.

Every engine adapter (Ollama, llama.cpp, LM Studio, OpenVINO, ...) implements
:class:`InferenceProvider`. Operations an engine cannot perform must be listed
as unsupported in :attr:`InferenceProvider.capabilities` and raise
:class:`UnsupportedOperation` instead of pretending to work.
"""
from __future__ import annotations

import abc
import asyncio
import functools
import ssl
from dataclasses import asdict, dataclass, field
from typing import AsyncIterator, Literal

import httpx


@functools.lru_cache(maxsize=1)
def shared_ssl_context() -> ssl.SSLContext:
    """One SSL context for all provider HTTP clients (same verification as httpx's default).

    Building one takes ~0.2 s and blocks the event loop, so creating a fresh one for each
    health check made the whole API stall for about a second every few seconds.
    """
    return httpx.create_ssl_context()

Role = Literal["system", "user", "assistant"]


class InferenceError(RuntimeError):
    """Engine-specific failure, carried with the provider name."""

    def __init__(self, provider: str, message: str, *, retryable: bool = False) -> None:
        super().__init__(f"[{provider}] {message}")
        self.provider = provider
        self.retryable = retryable


class UnsupportedOperation(InferenceError):
    pass


class ProviderUnavailable(InferenceError):
    def __init__(self, provider: str, message: str) -> None:
        super().__init__(provider, message, retryable=True)


@dataclass
class ChatMessage:
    role: Role
    content: str


def estimate_tokens(text: str) -> float:
    """About how many tokens a model needs for this text: one for 4 English letters, for 2 Telugu or Hindi
    ones, and for every digit or sign, so a table of numbers takes far more room than a letter."""
    return sum(0.5 if not c.isascii() else 0.25 if c.isalpha() or c.isspace() else 1 for c in text)


def merge_system(messages: list[ChatMessage]) -> list[ChatMessage]:
    """All system messages joined into one, first. Gemma's chat template (llama.cpp --jinja,
    OpenVINO) rejects a system message anywhere but first and a second one ("Unable to generate
    parser for this template"); KOCHERLA adds web results as a second one."""
    system = [m.content for m in messages if m.role == "system" and m.content]
    rest = [m for m in messages if m.role != "system"]
    return ([ChatMessage("system", "\n\n".join(system))] if system else []) + rest


@dataclass
class GenerationOptions:
    temperature: float = 0.6
    top_p: float = 0.9
    max_tokens: int = 512
    repeat_penalty: float = 1.1
    num_ctx: int | None = None
    num_threads: int | None = None
    think: bool = False  # reasoning traces are never spoken; off by default
    stop: list[str] = field(default_factory=list)


@dataclass
class Capabilities:
    streaming: bool = True
    load_unload: bool = False
    list_models: bool = True
    cancel: bool = True
    metrics: bool = False  # engine reports token counts/durations itself
    embeddings: bool = False
    platforms: tuple[str, ...] = ("windows",)
    notes: str = ""


@dataclass
class ModelInfo:
    id: str
    provider: str
    family: str | None = None
    parameters: str | None = None
    quantization: str | None = None
    size_bytes: int | None = None
    context_length: int | None = None
    capabilities: list[str] = field(default_factory=list)
    loaded: bool = False

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class StreamChunk:
    """One streamed piece of a reply. ``done`` chunks carry final metrics."""

    text: str = ""
    done: bool = False
    metrics: dict | None = None


@dataclass
class HealthStatus:
    provider: str
    available: bool
    detail: str = ""
    version: str | None = None
    starting: bool = False  # not available yet: KOCHERLA started it, and it is still loading its model


class InferenceProvider(abc.ABC):
    name: str = "base"
    capabilities: Capabilities = Capabilities()

    def __init__(self) -> None:
        self._cancel_events: dict[str, asyncio.Event] = {}

    # -- lifecycle ----------------------------------------------------------
    async def initialize(self) -> None:  # pragma: no cover - default no-op
        return None

    @abc.abstractmethod
    async def health_check(self) -> HealthStatus: ...

    @abc.abstractmethod
    async def list_models(self) -> list[ModelInfo]: ...

    async def load_model(self, model: str) -> dict:
        raise UnsupportedOperation(self.name, "explicit model loading is not supported")

    async def unload_model(self, model: str) -> dict:
        raise UnsupportedOperation(self.name, "explicit model unloading is not supported")

    async def wake(self) -> bool:
        """Start an engine that KOCHERLA stopped while idle; True if it was asleep and now runs."""
        return False

    async def prime(self, model: str, messages: list[ChatMessage]) -> bool:
        """Read ``messages`` now, so a question that follows them later is answered sooner.
        False: nothing was read, because this engine would read them again anyway (the default)."""
        return False

    # -- generation ---------------------------------------------------------
    @abc.abstractmethod
    def stream_generate(
        self, model: str, messages: list[ChatMessage], options: GenerationOptions, request_id: str
    ) -> AsyncIterator[StreamChunk]: ...

    async def generate(
        self, model: str, messages: list[ChatMessage], options: GenerationOptions, request_id: str
    ) -> StreamChunk:
        parts: list[str] = []
        final = StreamChunk(done=True)
        async for chunk in self.stream_generate(model, messages, options, request_id):
            parts.append(chunk.text)
            if chunk.done:
                final = chunk
        return StreamChunk(text="".join(parts), done=True, metrics=final.metrics)

    def cancel_generation(self, request_id: str) -> bool:
        ev = self._cancel_events.get(request_id)
        if ev is None:
            return False
        ev.set()
        return True

    def _cancel_event(self, request_id: str) -> asyncio.Event:
        ev = asyncio.Event()
        self._cancel_events[request_id] = ev
        return ev

    def _release(self, request_id: str) -> None:
        self._cancel_events.pop(request_id, None)

    async def get_metrics(self) -> dict:
        return {"provider": self.name, "note": "no engine-level metrics exposed"}

    def describe(self) -> dict:
        return {"name": self.name, "capabilities": asdict(self.capabilities)}

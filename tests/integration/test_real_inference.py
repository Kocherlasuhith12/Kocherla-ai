"""REAL inference tests: they call the local Ollama model. No mocks.

Skipped (not passed) when Ollama or the model is unavailable.
Run: pytest -m integration tests/integration
"""
import asyncio
import contextlib
import os

import pytest

from backend.inference.base import ChatMessage, GenerationOptions
from backend.inference.providers.ollama import OllamaProvider
from backend.inference.router import InferenceRouter
from backend.multilingual.policy import build_system_prompt
from tests.conftest import ollama_has

MODEL = os.environ.get("KOCHERLA_TEST_MODEL", "gemma3:4b")
pytestmark = [pytest.mark.integration, pytest.mark.slow,
              pytest.mark.skipif(not ollama_has(MODEL), reason=f"Ollama with {MODEL} not available")]

TE = range(0x0C00, 0x0C80)
HI = range(0x0900, 0x0980)


def _share(text: str, rng: range) -> float:
    letters = [c for c in text if c.isalpha()]
    return sum(ord(c) in rng for c in letters) / max(len(letters), 1)


async def _ask(prompt: str, lang: str, voice: bool = True, max_tokens: int = 120) -> tuple[str, dict]:
    p = OllamaProvider("http://127.0.0.1:11434")
    r = InferenceRouter([p], "ollama", MODEL)
    msgs = [ChatMessage("system", build_system_prompt(lang, "native", voice=voice)), ChatMessage("user", prompt)]
    out, metrics = [], {}
    async for _d, c in r.stream(msgs, GenerationOptions(max_tokens=max_tokens, temperature=0.2)):
        out.append(c.text)
        if c.done:
            metrics = c.metrics
    return "".join(out), metrics


def test_streams_english_with_real_metrics():
    text, m = asyncio.run(_ask("What is artificial intelligence?", "en"))
    assert len(text.split()) >= 5
    assert m["tokens_per_s"] and m["tokens_per_s"] > 0 and m["ttft_s"] is not None
    assert "<think>" not in text


def test_telugu_reply_is_in_telugu_script():
    text, _ = asyncio.run(_ask("కృత్రిమ మేధస్సు అంటే ఏమిటి?", "te"))
    assert _share(text, TE) > 0.8, text


def test_hindi_reply_is_in_devanagari():
    text, _ = asyncio.run(_ask("कृत्रिम बुद्धिमत्ता क्या है?", "hi"))
    assert _share(text, HI) > 0.8, text


def test_cancellation_stops_generation():
    async def run():
        p = OllamaProvider("http://127.0.0.1:11434")
        r = InferenceRouter([p], "ollama", MODEL)
        msgs = [ChatMessage("user", "Count slowly from 1 to 500, one number per line.")]
        n = 0
        async with contextlib.aclosing(r.stream(msgs, GenerationOptions(max_tokens=800), request_id="cancel-me")) as s:
            async for _d, c in s:
                n += 1
                if n == 5:
                    assert r.cancel("cancel-me")
                if c.done:
                    return c.metrics
        return None

    m = asyncio.run(run())
    assert m and m.get("cancelled") is True


def test_unknown_model_is_refused_not_faked():
    from backend.inference.router import RoutingError

    async def run():
        p = OllamaProvider("http://127.0.0.1:11434")
        r = InferenceRouter([p], "ollama", "no-such-model:1b")
        async for _ in r.stream([ChatMessage("user", "hi")], GenerationOptions()):
            pass

    with pytest.raises(RoutingError):
        asyncio.run(run())

"""Faster replies: quick language check, one set of Ollama runtime options, model warm-up.

No real models here: Whisper models are fakes and Ollama is an httpx MockTransport. The
timings behind these choices were measured on the real models (see docs/voice-latency.md).
"""
from __future__ import annotations

import asyncio
import json

import httpx
import numpy as np

from backend.actions import router as action_router
from backend.inference.base import ChatMessage, GenerationOptions
from backend.inference.providers.ollama import OllamaProvider
from backend.inference.router import InferenceRouter
from backend.speech.stt.whisper_stt import WhisperSTT


# -- quick language check -------------------------------------------------------------------
class FakeWhisper:
    def __init__(self, name: str, probs: dict[str, float], calls: list[str]) -> None:
        self.name, self.probs, self.calls = name, probs, calls

    def detect_language(self, audio):
        self.calls.append(self.name)
        return None, None, list(self.probs.items())


def stt_with(base_probs, small_probs, lid="base", installed=("whisper-base", "whisper-small")):
    calls: list[str] = []
    stt = WhisperSTT(models_root=None, lid_model=lid, lid_threshold=0.9)
    models = {"whisper-base": FakeWhisper("base", base_probs, calls),
              "whisper-small": FakeWhisper("small", small_probs, calls)}
    stt.available = lambda size: stt.catalog_id(size) in installed
    stt._get = lambda size: models[stt.catalog_id(size)]
    return stt, calls


AUDIO = np.zeros(16000, dtype=np.float32)
SURE_EN = {"en": 0.97, "te": 0.02, "hi": 0.01}
SURE_TE = {"te": 0.95, "en": 0.04, "hi": 0.01}
UNSURE = {"en": 0.70, "te": 0.29, "hi": 0.01}  # base's real mistake on a Telugu clip had p=0.73


def test_confident_light_model_that_agrees_with_the_conversation_decides():
    stt, calls = stt_with(SURE_EN, SURE_TE)
    lang, p, _, used = stt._detect(AUDIO, "small", hint="en")
    assert (lang, used, calls) == ("en", "whisper-base", ["base"])
    assert p > 0.9


def test_unsure_light_model_is_checked_by_the_transcription_model():
    stt, calls = stt_with(UNSURE, SURE_TE)
    lang, _, _, used = stt._detect(AUDIO, "small", hint="en")
    assert (lang, used, calls) == ("te", "whisper-small", ["base", "small"])


def test_a_language_switch_is_checked_by_the_transcription_model():
    # conversation in Hindi, light model is sure it heard English: do not trust it alone
    stt, calls = stt_with(SURE_EN, SURE_TE)
    lang, _, _, used = stt._detect(AUDIO, "small", hint="hi")
    assert (lang, used, calls) == ("te", "whisper-small", ["base", "small"])


UNSURE_TE = {"te": 0.40, "en": 0.35, "hi": 0.25}  # base's least sure correct Telugu answer: p=0.40


def test_light_model_ranking_telugu_first_decides_even_when_unsure():
    # measured: base ranked Telugu first for 15/16 Telugu clips and never for English/Hindi
    for probs in (SURE_TE, UNSURE_TE):
        for hint in ("te", "en", None):
            stt, calls = stt_with(probs, SURE_EN)
            lang, _, _, used = stt._detect(AUDIO, "small", hint=hint)
            assert (lang, used, calls) == ("te", "whisper-base", ["base"])


def test_telugu_conversation_where_light_model_hears_english_is_checked():
    # the one measured miss: a Telugu clip that base heard as English (p=0.76)
    stt, calls = stt_with({"en": 0.76, "te": 0.2, "hi": 0.04}, SURE_TE)
    lang, _, _, used = stt._detect(AUDIO, "small", hint="te")
    assert (lang, used, calls) == ("te", "whisper-small", ["base", "small"])


def test_trusting_telugu_can_be_turned_off():
    stt, calls = stt_with(SURE_TE, SURE_TE)
    stt.lid_trusted = ()
    assert stt._detect(AUDIO, "small", hint=None)[3] == "whisper-small"
    assert calls == ["base", "small"]


def test_no_hint_accepts_a_confident_light_model():
    stt, calls = stt_with(SURE_EN, SURE_TE)
    assert stt._detect(AUDIO, "small", hint=None)[0] == "en"
    assert calls == ["base"]


def test_without_the_light_model_the_transcription_model_decides():
    for kw in ({"lid": None}, {"installed": ("whisper-small",)}):
        stt, calls = stt_with(SURE_EN, SURE_TE, **kw)
        assert stt._detect(AUDIO, "small", hint="en")[3] == "whisper-small"
        assert calls == ["small"]


def test_light_model_equal_to_the_transcription_model_runs_once():
    stt, calls = stt_with(SURE_EN, SURE_EN, lid="small")
    assert stt._detect(AUDIO, "small", hint="en")[3] == "whisper-small"
    assert calls == ["small"]


def test_language_id_is_restricted_to_supported_languages():
    urdu_heavy = {"ur": 0.9, "hi": 0.08, "en": 0.02}
    stt, calls = stt_with(urdu_heavy, urdu_heavy)
    lang, p, cands, used = stt._detect(AUDIO, "small", hint=None)
    assert lang == "hi" and "ur" not in cands and abs(p - 0.8) < 1e-6  # 0.08 / (0.08 + 0.02)
    # 0.8 is below the threshold, so the transcription model was asked too
    assert used == "whisper-small" and calls == ["base", "small"]


# -- one set of Ollama runtime options ------------------------------------------------------
class OllamaMock:
    def __init__(self, loaded: bool = False) -> None:
        self.bodies: list[tuple[str, dict]] = []
        self.loaded = loaded

    def handler(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        body = json.loads(request.content) if request.content else {}
        self.bodies.append((path, body))
        if path == "/api/version":
            return httpx.Response(200, json={"version": "test"})
        if path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "gemma3:4b", "size": 1, "details": {}}]})
        if path == "/api/ps":
            return httpx.Response(200, json={"models": [{"name": "gemma3:4b"}] if self.loaded else []})
        if path == "/api/show":
            return httpx.Response(200, json={"capabilities": ["completion"]})
        if path == "/api/generate":
            self.loaded = True
            return httpx.Response(200, json={"done": True})
        if path == "/api/chat":
            lines = [{"message": {"content": "Hi."}, "done": False},
                     {"message": {"content": ""}, "done": True, "eval_count": 2, "eval_duration": 1e8,
                      "load_duration": 2e9, "prompt_eval_count": 300}]
            return httpx.Response(200, text="\n".join(json.dumps(x) for x in lines))
        return httpx.Response(404)

    def provider(self) -> OllamaProvider:
        p = OllamaProvider("http://ollama.test", num_ctx=4096, num_threads=8)
        p._client = lambda: httpx.AsyncClient(base_url=p.base_url, transport=httpx.MockTransport(self.handler))
        return p

    def options(self, path: str) -> list[dict]:
        return [b.get("options") for pth, b in self.bodies if pth == path]


def test_preload_chat_and_command_router_send_the_same_runtime_options(monkeypatch):
    mock = OllamaMock()
    p = mock.provider()

    async def run():
        await p.load_model("gemma3:4b")
        async for _ in p.stream_generate("gemma3:4b", [ChatMessage("user", "hi")], GenerationOptions(), "r1"):
            pass

    asyncio.run(run())

    real_client = httpx.AsyncClient
    monkeypatch.setattr(action_router.httpx, "AsyncClient", lambda **kw: real_client(
        transport=httpx.MockTransport(lambda r: (mock.bodies.append((r.url.path, json.loads(r.content))),
                                                 httpx.Response(200, json={"message": {"content": "{}"}}))[1]),
        timeout=kw.get("timeout")))
    lr = action_router.LLMRouter("http://ollama.test", lambda: "gemma3:4b", lambda: [], num_ctx=4096, num_threads=8)
    asyncio.run(lr.classify("turn on the lights"))

    load, = mock.options("/api/generate")
    chat_a, chat_b = mock.options("/api/chat")  # the reply, then the command router
    for opts in (load, chat_a, chat_b):
        assert (opts["num_ctx"], opts["num_thread"]) == (4096, 8), opts


def test_reply_metrics_include_load_time_and_prompt_length():
    mock = OllamaMock()
    p = mock.provider()

    async def run():
        return [c async for c in p.stream_generate("gemma3:4b", [ChatMessage("user", "hi")], GenerationOptions(), "r")]

    done = asyncio.run(run())[-1].metrics
    assert done["load_s"] == 2.0 and done["prompt_tokens"] == 300


# -- warm-up --------------------------------------------------------------------------------
def test_warm_loads_an_unloaded_model_through_the_normal_checks():
    mock = OllamaMock(loaded=False)
    r = InferenceRouter([mock.provider()], "ollama", "gemma3:4b")
    res = asyncio.run(r.warm())
    assert res["warmed"] is True and res["model"] == "gemma3:4b"
    assert mock.options("/api/generate") == [{"num_ctx": 4096, "num_thread": 8}]


def test_warm_skips_a_model_that_is_already_loaded():
    mock = OllamaMock(loaded=True)
    r = InferenceRouter([mock.provider()], "ollama", "gemma3:4b")
    assert asyncio.run(r.warm())["warmed"] is False
    assert mock.options("/api/generate") == []


def test_warm_refuses_a_model_that_is_not_installed():
    import pytest
    from backend.inference.router import RoutingError

    mock = OllamaMock()
    r = InferenceRouter([mock.provider()], "ollama", "gemma3:4b")
    with pytest.raises(RoutingError):
        asyncio.run(r.warm(model="no-such-model:1b"))
    assert mock.options("/api/generate") == []


def test_voice_session_warms_at_most_once_per_window():
    from types import SimpleNamespace

    from backend.voice import session as vs_mod

    warmed, primed = [], []

    class Router:
        async def warm(self, provider, model):
            warmed.append((provider, model))
            return {"warmed": False}

        async def prime(self, messages, provider, model):
            primed.append((provider, model))
            return True

    s = vs_mod.VoiceSession.__new__(vs_mod.VoiceSession)
    s.s = SimpleNamespace(router=Router(), settings=SimpleNamespace(warm_llm=True, address_user="sir",
                                                                  voice_excluded_models=["qwen3:4b"]),
                          memory_enabled=False)
    s.cfg = vs_mod.VoiceConfig(model="qwen3:4b")
    s.warm_task, s._warmed_at, s.closed = None, -1e9, True
    s._primed, s.language, s.history = ([], -1e9), "en", []

    async def run():
        s._warm_llm()
        await s.warm_task
        s._warm_llm()  # within WARM_EVERY_S: not loaded again, and the same prompt is not read again
        await s.warm_task
        assert (len(warmed), len(primed)) == (1, 1)
        s._warmed_at -= vs_mod.WARM_EVERY_S
        s._warm_llm()
        await s.warm_task
        s.s.settings.warm_llm = False
        s._warmed_at -= vs_mod.WARM_EVERY_S
        s._warm_llm()  # turned off: skipped

    asyncio.run(run())
    # the voice-excluded model is never loaded for voice; the default model is warmed instead
    assert warmed == [("auto", None), ("auto", None)] and primed == [("auto", None)]

"""RAM saver: 8-bit conversation memory for llama-server, Telugu / Hindi speech models loaded on
first use and stopped when idle, and the optional idle sleep of the AI model. No real engine runs."""
from __future__ import annotations

import asyncio
import json
import time
import types
from pathlib import Path

import httpx
import pytest

from backend.inference import llamacpp_server as ls
from backend.inference.base import ChatMessage, GenerationOptions, HealthStatus, ProviderUnavailable
from backend.inference.providers.openai_compat import OpenAICompatProvider
from backend.inference.router import router as router_module
from backend.inference.router.router import InferenceRouter
from backend.speech.stt.whispercpp import WhisperCpp


def _cmd(kv):
    return ls.build_command(Path("s.exe"), Path("m.gguf"), "m", "127.0.0.1", 8080, variant="vulkan",
                            threads=8, ctx=4096, kv_cache=kv)


# --------------------------------------------------------------------------- KV cache
def test_q8_kv_cache_adds_flash_attention_and_both_cache_types():
    cmd = _cmd("q8_0")
    assert cmd[cmd.index("-fa") + 1] == "on"
    assert cmd[cmd.index("-ctk") + 1] == "q8_0" and cmd[cmd.index("-ctv") + 1] == "q8_0"


def test_f16_kv_cache_leaves_the_command_as_before():
    assert not {"-fa", "-ctk", "-ctv"} & set(_cmd("f16"))


def test_unknown_kv_cache_type_is_refused():
    with pytest.raises(ValueError):
        _cmd("q2_k")


def test_default_setting_is_q8():
    from backend.config import Settings

    assert Settings().llamacpp_kv_cache == "q8_0"


# --------------------------------------------------------------------------- whisper.cpp idle stop
class FakeServer:
    def __init__(self, idle_s: float, alive: bool = True) -> None:
        self.last_used = time.monotonic() - idle_s
        self._alive = alive
        self.stopped = False

    def alive(self) -> bool:
        return self._alive and not self.stopped

    def stop(self) -> None:
        self.stopped = True


def _cpp(servers: dict) -> WhisperCpp:
    cpp = WhisperCpp.__new__(WhisperCpp)
    import threading

    cpp._servers, cpp._slock = servers, threading.Lock()
    return cpp


def test_idle_telugu_and_hindi_servers_stop_and_everyday_ones_stay():
    s = {"te-small": FakeServer(400), "hi-small": FakeServer(10), "small": FakeServer(9999),
         "base:lid": FakeServer(9999), "base": FakeServer(9999)}
    gone = _cpp(s).stop_idle(300, keep={"small", "base"})
    assert gone == ["te-small"]
    assert s["te-small"].stopped and not s["hi-small"].stopped
    assert not any(s[k].stopped for k in ("small", "base:lid", "base"))


def test_running_lists_only_live_servers():
    cpp = _cpp({"te-small": FakeServer(0, alive=False), "small": FakeServer(0)})
    assert cpp.running() == ["small"]


def test_whisper_server_records_use_even_when_the_request_fails():
    from backend.speech.stt.whispercpp import WhisperCppError, WhisperServer

    srv = WhisperServer(Path("x.exe"), Path("m.bin"), 1, 384)
    srv.proc = types.SimpleNamespace(poll=lambda: None)  # looks alive; nothing listens on port 1
    srv.port = 1
    srv.last_used = 0.0
    with pytest.raises(WhisperCppError):
        srv.infer(b"", "te", timeout=0.5)
    assert time.monotonic() - srv.last_used < 5


def test_app_start_warms_only_the_everyday_speech_model():
    src = (Path(__file__).parents[2] / "backend" / "main.py").read_text(encoding="utf-8")
    assert "names = [settings.stt_model]\n" in src
    assert "language_models[l] for l in settings.stt_languages" not in src


# --------------------------------------------------------------------------- idle loop
class FakeLlama:
    def __init__(self, idle: float) -> None:
        self._idle, self.slept, self.asleep = idle, False, False

    def idle_s(self) -> float:
        return self._idle

    def sleep(self) -> bool:
        self.slept = self.asleep = True
        return True


def _app(minutes, idle, active=None, cpp=None):
    from backend.main import free_idle_memory  # noqa: F401  (import check)

    store = types.SimpleNamespace(get_setting=lambda k, d=None: minutes if k == "llm_idle_sleep_min" else d)
    stt = types.SimpleNamespace(unload_idle=lambda: [], cpp=cpp)
    settings = types.SimpleNamespace(stt_model="small", wake_stt_model="base", stt_lid_model="base")
    services = types.SimpleNamespace(sessions=[object()], stt=stt, settings=settings, store=store,
                                     router=types.SimpleNamespace(_active=active or {}))
    return types.SimpleNamespace(state=types.SimpleNamespace(services=services, llama=FakeLlama(idle)))


@pytest.mark.parametrize("minutes,idle,active,slept", [
    (0, 99999, None, False),            # setting off (the default): never stopped
    (10, 5 * 60, None, False),          # not idle long enough
    (10, 11 * 60, None, True),          # idle past the setting
    (10, 11 * 60, {"r1": "llamacpp"}, False),  # a reply is streaming: never stopped mid-answer
])
def test_ai_model_sleeps_only_when_turned_on_and_idle(minutes, idle, active, slept):
    from backend.main import free_idle_memory

    app = _app(minutes, idle, active)
    free_idle_memory(app)
    assert app.state.llama.slept is slept


def test_idle_loop_stops_speech_servers_but_keeps_the_configured_models():
    from backend.main import SPEECH_IDLE_S, free_idle_memory

    seen = {}
    cpp = types.SimpleNamespace(stop_idle=lambda idle, keep: seen.update(idle=idle, keep=keep) or [])
    free_idle_memory(_app(0, 0, cpp=cpp))
    assert seen == {"idle": SPEECH_IDLE_S, "keep": {"small", "base"}}


# --------------------------------------------------------------------------- sleep / wake
def _settings(tmp_path):
    return types.SimpleNamespace(data_dir=tmp_path / "data", llamacpp_url="http://127.0.0.1:8080/v1",
                                 llamacpp_variant="vulkan", llamacpp_model="ollama:gemma3:4b",
                                 num_threads=8, num_ctx=4096, llamacpp_kv_cache="q8_0")


class FakeProc:
    def __init__(self) -> None:
        self.ended = False

    def poll(self):
        return 0 if self.ended else None

    def terminate(self):
        self.ended = True

    def wait(self, timeout=None):
        return 0


def _managed(tmp_path, monkeypatch, health=(503, 503, 200)):
    m = ls.ManagedLlamaServer(_settings(tmp_path))
    starts = []

    def fake_start():
        starts.append(1)
        m.proc = FakeProc()
        return True

    monkeypatch.setattr(m, "start", fake_start)
    answers = list(health)

    def handler(req: httpx.Request) -> httpx.Response:
        assert req.url.path == "/health" and req.url.host == "127.0.0.1"
        return httpx.Response(answers.pop(0) if len(answers) > 1 else answers[0])

    real = httpx.AsyncClient
    monkeypatch.setattr(ls.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    monkeypatch.setattr(ls.asyncio, "sleep", _no_sleep)
    m.proc = FakeProc()
    return m, starts


async def _no_sleep(_s):
    return None


def test_sleep_stops_the_server_and_wake_waits_until_the_model_is_loaded(tmp_path, monkeypatch):
    m, starts = _managed(tmp_path, monkeypatch)
    assert m.sleep() is True and m.asleep and m.proc is None
    assert m.sleep() is False  # already asleep
    assert asyncio.run(m.wake()) is True
    assert starts == [1] and not m.asleep and m.running()
    assert asyncio.run(m.wake()) is False  # awake: nothing to do


def test_two_questions_at_once_start_the_server_once(tmp_path, monkeypatch):
    m, starts = _managed(tmp_path, monkeypatch)
    m.sleep()

    async def both():
        return await asyncio.gather(m.wake(), m.wake())

    assert sorted(asyncio.run(both())) == [False, True] and starts == [1]


def test_wake_reports_a_server_that_never_loads(tmp_path, monkeypatch):
    m, _ = _managed(tmp_path, monkeypatch, health=(503,))
    m.sleep()
    with pytest.raises(RuntimeError, match="did not load"):
        asyncio.run(m.wake(timeout_s=0.05))
    assert m.asleep  # still asleep; the next question tries again


# --------------------------------------------------------------------------- provider and router
class FakeSleeper:
    alias = "gemma3:4b"

    def __init__(self, asleep=True, fail=False) -> None:
        self.asleep, self.fail, self.woken, self.touched = asleep, fail, 0, 0

    async def wake(self) -> bool:
        if self.fail:
            raise RuntimeError("boom")
        if not self.asleep:
            return False
        self.asleep, self.woken = False, self.woken + 1
        return True

    def touch(self) -> None:
        self.touched += 1


def test_sleeping_engine_looks_available_and_lists_its_model_without_a_connection():
    p = OpenAICompatProvider("llamacpp", "http://127.0.0.1:9/v1")  # nothing listens on port 9
    p.sleeper = FakeSleeper()
    h = asyncio.run(p.health_check())
    assert h.available and "asleep" in h.detail
    assert [m.id for m in asyncio.run(p.list_models())] == ["gemma3:4b"]


def test_an_engine_that_is_still_loading_is_not_reported_as_switched_off(tmp_path, monkeypatch):
    p = OpenAICompatProvider("llamacpp", "http://127.0.0.1:8080/v1")
    monkeypatch.setattr(p, "_client", lambda: httpx.AsyncClient(base_url=p.base_url, transport=httpx.MockTransport(lambda r: httpx.Response(503))))
    assert not asyncio.run(p.health_check()).starting  # started by hand: nothing is known about it
    p.sleeper = m = ls.ManagedLlamaServer(_settings(tmp_path))
    assert not asyncio.run(p.health_check()).starting  # it did not start at all
    m.proc, m.started_at = FakeProc(), time.monotonic()
    h = asyncio.run(p.health_check())
    assert h.starting and not h.available
    m.started_at -= ls.LOADING_S + 1
    assert not asyncio.run(p.health_check()).starting  # so long: something is wrong
    m.proc = None
    assert not m.loading


def test_the_end_of_loading_shows_soon(monkeypatch):
    now, checks = [100.0], []

    class Engine:
        name = "llamacpp"

        async def health_check(self):
            checks.append(now[0])
            return HealthStatus("llamacpp", len(checks) > 1, starting=len(checks) == 1)

    async def go():
        r = InferenceRouter([Engine()], default_provider="llamacpp", default_model="m")
        monkeypatch.setattr(router_module, "time", types.SimpleNamespace(monotonic=lambda: now[0]))
        assert (await r.health("llamacpp")).starting
        now[0] += router_module.STARTING_TTL_S
        await r.health("llamacpp")
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        assert (await r.health("llamacpp")).available and len(checks) == 2
        now[0] += router_module.STARTING_TTL_S
        await r.health("llamacpp")
        assert len(checks) == 2  # ready: asked every 10 seconds, as before

    asyncio.run(go())


def test_a_question_wakes_the_engine_before_streaming(monkeypatch):
    def handler(req):
        sse = 'data: {"choices":[{"delta":{"content":"Hi"}}]}\n\ndata: [DONE]\n\n'
        return httpx.Response(200, text=sse, headers={"content-type": "text/event-stream"})

    p = OpenAICompatProvider("llamacpp", "http://127.0.0.1:8080/v1")
    p.sleeper = FakeSleeper()
    monkeypatch.setattr(p, "_client", lambda: httpx.AsyncClient(base_url=p.base_url,
                                                                transport=httpx.MockTransport(handler)))

    async def go():
        out = ""
        async for ch in p.stream_generate("gemma3:4b", [ChatMessage("user", "hi")], GenerationOptions(), "r"):
            out += ch.text
        return out

    assert asyncio.run(go()) == "Hi"
    assert p.sleeper.woken == 1 and p.sleeper.touched == 1


def test_a_failed_wake_is_reported_not_hidden():
    p = OpenAICompatProvider("llamacpp", "http://127.0.0.1:8080/v1")
    p.sleeper = FakeSleeper(fail=True)
    with pytest.raises(ProviderUnavailable, match="could not start again"):
        asyncio.run(p.wake())


def test_router_warm_wakes_the_engine_while_the_user_speaks():
    p = OpenAICompatProvider("llamacpp", "http://127.0.0.1:8080/v1")
    p.sleeper = FakeSleeper()
    r = InferenceRouter([p], "llamacpp", "gemma3:4b")
    res = asyncio.run(r.warm())
    assert res == {"provider": "llamacpp", "model": "gemma3:4b", "warmed": True} and p.sleeper.woken == 1


def test_engines_kocherla_does_not_start_never_sleep():
    p = OpenAICompatProvider("lmstudio", "http://127.0.0.1:1234/v1")
    assert p.sleeper is None and asyncio.run(p.wake()) is False


# --------------------------------------------------------------------------- API
def test_ram_saver_setting_round_trip(app_client):
    st = app_client.get("/api/ram-saver").json()
    assert st["llm_idle_min"] == 0 and st["managed"] is False and 10 in st["choices"]
    st = app_client.put("/api/ram-saver", json={"llm_idle_min": 10}).json()
    assert st["llm_idle_min"] == 10
    assert app_client.get("/api/ram-saver").json()["llm_idle_min"] == 10
    assert app_client.put("/api/ram-saver", json={"llm_idle_min": 7}).status_code == 422
    assert json.loads(json.dumps(st))["asleep"] is False

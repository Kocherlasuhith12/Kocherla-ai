"""Engine adapters and packaging helpers, with fake engines (no models, no network)."""
from __future__ import annotations

import asyncio
import json
import sys
import types
from pathlib import Path

import httpx
import pytest

from backend.inference.base import ChatMessage, GenerationOptions, InferenceError
from backend.inference.providers.openai_compat import OpenAICompatProvider
from backend.inference.providers.openvino import OpenVINOProvider

ROOT = Path(__file__).resolve().parents[2]


# --------------------------------------------------------------------------- OpenVINO
class _Stat:
    def __init__(self, mean):
        self.mean = mean


class _PM:
    def get_num_input_tokens(self): return 21
    def get_num_generated_tokens(self): return 4
    def get_ttft(self): return _Stat(250.0)  # milliseconds, as OpenVINO reports it
    def get_throughput(self): return _Stat(17.5)


def fake_genai(pieces=("<think>plan</think>", "Hel", "lo")):
    calls: dict = {"pipes": [], "extra": None, "cfg": None}

    class ChatHistory:
        def __init__(self, msgs): self.msgs = msgs
        def set_extra_context(self, ctx): calls["extra"] = ctx

    class GenerationConfig:
        pass

    class LLMPipeline:
        def __init__(self, path, device, **props):
            calls["pipes"].append((path, device, props))

        def generate(self, history, cfg, streamer):
            calls["cfg"] = cfg
            calls["msgs"] = history.msgs
            for p in pieces:
                if streamer(p):
                    break
            return types.SimpleNamespace(perf_metrics=_PM())

    mod = types.SimpleNamespace(ChatHistory=ChatHistory, GenerationConfig=GenerationConfig,
                                LLMPipeline=LLMPipeline, __version__="fake")
    return mod, calls


def make_models(tmp_path: Path) -> Path:
    base = tmp_path / "models"
    (base / "openvino" / "qwen-text").mkdir(parents=True)
    (base / "openvino" / "qwen-text" / "openvino_model.xml").write_text("x")
    (base / "openvino" / "qwen-text" / "openvino_model.bin").write_bytes(b"0" * 10)
    (base / "openvino" / "gemma-vlm").mkdir()
    (base / "openvino" / "gemma-vlm" / "openvino_language_model.xml").write_text("x")
    return base


def run(coro):
    return asyncio.run(coro)


async def collect(p, model, **opts):
    text, metrics = "", None
    async for ch in p.stream_generate(model, [ChatMessage("system", "s"), ChatMessage("user", "hi")],
                                      GenerationOptions(**opts), "req-1"):
        text += ch.text
        if ch.done:
            metrics = ch.metrics
    return text, metrics


def test_openvino_reports_missing_package(tmp_path):
    p = OpenVINOProvider(make_models(tmp_path))
    p._genai = lambda: None
    h = run(p.health_check())
    assert not h.available and "not installed" in h.detail


def test_openvino_lists_only_text_models(tmp_path):
    p = OpenVINOProvider(make_models(tmp_path))
    p._genai = lambda: fake_genai()[0]
    assert [m.id for m in run(p.list_models())] == ["qwen-text"]
    assert run(p.health_check()).available


def test_openvino_rejects_unknown_device(tmp_path):
    with pytest.raises(ValueError):
        OpenVINOProvider(tmp_path, device="NPU9")


def test_openvino_refuses_paths_outside_its_folder(tmp_path):
    p = OpenVINOProvider(make_models(tmp_path))
    p._genai = lambda: fake_genai()[0]
    (tmp_path / "models" / "evil").mkdir()
    (tmp_path / "models" / "evil" / "openvino_model.xml").write_text("x")
    with pytest.raises(InferenceError):
        run(p.load_model("../evil"))
    with pytest.raises(InferenceError):
        run(p.load_model("gemma-vlm"))  # image+text export: not a text model


def test_openvino_streams_without_thinking_and_reports_engine_metrics(tmp_path):
    mod, calls = fake_genai()
    p = OpenVINOProvider(make_models(tmp_path), device="gpu", cache_dir=tmp_path / "cache")
    p._genai = lambda: mod
    text, m = run(collect(p, "qwen-text", temperature=0.0, max_tokens=7))
    assert text == "Hello"  # the <think> block is never passed on
    assert calls["extra"] == {"enable_thinking": False}
    assert calls["pipes"][0][1] == "GPU"
    assert calls["pipes"][0][2] == {"CACHE_DIR": str(tmp_path / "cache")}
    assert calls["cfg"].max_new_tokens == 7 and calls["cfg"].do_sample is False
    assert calls["msgs"][0] == {"role": "system", "content": "s"}
    assert m["completion_tokens"] == 4 and m["prompt_tokens"] == 21
    assert m["tokens_per_s"] == 17.5 and m["engine_ttft_s"] == 0.25 and m["device"] == "GPU"


def test_openvino_cancel_stops_generation(tmp_path):
    mod, _ = fake_genai(pieces=("a", "b", "c", "d"))
    p = OpenVINOProvider(make_models(tmp_path))
    p._genai = lambda: mod
    run(p.load_model("qwen-text"))

    async def go():
        out = []
        async for ch in p.stream_generate("qwen-text", [ChatMessage("user", "x")], GenerationOptions(), "r"):
            out.append(ch)
            if ch.text:
                p.cancel_generation("r")
        return out

    out = run(go())
    assert out[-1].done and out[-1].metrics.get("cancelled")


def test_openvino_unload_frees_the_pipeline(tmp_path):
    p = OpenVINOProvider(make_models(tmp_path))
    p._genai = lambda: fake_genai()[0]
    run(p.load_model("qwen-text"))
    assert run(p.list_models())[0].loaded
    run(p.unload_model("qwen-text"))
    assert not run(p.list_models())[0].loaded


# --------------------------------------------------------------------------- llama.cpp & co.
def test_openai_compat_asks_for_usage_and_no_thinking(monkeypatch):
    seen = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen["body"] = json.loads(req.content)
        sse = ('data: {"choices":[{"delta":{"content":"Hi"}}]}\n\n'
               'data: {"choices":[],"usage":{"prompt_tokens":9,"completion_tokens":3}}\n\n'
               "data: [DONE]\n\n")
        return httpx.Response(200, text=sse, headers={"content-type": "text/event-stream"})

    p = OpenAICompatProvider("llamacpp", "http://127.0.0.1:8080/v1")
    monkeypatch.setattr(p, "_client", lambda: httpx.AsyncClient(
        base_url=p.base_url, transport=httpx.MockTransport(handler)))
    text, m = run(collect(p, "gemma3:4b"))
    assert text == "Hi"
    assert seen["body"]["stream_options"] == {"include_usage": True}
    assert seen["body"]["chat_template_kwargs"] == {"enable_thinking": False}
    assert m["completion_tokens"] == 3 and m["prompt_tokens"] == 9


def test_openai_compat_still_refuses_non_loopback():
    with pytest.raises(ValueError):
        OpenAICompatProvider("llamacpp", "http://example.com/v1")


# --------------------------------------------------------------------------- scripts/llama_server.py
@pytest.fixture()
def llama_server(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    import llama_server as mod

    return mod


def test_llama_server_finds_the_gguf_ollama_already_has(tmp_path, monkeypatch, llama_server):
    man = tmp_path / "manifests" / "registry.ollama.ai" / "library" / "gemma3"
    man.mkdir(parents=True)
    (man / "4b").write_text(json.dumps({"layers": [
        {"mediaType": "application/vnd.ollama.image.projector", "digest": "sha256:proj"},
        {"mediaType": "application/vnd.ollama.image.model", "digest": "sha256:abc"}]}))
    monkeypatch.setenv("OLLAMA_MODELS", str(tmp_path))
    assert llama_server.ollama_gguf("gemma3:4b") == tmp_path / "blobs" / "sha256-abc"


def test_llama_server_runs_only_on_loopback(llama_server):
    with pytest.raises(SystemExit):
        llama_server.run("x.gguf", "cpu", "0.0.0.0", 8080, 4, 2048)


def test_llama_server_install_needs_a_published_checksum(monkeypatch, llama_server):
    rel = {"assets": [{"name": "llama-b1-bin-win-cpu-x64.zip", "digest": None,
                       "browser_download_url": "https://example.invalid/x.zip"}]}
    monkeypatch.setattr(llama_server, "_get", lambda url: json.dumps(rel).encode())
    monkeypatch.setattr(llama_server.urllib.request, "urlretrieve",
                        lambda *a: pytest.fail("must not download without a checksum"))
    with pytest.raises(SystemExit, match="no SHA-256"):
        llama_server.install("b1", "cpu")


# --------------------------------------------------------------------------- frozen build paths
def test_ui_dist_prefers_env_then_frozen_bundle(monkeypatch, tmp_path):
    import backend.main as m

    monkeypatch.setenv("KOCHERLA_UI_DIST", str(tmp_path / "ui-env"))
    assert m._ui_dist() == (tmp_path / "ui-env").resolve()
    monkeypatch.delenv("KOCHERLA_UI_DIST")
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    assert m._ui_dist() == tmp_path.resolve() / "ui"
    monkeypatch.delattr(sys, "_MEIPASS")
    assert m._ui_dist() == ROOT / "apps" / "desktop" / "dist"


# --------------------------------------------------------------------------- managed llama-server
def _settings(tmp_path, **kw):
    base = dict(data_dir=tmp_path / "data", llamacpp_url="http://127.0.0.1:8080/v1", llamacpp_variant="vulkan",
                llamacpp_model=str(tmp_path / "m.gguf"), num_threads=8, num_ctx=4096,
                llamacpp_kv_cache="q8_0")
    base.update(kw)
    return types.SimpleNamespace(**base)


def test_managed_llama_server_builds_a_loopback_gpu_command(tmp_path):
    from backend.inference.llamacpp_server import ManagedLlamaServer

    exe = tmp_path / "data" / "engines" / "llama.cpp" / "b1-vulkan" / "llama-server.exe"
    exe.parent.mkdir(parents=True)
    exe.write_text("")
    (tmp_path / "m.gguf").write_text("")
    cmd = ManagedLlamaServer(_settings(tmp_path)).command()
    assert cmd[0] == str(exe)
    assert cmd[cmd.index("--host") + 1] == "127.0.0.1" and cmd[cmd.index("--port") + 1] == "8080"
    assert cmd[cmd.index("-ngl") + 1] == "999" and cmd[cmd.index("--alias") + 1] == "m"


def test_managed_llama_server_reports_missing_engine_without_starting(tmp_path):
    from backend.inference.llamacpp_server import ManagedLlamaServer

    m = ManagedLlamaServer(_settings(tmp_path))
    assert m.start() is False and "not installed" in m.error and m.proc is None


def test_managed_llama_server_refuses_non_loopback(tmp_path):
    from backend.inference.llamacpp_server import build_command

    with pytest.raises(ValueError):
        build_command(Path("s.exe"), Path("m.gguf"), "m", "192.168.1.5", 8080, variant="cpu", threads=4, ctx=2048)


# --------------------------------------------------------------------------- shared settings file
def test_settings_read_the_shared_env_file_and_the_local_one_wins(tmp_path, monkeypatch):
    from backend import config

    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.delenv("KOCHERLA_IGNORE_ENV_FILES")
    (tmp_path / "KocherlaAI").mkdir()
    (tmp_path / "KocherlaAI" / ".env").write_text(
        'KOCHERLA_LLAMACPP_MANAGED=true\nKOCHERLA_FALLBACK_PROVIDERS=["ollama"]\nKOCHERLA_NUM_CTX=2048\n')
    work = tmp_path / "work"
    work.mkdir()
    (work / ".env").write_text("KOCHERLA_NUM_CTX=3072\n")
    monkeypatch.chdir(work)
    files = config._env_files()
    assert files == (str(tmp_path / "KocherlaAI" / ".env"), ".env")
    s = config.Settings(_env_file=files)
    assert s.llamacpp_managed is True and s.fallback_providers == ["ollama"]
    assert s.num_ctx == 3072  # the working folder's .env is read last


def test_tests_ignore_env_files():
    from backend import config

    assert config._env_files() == ()

"""Offline verification: the core voice assistant must work with NO internet.

Every socket connection to a non-loopback address is blocked inside this test
process, then the real pipeline is exercised end to end with real models:
TTS (Piper) -> audio -> STT (Whisper) and a full spoken voice turn over the
WebSocket (PTT audio in -> transcript -> LLM -> spoken audio out).

Requires installed speech models and Ollama with the default model; otherwise
the tests are skipped (not passed).
Run: pytest -m offline tests/offline -v
"""
from __future__ import annotations

import io
import ipaddress
import os
import socket
import struct
import wave
from pathlib import Path

import numpy as np
import pytest

from tests.conftest import ollama_has

REAL_MODELS = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "KocherlaAI" / "data" / "models"
LLM = os.environ.get("KOCHERLA_TEST_MODEL", "gemma3:4b")
NEEDED = ["whisper/whisper-small/model.bin", "whisper/whisper-base/model.bin",
          "piper/en_US-lessac-medium/en_US-lessac-medium.onnx",
          "piper/te_IN-padmavathi-medium/te_IN-padmavathi-medium.onnx"]

pytestmark = [
    pytest.mark.offline, pytest.mark.integration, pytest.mark.slow,
    pytest.mark.skipif(not all((REAL_MODELS / p).exists() for p in NEEDED), reason="speech models not installed"),
]

BLOCKED: list[str] = []


def _is_loopback(host) -> bool:
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return host in ("localhost",)


@pytest.fixture(autouse=True)
def no_internet(monkeypatch):
    real_connect = socket.socket.connect
    real_gai = socket.getaddrinfo

    def guarded_connect(self, address):
        host = address[0] if isinstance(address, tuple) else address
        if not _is_loopback(host):
            BLOCKED.append(str(address))
            raise OSError(f"offline test: blocked connection to {address}")
        return real_connect(self, address)

    def guarded_gai(host, *a, **kw):
        if host not in (None, "localhost") and not _is_loopback(host):
            BLOCKED.append(f"dns:{host}")
            raise socket.gaierror(f"offline test: blocked DNS lookup of {host}")
        return real_gai(host, *a, **kw)

    monkeypatch.setattr(socket.socket, "connect", guarded_connect)
    monkeypatch.setattr(socket, "getaddrinfo", guarded_gai)
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    BLOCKED.clear()
    yield
    assert not BLOCKED, f"core tried to reach the network: {BLOCKED}"


@pytest.fixture
def client(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from backend import config

    monkeypatch.setenv("KOCHERLA_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("KOCHERLA_MODELS_PATH", str(REAL_MODELS))
    config.get_settings.cache_clear()
    from backend.main import create_app

    app = create_app()
    token = config.get_settings().api_token()
    with TestClient(app, base_url="http://127.0.0.1:8765") as c:
        c.headers["Authorization"] = f"Bearer {token}"
        yield c
    config.get_settings.cache_clear()


def _wav_to_pcm16k(wav_bytes: bytes) -> bytes:
    with wave.open(io.BytesIO(wav_bytes)) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32)
    n = int(len(x) * 16000 / sr)
    y = np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x)
    return y.astype(np.int16).tobytes()


def test_tts_then_stt_round_trip_offline(client):
    from backend.evaluation.metrics import cer

    for lang, text in [("te", "ఇప్పుడు సమయం ఎంత?"), ("en", "Open the calculator application.")]:
        r = client.post("/api/speech/speak", json={"text": text, "language": lang})
        assert r.status_code == 200 and r.headers["content-type"] == "audio/wav"
        t = client.post("/api/speech/transcribe", files={"file": ("a.wav", r.content, "audio/wav")}).json()
        assert t["language"] == lang
        assert cer(text, t["text"]) < 0.3, t


@pytest.mark.skipif(not ollama_has(LLM), reason=f"Ollama {LLM} not available")
def test_spoken_voice_turn_end_to_end_offline(client):
    """Push-to-talk audio of a spoken question -> transcript -> LLM -> spoken reply."""
    wav = client.post("/api/speech/speak", json={"text": "What is artificial intelligence?", "language": "en"}).content
    pcm = _wav_to_pcm16k(wav) + b"\x00\x00" * 16000  # + 1 s silence
    with client.websocket_connect("/ws/voice", headers={"host": "127.0.0.1:8765"}) as ws:
        assert ws.receive_json()["type"] == "ready"
        ws.receive_json()  # state idle
        ws.send_json({"type": "config", "model": LLM, "provider": "ollama", "max_tokens": 60})
        ws.send_json({"type": "ptt_start"})
        for i in range(0, len(pcm), 1024):
            ws.send_bytes(pcm[i:i + 1024])
        ws.send_json({"type": "ptt_end"})
        events, audio_frames = [], 0
        while True:
            msg = ws.receive()
            if msg.get("bytes"):
                assert msg["bytes"][:4] == b"KAUD"
                seq, rate = struct.unpack("<II", msg["bytes"][4:12])
                assert rate > 8000
                audio_frames += 1
                continue
            e = __import__("json").loads(msg["text"])
            events.append(e)
            if e["type"] == "error":
                pytest.fail(f"pipeline error: {e}")
            if e["type"] == "assistant_done":
                break
    transcript = next(e for e in events if e["type"] == "transcript")
    assert "artificial intelligence" in transcript["text"].lower()
    done = next(e for e in events if e["type"] == "assistant_done")
    assert len(done["text"].split()) >= 4
    assert audio_frames >= 1, "no spoken audio was produced"
    m = done["metrics"]
    assert m["stt_s"] > 0 and m["first_audio_s"] > 0 and m["tokens_per_s"] > 0
    print("\nmeasured voice turn:", {k: m.get(k) for k in ("stt_s", "llm_ttft_s", "tokens_per_s", "first_audio_s", "turn_s")})

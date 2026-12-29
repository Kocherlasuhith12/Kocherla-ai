"""whisper.cpp transcription: window sizing, discovery, fallback and the early start.
No real engine runs here: whisper-cli is replaced by fakes."""
from __future__ import annotations

import numpy as np

from backend.speech.stt import whispercpp
from backend.speech.stt.whisper_stt import WhisperSTT
from backend.speech.stt.whispercpp import WhisperCpp, WhisperCppError, audio_ctx, find_cli


def test_window_covers_the_clip_with_a_margin():
    assert audio_ctx(1.2) == 384  # short commands use the smallest window
    assert audio_ctx(10.0) == 640  # 12 s needed: 600 frames, rounded up to 64
    assert audio_ctx(40.0) == 1500  # never more than the full 30 s
    assert audio_ctx(1.2, min_ctx=0) == 1500  # 0 = always the full window
    # Every window holds the clip itself (50 frames per second).
    for secs in (0.5, 3.0, 5.6, 7.0, 20.0, 27.9):
        assert audio_ctx(secs) >= secs * 50


def test_find_cli_prefers_the_plain_cpu_build(tmp_path):
    assert find_cli(tmp_path) is None
    for build in ("b1-blas", "b1-cpu/Release"):
        d = tmp_path / "whisper.cpp" / build
        d.mkdir(parents=True)
        (d / "whisper-cli.exe").write_bytes(b"")
    assert "cpu" in str(find_cli(tmp_path))


def test_discover_needs_both_the_engine_and_the_models(tmp_path):
    models = tmp_path / "models"
    models.mkdir()
    assert WhisperCpp.discover(models) is None
    cli = tmp_path / "engines" / "whisper.cpp" / "b1" / "whisper-cli.exe"
    cli.parent.mkdir(parents=True)
    cli.write_bytes(b"")
    assert WhisperCpp.discover(models) is None  # no ggml models yet
    (models / "whisper-ggml").mkdir()
    (models / "whisper-ggml" / "ggml-te-small-q8_0.bin").write_bytes(b"x")
    c = WhisperCpp.discover(models)
    assert c is not None and c.model_path("te-small") is not None and c.model_path("small") is None


def test_a_failed_run_raises(monkeypatch, tmp_path):
    class Done:
        returncode = 1
        stdout = ""
        stderr = "error: failed to load model"

    monkeypatch.setattr(whispercpp.subprocess, "run", lambda *a, **k: Done())
    c = WhisperCpp(tmp_path / "whisper-cli.exe", tmp_path)
    try:
        c.transcribe(np.zeros(16000, dtype=np.float32), "en", tmp_path / "m.bin")
    except WhisperCppError as e:
        assert "failed to load model" in str(e)
    else:
        raise AssertionError("expected WhisperCppError")


class FakeCpp:
    def __init__(self, fail: bool = False):
        self.calls: list[tuple[str, str]] = []
        self.fail = fail

    def model_path(self, name):
        return name

    def transcribe(self, audio, language, model, prompt=None):
        self.calls.append((language, model))
        if self.fail:
            raise WhisperCppError("boom")
        return f"{language}:{model}"


def stt_with(cpp, detected: str, tmp_path) -> WhisperSTT:
    stt = WhisperSTT(tmp_path, 4, ["en", "te", "hi"], lid_model="base", lid_unsure="hint", cpp=cpp)
    stt._detect = lambda audio, size, hint: (detected, 0.95, {detected: 0.95}, "whisper-base")
    return stt


AUDIO = np.zeros(16000, dtype=np.float32)


def test_same_language_uses_the_early_run(tmp_path):
    cpp = FakeCpp()
    t = stt_with(cpp, "te", tmp_path).transcribe_sync(AUDIO, "small", hint="te")
    assert t.engine == "whisper.cpp" and t.text == "te:te-small" and t.model == "whisper-te-small"
    assert cpp.calls == [("te", "te-small")]  # transcribed once


def test_a_language_switch_transcribes_again_in_the_new_language(tmp_path):
    cpp = FakeCpp()
    t = stt_with(cpp, "en", tmp_path).transcribe_sync(AUDIO, "small", hint="hi")
    assert t.language == "en" and t.text == "en:small"
    assert cpp.calls[-1] == ("en", "small")


def test_whispercpp_failure_falls_back_to_faster_whisper(tmp_path):
    stt = stt_with(FakeCpp(fail=True), "en", tmp_path)

    class Seg:
        text = " hello "

    class Model:
        def transcribe(self, audio, **kw):
            return [Seg()], None

    stt._get = lambda size: Model()
    t = stt.transcribe_sync(AUDIO, "small", hint="en")
    assert t.engine == "faster-whisper" and t.text == "hello"

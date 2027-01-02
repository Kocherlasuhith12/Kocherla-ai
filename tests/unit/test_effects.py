"""The sound effects: the user's own files, one switch, and a sound only for the moments that have one."""
import asyncio
import types
from pathlib import Path

import pytest

from backend import effects
from backend.config import Settings
from backend.voice import session as vs


def ring(s) -> list:
    return [d["name"] + ("-plain" if d["plain"] else "") for k, d in s.sent if k == "effect"]


@pytest.fixture
def window(tmp_path):
    """A voice session that only notes what it sends."""
    s = vs.VoiceSession.__new__(vs.VoiceSession)
    s.s = types.SimpleNamespace(settings=Settings(data_dir=tmp_path))
    s.device, s.closed, s.sent, s.language = None, False, [], "en"

    async def emit(kind, **data):
        s.sent.append((kind, data))

    async def speak(text, lang, turn=None):
        s.sent.append(("said", text))

    s.emit, s._speak_short, s._address = emit, speak, lambda text, lang: text
    return s


# -- the files and the switch ---------------------------------------------------------------------
def test_the_switch_and_the_files(app_client):
    st = app_client.get("/api/sounds").json()
    assert st["on"] is True and st["files"] == {}
    folder = Path(st["folder"])
    assert app_client.put("/api/sounds", json={"on": False}).json()["on"] is False
    assert (folder / "off").is_file()  # the desktop app looks for it before the service runs (main.rs, play_start)
    assert app_client.put("/api/sounds", json={"on": True}).json()["on"] is True and not (folder / "off").exists()

    (folder / "done.wav").write_bytes(b"RIFFfake")
    (folder / "secret.wav").write_bytes(b"no")
    (folder / "wake.wav").write_bytes(b"RIFFwake")
    (folder / "rest.mp3").write_bytes(b"0" * (effects.MAX_BYTES + 1))
    files = app_client.get("/api/sounds").json()["files"]
    assert set(files) == {"done"}
    r = app_client.get("/api/sounds/done")
    assert r.content == b"RIFFfake" and r.headers["content-type"] == "audio/wav"
    for name in ("secret", "rest", "alarm", "off"):
        assert app_client.get(f"/api/sounds/{name}").status_code == 404
    (folder / "done.wav").write_bytes(b"RIFFanother")
    assert app_client.get("/api/sounds").json()["files"]["done"] != files["done"]  # the pages fetch it again


# -- which results have a sound -------------------------------------------------------------------
@pytest.mark.parametrize("res, confirmed, sound", [
    ({"status": "ok", "tool": "phone_reply"}, True, "done"),
    ({"status": "ok", "tool": "whatsapp_send"}, False, "done"),
    ({"status": "ok", "tool": "set_timer"}, False, "done"),
    ({"status": "ok", "tool": "get_time"}, False, None),
    ({"status": "ok", "tool": "open_app"}, False, None),
    ({"status": "ok", "tool": "phone_call"}, True, None),
    ({"status": "unverified", "tool": "whatsapp_send"}, True, None),  # never a sound of success for what was not checked
    ({"status": "needs_confirmation"}, False, None),
    ({"status": "declined", "tool": "phone_reply"}, False, None),
    ({"status": "error", "tool": "open_app", "code": "app_missing"}, False, "error"),
    ({"status": "error", "tool": "whatsapp_send", "code": "wa_no_message"}, False, None),  # "What should I write?"
])
def test_the_sound_of_a_result(res, confirmed, sound):
    assert effects.for_result(res, confirmed) == sound


def test_the_tools_named_here_exist(app_client):
    have = {t["name"] for t in app_client.get("/api/tools").json()["tools"]}
    assert effects.KEPT | effects.CALLS <= have


# -- in a conversation ----------------------------------------------------------------------------
def test_off_means_off_but_an_alarm_still_beeps(window, tmp_path):
    async def go():
        for name in ("done", "alarm", None):
            await window.effect(name)
        effects.switch(tmp_path, False)
        for name in ("done", "error", "notify", "rest", "alarm", "reminder"):
            await window.effect(name)
    asyncio.run(go())
    assert ring(window) == ["done", "alarm", "alarm-plain", "reminder-plain"]


def test_a_yes_sounds_when_it_was_done(window):
    results = {"a": {"status": "ok", "tool": "phone_reply"}, "b": {"status": "error", "tool": "phone_reply", "code": "phone_offline"},
               "c": {"status": "declined", "tool": "phone_reply"}}

    window.pending_multi = window.pending_action = None
    window._tool_phrase = lambda tool, res, lang: res["status"]
    window.s.tools = types.SimpleNamespace(confirm=lambda action, yes: results[action])
    for action in results:
        asyncio.run(window._resolve_confirmation(action, action != "c", "en"))
    order = [d["name"] if k == "effect" else d for k, d in window.sent if k in ("effect", "said")]
    assert order[:4] == ["done", "ok", "error", "error"] and ring(window) == ["done", "error"]  # the sound, then the words


def test_an_alarm_rings_before_it_is_said(window):
    window.state = "idle"
    asyncio.run(window.speak_notification("Alarm", "en", shown=True, sound="alarm"))
    assert [k for k, _ in window.sent] == ["effect", "said"]
    window.state = "thinking"  # it cannot be said now: no sound without the words either
    asyncio.run(window.speak_notification("Alarm", "en", shown=True, sound="alarm"))
    assert ring(window) == ["alarm"]


def test_the_rest_sound_follows_the_words_and_only_those(window):
    window.state, window.audio_seq, window.sessions = "idle", 0, set()

    async def state(x):
        window.sent.append(("state", x))
    window.set_state, window._others = state, lambda: []
    asyncio.run(window._rest("take rest", "en", False))  # no voice installed: nothing to wait for
    kinds = [k for k, _ in window.sent]
    assert ring(window) == ["rest"] and kinds.index("said") < kinds.index("effect")
    window.resting = True  # another last word, such as a notification that was read out
    asyncio.run(window._after_reply())
    assert ring(window) == ["rest"]

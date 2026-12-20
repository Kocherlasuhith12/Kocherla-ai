"""Real device actions on this Windows computer (no mocks). Opt-in only (pytest.ini leaves
the `device` marker out of the default run, so CI and a plain `pytest` never touch the device):

    pytest -m device tests/integration/test_device_actions.py -v

What they do, and what they restore:
* volume: changes the system volume by a few points and puts back the exact previous level
  and mute state;
* brightness: dims the screen by ten points for about a second, then restores the exact level;
* player: plays a generated, quiet (-30 dB) tone through the default speakers for a few
  seconds, checking pause / resume / next / stop by the playback position;
* apps: opens Notepad and asks it to close. Skipped if Notepad is already open, so the
  user's own Notepad windows are never touched;
* offline: all of the above run while every non-loopback connection is blocked.
"""
from __future__ import annotations

import ipaddress
import platform
import socket
import time
import wave

import numpy as np
import pytest

pytestmark = [pytest.mark.integration, pytest.mark.device,
              pytest.mark.skipif(platform.system() != "Windows", reason="Windows device actions")]

BLOCKED: list[str] = []


@pytest.fixture(autouse=True)
def no_internet(monkeypatch):
    real = socket.socket.connect

    def guarded(self, address):
        host = address[0] if isinstance(address, tuple) else address
        try:
            loop = ipaddress.ip_address(host).is_loopback
        except ValueError:
            loop = host == "localhost"
        if not loop:
            BLOCKED.append(str(address))
            raise OSError(f"offline test: blocked {address}")
        return real(self, address)

    monkeypatch.setattr(socket.socket, "connect", guarded)
    yield
    assert BLOCKED == [], f"local actions tried to reach the network: {BLOCKED}"


def _has_output() -> bool:
    try:
        import sounddevice as sd

        return sd.query_devices(kind="output") is not None
    except Exception:
        return False


def test_volume_round_trip():
    from backend.actions import system

    try:
        before = system.get_volume()
    except Exception as e:  # e.g. a server or CI runner with no speakers ("Element not found")
        pytest.skip(f"no default audio endpoint: {e}")
    target = before["level"] - 5 if before["level"] >= 5 else before["level"] + 5
    try:
        r = system.set_volume(target)
        assert r["verified"] and abs(r["level"] - target) <= 1
        r = system.change_volume(+3)
        assert r["verified"] and abs(r["level"] - (target + 3)) <= 1
        m = system.set_mute(True)
        assert m["verified"] and m["muted"]
        m = system.set_mute(False)
        assert m["verified"] and not m["muted"]
    finally:
        system.set_volume(before["level"])
        system.set_mute(before["muted"])
    after = system.get_volume()
    assert abs(after["level"] - before["level"]) <= 1 and after["muted"] == before["muted"]


def test_brightness_round_trip():
    from backend.actions import system

    try:
        before = system.get_brightness()["level"]
    except system.ActionError as e:
        pytest.skip(f"this screen does not expose brightness to Windows: {e}")
    target = before - 10 if before >= 20 else before + 10
    try:
        r = system.set_brightness(target)
        assert r["verified"] and abs(r["level"] - target) <= 1, r
        r = system.change_brightness(+5)
        assert r["verified"] and abs(r["level"] - (target + 5)) <= 1, r
    finally:
        system.set_brightness(before)
    assert abs(system.get_brightness()["level"] - before) <= 1


def _tone(path, freq: float, seconds: float = 4.0, sr: int = 22050) -> None:
    t = np.arange(int(sr * seconds)) / sr
    pcm = (0.03 * np.sin(2 * np.pi * freq * t) * 32767).astype(np.int16)  # about -30 dB: quiet
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


@pytest.mark.skipif(not _has_output(), reason="no audio output device")
def test_local_player_real_audio(tmp_path):
    from backend.actions.media import LocalPlayer, MediaActions, MusicLibrary

    _tone(tmp_path / "Alpha tone.wav", 440)
    _tone(tmp_path / "Beta tone.wav", 660)
    media = MediaActions(MusicLibrary(lambda: [tmp_path]), LocalPlayer())
    media.player.set_volume(0.3)
    try:
        assert media.library.scan() == 2
        r = media.play("alpha")  # one match
        assert r["verified"], r
        assert media.player.current.title == "Alpha tone" and r["queue_length"] == 1
        r = media.control("next")  # nothing after it: playback must stop, and say so
        assert r["verified"] and r["track"] == "" and not media.player.active, r

        r = media.play("tone")  # both tracks
        assert r["verified"] and r["queue_length"] == 2, r
        first = media.player.current.title
        time.sleep(0.5)
        r = media.control("pause")
        assert r["verified"], r
        r = media.control("resume")
        assert r["verified"], r
        r = media.control("next")
        assert r["verified"] and r["track"] and first not in r["track"], r
        media.player.duck(True)
        assert media.player.status()["ducked"] is True
        r = media.control("stop")
        assert r["verified"] and media.player.state == "stopped"
    finally:
        media.player.stop(wait=True)


def test_open_and_close_notepad():
    from backend.actions import system

    if system._app_windows(system.APPS["notepad"]):
        pytest.skip("Notepad is already open; the test does not touch the user's windows")
    r = system.open_app("notepad")
    assert r["verified"], r
    assert system._wait(lambda: bool(system._app_windows(system.APPS["notepad"])), 8), "no Notepad window appeared"
    c = system.close_app("notepad")
    assert c["verified"], c
    with pytest.raises(system.ActionError):
        system.close_app("notepad")  # not open any more


def test_installed_apps_are_resolved():
    from backend.actions import system

    apps = system.installed_apps()
    assert "notepad" in apps and "explorer" in apps

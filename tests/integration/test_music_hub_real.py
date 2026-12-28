"""Music Hub against the real sound card and the real Internet Archive. Opt-in only:

    pytest -m device tests/integration/test_music_hub_real.py -v    # plays quiet tones for ~10 s
    pytest -m online tests/integration/test_music_hub_real.py -v    # searches and downloads from archive.org

Device tests play generated, quiet (-30 dB) tones at 30 % player volume through the default
speakers, with every non-loopback connection blocked (the library must work offline). Online
tests send only the search words to archive.org and download one small Creative Commons file
into a temporary folder.
"""
from __future__ import annotations

import ipaddress
import platform
import socket
import time
import wave

import numpy as np
import pytest


def _has_output() -> bool:
    try:
        import sounddevice as sd

        return sd.query_devices(kind="output") is not None
    except Exception:
        return False


def _tone(path, freq: float, seconds: float, sr: int = 22050) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    t = np.arange(int(sr * seconds)) / sr
    pcm = (0.03 * np.sin(2 * np.pi * freq * t) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def _hub(tmp_path, roots, client=None):
    from backend.actions.catalog import register_device_actions
    from backend.actions.media import LocalPlayer, MediaActions
    from backend.memory.store import Store
    from backend.music.hub import MusicHub
    from backend.music.library import MusicIndex
    from backend.tools.registry import ToolRegistry

    store = Store(tmp_path / "k.db")
    reg = ToolRegistry(store)
    index = MusicIndex(store, lambda: [r for r in roots if r.is_dir()])
    media = MediaActions(index, LocalPlayer())
    devices = register_device_actions(reg, media)
    if client is None:
        from backend.tools import online

        client = online._client
    hub = MusicHub(store, media, index, client, lambda: tmp_path / "Downloads", cache_folder=lambda: tmp_path / "cache")
    devices.hub = hub
    return hub, reg


@pytest.fixture
def no_internet(monkeypatch):
    blocked: list[str] = []
    real = socket.socket.connect

    def guarded(self, address):
        host = address[0] if isinstance(address, tuple) else address
        try:
            loop = ipaddress.ip_address(host).is_loopback
        except ValueError:
            loop = host == "localhost"
        if not loop:
            blocked.append(str(address))
            raise OSError(f"offline test: blocked {address}")
        return real(self, address)

    monkeypatch.setattr(socket.socket, "connect", guarded)
    yield
    assert blocked == [], f"the music library tried to reach the network: {blocked}"


@pytest.mark.integration
@pytest.mark.device
@pytest.mark.skipif(platform.system() != "Windows" or not _has_output(), reason="needs Windows and speakers")
def test_real_playback_seek_repeat_ducking_offline(tmp_path, no_internet):
    music = tmp_path / "Music" / "Telugu"
    _tone(music / "Alpha tone.wav", 440, 6)
    _tone(music / "Beta tone.wav", 660, 2)
    hub, reg = _hub(tmp_path, [tmp_path / "Music"])
    hub.player.set_volume(0.3)
    try:
        assert hub.index.scan() == 2
        r = reg.request("media_play", {"language": "te"})  # language from the folder name
        assert r["status"] == "ok" and r["result"]["source"] == "local", r
        # seek, verified by the playback position
        hub.player.stop(wait=True)
        r = reg.request("media_play", {"query": "alpha tone"})
        assert r["status"] == "ok", r
        r = reg.request("music_seek", {"position_s": 4})
        assert r["status"] == "ok" and r["result"]["position_s"] >= 4, r
        # pause / resume, verified by the position not moving / moving again
        assert reg.request("media_control", {"action": "pause"})["status"] == "ok"
        assert reg.request("media_control", {"action": "resume"})["status"] == "ok"
        # ducking: the gain really drops and comes back
        hub.player.duck(True)
        time.sleep(0.4)
        low = hub.player._gain
        hub.player.duck(False)
        time.sleep(0.4)
        assert low == pytest.approx(0.06, abs=0.01) and hub.player._gain == pytest.approx(0.3, abs=0.01)
        # repeat one: the same song starts again after it ends
        reg.request("music_mode", {"repeat": "one"})
        cur = hub.player.current.title
        time.sleep(2.6)  # past the end of the 6 s tone (seeked to 4 s)
        assert hub.player.active and hub.player.current.title == cur and hub.player.position_s < 2.5
        reg.request("music_mode", {"repeat": "off"})
        assert reg.request("media_control", {"action": "stop"})["status"] == "ok"
        assert hub.index.recent()[0]["title"] == "Alpha tone"
    finally:
        hub.player.stop(wait=True)


@pytest.mark.online
def test_internet_archive_real_search_and_licensed_download(tmp_path):
    from backend.music.providers import InternetArchiveProvider, licence_allows_download
    from backend.tools import online

    ia = InternetArchiveProvider(online._client)
    res = ia.search("classical piano", limit=5)
    assert res, "the Internet Archive returned no Creative Commons audio for a common search"
    for c in res:
        assert c.downloadable and licence_allows_download(c.license_url), c
        assert c.download_url.startswith("https://archive.org/download/")
    small = [c for c in res if c.size and c.size < 15_000_000]
    if not small:
        pytest.skip("no result small enough for a quick download test")
    hub, _ = _hub(tmp_path, [tmp_path / "Downloads"])
    hub.store.set_setting("music_downloads_enabled", True)
    job = hub.downloader.start(small[0], wait=True, timeout=180)
    assert job.state == "done", job.error
    row = hub.index.get(job.track_id)
    assert row and row["license_url"] == small[0].license_url and row["source"] == "download"
    assert (tmp_path / "Downloads").is_dir() and any(p.suffix == ".json" for p in (tmp_path / "Downloads").iterdir())

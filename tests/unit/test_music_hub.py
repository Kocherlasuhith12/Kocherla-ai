"""Music Hub: library index, search, player, intents, providers, downloads, hub flow, API.

Audio files are real (written with PyAV into tmp_path) and really decoded; only the sound card
is replaced by a fake output stream, and the internet by httpx.MockTransport.
"""
from __future__ import annotations

import json
import shutil
import sys
import time
import types
from pathlib import Path

import httpx
import numpy as np
import pytest

from backend.actions import media
from backend.actions.catalog import register_device_actions
from backend.actions.media import LocalPlayer, MediaActions, Track
from backend.actions.router import RouteContext, route_rules
from backend.memory.store import Store
from backend.music.downloads import DownloadError, Downloader, inside, safe_filename
from backend.music.hub import MusicHub
from backend.music.library import MusicIndex
from backend.music.providers import (Candidate, InternetArchiveProvider, licence_allows_download, licence_name,
                                     safe_host)
from backend.music.text import guess_language, loose, to_latin
from backend.tools.registry import ToolRegistry

REAL_RUN = LocalPlayer._run  # kept before tests/unit/conftest.py forbids audio output
SPEED = 8  # the fake sound card plays 8x faster than real time


# -- helpers ------------------------------------------------------------------------------------------
def make_audio(path: Path, seconds: float = 1.0, freq: float = 440, **tags) -> Path:
    import av

    path.parent.mkdir(parents=True, exist_ok=True)
    codec = {".flac": "flac", ".wav": "pcm_s16le", ".mp3": "libmp3lame", ".m4a": "aac"}[path.suffix]
    with av.open(str(path), "w") as c:
        for k, v in tags.items():
            c.metadata[k] = v
        s = c.add_stream(codec, rate=44100, layout="stereo")
        n = int(44100 * seconds)
        x = (0.1 * np.sin(2 * np.pi * freq * np.arange(n) / 44100) * 32767).astype(np.int16)
        fr = av.AudioFrame.from_ndarray(np.repeat(x, 2).reshape(1, -1), format="s16", layout="stereo")
        fr.sample_rate = 44100
        for p in s.encode(fr):
            c.mux(p)
        for p in s.encode(None):
            c.mux(p)
    return path


class FakeStream:
    instances: list = []

    def __init__(self, **kw):
        self.active, self.written, self.gains = False, 0, []
        FakeStream.instances.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def start(self):
        self.active = True

    def abort(self):
        self.active = False

    def write(self, pcm):
        self.written += len(pcm)
        self.gains.append(float(np.abs(pcm).max()))
        time.sleep(len(pcm) / 48000 / SPEED)


@pytest.fixture
def fake_audio(monkeypatch):
    FakeStream.instances = []
    monkeypatch.setitem(sys.modules, "sounddevice", types.SimpleNamespace(OutputStream=FakeStream))
    monkeypatch.setattr(LocalPlayer, "_run", REAL_RUN)
    yield
    # no playback thread may outlive the test


def wait(pred, timeout=5.0):
    end = time.monotonic() + timeout
    while not pred():
        if time.monotonic() > end:
            return False
        time.sleep(0.02)
    return True


@pytest.fixture
def lib(tmp_path):
    """A small library: Telugu, Hindi and English songs, a duplicate and a corrupt file."""
    root = tmp_path / "Music"
    make_audio(root / "Telugu" / "RRR" / "01 natu.flac", title="Naatu Naatu", artist="Rahul Sipligunj",
               album="RRR", composer="M. M. Keeravani", genre="Film")
    make_audio(root / "Telugu" / "Sarkaru" / "kalaavathi.mp3", title="కళావతి", artist="Sid Sriram",
               album="Sarkaru Vaari Paata", composer="Thaman S")
    make_audio(root / "Hindi" / "dilse.mp3", title="Chaiyya Chaiyya", artist="Sukhwinder Singh", album="Dil Se",
               composer="A. R. Rahman", genre="Bollywood")
    make_audio(root / "English" / "wake.m4a", title="Wake Up", artist="Anirudh Ravichander", album="Gym Mix")
    make_audio(root / "misc" / "Vaathi Coming.wav", artist="Anirudh Ravichander")  # no title tag: file name
    shutil.copy(root / "Telugu" / "RRR" / "01 natu.flac", root / "misc" / "natu copy.flac")  # duplicate
    (root / "misc" / "broken.mp3").write_bytes(b"\x00not audio" * 50)
    return root


def build(tmp_path, roots, handler=None, youtube=None):
    store = Store(tmp_path / "k.db")
    reg = ToolRegistry(store)
    index = MusicIndex(store, lambda: [r for r in roots if r.is_dir()])
    m = MediaActions(index, LocalPlayer())
    devices = register_device_actions(reg, m)

    def client():
        return httpx.Client(transport=httpx.MockTransport(handler or (lambda r: httpx.Response(503))))

    hub = MusicHub(store, m, index, client, lambda: tmp_path / "Downloads",
                   youtube_play=youtube, youtube_allowed=lambda: youtube is not None,
                   cache_folder=lambda: tmp_path / "cache")
    devices.hub = hub
    return hub, reg


# -- text -------------------------------------------------------------------------------------------
def test_transliteration_matches_romanised_spellings():
    assert loose("నాటు నాటు") == loose("Naatu Naatu") == loose("natu natu")
    assert loose("కళావతి") == loose("Kalaavathi")
    assert loose("ఊ అంటావా") == loose("Oo Antava")
    assert loose("दिल से") == loose("Dil Se")
    assert to_latin("हिंदी") == "himdii" and loose("हिंदी") == loose("hindi")


def test_language_guess_from_tags_folders_and_script():
    assert guess_language("tel") == "te"
    assert guess_language("", "Bollywood") == "hi"
    assert guess_language("und", "", "", "Telugu") == "te"
    assert guess_language("", "", "", "", "కళావతి") == "te"
    assert guess_language("", "Film", "Gym Mix", "English") == "en"
    assert guess_language("", "Pop") == ""


# -- library index ------------------------------------------------------------------------------------
def test_scan_reads_tags_finds_duplicates_and_corrupt_files(tmp_path, lib):
    hub, _ = build(tmp_path, [lib])
    idx = hub.index
    assert idx.scan() == 5  # 7 files: one duplicate, one unreadable
    st = idx.stats()
    assert st["duplicates"] == 1 and st["unreadable"] == 1
    natu = idx.browse("naatu")[0]
    assert natu["album"] == "RRR" and natu["composer"] == "M. M. Keeravani" and natu["language"] == "te"
    assert idx.browse(language="hi")[0]["title"] == "Chaiyya Chaiyya"
    assert any(t["title"] == "Vaathi Coming" for t in idx.browse())  # untagged file: its name
    dup = idx.duplicates()[0]
    assert dup["path"].endswith("natu copy.flac") and dup["original_path"].endswith("01 natu.flac")
    f = idx.facets()
    assert {a["value"] for a in f["artists"]} >= {"Anirudh Ravichander", "Sid Sriram"}
    assert {x["value"] for x in f["languages"]} == {"te", "hi", "en"}


def test_scan_is_incremental_and_marks_missing_files(tmp_path, lib):
    calls = []
    from backend.music import library

    def counting(p):
        calls.append(p.name)
        return library.read_tags(p)

    store = Store(tmp_path / "k.db")
    idx = MusicIndex(store, lambda: [lib], read=counting)
    idx.scan()
    n_first = len(calls)
    idx.scan()
    assert len(calls) == n_first and idx.last_scan["unchanged"] == 7  # nothing re-read
    make_audio(lib / "new.flac", title="Brand New")
    (lib / "Hindi" / "dilse.mp3").unlink()
    idx.scan()
    assert calls[n_first:] == ["new.flac"]
    assert idx.last_scan == {**idx.last_scan, "added": 1, "missing": 1}
    assert not idx.browse("chaiyya")
    # a favourite survives the file being away and coming back
    tid = idx.browse("brand new")[0]["id"]
    idx.set_favourite(tid, True)
    (lib / "new.flac").rename(tmp_path / "away.flac")
    idx.scan()
    (tmp_path / "away.flac").rename(lib / "new.flac")
    idx.scan()
    assert idx.get(tid)["favourite"] == 1 and idx.get(tid)["missing"] == 0


def test_onedrive_placeholders_are_not_read(tmp_path, lib, monkeypatch):
    from backend.music import library

    real_stat = Path.stat

    def fake_stat(self, *a, **k):
        st = real_stat(self, *a, **k)
        if self.name == "wake.m4a":
            vals = list(st)
            return types.SimpleNamespace(st_mode=st.st_mode, st_size=st.st_size, st_mtime=st.st_mtime,
                                         st_file_attributes=0x400000, _v=vals)
        return st

    monkeypatch.setattr(Path, "stat", fake_stat)
    store = Store(tmp_path / "k.db")
    read = []
    idx = MusicIndex(store, lambda: [lib], read=lambda p: (read.append(p.name), library.read_tags(p))[1])
    idx.scan()
    assert "wake.m4a" not in read and idx.last_scan["skipped_online_only"] == 1


# -- search -------------------------------------------------------------------------------------------
@pytest.mark.parametrize("query,title", [
    ("naatu naatu", "Naatu Naatu"),
    ("natu natu", "Naatu Naatu"),  # spelling variant
    ("nattu nattu song", "Naatu Naatu"),  # misspelling
    ("నాటు నాటు", "Naatu Naatu"),  # Telugu script for a romanised tag
    ("kalavathi", "కళావతి"),  # romanised for a Telugu-script tag
    ("RRR movie songs", "Naatu Naatu"),  # movie (album)
    ("keeravani", "Naatu Naatu"),  # composer
    ("sid sriram", "కళావతి"),  # artist
    ("chaiya chaiya", "Chaiyya Chaiyya"),
    ("anirud", None),  # misspelt composer: both Anirudh songs
])
def test_fuzzy_multilingual_search(tmp_path, lib, query, title):
    hub, _ = build(tmp_path, [lib])
    hits = hub.index.search(query)
    if title is None:
        assert {t.title for t in hits[:2]} == {"Wake Up", "Vaathi Coming"}
    else:
        assert hits and hits[0].title == title


def test_language_filter_and_favourites(tmp_path, lib):
    hub, _ = build(tmp_path, [lib])
    te = hub.index.search("telugu songs")
    assert {t.title for t in te} == {"Naatu Naatu", "కళావతి"}
    assert {t.title for t in hub.index.search("", language="hi")} == {"Chaiyya Chaiyya"}
    assert hub.index.search("", favourites=True) == []
    hub.index.set_favourite(te[0].id, True)
    assert [t.id for t in hub.index.search("", favourites=True)] == [te[0].id]


def test_unrelated_query_finds_nothing(tmp_path, lib):
    hub, _ = build(tmp_path, [lib])
    assert hub.index.search("bohemian rhapsody") == []


# -- player -------------------------------------------------------------------------------------------
def _tracks(lib, *names):
    return [Track(str(lib / n), Path(n).stem, duration_s=1.0) for n in names]


def test_player_plays_real_files_through_queue_and_skips_corrupt(tmp_path, lib, fake_audio):
    p = LocalPlayer()
    started = []
    p.on_track = lambda t: started.append(Path(t.path).name)
    p.play(_tracks(lib, "misc/broken.mp3", "Telugu/RRR/01 natu.flac", "Hindi/dilse.mp3"))
    assert wait(lambda: p.state == "stopped", 5)
    assert started == ["broken.mp3", "01 natu.flac", "dilse.mp3"]
    assert "broken.mp3" in p.last_error
    assert FakeStream.instances[0].written > 1.9 * 48000  # two seconds of real decoded audio


def test_repeat_one_and_all(tmp_path, lib, fake_audio):
    p = LocalPlayer()
    seen = []
    p.on_track = lambda t: seen.append(Path(t.path).name)
    p.set_repeat("one")
    p.play(_tracks(lib, "Telugu/RRR/01 natu.flac", "Hindi/dilse.mp3"))
    assert wait(lambda: len(seen) >= 3)
    assert seen[:3] == ["01 natu.flac"] * 3
    p.set_repeat("all")
    assert wait(lambda: len(seen) >= 6)
    assert "dilse.mp3" in seen and seen[-1] in ("01 natu.flac", "dilse.mp3")
    p.stop(wait=True)
    assert p.state == "stopped"


def test_seek_pause_resume_and_queue_editing(tmp_path, fake_audio):
    long = make_audio(tmp_path / "long.flac", seconds=8)
    other = make_audio(tmp_path / "other.flac", seconds=1)
    p = LocalPlayer()
    p.play([Track(str(long), "long", duration_s=8.0), Track(str(other), "other", duration_s=1.0)])
    assert wait(lambda: p.position_s > 0.2)
    p.seek(5.0)
    assert wait(lambda: p._seek_to is None) and p.position_s >= 5.0
    p.pause()
    time.sleep(0.15)
    a = p.position_s
    time.sleep(0.15)
    assert p.state == "paused" and p.position_s == a
    p.resume()
    assert wait(lambda: p.position_s > a)
    # queue editing while playing
    p.enqueue([Track(str(other), "next-up", duration_s=1.0)], play_next=True)
    assert [t.title for t in p.queue] == ["long", "next-up", "other"]
    p.move(2, 1)
    assert [t.title for t in p.queue] == ["long", "other", "next-up"]
    with pytest.raises(ValueError):
        p.remove(0)  # the playing track
    p.remove(2)
    p.jump(1)
    assert wait(lambda: p.current and p.current.title == "other")
    assert wait(lambda: p.state == "stopped")


def test_shuffle_keeps_the_current_track_and_restores_order(tmp_path):
    p = LocalPlayer()
    q = [Track(f"/x/{i}.mp3", str(i)) for i in range(30)]
    p.queue, p.index = list(q), 3
    p.set_shuffle(True)
    assert p.queue[3] is q[3] and sorted(t.title for t in p.queue) == sorted(t.title for t in q)
    assert [t.title for t in p.queue] != [t.title for t in q]
    p.set_shuffle(False)
    assert p.queue == q and p.index == 3


def test_ducking_ramps_down_and_back_to_the_same_level():
    p = LocalPlayer()
    p.set_volume(0.8)
    g = p._gain_ramp(1024, np)
    assert float(np.max(g)) == pytest.approx(0.8)
    p.duck(True)
    levels = []
    for _ in range(20):  # 20 x 1024 samples = 0.43 s
        levels.append(float(np.min(p._gain_ramp(1024, np))))
    assert levels[0] > 0.6 and levels[-1] == pytest.approx(0.16)  # faded, not cut
    assert all(a >= b for a, b in zip(levels, levels[1:]))
    p.duck(False)
    for _ in range(20):
        p._gain_ramp(1024, np)
    assert p._gain == pytest.approx(0.8)  # back to the volume it had


def test_voice_session_does_not_listen_to_music_as_commands():
    from backend.voice.session import VoiceSession

    class S:
        media = types.SimpleNamespace(player=types.SimpleNamespace(state="playing"))

    vs = VoiceSession.__new__(VoiceSession)
    vs.s = S()
    assert vs._music_playing() is True
    S.media.player.state = "paused"
    assert vs._music_playing() is False


# -- voice commands ----------------------------------------------------------------------------------
ctx = RouteContext(routines=[], player_active=True)


@pytest.mark.parametrize("text,tool,args", [
    ("Hey Kocherla, play Telugu songs.", "media_play", {"language": "te", "shuffle": True}),
    ("Play my favourite song.", "media_play", {"favourites": True, "shuffle": True}),
    ("Naa favourite song play chey", "media_play", {"favourites": True, "shuffle": True}),
    ("నా ఫేవరెట్ పాటలు పెట్టు", "media_play", {"favourites": True, "shuffle": True}),
    ("मेरे पसंदीदा गाने चलाओ", "media_play", {"favourites": True, "shuffle": True}),
    ("Next song pettu", "media_control", {"action": "next"}),
    ("Music pause chey", "media_control", {"action": "pause"}),
    ("Play Anirudh songs", "media_play", {"query": "Anirudh", "shuffle": False}),
    ("Create a gym playlist", "playlist_create", {"name": "gym"}),
    ("gym playlist banao", "playlist_create", {"name": "gym"}),
    ("జిమ్ ప్లేలిస్ట్ క్రియేట్ చేయి", "playlist_create", {"name": "జిమ్"}),
    ("make a playlist called road trip", "playlist_create", {"name": "road trip"}),
    ("Play my offline music", "media_play", {"query": "", "shuffle": True}),
    ("Download this song if available", "music_download", {"query": ""}),
    ("ఈ పాట డౌన్‌లోడ్ చేయి", "music_download", {"query": ""}),
    ("इस गाने को डाउनलोड करो", "music_download", {"query": ""}),
    ("download naatu naatu song", "music_download", {"query": "naatu naatu"}),
    ("Volume konchem tagginchu", "volume_change", {"delta": -10}),  # system volume, as before
    ("music volume konchem tagginchu", "music_volume", {"delta": -10}),
    ("set music volume to 30", "music_volume", {"level": 30}),
    ("play my gym playlist", "media_play", {"playlist": "gym"}),
    ("gym playlist pettu", "media_play", {"playlist": "gym"}),
    ("add this song to the gym playlist", "playlist_add", {"name": "gym"}),
    ("ee paata gym playlist lo add cheyyi", "playlist_add", {"name": "gym"}),
    ("add this song to favourites", "music_favourite", {"on": True}),
    ("ee paata favourite lo pettu", "music_favourite", {"on": True}),
    ("remove this song from favourites", "music_favourite", {"on": False}),
    ("shuffle on", "music_mode", {"shuffle": True}),
    ("shuffle off", "music_mode", {"shuffle": False}),
    ("repeat this song", "music_mode", {"repeat": "one"}),
    ("repeat all songs", "music_mode", {"repeat": "all"}),
    ("turn off repeat", "music_mode", {"repeat": "off"}),
    ("telugu paatalu pettu", "media_play", {"language": "te", "shuffle": True}),
    ("हिंदी गाने चलाओ", "media_play", {"language": "hi", "shuffle": True}),
    ("add naatu naatu to the queue", "music_queue_add", {"query": "naatu naatu"}),
    ("play naatu naatu next", "music_queue_add", {"query": "naatu naatu", "play_next": True}),
])
def test_music_voice_commands(text, tool, args):
    it = route_rules(text, ctx)
    assert it is not None and it.kind == "tool" and it.tool == tool and it.args == args


@pytest.mark.parametrize("text,tool", [
    ("play naatu naatu", "media_play"), ("play the next song", "media_control"), ("stop the music", "media_control"),
    ("what's playing", "media_status"), ("open youtube and play arijit songs", "youtube_play"),
    ("remind me to call amma in 10 minutes", "set_reminder"), ("create a note saying buy milk", "create_note"),
    ("set volume to 30", "volume_set"), ("pause", "media_control"),
])
def test_existing_commands_keep_their_meaning(text, tool):
    it = route_rules(text, ctx)
    assert it is not None and it.tool == tool


@pytest.mark.parametrize("text", ["what is my favourite colour", "repeat", "repeat that please",
                                  "download the whisper model", "I like this"])
def test_not_music_commands_when_nothing_plays(text):
    it = route_rules(text, RouteContext(routines=[], player_active=False))
    assert it is None or it.tool not in ("music_favourite", "music_mode", "music_download")


# -- providers and licences -----------------------------------------------------------------------------
def test_licence_checks():
    assert licence_allows_download("https://creativecommons.org/licenses/by-sa/4.0/")
    assert licence_allows_download("http://creativecommons.org/publicdomain/zero/1.0/")
    assert not licence_allows_download("")
    assert not licence_allows_download("https://example.com/creativecommons.org/licenses/by/4.0/")
    assert licence_name("https://creativecommons.org/licenses/by-nc/3.0/") == "CC BY-NC 3.0"
    assert safe_host("https://ia800.us.archive.org/x.mp3", ("archive.org",))
    for bad in ("http://archive.org/x", "https://archive.org.evil.com/x", "https://user:pw@archive.org/x",
                "https://archive.org:8443/x", "file:///c:/x.mp3", "https://evilarchive.org/x"):
        assert not safe_host(bad, ("archive.org",)), bad


def ia_handler(audio: bytes, licence="https://creativecommons.org/licenses/by-sa/4.0/", redirect_to=None,
               length=None, calls=None):
    def handler(req: httpx.Request) -> httpx.Response:
        if calls is not None:
            calls.append(str(req.url))
        u = str(req.url)
        if "advancedsearch" in u:
            return httpx.Response(200, json={"response": {"docs": [
                {"identifier": "no-licence", "title": "Naatu Naatu (rip)", "licenseurl": ""},
                {"identifier": "natu-cc", "title": "Natu Natu cover", "creator": "Free Band", "licenseurl": licence}]}})
        if "/metadata/natu-cc" in u:
            return httpx.Response(200, json={"metadata": {"title": "Natu Natu cover", "creator": "Free Band",
                                                          "licenseurl": licence},
                                             "files": [{"name": "cover.jpg", "format": "JPEG"},
                                                       {"name": "01 Naatu Naatu.mp3", "format": "VBR MP3",
                                                        "size": str(len(audio)), "length": "1.0",
                                                        "title": "Naatu Naatu", "creator": "Free Band"}]})
        if u.startswith("https://archive.org/download/"):
            return httpx.Response(302, headers={"location": redirect_to or "https://ia801.us.archive.org/f/n.mp3"})
        if "ia801.us.archive.org" in u or "evil" in u:
            headers = {"content-length": str(length)} if length else {}
            return httpx.Response(200, content=audio, headers=headers)
        return httpx.Response(404)
    return handler


@pytest.fixture
def mp3(tmp_path) -> bytes:
    return make_audio(tmp_path / "src" / "n.mp3", seconds=1, title="Naatu Naatu", artist="Free Band").read_bytes()


def test_internet_archive_search_keeps_only_licensed_items(mp3):
    ia = InternetArchiveProvider(lambda: httpx.Client(transport=httpx.MockTransport(ia_handler(mp3))))
    res = ia.search("naatu naatu")
    assert [c.item_id for c in res] == ["natu-cc"]
    c = res[0]
    assert c.downloadable and c.license == "CC BY-SA 4.0" and c.title == "Naatu Naatu" and c.score >= 0.6
    assert c.download_url == "https://archive.org/download/natu-cc/01%20Naatu%20Naatu.mp3"


def test_network_failure_is_reported_not_crashed():
    from backend.music.providers import ProviderError

    def down(req):
        raise httpx.ConnectError("no network")

    ia = InternetArchiveProvider(lambda: httpx.Client(transport=httpx.MockTransport(down)))
    with pytest.raises(ProviderError) as e:
        ia.search("naatu")
    assert e.value.code == "music_online_offline"


# -- downloads -------------------------------------------------------------------------------------------
def _cand(**kw):
    base = dict(provider="internet_archive", item_id="natu-cc", title="Naatu Naatu", artist="Free Band",
                download_url="https://archive.org/download/natu-cc/01%20Naatu%20Naatu.mp3", file_name="n.mp3",
                license="CC BY-SA 4.0", license_url="https://creativecommons.org/licenses/by-sa/4.0/",
                downloadable=True)
    base.update(kw)
    return Candidate(**base)


def _downloader(tmp_path, handler, done=None, max_mb=100):
    return Downloader(lambda: httpx.Client(transport=httpx.MockTransport(handler)), lambda: tmp_path / "dl",
                      done or (lambda p, m: {"id": "t1"}), lambda: max_mb)


def test_download_follows_allowed_redirect_verifies_and_keeps_licence(tmp_path, mp3):
    got = {}
    d = _downloader(tmp_path, ia_handler(mp3), done=lambda p, m: got.update(path=p, meta=m) or {"id": "t1"})
    job = d.start(_cand(), wait=True)
    assert job.state == "done", job.error
    p = got["path"]
    assert p.name == "Free Band - Naatu Naatu.mp3" and p.parent == (tmp_path / "dl").resolve()
    side = json.loads(p.with_name(p.name + ".kocherla.json").read_text("utf-8"))
    assert side["license"] == "CC BY-SA 4.0" and side["page_url"] == "" and side["provider"] == "internet_archive"
    assert not list((tmp_path / "dl").glob("*.part"))


@pytest.mark.parametrize("case,code", [
    ("redirect_evil", "music_download_unsafe"), ("too_big", "music_download_too_big"),
    ("corrupt", "music_download_corrupt"),
])
def test_download_refusals(tmp_path, mp3, case, code):
    if case == "redirect_evil":
        h = ia_handler(mp3, redirect_to="https://evil.example.com/n.mp3")
    elif case == "too_big":
        h = ia_handler(mp3, length=500_000_000)
    else:
        h = ia_handler(b"\x00" * 5000)
    d = _downloader(tmp_path, h)
    job = d.start(_cand(), wait=True)
    assert job.state == "error" and job.code == code
    assert not [p for p in (tmp_path / "dl").glob("*") if p.is_file()]  # nothing left behind


def test_download_size_limit_while_reading(tmp_path, mp3):
    d = _downloader(tmp_path, ia_handler(mp3 * 3), max_mb=0)
    job = d.start(_cand(size=None), wait=True)
    assert job.code == "music_download_too_big"


def test_download_requires_permitting_licence_and_allowed_host():
    with pytest.raises(DownloadError) as e:
        Downloader.check(_cand(downloadable=False))
    assert e.value.code == "music_not_downloadable"
    with pytest.raises(DownloadError):
        Downloader.check(_cand(license_url="https://example.com/all-rights-reserved"))
    with pytest.raises(DownloadError) as e:
        Downloader.check(_cand(download_url="https://evil.example.com/x.mp3"))
    assert e.value.code == "music_download_unsafe"


@pytest.mark.parametrize("title,artist,expect", [
    ("..\\..\\Windows\\evil", "", "Windows evil.mp3"),
    ("CON", "", "_CON.mp3"),
    ("a/b:c*d?\"e<f>g|", "x", "x - a b c d e f g.mp3"),
    ("", "", "track.mp3"),
])
def test_safe_filenames(tmp_path, title, artist, expect):
    name = safe_filename(title, artist, ".mp3")
    assert name.endswith(expect) or name == expect
    assert inside(tmp_path, name).parent == tmp_path.resolve()


def test_inside_refuses_traversal(tmp_path):
    with pytest.raises(DownloadError):
        inside(tmp_path, "../x.mp3")
    assert safe_filename("x", "", ".exe").endswith(".mp3")  # only audio extensions


# -- hub: local first, online fallback -------------------------------------------------------------------
def test_local_match_plays_offline_without_any_network(tmp_path, lib, fake_audio):
    calls = []
    hub, reg = build(tmp_path, [lib], handler=ia_handler(b"", calls=calls))
    hub.store.set_setting("music_online_enabled", True)
    r = reg.request("media_play", {"query": "naatu naatu"})
    assert r["status"] == "ok" and r["result"]["source"] == "local" and r["result"]["offline"] is True
    assert calls == []  # the internet was not touched
    hub.player.stop(wait=True)
    # history was written when the track started
    assert hub.index.recent()[0]["title"] == "Naatu Naatu"


def test_no_local_match_and_online_off_says_so(tmp_path, lib):
    hub, reg = build(tmp_path, [lib], handler=lambda r: pytest.fail("network used"))
    r = reg.request("media_play", {"query": "bohemian rhapsody"})
    assert r["status"] == "error" and r["code"] == "music_no_match"


def test_online_fallback_streams_licensed_song(tmp_path, lib, mp3, fake_audio):
    hub, reg = build(tmp_path, [lib], handler=ia_handler(mp3))
    hub.store.set_setting("music_online_enabled", True)
    r = reg.request("media_play", {"query": "natu natu cover free band"})
    res = r["result"]
    assert r["status"] == "ok" and res["streamed"] and res["source"] == "internet_archive"
    assert res["license"] == "CC BY-SA 4.0" and res["offline"] is False
    hub.player.stop(wait=True)
    # "download this song if available" now refers to it, but downloads are off
    r = reg.request("music_download", {})
    assert r["code"] == "music_downloads_off"


def test_online_fallback_downloads_indexes_and_plays_when_allowed(tmp_path, lib, mp3, fake_audio):
    hub, reg = build(tmp_path, [lib, tmp_path / "Downloads"], handler=ia_handler(mp3))
    hub.store.set_setting("music_online_enabled", True)
    hub.store.set_setting("music_downloads_enabled", True)
    r = reg.request("media_play", {"query": "natu natu cover free band"})
    res = r["result"]
    assert r["status"] == "ok" and res["downloaded"] and res["offline"] is True
    hub.player.stop(wait=True)
    row = [t for t in hub.index.browse() if t["source"] == "download"][0]
    assert row["license"] == "CC BY-SA 4.0" and row["provider"] == "internet_archive"
    assert row["source_url"] == "https://archive.org/details/natu-cc" or row["source_url"] == ""


def _fake_youtube(reg, opened):
    def yt(query):
        opened.append(query)
        return {"query": query, "mode": "results", "reason": "no_key", "verified": True,
                "verification": "browser opened"}

    reg.tools["youtube_play"].fn = yt  # the real tool would open the browser
    return yt


def test_no_legal_copy_offers_youtube_and_opens_it_only_after_yes(tmp_path, lib, fake_audio):
    opened = []
    calls = []
    hub, reg = build(tmp_path, [lib], handler=ia_handler(b"", calls=calls), youtube=lambda q: None)
    _fake_youtube(reg, opened)
    hub.store.set_setting("music_online_enabled", True)
    hub.store.set_setting("music_downloads_enabled", True)
    r = reg.request("media_play", {"query": "radhimaa"}, "voice")
    assert r["status"] == "needs_confirmation" and r["code"] == "music_offer_youtube"
    assert r["tool"] == "youtube_play" and r["args"] == {"query": "radhimaa"} and r["offered_by"] == "media_play"
    assert opened == [] and hub.player.state != "playing"  # nothing opened or downloaded before the answer
    assert not (tmp_path / "Downloads").exists() or not any((tmp_path / "Downloads").iterdir())
    done = reg.confirm(r["action_id"], True)
    assert done["status"] == "ok" and done["tool"] == "youtube_play" and opened == ["radhimaa"]
    assert any(a["tool"] == "media_play" and a["status"] == "offered" for a in hub.store.audit_entries())


def test_declining_the_youtube_offer_opens_nothing(tmp_path, lib):
    opened = []
    hub, reg = build(tmp_path, [lib], handler=lambda r: pytest.fail("network used"), youtube=lambda q: None)
    _fake_youtube(reg, opened)
    r = reg.request("media_play", {"query": "radhimaa"})  # online music off: the offer needs no network
    assert r["status"] == "needs_confirmation" and r["code"] == "music_offer_youtube_local"
    assert reg.confirm(r["action_id"], False)["status"] == "declined" and opened == []


def test_youtube_offer_when_archive_unreachable(tmp_path, lib, fake_audio):
    def down(req):
        raise httpx.ConnectError("offline")

    hub, reg = build(tmp_path, [lib], handler=down, youtube=lambda q: None)
    hub.store.set_setting("music_online_enabled", True)
    r = reg.request("media_play", {"query": "bohemian rhapsody"})
    assert r["status"] == "needs_confirmation" and r["code"] == "music_offer_youtube_offline"


def test_offer_in_a_multi_step_command_is_a_plain_error(tmp_path, lib):
    hub, reg = build(tmp_path, [lib], youtube=lambda q: None)
    r = reg.run_step("media_play", {"query": "radhimaa"}, "voice:multi", False)
    assert r["status"] == "error" and r["code"] == "music_offer_youtube_local" and not reg.pending


def test_offer_question_is_spoken_in_each_language():
    from backend.voice.templates import say

    assert "YouTube" in say("music_offer_youtube", "en", title="Radhimaa")
    assert "Radhimaa" in say("music_offer_youtube", "te", title="Radhimaa") and "యూట్యూబ్" in say(
        "music_offer_youtube", "te", title="Radhimaa")
    assert "यूट्यूब" in say("music_offer_youtube_local", "hi", title="Radhimaa")


def test_everything_offline_is_reported_honestly(tmp_path, lib):
    def down(req):
        raise httpx.ConnectError("offline")

    hub, reg = build(tmp_path, [lib], handler=down)
    hub.store.set_setting("music_online_enabled", True)
    r = reg.request("media_play", {"query": "bohemian rhapsody"})
    assert r["status"] == "error" and r["code"] == "music_online_offline"


def test_favourites_playlists_and_queue_persist(tmp_path, lib, fake_audio):
    hub, reg = build(tmp_path, [lib])
    assert reg.request("media_play", {"favourites": True})["code"] == "music_no_favourites"
    reg.request("media_play", {"query": "naatu naatu"})
    assert reg.request("music_favourite", {"on": True})["status"] == "ok"
    assert reg.request("playlist_create", {"name": "Gym"})["result"]["existed"] is False
    assert reg.request("playlist_add", {"name": "gym"})["status"] == "ok"  # name matched loosely
    assert reg.request("playlist_add", {"name": "road trip"})["result"]["created"] is True
    hub.player.stop(wait=True)
    r = reg.request("media_play", {"favourites": True})
    assert r["status"] == "ok" and r["result"]["track"].startswith("Naatu Naatu")
    hub.player.stop(wait=True)
    assert reg.request("media_play", {"playlist": "GYM"})["result"]["playlist"] == "Gym"
    hub.player.stop(wait=True)
    assert reg.request("media_play", {"playlist": "dance"})["code"] == "music_playlist_missing"
    # a new process sees the same playlists, favourites and queue
    hub2, _ = build(tmp_path, [lib])
    assert [p["name"] for p in hub2.index.playlists()] == ["Gym", "road trip"]
    assert hub2.index.stats()["favourites"] == 1
    assert hub2.restore_queue() == 1 and hub2.player.queue[0].title == "Naatu Naatu"


def test_music_volume_is_separate_and_remembered(tmp_path, lib, monkeypatch):
    hub, reg = build(tmp_path, [lib])
    r = reg.request("music_volume", {"level": 35})
    assert r["status"] == "ok" and hub.player.volume == pytest.approx(0.35)
    assert reg.request("music_volume", {"delta": -10})["result"]["level"] == 25
    hub2, _ = build(tmp_path, [lib])
    assert hub2.player.volume == pytest.approx(0.25)


def test_controls_need_something_playing(tmp_path, lib):
    hub, reg = build(tmp_path, [lib])
    assert reg.request("music_favourite", {"on": True})["code"] == "music_idle"
    assert reg.request("music_seek", {"position_s": 10})["code"] == "music_idle"


def test_spoken_replies_are_localised_and_honest(tmp_path):
    from backend.actions.phrases import phrase

    ok = {"status": "ok", "result": {"track": "Naatu Naatu", "queue_length": 2, "source": "local"},
          "args": {"language": "te", "shuffle": True}}
    assert phrase("media_play", ok, "en") == "Playing Telugu songs, starting with Naatu Naatu."
    assert phrase("media_play", ok, "te") == "తెలుగు పాటలు ప్లే చేస్తున్నాను."
    err = {"status": "error", "code": "music_downloads_off", "error": "x", "args": {}}
    assert "Downloads are turned off" in phrase("music_download", err, "en")
    assert "డౌన్‌లోడ్" in phrase("music_download", err, "te")
    assert "डाउनलोड" in phrase("music_download", err, "hi")


# -- API ---------------------------------------------------------------------------------------------------
def test_music_api_library_playlists_settings_and_ws(app_client, tmp_path, lib):
    assert app_client.put("/api/tools/settings", json={"music_folders": [str(lib)]}).status_code == 200
    r = app_client.post("/api/music/scan").json()
    assert r["tracks"] == 5 and r["duplicates"] == 1
    items = app_client.get("/api/music/library", params={"q": "kalavathi"}).json()["items"]
    assert items[0]["title"] == "కళావతి" and items[0]["offline"] is True
    tid = items[0]["id"]
    assert app_client.get(f"/api/music/art/{tid}").status_code == 404  # no cover in the test file
    assert app_client.post(f"/api/music/tracks/{tid}/favourite", json={"on": True}).json()["favourite"] is True
    assert app_client.get("/api/music/library", params={"favourites": True}).json()["items"][0]["id"] == tid
    p = app_client.post("/api/music/playlists", json={"name": "Gym"}).json()
    assert app_client.post(f"/api/music/playlists/{p['id']}/tracks", json={"track_ids": [tid, tid]}).json()["added"] == 1
    assert app_client.get(f"/api/music/playlists/{p['id']}").json()["items"][0]["id"] == tid
    assert app_client.patch(f"/api/music/playlists/{p['id']}", json={"name": "Gym Mix"}).status_code == 200
    assert app_client.delete(f"/api/music/playlists/{p['id']}/tracks/0").json()["removed"] is True
    assert app_client.delete(f"/api/music/playlists/{p['id']}").json()["deleted"] is True
    # settings: online off by default; download folder validated
    s = app_client.get("/api/music/settings").json()
    assert s["online_enabled"] is False and s["downloads_enabled"] is False
    assert {x["name"] for x in s["providers"]} == {"local", "internet_archive", "youtube", "spotify"}
    assert app_client.put("/api/music/settings", json={"download_folder": "C:\\"}).status_code == 400
    assert app_client.put("/api/music/settings", json={"download_folder": "relative\\dir"}).status_code == 400
    ok = app_client.put("/api/music/settings", json={"download_folder": str(tmp_path / "dl"), "max_download_mb": 50})
    assert ok.json()["max_download_mb"] == 50
    assert app_client.get("/api/music/online/search", params={"q": "naatu"}).status_code == 409  # online off
    assert app_client.post("/api/music/downloads", json={"provider": "internet_archive", "item_id": "x"}).status_code == 409
    with app_client.websocket_connect("/ws/music", headers={"host": "127.0.0.1:8765"}) as ws:
        first = ws.receive_json()
        assert first["type"] == "status" and first["data"]["state"] == "stopped"
    # the audit log records settings changes
    assert any(e["tool"] == "music_settings" for e in app_client.get("/api/tools/audit").json())


def test_music_api_requires_the_token(app_client):
    r = app_client.get("/api/music/library", headers={"Authorization": "Bearer wrong"})
    assert r.status_code == 403


def test_erase_all_clears_music_history_and_playlists(tmp_path, lib):
    hub, _ = build(tmp_path, [lib])
    hub.index.scan()
    t = hub.index.tracks[0]
    hub.index.record_play(t)
    hub.index.set_favourite(t.id, True)
    hub.index.create_playlist("x")
    exported = hub.store.export_all()
    assert exported["music_history"] and exported["music_playlists"] and exported["music_favourites"]
    hub.store.erase_all()
    assert hub.index.recent() == [] and hub.index.playlists() == [] and hub.index.stats()["favourites"] == 0

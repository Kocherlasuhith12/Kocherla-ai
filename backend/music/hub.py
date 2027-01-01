"""Music Hub: one place that decides where a song comes from and plays it, verified.

Request flow (``play_request``):

1. **Local library first.** The indexed music folders are searched (title, artist, album/movie,
   composer, genre, language, folder; fuzzy and romanised). A match plays at once, with no
   network access at all.
2. **Online, only when the user turned it on** (Music page → Settings, off by default):
   a. Internet Archive (Creative Commons / public-domain audio). If downloads are also on,
      the song is downloaded, checked, indexed with its licence, and played from disk;
      otherwise it is streamed from archive.org.
3. **No legal copy:** KOCHERLA *asks* "play it on YouTube?" (an ``OfferInstead``: a normal yes/no
   confirmation of the existing ``youtube_play`` action, which opens the browser). Copyrighted
   songs are never downloaded from YouTube, Spotify or unofficial MP3 sites.
4. With YouTube links turned off, the reply says the song is not in the library.

Every result reports what was really verified (audio reaching the output device, or a browser
window opening); a failure is never reported as playback.
"""
from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Callable

from ..actions.media import MediaActions, Track, _wait
from ..memory.store import Store
from ..network import NET
from ..tools.registry import OfferInstead, ToolError
from .downloads import DEFAULT_MAX_MB, DownloadError, Downloader
from .library import MusicIndex, public
from .providers import Candidate, InternetArchiveProvider, ProviderError, SpotifyProvider, YouTubeProvider, describe

MIN_ONLINE_SCORE = 0.6
MONITOR_EVERY_S = 120


class MusicHub:
    def __init__(self, store: Store, media: MediaActions, index: MusicIndex, client: Callable,
                 default_download_folder: Callable[[], Path], youtube_key: Callable[[], str] = lambda: "",
                 youtube_play: Callable[[str], dict] | None = None, youtube_allowed: Callable[[], bool] = lambda: True,
                 cache_folder: Callable[[], Path] | None = None):
        self.store = store
        self.media = media
        self.player = media.player
        self.index = index
        self.ia = InternetArchiveProvider(client)
        self.providers = [self.ia, YouTubeProvider(youtube_key), SpotifyProvider()]
        self._default_folder = default_download_folder
        self._youtube_play = youtube_play
        self._youtube_allowed = youtube_allowed
        self.downloader = Downloader(client, self.download_folder, self._downloaded, self.max_download_mb,
                                     audit=lambda tool, args, status, res: store.audit(tool, args, status, res, True,
                                                                                       "music"),
                                     cache=cache_folder)
        self.last_online: Candidate | None = None
        self._cands: dict[tuple[str, str], Candidate] = {}
        self._monitor: threading.Thread | None = None
        self._stop = threading.Event()
        self.player.on_track = self._on_track
        self.player.on_change = self._save_queue
        self.player.set_volume(float(store.get_setting("music_volume", self.player.volume)))
        self.player.repeat = store.get_setting("music_repeat", "off")
        self.player.shuffle = bool(store.get_setting("music_shuffle", False))

    # -- settings ---------------------------------------------------------------------------------
    @property
    def online_enabled(self) -> bool:
        return bool(self.store.get_setting("music_online_enabled", False))

    @property
    def downloads_enabled(self) -> bool:
        return bool(self.store.get_setting("music_downloads_enabled", False))

    def max_download_mb(self) -> int:
        return int(self.store.get_setting("music_max_download_mb", DEFAULT_MAX_MB))

    def download_folder(self) -> Path:
        p = self.store.get_setting("music_download_folder", "")
        return Path(p) if p else self._default_folder()

    def settings(self) -> dict:
        return {"online_enabled": self.online_enabled, "downloads_enabled": self.downloads_enabled,
                "download_folder": str(self.download_folder()), "max_download_mb": self.max_download_mb(),
                "monitor_enabled": bool(self.store.get_setting("music_monitor", True)),
                "media_keys_enabled": bool(self.store.get_setting("music_media_keys", True)),
                "providers": describe(self.providers)}

    # -- status ---------------------------------------------------------------------------------
    def status(self) -> dict:
        st = self.media.status()
        t = st.get("track")
        if t and t.get("id"):
            row = self.index.get(t["id"])
            t["favourite"] = bool(row and row["favourite"])
        if t:
            t["offline"] = t.get("source") in ("local", "download")
        st["online_enabled"] = self.online_enabled
        st["downloads_active"] = sum(1 for j in self.downloader.jobs.values() if j.state in ("queued", "downloading",
                                                                                               "verifying"))
        return st

    def queue(self) -> dict:
        with self.player._lock:
            q = list(self.player.queue)
            idx = self.player.index
        return {"index": idx, "state": self.player.state,
                "items": [{"pos": i, "id": t.id, "title": t.title, "artist": t.artist, "album": t.album,
                           "duration_s": t.duration_s, "source": t.source, "offline": t.source in ("local", "download"),
                           "has_art": t.has_art} for i, t in enumerate(q)]}

    # -- playback ---------------------------------------------------------------------------------
    def _verify_start(self, tracks: list[Track], start: int = 0) -> dict:
        self.player.play(tracks, start)
        ok = _wait(lambda: self.player.position_s > 0.05 or self.player.state == "error", 4) \
            and self.player.state == "playing"
        cur = self.player.current
        return {"track": cur.label() if cur else "", "queue_length": len(tracks), "verified": ok,
                "verification": f"audio is playing ({self.player.position_s:.1f} s so far)" if ok
                else (self.player.last_error or "no audio reached the output device")}

    def play_own(self, query: str) -> dict | None:
        """The user's own music only. None: nothing in it matches."""
        tracks = self.index.search(query)
        return {**self._verify_start(tracks), "source": "local", "offline": True} if tracks else None

    def play_request(self, query: str = "", shuffle: bool = False, favourites: bool = False, playlist: str = "",
                     language: str = "") -> dict:
        query = (query or "").strip()
        if playlist:
            p = self.index.find_playlist(playlist)
            if not p:
                raise ToolError(f"There is no playlist called '{playlist}'.", "music_playlist_missing")
            tracks = self.index.playlist_tracks(p["id"])
            if not tracks:
                raise ToolError(f"The playlist '{p['name']}' is empty.", "music_playlist_empty")
            if shuffle:
                import random

                random.shuffle(tracks)
            return {**self._verify_start(tracks), "source": "local", "offline": True, "playlist": p["name"]}
        tracks = self.index.search(query, language=language, favourites=favourites)
        if favourites and not tracks:
            raise ToolError("You have no favourite songs yet. Say: add this song to favourites.",
                            "music_no_favourites")
        if tracks:
            if shuffle:
                import random

                random.shuffle(tracks)
            return {**self._verify_start(tracks), "source": "local", "offline": True}
        if self.index.count() == 0 and not query and not language:
            raise ToolError("No music files were found in your music folders.", "music_empty")
        if not self.online_enabled:
            if self.index.count() == 0 and not query:
                raise ToolError("No music files were found in your music folders.", "music_empty")
            if query and not NET.reach("www.youtube.com"):
                raise ToolError(f"'{query}' is not in your music, and there is no internet.", "music_no_internet")
            if query and self._youtube_allowed():
                raise OfferInstead(f"'{query}' is not in your music. Play it on YouTube?", "music_offer_youtube_local",
                                   "youtube_play", {"query": query}, f"play {query} on YouTube")
            raise ToolError(f"No songs matched '{query or language}'.", "music_no_match")
        return self._online_play(query or {"te": "telugu songs", "hi": "hindi songs"}.get(language, "music"))

    def _online_play(self, query: str) -> dict:
        if not NET.reach("archive.org"):
            raise ToolError(f"'{query}' is not in your music, and there is no internet.", "music_no_internet")
        problems = []
        try:
            cands = [c for c in self.ia.search(query) if c.score >= MIN_ONLINE_SCORE]
        except ProviderError as e:
            cands, problems = [], [str(e)]
        if cands:
            c = cands[0]
            self._remember(cands)
            self.last_online = c
            if self.downloads_enabled:
                job = self.downloader.start(c, wait=True, timeout=120)
                if job.state == "done" and job.track_id and (t := self.index.track(job.track_id)):
                    return {**self._verify_start([t]), "source": "download", "offline": True,
                            "provider": c.provider, "license": c.license, "downloaded": True}
                problems.append(job.error or "the download did not finish")
            else:
                # streaming: fetched with the same host/size/format checks into a temporary cache, not kept
                job = self.downloader.start(c, wait=True, timeout=120, keep=False)
                if job.state == "done":
                    t = Track(job.path, c.title, c.artist, c.album, c.duration_s, source=c.provider,
                              license=c.license)
                    res = self._verify_start([t])
                    if res["verified"]:
                        return {**res, "source": c.provider, "offline": False, "license": c.license,
                                "streamed": True}
                    problems.append(res["verification"])
                else:
                    problems.append(job.error or "the song could not be fetched")
        unreachable = any("could not be reached" in p for p in problems)
        if self._youtube_allowed():
            # no legal copy to play here: ask before opening YouTube (it is the user's choice, not a silent fallback)
            why = ("the free music catalogue could not be reached" if unreachable
                   else "there is no free, legal copy to download")
            raise OfferInstead(f"'{query}' is not in your music and {why}. Play it on YouTube?",
                               "music_offer_youtube_offline" if unreachable else "music_offer_youtube",
                               "youtube_play", {"query": query}, f"play {query} on YouTube")
        if unreachable:
            raise ToolError("The online music services could not be reached. Local music still works.",
                            "music_online_offline")
        raise ToolError(f"No songs matched '{query}', in your music or online.", "music_no_match")

    def play_tracks(self, ids: list[str], start: int = 0, shuffle: bool = False) -> dict:
        tracks = self.index.tracks_by_ids(ids)
        if not tracks:
            raise ToolError("Those songs are not in the library any more.", "music_no_match")
        if shuffle:
            import random

            random.shuffle(tracks)
            start = 0
        start = max(0, min(start, len(tracks) - 1))
        return {**self._verify_start(tracks, start), "source": "local", "offline": True}

    def play_saved_queue(self) -> dict:
        with self.player._lock:
            q, idx = list(self.player.queue), self.player.index
        if not q:
            raise ToolError("The queue is empty.", "music_queue_empty")
        return {**self._verify_start(q, min(idx, len(q) - 1)), "source": "local", "offline": True}

    def seek(self, position_s: float) -> dict:
        p = self.player
        if not p.active:
            raise ToolError("Nothing is playing in KOCHERLA.", "music_idle")
        p.seek(position_s)
        target = p._seek_to if p._seek_to is not None else position_s
        if p.state == "paused":
            ok = _wait(lambda: p._seek_to is None, 3) and abs(p.position_s - target) < 1.5
        else:
            ok = _wait(lambda: p._seek_to is None and p.position_s >= target, 4)
        return {"position_s": round(p.position_s, 1), "verified": ok,
                "verification": f"playback is at {p.position_s:.0f} s" if ok else "the player did not move"}

    def set_volume(self, level: int | None = None, delta: int | None = None) -> dict:
        cur = round(self.player.volume * 100)
        new = level if level is not None else cur + (delta or 0)
        new = max(0, min(100, int(new)))
        self.player.set_volume(new / 100)
        self.store.set_setting("music_volume", new / 100)
        ok = round(self.player.volume * 100) == new
        return {"level": new, "verified": ok, "verification": f"music volume is {new}%"}

    def set_mode(self, shuffle: bool | None = None, repeat: str | None = None) -> dict:
        if shuffle is not None:
            self.player.set_shuffle(shuffle)
            self.store.set_setting("music_shuffle", shuffle)
        if repeat is not None:
            self.player.set_repeat(repeat)
            self.store.set_setting("music_repeat", repeat)
        ok = (shuffle is None or self.player.shuffle == shuffle) and (repeat is None or self.player.repeat == repeat)
        return {"shuffle": self.player.shuffle, "repeat": self.player.repeat, "verified": ok,
                "verification": f"shuffle {'on' if self.player.shuffle else 'off'}, repeat {self.player.repeat}"}

    # -- favourites and playlists ---------------------------------------------------------------
    def _current_local(self) -> Track:
        cur = self.player.current if self.player.active else None
        if cur is None:
            raise ToolError("Nothing is playing in KOCHERLA.", "music_idle")
        if not cur.id:
            raise ToolError("This song is not saved on this device.", "music_not_local")
        return cur

    def favourite_current(self, on: bool = True) -> dict:
        cur = self._current_local()
        self.index.set_favourite(cur.id, on)
        ok = bool(self.index.get(cur.id)["favourite"]) == on
        return {"track": cur.label(), "favourite": on, "verified": ok,
                "verification": "saved in the library" if ok else "the library did not change"}

    def playlist_create(self, name: str) -> dict:
        try:
            p = self.index.create_playlist(name)
        except ValueError as e:
            raise ToolError(str(e), "bad_args") from None
        ok = self.index.find_playlist(p["name"]) is not None
        return {"playlist": p["name"], "id": p["id"], "existed": p["existed"], "verified": ok,
                "verification": "saved in the library" if ok else "the playlist was not saved"}

    def playlist_add_current(self, name: str) -> dict:
        cur = self._current_local()
        p = self.index.find_playlist(name)
        created = False
        if not p:
            p, created = self.index.create_playlist(name), True
        self.index.add_to_playlist(p["id"], [cur.id])
        ok = any(i["id"] == cur.id for i in self.index.playlist_items(p["id"]))
        return {"track": cur.label(), "playlist": p["name"], "created": created, "verified": ok,
                "verification": "saved in the playlist" if ok else "the playlist did not change"}

    def queue_add(self, query: str, play_next: bool = False) -> dict:
        tracks = self.index.search(query, limit=1)
        if not tracks:
            raise ToolError(f"No songs matched '{query}'.", "music_no_match")
        if not self.player.active:
            return {**self._verify_start(tracks), "source": "local", "offline": True, "queued": False}
        n0 = len(self.player.queue)
        self.player.enqueue(tracks, play_next=play_next)
        ok = len(self.player.queue) == n0 + 1
        return {"track": tracks[0].label(), "queued": True, "verified": ok,
                "verification": "added to the queue" if ok else "the queue did not change"}

    # -- online search and downloads -------------------------------------------------------------
    def _remember(self, cands: list[Candidate]) -> None:
        for c in cands:
            self._cands[(c.provider, c.item_id)] = c
        while len(self._cands) > 200:
            self._cands.pop(next(iter(self._cands)))

    def online_search(self, query: str) -> dict:
        if not self.online_enabled:
            raise ToolError("Online music is turned off. Turn it on in Music → Settings.", "music_online_off")
        out, errors = [], []
        try:
            ia = self.ia.search(query, limit=8)
            self._remember(ia)
            out += ia
        except ProviderError as e:
            errors.append({"provider": "internet_archive", "error": str(e)})
        for p in self.providers[1:]:
            try:
                out += p.search(query)
            except ProviderError as e:
                errors.append({"provider": p.name, "error": str(e)})
        if out and out[0].provider == "internet_archive":
            self.last_online = out[0]
        return {"results": [c.to_dict() for c in out], "errors": errors,
                "downloads_enabled": self.downloads_enabled}

    def download(self, provider: str, item_id: str) -> dict:
        if not self.downloads_enabled:
            raise ToolError("Downloads are turned off. Turn them on in Music → Settings.", "music_downloads_off")
        c = self._cands.get((provider, item_id))
        if c is None:
            raise ToolError("Search for the song first; only songs from a search can be downloaded.", "bad_args")
        try:
            job = self.downloader.start(c)
        except DownloadError as e:
            raise ToolError(str(e), e.code) from None
        return job.to_dict()

    def download_request(self, query: str = "") -> dict:
        """Voice: "download this song if available"."""
        query = (query or "").strip()
        cur = self.player.current if self.player.active else None
        if not query and cur is not None and cur.source in ("local", "download"):
            return {"track": cur.label(), "already_offline": True, "verified": True,
                    "verification": "the song is already saved on this device"}
        if not self.online_enabled:
            raise ToolError("Online music is turned off. Turn it on in Music → Settings.", "music_online_off")
        if not self.downloads_enabled:
            raise ToolError("Downloads are turned off. Turn them on in Music → Settings.", "music_downloads_off")
        c = None
        if not query:
            c = self.last_online
            if c is None:
                raise ToolError("Which song? Say: download, and the song's name.", "music_no_current")
        else:
            local = self.index.search(query, limit=1)
            if local:
                return {"track": local[0].label(), "already_offline": True, "verified": True,
                        "verification": "the song is already saved on this device"}
            try:
                cands = [x for x in self.ia.search(query) if x.score >= MIN_ONLINE_SCORE]
            except ProviderError as e:
                raise ToolError(str(e), e.code) from None
            if not cands:
                raise ToolError(f"'{query}' is not available from a source that allows downloads.",
                                "music_not_downloadable")
            self._remember(cands)
            c = cands[0]
        try:
            job = self.downloader.start(c, wait=True, timeout=180)
        except DownloadError as e:
            raise ToolError(str(e), e.code) from None
        if job.state != "done":
            raise ToolError(job.error or "the download did not finish", job.code or "music_download_failed")
        return {"track": f"{c.title} – {c.artist}" if c.artist else c.title, "license": c.license,
                "path": job.path, "track_id": job.track_id, "verified": bool(job.track_id),
                "verification": f"saved and added to the library ({c.license})" if job.track_id
                else "saved, but it was not added to the library"}

    def _downloaded(self, path: Path, meta: dict) -> dict | None:
        row = self.index.add_file(path, meta)
        return public(row) if row else None

    # -- history, queue persistence, monitoring ---------------------------------------------------
    def _on_track(self, track: Track) -> None:
        self.index.record_play(track)

    def _save_queue(self) -> None:
        with self.player._lock:
            ids = [t.id for t in self.player.queue if t.id][:1000]
            idx = self.player.index
        self.store.set_setting("music_queue", {"ids": ids, "index": idx})

    def restore_queue(self) -> int:
        saved = self.store.get_setting("music_queue", None) or {}
        tracks = self.index.tracks_by_ids(saved.get("ids", []))
        if tracks:
            self.player.load_queue(tracks, int(saved.get("index", 0)))
        return len(tracks)

    def start_monitor(self) -> None:
        """Rescan the music folders every two minutes (incremental: only changed files are read)."""
        if self._monitor and self._monitor.is_alive():
            return

        def loop() -> None:
            while not self._stop.wait(MONITOR_EVERY_S):
                if self.store.get_setting("music_monitor", True):
                    try:
                        self.index.scan()
                    except Exception:  # noqa: BLE001 - a folder became unreadable; try again later
                        pass

        self._monitor = threading.Thread(target=loop, daemon=True, name="music-monitor")
        self._monitor.start()

    def close(self) -> None:
        self._stop.set()


def now() -> float:
    return time.time()

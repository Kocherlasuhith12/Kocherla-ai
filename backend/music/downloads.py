"""Authorised music downloads: only from allowed hosts, only licences that permit a copy.

Every download is checked before it is kept:

* the URL is https, on an allowed host (archive.org), with no user name, password or port;
  every redirect is checked the same way before it is followed;
* the provider said the licence allows keeping a copy (Creative Commons / public domain);
* the size limit (default 100 MB) is enforced from the Content-Length header and while
  reading, so a server that lies about the size is cut off;
* the file name is made safe (no path separators, reserved names or control characters) and
  the final path must stay inside the download folder;
* the finished file must open in FFmpeg with an audio stream and a length, otherwise it is
  deleted ("corrupted download");
* the source and licence are written next to the file (``<file>.kocherla.json``) and into the
  library index, so they stay with the track.

Downloads run in a background thread; progress is polled or pushed over /ws/music.

Streaming (online music on, downloads off) uses the same checks: the file is fetched into a
temporary cache (``keep=False``), played from there, not added to the library, and the cache
keeps only the last few files.
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable
from urllib.parse import urljoin

import httpx

from ..actions.media import AUDIO_EXT
from .providers import Candidate, licence_allows_download, safe_host

ALLOWED_HOSTS = ("archive.org",)
DEFAULT_MAX_MB = 100
CHUNK = 64 * 1024
_RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}


class DownloadError(RuntimeError):
    def __init__(self, message: str, code: str = "music_download_failed") -> None:
        super().__init__(message)
        self.code = code


def safe_filename(title: str, artist: str, ext: str) -> str:
    """'Artist - Title.ext' with anything Windows or a path could misread removed."""
    ext = ext.lower() if ext.lower() in AUDIO_EXT else ".mp3"
    base = f"{artist} - {title}" if artist and artist.lower() not in title.lower() else title
    base = re.sub(r"[\x00-\x1f<>:\"/\\|?*]+", " ", base)
    base = re.sub(r"\s+", " ", base).strip(" .")
    base = base.replace("..", ".")[:120].strip(" .") or "track"
    if base.split(".")[0].lower() in _RESERVED:
        base = f"_{base}"
    return base + ext


def inside(folder: Path, name: str) -> Path:
    """folder/name, refusing anything that would land outside folder."""
    root = folder.resolve()
    p = (root / name).resolve()
    if p.parent != root:
        raise DownloadError("unsafe file name", "music_download_unsafe")
    return p


def unique_path(p: Path) -> Path:
    if not p.exists():
        return p
    for i in range(2, 1000):
        q = p.with_name(f"{p.stem} ({i}){p.suffix}")
        if not q.exists():
            return q
    raise DownloadError("too many files with the same name", "music_download_unsafe")


def probe_audio(path: Path) -> float:
    """Length in seconds; raises DownloadError when FFmpeg cannot decode the file."""
    import av

    try:
        with av.open(str(path)) as c:
            audio = next((s for s in c.streams if s.type == "audio"), None)
            if audio is None:
                raise DownloadError("the file has no audio", "music_download_corrupt")
            for packet in c.demux(audio):  # decode a little to be sure
                packet.decode()
                break
            return (c.duration or 0) / 1_000_000
    except DownloadError:
        raise
    except Exception:  # noqa: BLE001
        raise DownloadError("the downloaded file is not playable audio", "music_download_corrupt") from None


@dataclass
class DownloadJob:
    id: str
    title: str
    artist: str
    provider: str
    license: str
    state: str = "queued"  # queued | downloading | verifying | done | error | cancelled
    kind: str = "download"  # download (kept in the library) | stream (temporary cache)
    bytes: int = 0
    total: int | None = None
    error: str = ""
    code: str = ""
    track_id: str = ""
    path: str = ""
    started_at: float = field(default_factory=time.time)
    finished_at: float | None = None

    def to_dict(self) -> dict:
        d = asdict(self)
        d["progress"] = round(self.bytes / self.total, 3) if self.total else None
        return d


class Downloader:
    CACHE_KEEP = 5

    def __init__(self, client: Callable[[], httpx.Client], folder: Callable[[], Path],
                 on_done: Callable[[Path, dict], dict | None], max_mb: Callable[[], int] = lambda: DEFAULT_MAX_MB,
                 audit: Callable[[str, dict, str, str], None] | None = None,
                 cache: Callable[[], Path] | None = None) -> None:
        self._client = client
        self._folder = folder
        self._cache = cache or (lambda: Path(__import__("tempfile").gettempdir()) / "kocherla-music-cache")
        self._on_done = on_done
        self._max_mb = max_mb
        self._audit = audit or (lambda *a: None)
        self.jobs: dict[str, DownloadJob] = {}
        self._cancel: set[str] = set()
        self._lock = threading.Lock()

    def list(self) -> list[dict]:
        return [j.to_dict() for j in sorted(self.jobs.values(), key=lambda j: -j.started_at)][:50]

    def cancel(self, jid: str) -> bool:
        j = self.jobs.get(jid)
        if not j or j.state not in ("queued", "downloading"):
            return False
        self._cancel.add(jid)
        return True

    def start(self, cand: Candidate, wait: bool = False, timeout: float = 120, keep: bool = True) -> DownloadJob:
        """keep=False: fetch for streaming into the temporary cache, without adding it to the library."""
        self.check(cand)
        job = DownloadJob(uuid.uuid4().hex[:10], cand.title, cand.artist, cand.provider, cand.license)
        job.kind = "download" if keep else "stream"
        if keep:
            with self._lock:
                self.jobs[job.id] = job
        t = threading.Thread(target=self._run, args=(job, cand, keep), daemon=True, name=f"music-dl-{job.id}")
        t.start()
        if wait:
            t.join(timeout)
            if t.is_alive():
                self._cancel.add(job.id)
                t.join(5)
        return job

    @staticmethod
    def check(cand: Candidate) -> None:
        if not cand.downloadable or not licence_allows_download(cand.license_url):
            raise DownloadError("this source does not allow downloading the song", "music_not_downloadable")
        if not safe_host(cand.download_url, ALLOWED_HOSTS):
            raise DownloadError("downloads are only allowed from approved music catalogues", "music_download_unsafe")

    def _trim_cache(self, folder: Path) -> None:
        files = sorted((p for p in folder.glob("*") if p.is_file()), key=lambda p: p.stat().st_mtime, reverse=True)
        for p in files[self.CACHE_KEEP:]:
            try:
                p.unlink()
            except OSError:
                pass

    def _run(self, job: DownloadJob, cand: Candidate, keep: bool = True) -> None:
        folder = self._folder() if keep else self._cache()
        part: Path | None = None
        try:
            folder.mkdir(parents=True, exist_ok=True)
            ext = os.path.splitext(cand.file_name)[1] or ".mp3"
            final = unique_path(inside(folder, safe_filename(cand.title, cand.artist, ext)))
            part = final.with_name(final.name + ".part")
            limit = int(self._max_mb()) * 1_000_000
            if cand.size and cand.size > limit:
                raise DownloadError(f"the file is larger than the {self._max_mb()} MB limit", "music_download_too_big")
            job.state = "downloading"
            with self._client() as c:
                url = cand.download_url
                for _hop in range(6):
                    if not safe_host(url, ALLOWED_HOSTS):
                        raise DownloadError("the download was redirected to a site that is not allowed",
                                            "music_download_unsafe")
                    with c.stream("GET", url, follow_redirects=False) as r:
                        if r.is_redirect:
                            url = urljoin(url, r.headers.get("location", ""))
                            continue
                        if r.status_code != 200:
                            raise DownloadError(f"the server answered HTTP {r.status_code}")
                        total = int(r.headers.get("content-length") or 0) or None
                        if total and total > limit:
                            raise DownloadError(f"the file is larger than the {self._max_mb()} MB limit",
                                                "music_download_too_big")
                        job.total = total or cand.size
                        with open(part, "wb") as fh:
                            for chunk in r.iter_bytes(CHUNK):
                                if job.id in self._cancel:
                                    raise DownloadError("cancelled", "music_download_cancelled")
                                job.bytes += len(chunk)
                                if job.bytes > limit:
                                    raise DownloadError(f"the file is larger than the {self._max_mb()} MB limit",
                                                        "music_download_too_big")
                                fh.write(chunk)
                        break
                else:
                    raise DownloadError("too many redirects")
            job.state = "verifying"
            probe_audio(part)
            os.replace(part, final)
            part = None
            if not keep:
                job.path, job.state = str(final), "done"
                self._trim_cache(folder)
                return
            meta = {"source": "download", "provider": cand.provider, "item_id": cand.item_id,
                    "page_url": cand.page_url, "download_url": cand.download_url, "license": cand.license,
                    "license_url": cand.license_url, "title": cand.title, "artist": cand.artist,
                    "downloaded_at": time.time()}
            final.with_name(final.name + ".kocherla.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1),
                                                                       "utf-8")
            row = self._on_done(final, meta) or {}
            job.track_id, job.path, job.state = row.get("id", ""), str(final), "done"
            self._audit("music_download", {"title": cand.title, "provider": cand.provider}, "ok",
                        f"saved {final.name} ({cand.license})")
        except DownloadError as e:
            job.state = "cancelled" if e.code == "music_download_cancelled" else "error"
            job.error, job.code = str(e), e.code
            self._audit("music_download", {"title": cand.title, "provider": cand.provider}, "error", str(e))
        except (httpx.HTTPError, OSError) as e:
            job.state, job.error, job.code = "error", f"download failed ({type(e).__name__})", "music_online_offline"
            self._audit("music_download", {"title": cand.title, "provider": cand.provider}, "error", job.error)
        finally:
            job.finished_at = time.time()
            self._cancel.discard(job.id)
            if part is not None and part.exists():
                try:
                    part.unlink()
                except OSError:
                    pass

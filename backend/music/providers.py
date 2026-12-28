"""Music providers: where a song can come from, behind one small interface.

=================  ==========  ===========================================================
provider           kind        what KOCHERLA does with it
=================  ==========  ===========================================================
local              library     search the indexed music folders; play offline
internet_archive   catalogue   search archive.org's free audio collections through its
                               public API (no key). Only items whose licence is Creative
                               Commons or public domain are offered; those may be
                               downloaded and kept, with their source and licence.
youtube            streaming   find a video with the user's own YouTube Data API key and
                               open it in the browser (never downloaded)
spotify            streaming   open Spotify's own search (app or web). Playback control
                               through the Spotify Web API needs the user's own OAuth app
                               and Premium; that is not implemented.
=================  ==========  ===========================================================

A new provider is a class with ``name``, ``kind``, ``online`` and ``search()``; it is added in
``build_providers``. Online providers only run when the user has turned on online music.
Nothing here scrapes web pages, uses unofficial downloaders, or touches DRM.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Callable, Protocol
from urllib.parse import quote, urlparse

import httpx

from .text import loose

IA_SEARCH = "https://archive.org/advancedsearch.php"
IA_META = "https://archive.org/metadata/{id}"
IA_DOWNLOAD = "https://archive.org/download/{id}/{file}"
IA_PAGE = "https://archive.org/details/{id}"
IA_ID = re.compile(r"^[A-Za-z0-9._-]{1,100}$")
# Audio formats on archive.org, best first
IA_FORMATS = ("VBR MP3", "MP3", "128Kbps MP3", "64Kbps MP3", "Ogg Vorbis", "Flac", "FLAC", "M4A", "WAVE")
_LICENCE_OK = re.compile(r"^https?://(?:www\.)?creativecommons\.org/(?:licenses/(?:by|by-sa|by-nd|by-nc|by-nc-sa|"
                         r"by-nc-nd|sa|nc|nc-sa)/[\d.]+|publicdomain/(?:zero|mark)/[\d.]+)/?", re.I)


class ProviderError(RuntimeError):
    def __init__(self, message: str, code: str = "music_online_error") -> None:
        super().__init__(message)
        self.code = code


@dataclass
class Candidate:
    """A song found by a provider."""

    provider: str
    item_id: str
    title: str
    artist: str = ""
    album: str = ""
    duration_s: float | None = None
    page_url: str = ""  # where a person can see the item and its licence
    download_url: str = ""
    file_name: str = ""
    size: int | None = None
    license: str = ""  # short name, e.g. "CC BY-SA 4.0"
    license_url: str = ""
    downloadable: bool = False  # the licence allows keeping a copy
    streamable: bool = False  # KOCHERLA may play the file directly from the provider
    open_only: bool = False  # can only be opened in the browser / provider app
    score: float = 0.0
    extra: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


def licence_allows_download(url: str) -> bool:
    """Creative Commons licences and public-domain marks allow keeping a personal copy."""
    return bool(_LICENCE_OK.match((url or "").strip()))


def licence_name(url: str) -> str:
    m = re.search(r"creativecommons\.org/(licenses|publicdomain)/([a-z-]+)/([\d.]+)", url or "", re.I)
    if not m:
        return ""
    if m.group(1).lower() == "publicdomain":
        return "CC0 (public domain)" if m.group(2).lower() == "zero" else "Public domain"
    return f"CC {m.group(2).upper()} {m.group(3)}"


def match_score(query: str, title: str, artist: str = "") -> float:
    import difflib

    q, t, a = loose(query), loose(title), loose(artist)
    if not q:
        return 0.0
    words = q.split()
    hay = f"{t} {a}".split()
    hits = sum(1 for w in words if w in hay or any(w in h for h in hay if len(w) >= 3))
    return max(hits / len(words), difflib.SequenceMatcher(None, q, t).ratio(),
               difflib.SequenceMatcher(None, q, f"{t} {a}".strip()).ratio())


class MusicProvider(Protocol):
    name: str
    kind: str  # library | catalogue | streaming
    online: bool

    def search(self, query: str, limit: int = 5) -> list[Candidate]: ...


class InternetArchiveProvider:
    """archive.org audio, filtered to Creative Commons / public-domain licences."""

    name, kind, online = "internet_archive", "catalogue", True
    label = "Internet Archive"
    notes = "Free audio with Creative Commons or public-domain licences; downloads keep the licence."

    def __init__(self, client: Callable[[], httpx.Client]) -> None:
        self._client = client

    def search(self, query: str, limit: int = 5) -> list[Candidate]:
        q = re.sub(r"[^\w\s'-]+", " ", query, flags=re.U).strip()[:120]
        if not q:
            return []
        params = {"q": f"({q}) AND mediatype:(audio) AND licenseurl:(*creativecommons.org*)",
                  "fl[]": ["identifier", "title", "creator", "licenseurl"], "rows": str(limit * 2),
                  "output": "json", "sort[]": "downloads desc"}
        try:
            with self._client() as c:
                r = c.get(IA_SEARCH, params=params)
                r.raise_for_status()
                docs = r.json().get("response", {}).get("docs", [])
                out: list[Candidate] = []
                for d in docs:
                    if len(out) >= limit:
                        break
                    ident = str(d.get("identifier", ""))
                    if not IA_ID.match(ident) or not licence_allows_download(str(d.get("licenseurl", ""))):
                        continue
                    cand = self._item(c, ident, query)
                    if cand:
                        out.append(cand)
        except httpx.HTTPError as e:
            raise ProviderError(f"Internet Archive could not be reached ({type(e).__name__})",
                                "music_online_offline") from None
        except ValueError:
            raise ProviderError("Internet Archive sent an answer KOCHERLA could not read") from None
        out.sort(key=lambda x: -x.score)
        return out

    def _item(self, c: httpx.Client, ident: str, query: str) -> Candidate | None:
        r = c.get(IA_META.format(id=ident))
        if r.status_code != 200:
            return None
        data = r.json()
        md = data.get("metadata") or {}
        lic = str(md.get("licenseurl") or "")
        if not licence_allows_download(lic):
            return None
        files = [f for f in data.get("files") or [] if f.get("format") in IA_FORMATS and f.get("name")]
        if not files:
            return None
        best, best_score = None, -1.0
        for f in files:
            title = str(f.get("title") or re.sub(r"\.[^.]+$", "", f["name"].split("/")[-1]))
            s = match_score(query, title, str(f.get("creator") or md.get("creator") or ""))
            fmt_rank = IA_FORMATS.index(f["format"])
            key = s - fmt_rank * 0.01
            if key > best_score:
                best, best_score = (f, title, s), key
        f, title, s = best
        name = str(f["name"])
        if ".." in name or name.startswith("/"):
            return None
        creator = md.get("creator") or ""
        creator = ", ".join(creator) if isinstance(creator, list) else str(creator)
        length = f.get("length")
        try:
            dur = float(length) if length and ":" not in str(length) else None
        except ValueError:
            dur = None
        size = int(f["size"]) if str(f.get("size", "")).isdigit() else None
        return Candidate(
            provider=self.name, item_id=ident, title=title, artist=str(f.get("creator") or creator),
            album=str(md.get("title") or ""), duration_s=dur, page_url=IA_PAGE.format(id=ident),
            download_url=IA_DOWNLOAD.format(id=ident, file=quote(name)), file_name=name.split("/")[-1], size=size,
            license=licence_name(lic) or "Creative Commons", license_url=lic, downloadable=True, streamable=True,
            score=round(max(s, match_score(query, str(md.get("title") or ""), creator)), 3))


class YouTubeProvider:
    """Finds a video with the user's own API key; it is opened in the browser, never downloaded."""

    name, kind, online = "youtube", "streaming", True
    label = "YouTube"
    notes = "Opens in your browser. Finding a specific video needs your own free YouTube Data API key."

    def __init__(self, api_key: Callable[[], str]) -> None:
        self._key = api_key

    def search(self, query: str, limit: int = 1) -> list[Candidate]:
        from ..actions import system
        from ..tools import online

        key = self._key()
        if not key:
            return [Candidate(self.name, "", query, page_url=system.youtube_url(query), open_only=True)]
        try:
            v = online.youtube_find(query, key)
        except online.OnlineError as e:
            raise ProviderError(str(e), e.code) from None
        return [Candidate(self.name, v["video_id"], v.get("title", query), v.get("channel", ""),
                          page_url=system.youtube_watch_url(v["video_id"]), open_only=True,
                          score=match_score(query, v.get("title", "")))]


class SpotifyProvider:
    name, kind, online = "spotify", "streaming", True
    label = "Spotify"
    notes = ("Opens Spotify's own search (app or web). Playing a specific song by voice needs the Spotify Web "
             "API with your own login, which is not built yet.")

    def search(self, query: str, limit: int = 1) -> list[Candidate]:
        return [Candidate(self.name, "", query, page_url=f"https://open.spotify.com/search/{quote(query)}",
                          open_only=True)]


def describe(providers: list) -> list[dict]:
    out = [{"name": "local", "label": "Your music folders", "kind": "library", "online": False,
            "can_download": False, "notes": "Plays offline from the folders you chose."}]
    for p in providers:
        out.append({"name": p.name, "label": p.label, "kind": p.kind, "online": p.online,
                    "can_download": p.kind == "catalogue", "notes": p.notes})
    return out


def safe_host(url: str, allowed: tuple[str, ...]) -> bool:
    u = urlparse(url)
    host = (u.hostname or "").lower()
    return (u.scheme == "https" and not u.username and not u.password and u.port in (None, 443)
            and any(host == h or host.endswith("." + h) for h in allowed))

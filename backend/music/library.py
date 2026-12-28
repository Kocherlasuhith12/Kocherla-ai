"""The indexed local music library (SQLite + FTS5), with favourites, history and playlists.

* Only folders the user chose (Music folders in Settings, plus folders approved in Tools &
  Permissions, plus the music download folder) are scanned. Nothing else on disk is read.
* Scans are incremental: a file whose size and modification time are unchanged is not opened
  again. Files that disappear are marked missing (their favourites and playlist entries are
  kept), and come back when the file does.
* Tags (title, artist, album, album artist, composer, genre, language, year, cover art) are
  read with PyAV (FFmpeg), which KOCHERLA already uses for playback, so no tag library is
  added. Files PyAV cannot decode are kept out of playback and counted as unreadable.
* Duplicates: the same song (same loose title + artist and length within 2 s, or the same
  size and length) found twice is marked as a duplicate of the first copy and hidden from
  search, so it is not queued twice.
* OneDrive "online-only" placeholders are skipped: reading them would download them.
"""
from __future__ import annotations

import difflib
import hashlib
import json
import os
import random
import re
import sqlite3
import stat
import threading
import time
from pathlib import Path
from typing import Callable, Iterable

from ..actions.media import _NOISE, _OFFLINE_ATTRS, AUDIO_EXT, MAX_FILES, Track
from ..memory.store import Store
from .text import guess_language, language_word, loose, plain, to_latin

SCHEMA = """
CREATE TABLE IF NOT EXISTS music_tracks (
    id TEXT PRIMARY KEY, path TEXT UNIQUE NOT NULL, folder TEXT, title TEXT, artist TEXT, album TEXT,
    album_artist TEXT, composer TEXT, genre TEXT, language TEXT, year TEXT, duration_s REAL,
    size INTEGER, mtime REAL, codec TEXT, has_art INTEGER DEFAULT 0, fingerprint TEXT, duplicate_of TEXT,
    source TEXT DEFAULT 'local', source_url TEXT, license TEXT, license_url TEXT, provider TEXT,
    favourite INTEGER DEFAULT 0, play_count INTEGER DEFAULT 0, last_played REAL, added_at REAL,
    missing INTEGER DEFAULT 0, error TEXT, search_text TEXT
);
CREATE VIRTUAL TABLE IF NOT EXISTS music_fts USING fts5(
    search_text, content='music_tracks', content_rowid='rowid', tokenize='trigram');
CREATE TRIGGER IF NOT EXISTS music_ai AFTER INSERT ON music_tracks BEGIN
  INSERT INTO music_fts(rowid, search_text) VALUES (new.rowid, new.search_text); END;
CREATE TRIGGER IF NOT EXISTS music_ad AFTER DELETE ON music_tracks BEGIN
  INSERT INTO music_fts(music_fts, rowid, search_text) VALUES('delete', old.rowid, old.search_text); END;
CREATE TRIGGER IF NOT EXISTS music_au AFTER UPDATE OF search_text ON music_tracks BEGIN
  INSERT INTO music_fts(music_fts, rowid, search_text) VALUES('delete', old.rowid, old.search_text);
  INSERT INTO music_fts(rowid, search_text) VALUES (new.rowid, new.search_text); END;
CREATE INDEX IF NOT EXISTS idx_music_fp ON music_tracks(fingerprint);
CREATE TABLE IF NOT EXISTS music_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT, track_id TEXT, played_at REAL, source TEXT);
CREATE INDEX IF NOT EXISTS idx_music_hist ON music_history(played_at);
CREATE TABLE IF NOT EXISTS music_playlists (id TEXT PRIMARY KEY, name TEXT NOT NULL, created_at REAL, updated_at REAL);
CREATE UNIQUE INDEX IF NOT EXISTS idx_music_pl_name ON music_playlists(name COLLATE NOCASE);
CREATE TABLE IF NOT EXISTS music_playlist_items (
    playlist_id TEXT REFERENCES music_playlists(id) ON DELETE CASCADE, pos INTEGER, track_id TEXT,
    PRIMARY KEY (playlist_id, pos));
"""
SIDECAR = ".kocherla.json"  # source and licence of a downloaded track, kept next to the file
HISTORY_KEEP = 2000
# Words in a request that are not part of a song's name
NOISE = _NOISE | {"offline", "downloaded", "saved", "all", "of", "by", "movie", "film", "cinema", "album",
                  "singer", "music director", "naa", "na", "nenu", "mera", "meri", "mere", "nā", "lo", "ki", "ke",
                  "ka", "songs", "and", "నా", "సినిమా", "మూవీ", "पसंदीदा", "फ़िल्म", "फिल्म", "मेरा", "मेरे", "मेरी"}


def track_id(path: str) -> str:
    return hashlib.sha1(os.path.normcase(os.path.abspath(path)).encode("utf-8")).hexdigest()[:16]


def read_tags(path: Path) -> dict:
    """Tags and stream facts of one audio file. ``error`` is set when it cannot be decoded."""
    import av

    info = {"title": "", "artist": "", "album": "", "album_artist": "", "composer": "", "genre": "",
            "language": "", "year": "", "duration_s": None, "codec": "", "has_art": 0, "error": ""}
    try:
        with av.open(str(path), metadata_errors="ignore") as c:
            md = {k.lower(): str(v) for k, v in (c.metadata or {}).items()}
            audio = next((s for s in c.streams if s.type == "audio"), None)
            if audio is None:
                info["error"] = "no audio stream"
                return info
            md.update({k.lower(): str(v) for k, v in (audio.metadata or {}).items() if k.lower() not in md})
            info.update(title=md.get("title", ""), artist=md.get("artist", ""), album=md.get("album", ""),
                        album_artist=md.get("album_artist", "") or md.get("albumartist", ""),
                        composer=md.get("composer", ""), genre=md.get("genre", ""),
                        language=md.get("language", ""), year=(md.get("date", "") or md.get("year", ""))[:4],
                        codec=audio.codec_context.name if audio.codec_context else "")
            dur = c.duration / 1_000_000 if c.duration else None
            if dur is None and audio.duration and audio.time_base:
                dur = float(audio.duration * audio.time_base)
            info["duration_s"] = round(dur, 2) if dur else None
            info["has_art"] = int(any(s.disposition & av.stream.Disposition.attached_pic for s in c.streams
                                      if s.type == "video"))
    except Exception as e:  # noqa: BLE001 - corrupt or unsupported file
        info["error"] = f"{type(e).__name__}"
    return info


def read_art(path: str) -> tuple[bytes, str] | None:
    """The embedded cover picture, else cover.jpg/folder.jpg in the same folder."""
    import av

    try:
        with av.open(path, metadata_errors="ignore") as c:
            for s in c.streams:
                if s.type == "video" and s.disposition & av.stream.Disposition.attached_pic:
                    for pkt in c.demux(s):
                        data = bytes(pkt)
                        if data:
                            return data, "image/png" if data[:4] == b"\x89PNG" else "image/jpeg"
                        break
    except Exception:  # noqa: BLE001
        pass
    folder = Path(path).parent
    for name in ("cover.jpg", "folder.jpg", "cover.png", "front.jpg", "album.jpg"):
        p = folder / name
        if p.is_file() and p.stat().st_size < 5_000_000:
            return p.read_bytes(), "image/png" if name.endswith(".png") else "image/jpeg"
    return None


def _fingerprint(title: str, artist: str, duration: float | None) -> str:
    return f"{loose(title)}|{loose(artist)}|{int(round((duration or 0) / 2))}"


def _search_text(row: dict) -> str:
    fields = [row.get(k) or "" for k in ("title", "artist", "album", "album_artist", "composer", "genre")]
    p = Path(row["path"])
    fields += [p.parent.name, p.stem]
    lang = {"te": "telugu", "hi": "hindi", "en": "english", "ta": "tamil"}.get(row.get("language") or "", "")
    base = " ".join(plain(f) for f in fields if f) + " " + lang
    return f"{base} {plain(to_latin(base))} {loose(base)}"


def _row_track(r: dict) -> Track:
    return Track(r["path"], r["title"] or Path(r["path"]).stem, r["artist"] or "", r["album"] or "",
                 r["duration_s"], id=r["id"], source=r["source"] or "local", language=r["language"] or "",
                 has_art=bool(r["has_art"]), license=r["license"] or "")


def public(r: dict) -> dict:
    """A track row as the API shows it."""
    keys = ("id", "title", "artist", "album", "album_artist", "composer", "genre", "language", "year",
            "duration_s", "has_art", "favourite", "play_count", "last_played", "source", "license",
            "license_url", "source_url", "provider", "duplicate_of", "codec", "added_at")
    out = {k: r.get(k) for k in keys}
    out["title"] = out["title"] or Path(r["path"]).stem
    out["path"] = r["path"]
    out["has_art"], out["favourite"] = bool(out["has_art"]), bool(out["favourite"])
    out["offline"] = True
    return out


class MusicIndex:
    """Drop-in for ``MusicLibrary`` (search/scan/stats/ensure) backed by SQLite."""

    def __init__(self, store: Store, folders: Callable[[], list[Path]],
                 read: Callable[[Path], dict] = read_tags) -> None:
        self.store = store
        self._folders = folders
        self._read = read
        self._scan_lock = threading.Lock()
        self.scanned_at = 0.0
        self.last_scan: dict = {}
        with store._lock:
            store.db.executescript(SCHEMA)
            store.db.commit()

    # -- scanning -----------------------------------------------------------------------------
    @property
    def tracks(self) -> list[Track]:
        return [_row_track(r) for r in self._q(
            "SELECT * FROM music_tracks WHERE missing=0 AND error='' AND duplicate_of IS NULL ORDER BY title")]

    def _q(self, sql: str, args: tuple = ()) -> list[dict]:
        return self.store._q(sql, args)

    def _x(self, sql: str, args: tuple = ()) -> int:
        return self.store._x(sql, args)

    def scan(self) -> int:
        """Index new and changed files, mark missing ones; returns the number of playable tracks."""
        with self._scan_lock:
            t0 = time.time()
            roots = self._folders()
            known = {r["path"]: r for r in self._q("SELECT id,path,size,mtime,missing,error FROM music_tracks")}
            seen: set[str] = set()
            added = updated = skipped_online = unchanged = 0
            for root in roots:
                for dirpath, _dirs, files in os.walk(root):
                    for f in files:
                        p = Path(dirpath) / f
                        if p.suffix.lower() not in AUDIO_EXT:
                            continue
                        key = str(p)
                        if key in seen or len(seen) >= MAX_FILES:
                            continue
                        try:
                            st = p.stat()
                        except OSError:
                            continue
                        if getattr(st, "st_file_attributes", 0) & _OFFLINE_ATTRS or not stat.S_ISREG(st.st_mode):
                            skipped_online += 1  # cloud placeholder: reading it would download the file
                            continue
                        seen.add(key)
                        old = known.get(key)
                        if old and old["size"] == st.st_size and abs((old["mtime"] or 0) - st.st_mtime) < 1:
                            if old["missing"]:
                                self._x("UPDATE music_tracks SET missing=0 WHERE id=?", (old["id"],))
                            unchanged += 1
                            continue
                        self._index_file(p, st, existing=old is not None)
                        added, updated = (added, updated + 1) if old else (added + 1, updated)
            gone = [r["id"] for path, r in known.items() if path not in seen and not r["missing"]]
            for tid in gone:
                self._x("UPDATE music_tracks SET missing=1 WHERE id=?", (tid,))
            self._mark_duplicates()
            n = self.count()
            self.scanned_at = time.time()
            self.last_scan = {"added": added, "updated": updated, "unchanged": unchanged, "missing": len(gone),
                              "skipped_online_only": skipped_online, "seconds": round(time.time() - t0, 2)}
            return n

    def _index_file(self, p: Path, st: os.stat_result, existing: bool, meta: dict | None = None) -> str:
        info = self._read(p)
        side = p.with_name(p.name + SIDECAR)
        if meta is None and side.is_file():
            try:
                meta = json.loads(side.read_text("utf-8"))
            except (OSError, ValueError):
                meta = None
        meta = meta or {}
        title = info["title"] or meta.get("title") or p.stem
        artist = info["artist"] or meta.get("artist", "")
        row = {"id": track_id(str(p)), "path": str(p), "folder": str(p.parent), **info, "title": title,
               "artist": artist, "size": st.st_size, "mtime": st.st_mtime,
               "source": meta.get("source", "local"), "source_url": meta.get("page_url", ""),
               "license": meta.get("license", ""), "license_url": meta.get("license_url", ""),
               "provider": meta.get("provider", "")}
        row["language"] = guess_language(info["language"], info["genre"], info["album"], p.parent.name,
                                         p.parent.parent.name, title) or meta.get("language", "")
        row["fingerprint"] = _fingerprint(title, artist, info["duration_s"])
        row["search_text"] = _search_text(row)
        cols = ("id", "path", "folder", "title", "artist", "album", "album_artist", "composer", "genre", "language",
                "year", "duration_s", "size", "mtime", "codec", "has_art", "fingerprint", "source", "source_url",
                "license", "license_url", "provider", "error", "search_text")
        vals = tuple(row[c] for c in cols)
        if existing:
            sets = ",".join(f"{c}=?" for c in cols[1:])
            self._x(f"UPDATE music_tracks SET {sets}, missing=0 WHERE id=?",  # noqa: S608 - fixed columns
                    vals[1:] + (row["id"],))
        else:
            self._x(f"INSERT INTO music_tracks({','.join(cols)},added_at) VALUES({','.join('?' * len(cols))},?)",  # noqa: S608
                    vals + (time.time(),))
        return row["id"]

    def add_file(self, path: Path, meta: dict) -> dict | None:
        """Index one file now (a finished download)."""
        st = path.stat()
        tid = self._index_file(path, st, existing=bool(self.get(track_id(str(path)))), meta=meta)
        self._mark_duplicates()
        return self.get(tid)

    def _mark_duplicates(self) -> None:
        # The original is the user's own copy over a download, then the oldest file on disk
        rows = self._q("SELECT id, fingerprint, size, duration_s, source, added_at FROM music_tracks "
                       "WHERE missing=0 AND error='' ORDER BY (source='local') DESC, mtime, path")
        first_fp: dict[str, str] = {}
        first_sz: dict[tuple, str] = {}
        dup: dict[str, str | None] = {}
        for r in rows:
            fp, sz = r["fingerprint"], (r["size"], int(round(r["duration_s"] or 0)))
            title_part = fp.split("|")[0]
            orig = (first_fp.get(fp) if title_part else None) or first_sz.get(sz)
            dup[r["id"]] = orig
            if orig is None:
                first_fp.setdefault(fp, r["id"])
                first_sz.setdefault(sz, r["id"])
        current = {r["id"]: r["duplicate_of"] for r in self._q("SELECT id, duplicate_of FROM music_tracks")}
        for tid, orig in dup.items():
            if current.get(tid) != orig:
                self._x("UPDATE music_tracks SET duplicate_of=? WHERE id=?", (orig, tid))

    def ensure(self, max_age_s: float = 600) -> None:
        if not self.scanned_at or time.time() - self.scanned_at > max_age_s:
            self.scan()

    # -- reading -----------------------------------------------------------------------------
    def count(self) -> int:
        return self._q("SELECT COUNT(*) n FROM music_tracks WHERE missing=0 AND error='' "
                       "AND duplicate_of IS NULL")[0]["n"]

    def get(self, tid: str) -> dict | None:
        rows = self._q("SELECT * FROM music_tracks WHERE id=?", (tid,))
        return rows[0] if rows else None

    def track(self, tid: str) -> Track | None:
        r = self.get(tid)
        return _row_track(r) if r and not r["missing"] and not r["error"] else None

    def tracks_by_ids(self, ids: Iterable[str]) -> list[Track]:
        out = []
        for tid in ids:
            t = self.track(tid)
            if t:
                out.append(t)
        return out

    def stats(self) -> dict:
        c = self._q("SELECT COUNT(*) total, SUM(missing) missing, SUM(error!='') unreadable, "
                    "SUM(duplicate_of IS NOT NULL AND missing=0) duplicates, SUM(favourite) favourites, "
                    "SUM(source!='local' AND missing=0) downloaded FROM music_tracks")[0]
        return {"tracks": self.count(), "folders": [str(f) for f in self._folders()],
                "missing": c["missing"] or 0, "unreadable": c["unreadable"] or 0,
                "duplicates": c["duplicates"] or 0, "favourites": c["favourites"] or 0,
                "downloaded": c["downloaded"] or 0, "scanned_at": self.scanned_at, "last_scan": self.last_scan,
                "skipped_online_only": self.last_scan.get("skipped_online_only", 0)}

    def facets(self) -> dict:
        base = "FROM music_tracks WHERE missing=0 AND error='' AND duplicate_of IS NULL"

        def col(c: str) -> list[dict]:
            return self._q(f"SELECT {c} value, COUNT(*) n {base} AND COALESCE({c},'')!='' "  # noqa: S608
                           f"GROUP BY {c} COLLATE NOCASE ORDER BY n DESC, value LIMIT 200")
        return {"artists": col("artist"), "albums": col("album"), "genres": col("genre"),
                "languages": col("language"), "composers": col("composer")}

    def duplicates(self) -> list[dict]:
        rows = self._q("SELECT d.id, d.path, d.title, d.duplicate_of, o.path original_path FROM music_tracks d "
                       "JOIN music_tracks o ON o.id=d.duplicate_of WHERE d.missing=0 ORDER BY d.title")
        return rows

    def browse(self, query: str = "", artist: str = "", album: str = "", genre: str = "", language: str = "",
               favourites: bool = False, limit: int = 200, offset: int = 0) -> list[dict]:
        """The library page: filters, then (if a query is given) fuzzy ranking."""
        where, args = ["missing=0", "error=''", "duplicate_of IS NULL"], []
        for col, val in (("artist", artist), ("album", album), ("genre", genre), ("language", language)):
            if val:
                where.append(f"{col}=? COLLATE NOCASE")
                args.append(val)
        if favourites:
            where.append("favourite=1")
        rows = self._q(f"SELECT * FROM music_tracks WHERE {' AND '.join(where)} ORDER BY title COLLATE NOCASE",  # noqa: S608
                       tuple(args))
        if query.strip():
            rows = [r for _, r in self._rank(query, rows, min_score=0.5)]
        return [public(r) for r in rows[offset:offset + limit]]

    # -- search ------------------------------------------------------------------------------
    def parse_query(self, query: str) -> tuple[list[str], str]:
        """Song words and a language filter: "telugu melody songs" -> (["melody"], "te")."""
        words, lang = [], ""
        for w in plain(query).split():
            if (lw := language_word(w)) and not lang:
                lang = lw
            elif w not in NOISE:
                words.append(w)
        return words, lang

    def _rank(self, query: str, rows: list[dict], min_score: float = 0.6) -> list[tuple[float, dict]]:
        raw = [w for w in plain(query).split() if w not in NOISE]
        qwords = [(w, loose(w)) for w in raw if loose(w)]
        if not qwords:
            return [(1.0, r) for r in rows]
        q = " ".join(lw for _, lw in qwords)
        scored = []
        for r in rows:
            exact = set((r["search_text"] or "").split())
            # one-letter keys ("R." in "A. R. Rahman") are initials, not words to match
            toks = {t for t in loose(r["search_text"] or "").split() if len(t) > 1} | exact
            title = loose(r["title"] or Path(r["path"]).stem)
            total = 0.0
            for pw, w in qwords:
                if pw in exact and len(pw) > 1:
                    total += 1.1  # the word as written ("rrr"), before spelling folding
                elif w in toks:
                    total += 1.0
                elif len(w) >= 3 and any(w in t for t in toks):
                    total += 0.85
                else:
                    best = max((difflib.SequenceMatcher(None, w, t).ratio() for t in toks if abs(len(t) - len(w)) <= 3),
                               default=0.0)
                    total += best if best >= 0.75 else 0.0
            frac = total / len(qwords)
            ratio = difflib.SequenceMatcher(None, q, title).ratio()
            score = max(frac, ratio)
            if score >= min_score:
                scored.append((score + 0.3 * ratio + 0.05 * bool(r.get("favourite")), r))
        scored.sort(key=lambda x: -x[0])
        return scored

    def _candidates(self, words: list[str]) -> list[dict]:
        """FTS5 trigram pre-filter for big libraries; the whole library for small ones."""
        base = "SELECT m.* FROM music_tracks m WHERE m.missing=0 AND m.error='' AND m.duplicate_of IS NULL"
        if self.count() <= 3000 or not words:
            return self._q(base)
        terms = {t for w in words for t in (plain(w), loose(w)) if len(t) >= 3}
        if not terms:
            return self._q(base)
        match = " OR ".join('"' + t.replace('"', "") + '"' for t in terms)
        try:
            rows = self._q("SELECT m.* FROM music_fts f JOIN music_tracks m ON m.rowid=f.rowid WHERE music_fts MATCH ? "
                           "AND m.missing=0 AND m.error='' AND m.duplicate_of IS NULL LIMIT 3000", (match,))
        except sqlite3.OperationalError:
            rows = []
        return rows or self._q(base)  # a misspelling with no shared trigram: rank everything

    def search(self, query: str, limit: int = 100, language: str = "", favourites: bool = False) -> list[Track]:
        """Best matches for a song/artist/album/movie/composer/folder; nothing named = everything, shuffled."""
        self.ensure()
        words, lang = self.parse_query(query)
        lang = language or lang
        rows = self._candidates(words)
        if lang:
            rows = [r for r in rows if r["language"] == lang]
        if favourites:
            rows = [r for r in rows if r["favourite"]]
        if not words:
            random.shuffle(rows)
            return [_row_track(r) for r in rows[:limit]]
        return [_row_track(r) for _, r in self._rank(" ".join(words), rows)[:limit]]

    # -- favourites and history ---------------------------------------------------------------
    def set_favourite(self, tid: str, on: bool) -> bool:
        return self._x("UPDATE music_tracks SET favourite=? WHERE id=?", (int(on), tid)) > 0

    def record_play(self, track: Track) -> None:
        now = time.time()
        if track.id:
            self._x("UPDATE music_tracks SET play_count=play_count+1, last_played=? WHERE id=?", (now, track.id))
        self._x("INSERT INTO music_history(track_id, played_at, source) VALUES(?,?,?)",
                (track.id or track.path[:300], now, track.source))
        self._x("DELETE FROM music_history WHERE id <= (SELECT MAX(id) FROM music_history) - ?", (HISTORY_KEEP,))

    def recent(self, limit: int = 30) -> list[dict]:
        rows = self._q("SELECT h.track_id, MAX(h.played_at) played_at FROM music_history h "
                       "GROUP BY h.track_id ORDER BY played_at DESC LIMIT ?", (limit,))
        out = []
        for r in rows:
            t = self.get(r["track_id"])
            if t and not t["missing"]:
                out.append({**public(t), "played_at": r["played_at"]})
        return out

    def most_played(self, limit: int = 50) -> list[Track]:
        return [_row_track(r) for r in self._q(
            "SELECT * FROM music_tracks WHERE missing=0 AND error='' AND play_count>0 "
            "ORDER BY play_count DESC, last_played DESC LIMIT ?", (limit,))]

    # -- playlists ---------------------------------------------------------------------------
    def playlists(self) -> list[dict]:
        return self._q("SELECT p.*, (SELECT COUNT(*) FROM music_playlist_items i WHERE i.playlist_id=p.id) n "
                       "FROM music_playlists p ORDER BY p.name COLLATE NOCASE")

    def find_playlist(self, name: str) -> dict | None:
        rows = self._q("SELECT * FROM music_playlists WHERE name=? COLLATE NOCASE", (name.strip(),))
        if rows:
            return rows[0]
        key = loose(name)
        for p in self._q("SELECT * FROM music_playlists"):
            if loose(p["name"]) == key or difflib.SequenceMatcher(None, loose(p["name"]), key).ratio() >= 0.85:
                return p
        return None

    def create_playlist(self, name: str) -> dict:
        name = re.sub(r"\s+", " ", name).strip()[:80]
        if not name:
            raise ValueError("a playlist needs a name")
        if (p := self.find_playlist(name)) and p["name"].lower() == name.lower():
            return {**p, "existed": True}
        pid, now = hashlib.sha1(f"{name}{now_ns()}".encode()).hexdigest()[:12], time.time()
        self._x("INSERT INTO music_playlists(id,name,created_at,updated_at) VALUES(?,?,?,?)", (pid, name, now, now))
        return {**self._q("SELECT * FROM music_playlists WHERE id=?", (pid,))[0], "existed": False}

    def rename_playlist(self, pid: str, name: str) -> bool:
        name = re.sub(r"\s+", " ", name).strip()[:80]
        if not name:
            raise ValueError("a playlist needs a name")
        try:
            return self._x("UPDATE music_playlists SET name=?, updated_at=? WHERE id=?", (name, time.time(), pid)) > 0
        except sqlite3.IntegrityError:
            raise ValueError("a playlist with that name already exists") from None

    def delete_playlist(self, pid: str) -> bool:
        self._x("DELETE FROM music_playlist_items WHERE playlist_id=?", (pid,))
        return self._x("DELETE FROM music_playlists WHERE id=?", (pid,)) > 0

    def playlist_items(self, pid: str) -> list[dict]:
        out = []
        for r in self._q("SELECT pos, track_id FROM music_playlist_items WHERE playlist_id=? ORDER BY pos", (pid,)):
            t = self.get(r["track_id"])
            if t:
                out.append({**public(t), "pos": r["pos"], "missing": bool(t["missing"])})
        return out

    def playlist_tracks(self, pid: str) -> list[Track]:
        ids = [r["track_id"] for r in self._q(
            "SELECT track_id FROM music_playlist_items WHERE playlist_id=? ORDER BY pos", (pid,))]
        return self.tracks_by_ids(ids)

    def add_to_playlist(self, pid: str, track_ids: list[str]) -> int:
        have = {r["track_id"] for r in self._q("SELECT track_id FROM music_playlist_items WHERE playlist_id=?", (pid,))}
        pos = self._q("SELECT COALESCE(MAX(pos), -1) m FROM music_playlist_items WHERE playlist_id=?", (pid,))[0]["m"]
        n = 0
        for tid in track_ids:
            if tid in have or not self.get(tid):
                continue
            pos += 1
            self._x("INSERT INTO music_playlist_items(playlist_id,pos,track_id) VALUES(?,?,?)", (pid, pos, tid))
            have.add(tid)
            n += 1
        self._x("UPDATE music_playlists SET updated_at=? WHERE id=?", (time.time(), pid))
        return n

    def remove_from_playlist(self, pid: str, pos: int) -> bool:
        ok = self._x("DELETE FROM music_playlist_items WHERE playlist_id=? AND pos=?", (pid, pos)) > 0
        if ok:  # keep positions dense: 0..n-1
            rows = self._q("SELECT pos FROM music_playlist_items WHERE playlist_id=? ORDER BY pos", (pid,))
            for i, r in enumerate(rows):
                if r["pos"] != i:
                    self._x("UPDATE music_playlist_items SET pos=? WHERE playlist_id=? AND pos=?", (i, pid, r["pos"]))
        return ok


def now_ns() -> int:
    return time.time_ns()

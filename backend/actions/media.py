"""Offline music: a library of local audio files and a player that KOCHERLA controls.

* Library: audio files in the user's music folders (default: the Windows Music folder) and in
  folders approved in Tools & Permissions. Title/artist/album tags are read with PyAV.
  OneDrive "online-only" placeholders are skipped, so searching never triggers a download.
* Player: decodes with PyAV (FFmpeg) and plays through the default output device with
  sounddevice (PortAudio), in a background thread. It supports play, pause, resume, next,
  previous, stop and its own volume, and lowers ("ducks") the music while the assistant is
  listening or speaking.
* Status is real: ``position_s`` is the number of samples actually handed to the audio
  device, which is what verification checks.
"""
from __future__ import annotations

import difflib
import os
import random
import re
import stat
import threading
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable

AUDIO_EXT = {".mp3", ".m4a", ".aac", ".flac", ".wav", ".ogg", ".opus", ".wma"}
MAX_FILES = 20000
SR = 48000
DUCK_GAIN = 0.2
_OFFLINE_ATTRS = 0x1000 | 0x400000 | 0x40000  # OFFLINE | RECALL_ON_DATA_ACCESS | RECALL_ON_OPEN

# Words that ask for music but are not part of a song name
_NOISE = {"play", "some", "a", "an", "the", "song", "songs", "music", "track", "tracks", "please", "me",
          "paata", "pata", "paatalu", "patalu", "song", "gaana", "gana", "gaane", "gane", "sangeet", "local",
          "my", "from", "pettu", "chey", "cheyyi", "chalao", "bajao", "lagao", "sunao", "vinipinchu",
          "పాట", "పాటలు", "సాంగ్", "సాంగ్స్", "మ్యూజిక్", "పెట్టు", "వినిపించు", "ప్లే", "చేయి", "చెయ్యి",
          "गाना", "गाने", "संगीत", "म्यूज़िक", "म्यूजिक", "चलाओ", "बजाओ", "लगाओ", "सुनाओ", "प्ले", "करो"}


def default_music_folders() -> list[Path]:
    """The Windows "Music" known folder (may be redirected to OneDrive)."""
    folders = []
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
            folders.append(Path(os.path.expandvars(winreg.QueryValueEx(k, "My Music")[0])))
    except OSError:
        pass
    home_music = Path.home() / "Music"
    if home_music not in folders:
        folders.append(home_music)
    return [f for f in folders if f.is_dir()]


@dataclass
class Track:
    path: str  # a local file, or an https URL for authorised online streaming
    title: str
    artist: str = ""
    album: str = ""
    duration_s: float | None = None
    id: str = ""  # library id (music_tracks.id); "" for tracks not in the index
    source: str = "local"  # local | download | internet_archive (stream) ...
    language: str = ""
    has_art: bool = False
    license: str = ""

    def label(self) -> str:
        return f"{self.title} – {self.artist}" if self.artist else self.title


def _norm(s: str) -> str:
    return re.sub(r"[\W_]+", " ", s.lower()).strip()


def _read_tags(path: Path) -> tuple[str, str, str, float | None]:
    import av

    try:
        with av.open(str(path), metadata_errors="ignore") as c:
            md = {k.lower(): v for k, v in (c.metadata or {}).items()}
            dur = c.duration / 1_000_000 if c.duration else None
            return md.get("title", ""), md.get("artist", ""), md.get("album", ""), dur
    except Exception:  # noqa: BLE001 - unreadable file: fall back to the file name
        return "", "", "", None


class MusicLibrary:
    def __init__(self, folders: Callable[[], list[Path]]) -> None:
        self._folders = folders
        self.tracks: list[Track] = []
        self.scanned_at = 0.0
        self.skipped_online_only = 0
        self._lock = threading.Lock()

    def scan(self) -> int:
        tracks, skipped, seen = [], 0, set()
        for root in self._folders():
            for dirpath, _dirs, files in os.walk(root):
                for f in files:
                    p = Path(dirpath) / f
                    if p.suffix.lower() not in AUDIO_EXT or str(p).lower() in seen:
                        continue
                    try:
                        st = p.stat()
                    except OSError:
                        continue
                    if getattr(st, "st_file_attributes", 0) & _OFFLINE_ATTRS or not stat.S_ISREG(st.st_mode):
                        skipped += 1  # cloud placeholder: reading it would download the file
                        continue
                    seen.add(str(p).lower())
                    title, artist, album, dur = _read_tags(p)
                    tracks.append(Track(str(p), title or p.stem, artist, album, dur))
                    if len(tracks) >= MAX_FILES:
                        break
        with self._lock:
            self.tracks, self.skipped_online_only, self.scanned_at = tracks, skipped, time.time()
        return len(tracks)

    def ensure(self, max_age_s: float = 600) -> None:
        if not self.scanned_at or time.time() - self.scanned_at > max_age_s:
            self.scan()

    def search(self, query: str, limit: int = 100) -> list[Track]:
        """Best matches for a song/artist/album/folder name; empty query = everything, shuffled."""
        self.ensure()
        with self._lock:
            tracks = list(self.tracks)
        words = [w for w in _norm(query).split() if w not in _NOISE]
        if not words:
            random.shuffle(tracks)
            return tracks[:limit]
        q = " ".join(words)
        scored = []
        for t in tracks:
            hay = _norm(f"{t.title} {t.artist} {t.album} {Path(t.path).parent.name} {Path(t.path).stem}")
            hits = sum(1 for w in words if w in hay)
            frac = hits / len(words)
            ratio = difflib.SequenceMatcher(None, q, _norm(t.title)).ratio()
            if frac >= 0.6 or ratio >= 0.75:
                scored.append((frac + 0.5 * ratio, t))
        scored.sort(key=lambda x: -x[0])
        return [t for _, t in scored[:limit]]

    def stats(self) -> dict:
        return {"tracks": len(self.tracks), "folders": [str(f) for f in self._folders()],
                "skipped_online_only": self.skipped_online_only, "scanned_at": self.scanned_at}


class LocalPlayer:
    """Single background playback thread; every public method is thread-safe.

    Besides play/pause/resume/next/previous/stop and its own volume it supports seeking,
    shuffle, repeat (off / one / all), editing the queue while playing, and ducking with a
    short gain ramp so the music fades down while the assistant listens or speaks and fades
    back to the same level afterwards.
    """

    REPEAT_MODES = ("off", "one", "all")

    def __init__(self) -> None:
        self.queue: list[Track] = []
        self.index = 0
        self.volume = 0.8
        self.ducked = False
        self.state = "stopped"  # stopped | playing | paused | error
        self.last_error = ""
        self.shuffle = False
        self.repeat = "off"
        self.on_track: Callable[[Track], None] | None = None  # called when a track starts (history)
        self.on_change: Callable[[], None] | None = None  # queue or index changed (persistence)
        self._unshuffled: list[Track] | None = None
        self._frames = 0
        self._gen = 0
        self._cmd: str | None = None
        self._jump_to: int | None = None
        self._seek_to: float | None = None
        self._paused = False
        self._gain = None  # gain applied to the last chunk (for the ducking ramp)
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None

    # -- control -------------------------------------------------------------------
    def play(self, tracks: list[Track], start: int = 0) -> None:
        self.stop(wait=True)
        with self._lock:
            self.queue, self.index, self._paused, self._cmd = list(tracks), start, False, None
            self._unshuffled = None
            if self.shuffle and len(self.queue) > 1:
                self._shuffle_after_current()
            self._gen += 1
            gen = self._gen
            self.state, self.last_error, self._frames, self._seek_to = "playing", "", 0, None
        self._changed()
        self._thread = threading.Thread(target=self._run, args=(gen,), daemon=True, name="kocherla-player")
        self._thread.start()

    def pause(self) -> None:
        with self._lock:
            if self.state == "playing":
                self._paused, self.state = True, "paused"

    def resume(self) -> None:
        with self._lock:
            if self.state == "paused":
                self._paused, self.state = False, "playing"

    def next(self) -> None:
        with self._lock:
            self._cmd, self._paused = "next", False
            if self.state == "paused":
                self.state = "playing"

    def previous(self) -> None:
        with self._lock:
            self._cmd, self._paused = "prev", False
            if self.state == "paused":
                self.state = "playing"

    def jump(self, i: int) -> None:
        """Play queue entry i now."""
        with self._lock:
            if not 0 <= i < len(self.queue):
                raise IndexError(i)
            self._jump_to, self._cmd, self._paused = i, "jump", False
            if self.state == "paused":
                self.state = "playing"

    def seek(self, seconds: float) -> None:
        with self._lock:
            if self.state not in ("playing", "paused"):
                raise RuntimeError("nothing is playing")
            dur = self.queue[self.index].duration_s if 0 <= self.index < len(self.queue) else None
            s = max(0.0, float(seconds))
            if dur:
                s = min(s, max(0.0, dur - 0.5))
            self._seek_to = s

    def stop(self, wait: bool = False) -> None:
        with self._lock:
            self._gen += 1
            self._cmd, self._paused = "stop", False
            self.state = "stopped"
        t = self._thread
        if wait and t and t.is_alive() and t is not threading.current_thread():
            t.join(timeout=3)

    def set_volume(self, v: float) -> None:
        self.volume = max(0.0, min(1.0, float(v)))

    def duck(self, on: bool) -> None:
        self.ducked = on

    def set_shuffle(self, on: bool) -> None:
        with self._lock:
            if on == self.shuffle:
                return
            self.shuffle = on
            if on:
                self._shuffle_after_current()
            elif self._unshuffled is not None:
                cur = self.queue[self.index] if 0 <= self.index < len(self.queue) else None
                self.queue, self._unshuffled = self._unshuffled, None
                self.index = next((i for i, t in enumerate(self.queue) if t is cur), 0)
        self._changed()

    def set_repeat(self, mode: str) -> None:
        if mode not in self.REPEAT_MODES:
            raise ValueError(mode)
        self.repeat = mode

    def _shuffle_after_current(self) -> None:
        """Shuffle what is still to come; the current track keeps playing (lock held)."""
        self._unshuffled = list(self.queue)
        rest = self.queue[self.index + 1:]
        random.shuffle(rest)
        self.queue = self.queue[:self.index + 1] + rest

    # -- queue editing ---------------------------------------------------------------
    def enqueue(self, tracks: list[Track], play_next: bool = False) -> None:
        with self._lock:
            at = self.index + 1 if play_next and self.queue else len(self.queue)
            self.queue[at:at] = list(tracks)
            if self._unshuffled is not None:
                self._unshuffled.extend(tracks)
        self._changed()

    def remove(self, i: int) -> None:
        with self._lock:
            if not 0 <= i < len(self.queue):
                raise IndexError(i)
            if i == self.index and self.state in ("playing", "paused"):
                raise ValueError("the track that is playing cannot be removed; skip it first")
            t = self.queue.pop(i)
            if self._unshuffled is not None and t in self._unshuffled:
                self._unshuffled.remove(t)
            if i < self.index:
                self.index -= 1
        self._changed()

    def move(self, i: int, j: int) -> None:
        with self._lock:
            n = len(self.queue)
            if not (0 <= i < n and 0 <= j < n):
                raise IndexError((i, j))
            cur = self.queue[self.index] if 0 <= self.index < n else None
            t = self.queue.pop(i)
            self.queue.insert(j, t)
            if cur is not None:
                self.index = next(k for k, x in enumerate(self.queue) if x is cur)
        self._changed()

    def clear_upcoming(self) -> None:
        with self._lock:
            self.queue = self.queue[:self.index + 1] if self.state in ("playing", "paused") else []
            if self.state not in ("playing", "paused"):
                self.index = 0
            self._unshuffled = None
        self._changed()

    def load_queue(self, tracks: list[Track], index: int) -> None:
        """Restore a saved queue without playing it."""
        with self._lock:
            if self.state in ("playing", "paused"):
                return
            self.queue, self.index = list(tracks), max(0, min(index, len(tracks) - 1)) if tracks else 0

    def _changed(self) -> None:
        if self.on_change:
            try:
                self.on_change()
            except Exception:  # noqa: BLE001 - persistence must never stop playback
                pass

    # -- status --------------------------------------------------------------------
    @property
    def position_s(self) -> float:
        return self._frames / SR

    @property
    def current(self) -> Track | None:
        with self._lock:
            return self.queue[self.index] if 0 <= self.index < len(self.queue) else None

    @property
    def active(self) -> bool:
        return self.state in ("playing", "paused")

    def status(self) -> dict:
        cur = self.current
        return {"state": self.state, "track": asdict(cur) if cur else None, "index": self.index,
                "queue_length": len(self.queue), "position_s": round(self.position_s, 2),
                "volume": round(self.volume, 2), "ducked": self.ducked, "error": self.last_error,
                "shuffle": self.shuffle, "repeat": self.repeat}

    # -- playback thread -----------------------------------------------------------
    def _take_cmd(self) -> str | None:
        with self._lock:
            c, self._cmd = self._cmd, None
            return c

    def _next_index(self, result: str) -> int | None:
        """Where the queue goes after a track (lock held); None = stop."""
        n = len(self.queue)
        if result == "jump" and self._jump_to is not None:
            i, self._jump_to = self._jump_to, None
            return i
        if result == "prev":
            return max(0, self.index - 1)
        if result == "ended" and self.repeat == "one":
            return self.index
        i = self.index + 1
        if i >= n:
            return 0 if self.repeat == "all" and n else None
        return i

    def _run(self, gen: int) -> None:
        try:
            import sounddevice as sd

            with sd.OutputStream(samplerate=SR, channels=2, dtype="float32", latency="high") as stream:
                while gen == self._gen:
                    with self._lock:
                        if not 0 <= self.index < len(self.queue):
                            break
                        track = self.queue[self.index]
                    self._frames = 0
                    if self.on_track:
                        try:
                            self.on_track(track)
                        except Exception:  # noqa: BLE001 - history must never stop playback
                            pass
                    result = self._play_track(track, stream, gen)
                    if result == "stop" or gen != self._gen:
                        break
                    with self._lock:
                        nxt = self._next_index(result)
                        if nxt is None:
                            self.index = len(self.queue)  # past the end: the loop ends
                        else:
                            self.index = nxt
                    self._changed()
        except Exception as e:  # noqa: BLE001 - no audio device, driver error
            with self._lock:
                if gen == self._gen:
                    self.state, self.last_error = "error", f"{type(e).__name__}: {e}"
            return
        with self._lock:
            if gen == self._gen:
                self.state = "stopped"
                if self.index >= len(self.queue):
                    self.index = max(0, len(self.queue) - 1)

    def _play_track(self, track: Track, stream, gen: int) -> str:
        import av
        import numpy as np

        try:
            container = av.open(track.path)  # local files only: online audio is fetched by the guarded downloader
        except Exception as e:  # noqa: BLE001
            self.last_error = f"cannot open {Path(track.path).name}: {type(e).__name__}"
            return "next"
        with container:
            audio = next((s for s in container.streams if s.type == "audio"), None)
            if audio is None:
                self.last_error = f"{Path(track.path).name} has no audio"
                return "next"
            while True:
                rs = av.AudioResampler(format="flt", layout="stereo", rate=SR)
                try:
                    r = self._decode(container, audio, rs, stream, gen, np)
                except Exception as e:  # noqa: BLE001 - corrupt file: skip it
                    self.last_error = f"error in {Path(track.path).name}: {type(e).__name__}"
                    return "next"
                if r != "seek":
                    return r
                with self._lock:
                    target, self._seek_to = self._seek_to or 0.0, None
                try:
                    container.seek(int(target * 1_000_000), backward=True, any_frame=False)
                except Exception as e:  # noqa: BLE001 - not seekable (some streams)
                    self.last_error = f"cannot seek: {type(e).__name__}"
                self._frames = int(target * SR)

    def _decode(self, container, audio, rs, stream, gen: int, np) -> str:
        for packet in container.demux(audio):
            for frame in packet.decode():
                for out in rs.resample(frame):
                    r = self._write(out.to_ndarray().reshape(-1, 2), stream, gen, np)
                    if r:
                        return r
        for out in rs.resample(None):
            r = self._write(out.to_ndarray().reshape(-1, 2), stream, gen, np)
            if r:
                return r
        return "ended"

    def _write(self, pcm, stream, gen: int, np) -> str | None:
        while True:
            if gen != self._gen:
                return "stop"
            if self._seek_to is not None:
                return "seek"
            cmd = self._take_cmd()
            if cmd in ("next", "prev", "stop", "jump"):
                return cmd
            if not self._paused:
                break
            if stream.active:
                stream.abort()  # stop at once; stop() would first play out the buffer
            time.sleep(0.05)
        if not stream.active:
            stream.start()
        stream.write(np.ascontiguousarray(pcm * self._gain_ramp(len(pcm), np), dtype=np.float32))
        self._frames += len(pcm)
        return None

    def _gain_ramp(self, n: int, np):
        """Per-sample gain: moves from the last chunk's gain to the target within ~150 ms."""
        target = self.volume * (DUCK_GAIN if self.ducked else 1.0)
        start = target if self._gain is None else self._gain
        if abs(target - start) < 1e-4:
            self._gain = target
            return np.float32(target)
        step = 1.0 / (0.15 * SR)  # full scale in 150 ms: a 0.8 -> 0.16 duck takes about 100 ms
        end = start + max(-step * n, min(step * n, target - start))
        self._gain = end
        return np.linspace(start, end, n, dtype=np.float32)[:, None]


# -- verified actions --------------------------------------------------------------------------
def _wait(pred, timeout: float) -> bool:
    end = time.monotonic() + timeout
    while not pred():
        if time.monotonic() > end:
            return False
        time.sleep(0.05)
    return True


class MediaActions:
    def __init__(self, library: MusicLibrary, player: LocalPlayer) -> None:
        self.library = library
        self.player = player

    def play(self, query: str = "", shuffle: bool = False) -> dict:
        tracks = self.library.search(query)
        if not tracks:
            stats = self.library.stats()
            from ..tools.registry import ToolError

            if stats["tracks"] == 0:
                raise ToolError("No music files were found in your music folders.", "music_empty")
            raise ToolError(f"No songs matched '{query}'.", "music_no_match")
        if shuffle:
            random.shuffle(tracks)
        self.player.play(tracks)
        ok = _wait(lambda: self.player.position_s > 0.05 or self.player.state == "error", 4) \
            and self.player.state == "playing"
        cur = self.player.current
        return {"track": cur.label() if cur else "", "queue_length": len(tracks), "verified": ok,
                "verification": f"audio is playing ({self.player.position_s:.1f} s so far)" if ok
                else (self.player.last_error or "no audio reached the output device")}

    def control(self, action: str) -> dict:
        p = self.player
        if not p.active:
            from ..tools.registry import ToolError

            raise ToolError("Nothing is playing in KOCHERLA.", "music_idle")
        if action == "pause":
            p.pause()
            time.sleep(0.4)
            a = p.position_s
            time.sleep(0.4)
            ok = p.state == "paused" and p.position_s == a
            note = "playback position stopped moving" if ok else "playback did not stop"
        elif action == "resume":
            a = p.position_s
            p.resume()
            ok = _wait(lambda: p.position_s > a, 3) and p.state == "playing"
            note = "playback position is moving again" if ok else "playback did not restart"
        elif action in ("next", "previous"):
            i0, pos0 = p.index, p.position_s
            (p.next if action == "next" else p.previous)()
            changed = _wait(lambda: p.index != i0 or p.position_s < pos0 or not p.active, 3)
            if not 0 <= p.index < len(p.queue) or not p.active:
                _wait(lambda: not p.active, 2)
                return {"action": action, "track": "", "verified": not p.active,
                        "verification": "end of the queue; playback stopped" if not p.active
                        else "the player did not stop at the end of the queue"}
            ok = changed and _wait(lambda: p.position_s > 0.05, 3) and p.state == "playing"
            note = f"track {p.index + 1} of {len(p.queue)} is playing" if ok else "the track did not change"
        elif action == "stop":
            p.stop(wait=True)
            ok, note = p.state == "stopped", "playback stopped"
        else:
            raise ValueError(action)
        cur = p.current
        return {"action": action, "track": cur.label() if cur and p.active else "", "verified": ok,
                "verification": note}

    def status(self) -> dict:
        return {**self.player.status(), "library": self.library.stats()}

# Music Hub

The Music Hub is KOCHERLA's offline-first music engine. It plays the songs already on your
computer, and, only if you turn it on, finds free and legally downloadable music online.

* **Offline first.** Your own library is always searched first. It works with the internet off.
* **Online is opt-in.** "Online music" and "Downloads" are both **off** by default
  (Music → Settings).
* **No DRM bypass.** KOCHERLA never downloads from YouTube or Spotify, never records a stream,
  and never uses an unofficial source. It downloads only files whose licence allows it
  (Creative Commons or public domain, from the Internet Archive).
* **No false success.** "Playing …" is said only after the player has actually written audio to
  the sound card.

## How a "play" request is answered

```
"play Anirudh songs"
   │
   ├─ 1. Local library (offline)  ── match ──► play, verified by audio position
   │        │ no match
   │        ▼
   ├─ 2. Online music on? ── no ──► "Not in your music. Play it on YouTube?" (yes / no)
   │        │ yes
   │        ▼
   ├─ 3. Internet Archive (CC / public domain only), match score ≥ 0.6
   │        ├─ Downloads on  ──► download → check → index → play from the library
   │        └─ Downloads off ──► fetch to a small cache (not added to the library) → play
   │        │ nothing suitable
   │        ▼
   └─ 4. No legal copy ──► asks: "… there's no free, legal copy to download. Play it on YouTube?"
            yes ──► YouTube in the browser (the video is searched for and played on the page)
            no  ──► nothing is opened.  "play … on Spotify" opens Spotify instead.
```

Spotify is opened in the browser on request ("play X on Spotify"). It is never used to fetch audio.

**Popular film songs** (for example "Radhimaa") are owned by their music labels. No source that
KOCHERLA may use offers them as free downloads, so they end at step 4. Sites such as YouTube
rippers or unofficial MP3 sites (Naa Songs and similar) are not used: they don't hold the labels'
licences. Songs you buy as MP3s and save in your Music folder are indexed and played like any other.

The question in step 4 is an ordinary yes/no confirmation (`OfferInstead` in
[backend/tools/registry.py](../backend/tools/registry.py)), spoken in the user's language. With
YouTube links turned off, KOCHERLA only says the song is not in your music.

## Parts

| Module | What it does |
|---|---|
| [backend/music/library.py](../backend/music/library.py) | `MusicIndex`: the SQLite library: tracks, full-text search (FTS5, trigram), fuzzy ranking, duplicates, favourites, history, playlists |
| [backend/music/text.py](../backend/music/text.py) | Text matching for Telugu, Hindi and romanised names (`to_latin`, `loose`), and language detection from tags, folders and script |
| [backend/music/providers.py](../backend/music/providers.py) | Provider adapters: Internet Archive (search + download), YouTube (open only), Spotify (open only), licence checks, URL host checks |
| [backend/music/downloads.py](../backend/music/downloads.py) | `Downloader`: licensed downloads with size limits, redirect checks, safe filenames, an FFmpeg integrity check and cancel |
| [backend/music/hub.py](../backend/music/hub.py) | `MusicHub`: ties library, player, providers and settings together; queue persistence; folder monitor |
| [backend/music/intents.py](../backend/music/intents.py) | Music voice commands in English, Telugu and Hindi (script and romanised) |
| [backend/music/mediakeys.py](../backend/music/mediakeys.py) | Keyboard media keys (play/pause, next, previous, stop) while KOCHERLA is playing |
| [backend/actions/media.py](../backend/actions/media.py) | `LocalPlayer`: the playback engine (PyAV decode → sounddevice output) |
| [backend/api/music.py](../backend/api/music.py) | REST API under `/api/music` and the `/ws/music` WebSocket |
| [apps/desktop/src/pages/Music.tsx](../apps/desktop/src/pages/Music.tsx) | The Music page |

## Local library

* **Folders:** the Windows Music folder, the folders approved in Tools & Permissions
  (`music_folders`), and the download folder. Nothing outside these folders is read.
* **Formats:** MP3, WAV, FLAC, AAC, M4A, OGG, Opus and WMA (anything FFmpeg can decode).
* **Metadata:** title, artist, album, genre, year, track number, duration and artwork are read
  from the file tags with PyAV. Artwork is the embedded picture, or `cover.jpg` / `folder.jpg`
  in the same folder. Files without tags get a title from the filename.
* **Language:** from the language tag, the genre ("Telugu", "Tollywood", "Bollywood"…), the folder
  name, or the script of the title. "Play Telugu songs" uses it.
* **Incremental indexing:** a rescan only reads files whose size or modified time changed.
  Deleted files are marked missing, not forgotten (favourites and history stay). OneDrive
  "online-only" placeholders are skipped, so a scan never starts a OneDrive download.
* **Folder monitoring:** the folders are rescanned every 2 minutes in the background
  (Music → Settings → "Watch the folders for new songs"). The first scan runs when the backend starts.
* **Duplicates:** files with the same title, artist and duration (to within about 2 seconds) are grouped.
  The first copy (local before downloaded, then oldest) is kept in search results; the others
  are listed under Library → Duplicates. Nothing is deleted.
* **Search:** full-text search with SQLite FTS5 (trigram tokenizer) plus fuzzy ranking, so
  "anirud", "అనిరుధ్" and "Anirudh Ravichander" find the same songs. Filters: artist, album or
  movie, genre, language and favourites.
* **Favourites, play counts, history and recently played** are stored in the local database.
* **Playlists** are stored in the database and keep their order. Names are unique, ignoring case.

## Playback engine

**Decision:** keep the existing PyAV (FFmpeg) + sounddevice player rather than switch to VLC or
MPV.

| | PyAV + sounddevice (chosen) | python-vlc | python-mpv |
|---|---|---|---|
| Extra install | none, already a dependency | VLC must be installed separately (LGPL-2.1) | `libmpv` DLL must be shipped (GPL/LGPL) |
| Verify that audio is really playing | yes: counts the samples written to the device | indirect (player state) | indirect (property) |
| Ducking and separate music volume | yes, in the sample loop | yes | yes |
| Already tested on this machine | yes | no | no |

VLC or MPV could be added later as an optional backend for formats FFmpeg can't decode, but
none have been needed so far.

**Features:** play, pause, resume, stop, next, previous, seek, progress, a separate music volume
(independent of the Windows volume), shuffle, repeat (off / all / one), a queue that you can
reorder, playback in the background while you use other pages, and media keys.
The queue, volume, shuffle and repeat are saved and restored when KOCHERLA restarts. The
restored queue is not started by itself.

**Verification:** after starting a song the hub waits up to 4 seconds for the player's audio
position to move. If it doesn't, KOCHERLA says the song could not be played. A corrupt file is
skipped and the error is shown.

**Ducking and the microphone:**
* While you speak to KOCHERLA and while it answers, the music fades to 20% and back.
* While music plays, KOCHERLA's own speech is not interrupted by the microphone hearing music
  ("barge-in" is off during music).
* With the wake word on, KOCHERLA does not keep listening after answering while music plays, so
  song lyrics are not taken as commands. Say the wake word again.
* With push-to-talk, the microphone is only on while you hold the key.

**Media keys:** Play/Pause, Next, Previous and Stop on the keyboard control KOCHERLA's player
only while it has music loaded. When KOCHERLA stops, the keys go back to Windows (and to
Spotify, YouTube, etc.). Turn this off in Music → Settings.

## Providers

| Provider | What KOCHERLA does | Downloads |
|---|---|---|
| Local library | search, play | n/a |
| Internet Archive (archive.org) | searches the audio collection over its public API (no key, no account), keeps only items with a Creative Commons or public-domain licence | yes, if Downloads is on and the licence allows it |
| YouTube | searches on the YouTube page in your browser and plays the video there (Firefox: opens the search results) | never |
| Spotify | opens the Spotify search page in your browser or app | never |

Every downloaded file keeps its source, page link, licence and licence link, in the library and
in a small `<song>.kocherla.json` file next to it. The licence is shown on the track in the
Music page. When you share a CC-BY song you must credit the artist; KOCHERLA shows who to credit.

New providers implement `search(query) -> list[Candidate]` and, if they may download,
return candidates with a direct file URL and a licence that `licence_allows_download` accepts.

## Downloads: safety checks

1. Downloads come only from an earlier search result (a URL can't be sent in directly).
2. The licence must be Creative Commons or public domain.
3. HTTPS only, port 443, no user name or password in the URL, host `archive.org` or a subdomain.
   Each redirect is checked again.
4. Size limit: 100 MB by default (`music_max_download_mb`), checked from the header and again
   while downloading.
5. The file is written to `<name>.part` and checked with FFmpeg (it must decode as audio)
   before it is renamed. A failed check deletes it.
6. Filenames are cleaned (no `..`, slashes, reserved Windows names or control characters), and
   the final path must be inside the download folder.
7. Each download, refusal and failure is written to the local audit log.
8. Without "Downloads", streamed songs go to `data\cache\music` (the last 5 are kept) and are not
   added to your library.

The download folder defaults to `Music\KOCHERLA Downloads`. It can be changed in Music → Settings;
it must be an absolute path, not a whole drive, and its parent folder must exist.

## Voice commands

Each works in English, Telugu and Hindi, in the script or romanised. Examples:

| You say | Action |
|---|---|
| "play Telugu songs" / "Telugu paatalu pettu" / "तेलुगु गाने चलाओ" | play local songs in that language |
| "play Anirudh songs" / "play Radhimaa" | search the library, then online (if on); with no legal copy, asks "play it on YouTube?" |
| "Naa favourite song play chey" / "play my favourites" | play your favourites |
| "play my offline music" | play the library only, never online |
| "Next song pettu" / "previous song" | next / previous |
| "Music pause chey" / "music resume" / "stop" | pause / resume / stop |
| "music volume 40" / "music volume konchem penchu" | music volume only |
| "Volume konchem tagginchu" | Windows volume (unchanged behaviour) |
| "shuffle on" / "repeat this song" / "repeat off" | shuffle, repeat |
| "I like this song" / "add to favourites" (while playing) | favourite the current song |
| "Create a gym playlist" / "add this to gym playlist" / "play gym playlist" | playlists |
| "play Naatu Naatu next" / "add Naatu Naatu to the queue" | queue |
| "Download this song if available" / "download Moonlight Sonata" | licensed download (Downloads must be on) |

## Music page

Open **Music** in the sidebar. It has:
* **Now playing:** artwork, title, artist, source and licence, a seek bar, play/pause, next,
  previous, stop, shuffle, repeat, favourite and a music volume slider. It updates live over a
  WebSocket and falls back to polling.
* **Library:** search, filters (artist, album or movie, genre, language, favourites), play, add
  to the queue or a playlist, favourite, a Duplicates view and a Rescan button.
* **Playlists:** create, rename, delete, remove songs, play.
* **Recently played.** (Play counts are stored, but there is no Most played view yet.)
* **Queue:** reorder, jump to, remove, clear.
* **Online & downloads:** search the Internet Archive, see each result's licence, stream or
  download (when the licence allows it), open YouTube results in the browser, and follow and
  cancel downloads. It is disabled until Online music is on.
* **Settings:** Online music, Downloads, the download folder, the size limit, watch folders and
  media keys. Each change is written to the audit log.

## API

All routes are on `127.0.0.1:8765` and use the same local protection as the rest of the API
(allowed origin or the local token). See [api.md](api.md#music-hub).

## Privacy

* The library, history, favourites, playlists and queue stay in the local SQLite database.
* No telemetry. The only network requests are the ones listed under Providers, and only when
  Online music is on (or when you ask for YouTube / Spotify, which open in your browser).
* Searches sent to the Internet Archive contain only the song words, nothing about you.
* **Erase all** (Personal Memory) clears music history, playlists, favourites and play counts and
  the saved queue. It does not delete your music files. **Export** includes playlists,
  favourites and history.

## Installation

Nothing new to install. The Music Hub uses packages KOCHERLA already depends on: `av` (PyAV,
with FFmpeg built in), `sounddevice`, `httpx` and SQLite with FTS5 (part of Python 3.11+ on
Windows). Mutagen was not used for tags because it is GPL-2.0; PyAV reads the same tags.

## Tests

| Suite | Result (2026-12-28) |
|---|---|
| `pytest tests/unit` (whole unit suite, includes 104 Music Hub tests) | 574 passed (470 before the Music Hub) |
| `pytest tests/integration/test_music_hub_real.py -m "device or online"`: real speakers, network blocked; then a real Internet Archive search and CC download | 2 passed |
| Existing real-audio player test (`test_local_player_real_audio`) | passed |
| `npm test` in `apps/desktop` (Music page helpers) | 7 passed |
| `npx tsc -b`, `npm run build`, `npm run lint` | clean (no Music warnings) |

The unit tests use real audio files written with PyAV and a fake sound card. Online tests in
the unit suite use a mock HTTP transport and say so; only the integration test talks to the
real Internet Archive.

## Limitations

* **Spotify playback control** (Spotify Web API) is not built: it needs your own Spotify login
  (OAuth) and Spotify Premium. Today KOCHERLA opens Spotify search, and media keys reach Spotify
  when KOCHERLA is not playing.
* **YouTube** is only opened in the browser, after you say yes. The player bar and the media keys of KOCHERLA don't control it; spoken
  commands do ("pause the video", see [actions.md](actions.md#youtube)).
* The Internet Archive has mostly older, classical, folk and independent music. Most film songs
  are not there legally, so "play Naatu Naatu" online usually ends on YouTube.
* No gapless playback or crossfade. No equaliser.
* Folder monitoring polls every 2 minutes rather than using file-system events.
* Duplicate detection uses title, artist and duration, not an acoustic fingerprint.
* Playlists can't be reordered yet (the queue can).
* Not yet tried on the user's own music collection (the Music folder on this machine is empty)
  or with real spoken commands over the microphone; those are tested with typed text and
  synthetic songs.
* The Windows media overlay (SMTC) does not show KOCHERLA's song.

## Future work

* Spotify Web API control with the user's own login.
* Optional VLC / MPV backend.
* Watching folders with file-system events.
* More licensed catalogues (e.g. Jamendo, Free Music Archive) behind the same provider interface.
* Windows media overlay (SMTC) integration; gapless playback and crossfade.
* Lyrics from local `.lrc` files.

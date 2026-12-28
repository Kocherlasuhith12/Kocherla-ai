"""KOCHERLA Music Hub: indexed local library, providers, authorised downloads, playback.

backend/music/text.py       transliteration and loose spelling keys for matching song names
backend/music/library.py    SQLite + FTS5 library index, favourites, history, playlists
backend/music/providers.py  provider adapters (Internet Archive, YouTube, Spotify) and licence checks
backend/music/downloads.py  guarded downloads (allowed hosts, size limit, safe names, verification)
backend/music/hub.py        local-first play flow, queue persistence, folder monitoring
backend/music/mediakeys.py  keyboard media keys while KOCHERLA's player is active (Windows)

Playback itself is backend/actions/media.py (PyAV decoding + sounddevice output). See docs/music-hub.md.
"""

"""Music Hub API: /api/music/* (REST) and /ws/music (live status and download progress).

Playback actions go through the action engine (``tools.request``), so they are validated,
verified and written to the local audit log like voice commands. Library reads are direct.
All endpoints sit behind the same localhost guard and token as the rest of the API.
"""
from __future__ import annotations

import asyncio
import json
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import Response
from pydantic import BaseModel, Field

from ..music.library import public, read_art
from ..tools.registry import ToolError

router = APIRouter(prefix="/api/music")
ws_router = APIRouter()


def hub(request: Request):
    h = request.app.state.services.music
    if h is None:
        raise HTTPException(503, "the music library is not available")
    return h


def tool(request: Request, name: str, args: dict) -> dict:
    return request.app.state.services.tools.request(name, args, "ui")


def _err(e: Exception) -> HTTPException:
    return HTTPException(400, str(e))


# -- status, library ------------------------------------------------------------------------------
@router.get("/status")
async def status(request: Request):
    return hub(request).status()


@router.get("/library")
async def library(request: Request, q: str = "", artist: str = "", album: str = "", genre: str = "",
                  language: str = "", favourites: bool = False, limit: int = 200, offset: int = 0):
    h = hub(request)
    limit = max(1, min(limit, 1000))
    items = await asyncio.to_thread(h.index.browse, q[:200], artist, album, genre, language, favourites, limit,
                                    max(0, offset))
    return {"items": items, "stats": h.index.stats()}


@router.get("/facets")
async def facets(request: Request):
    return hub(request).index.facets()


@router.get("/duplicates")
async def duplicates(request: Request):
    return hub(request).index.duplicates()


@router.get("/recent")
async def recent(request: Request, limit: int = 30):
    return hub(request).index.recent(max(1, min(limit, 200)))


@router.post("/scan")
async def scan(request: Request):
    h = hub(request)
    n = await asyncio.to_thread(h.index.scan)
    request.app.state.services.store.audit("music_rescan", {}, "ok", f"{n} tracks", True, "ui")
    return {"tracks": n, **h.index.stats()}


@router.get("/tracks/{tid}")
async def track(request: Request, tid: str):
    r = hub(request).index.get(tid)
    if not r:
        raise HTTPException(404, "no such track")
    return public(r)


@router.get("/art/{tid}")
async def art(request: Request, tid: str):
    r = hub(request).index.get(tid)
    if not r or r["missing"]:
        raise HTTPException(404, "no such track")
    got = await asyncio.to_thread(read_art, r["path"])
    if not got:
        raise HTTPException(404, "no cover art")
    data, mime = got
    return Response(data, media_type=mime, headers={"Cache-Control": "private, max-age=3600"})


class Favourite(BaseModel):
    on: bool = True


@router.post("/tracks/{tid}/favourite")
async def favourite(request: Request, tid: str, body: Favourite):
    h = hub(request)
    if not h.index.set_favourite(tid, body.on):
        raise HTTPException(404, "no such track")
    return {"id": tid, "favourite": body.on}


# -- playback ------------------------------------------------------------------------------------
class Play(BaseModel):
    track_ids: list[str] | None = Field(default=None, max_length=5000)
    start: int = 0
    shuffle: bool = False
    query: str | None = None
    playlist: str | None = None
    favourites: bool = False
    language: str | None = None


@router.post("/play")
async def play(request: Request, body: Play):
    if body.track_ids:
        return await asyncio.to_thread(tool, request, "music_play_tracks",
                                       {"track_ids": body.track_ids, "start": body.start, "shuffle": body.shuffle})
    args = {"query": body.query or "", "shuffle": body.shuffle, "favourites": body.favourites,
            "playlist": body.playlist or "", "language": body.language or ""}
    return await asyncio.to_thread(tool, request, "media_play", args)


class Control(BaseModel):
    action: str


@router.post("/control")
async def control(request: Request, body: Control):
    if body.action == "play_queue":
        h = hub(request)
        try:
            return {"status": "ok", "result": await asyncio.to_thread(h.play_saved_queue)}
        except ToolError as e:
            return {"status": "error", "error": str(e), "code": e.code}
    return await asyncio.to_thread(tool, request, "media_control", {"action": body.action})


class Seek(BaseModel):
    position_s: float = Field(ge=0, le=36000)


@router.post("/seek")
async def seek(request: Request, body: Seek):
    return await asyncio.to_thread(tool, request, "music_seek", {"position_s": body.position_s})


class Volume(BaseModel):
    level: int = Field(ge=0, le=100)


@router.post("/volume")
async def volume(request: Request, body: Volume):
    return await asyncio.to_thread(tool, request, "music_volume", {"level": body.level})


class Mode(BaseModel):
    shuffle: bool | None = None
    repeat: str | None = None


@router.post("/mode")
async def mode(request: Request, body: Mode):
    args = {k: v for k, v in (("shuffle", body.shuffle), ("repeat", body.repeat)) if v is not None}
    return await asyncio.to_thread(tool, request, "music_mode", args)


# -- queue -------------------------------------------------------------------------------------
@router.get("/queue")
async def queue(request: Request):
    return hub(request).queue()


class QueueAdd(BaseModel):
    track_ids: list[str] = Field(max_length=1000)
    play_next: bool = False


@router.post("/queue")
async def queue_add(request: Request, body: QueueAdd):
    h = hub(request)
    tracks = h.index.tracks_by_ids(body.track_ids)
    if not tracks:
        raise HTTPException(404, "no such tracks")
    h.player.enqueue(tracks, play_next=body.play_next)
    return h.queue()


class QueueMove(BaseModel):
    from_pos: int
    to_pos: int


@router.post("/queue/move")
async def queue_move(request: Request, body: QueueMove):
    h = hub(request)
    try:
        h.player.move(body.from_pos, body.to_pos)
    except IndexError:
        raise HTTPException(400, "no such queue position") from None
    return h.queue()


@router.post("/queue/jump/{pos}")
async def queue_jump(request: Request, pos: int):
    h = hub(request)
    if not h.player.active:
        with h.player._lock:
            q = list(h.player.queue)
        if not 0 <= pos < len(q):
            raise HTTPException(400, "no such queue position")
        return await asyncio.to_thread(lambda: {"status": "ok", "result": h._verify_start(q, pos)})
    try:
        h.player.jump(pos)
    except IndexError:
        raise HTTPException(400, "no such queue position") from None
    return h.queue()


@router.delete("/queue/{pos}")
async def queue_remove(request: Request, pos: int):
    h = hub(request)
    try:
        h.player.remove(pos)
    except IndexError:
        raise HTTPException(400, "no such queue position") from None
    except ValueError as e:
        raise _err(e) from None
    return h.queue()


@router.post("/queue/clear")
async def queue_clear(request: Request):
    h = hub(request)
    h.player.clear_upcoming()
    return h.queue()


# -- playlists ---------------------------------------------------------------------------------
class PlaylistBody(BaseModel):
    name: str = Field(min_length=1, max_length=80)


@router.get("/playlists")
async def playlists(request: Request):
    return hub(request).index.playlists()


@router.post("/playlists")
async def playlist_create(request: Request, body: PlaylistBody):
    try:
        p = hub(request).index.create_playlist(body.name)
    except ValueError as e:
        raise _err(e) from None
    request.app.state.services.store.audit("playlist_create", {"name": body.name}, "ok", p["id"], True, "ui")
    return p


@router.get("/playlists/{pid}")
async def playlist(request: Request, pid: str):
    h = hub(request)
    p = next((x for x in h.index.playlists() if x["id"] == pid), None)
    if not p:
        raise HTTPException(404, "no such playlist")
    return {**p, "items": h.index.playlist_items(pid)}


@router.patch("/playlists/{pid}")
async def playlist_rename(request: Request, pid: str, body: PlaylistBody):
    try:
        if not hub(request).index.rename_playlist(pid, body.name):
            raise HTTPException(404, "no such playlist")
    except ValueError as e:
        raise _err(e) from None
    return {"id": pid, "name": body.name.strip()}


@router.delete("/playlists/{pid}")
async def playlist_delete(request: Request, pid: str):
    ok = hub(request).index.delete_playlist(pid)
    if ok:
        request.app.state.services.store.audit("playlist_delete", {"id": pid}, "ok", "deleted", True, "ui")
    return {"deleted": ok}


class PlaylistAdd(BaseModel):
    track_ids: list[str] = Field(max_length=1000)


@router.post("/playlists/{pid}/tracks")
async def playlist_add(request: Request, pid: str, body: PlaylistAdd):
    h = hub(request)
    if not any(x["id"] == pid for x in h.index.playlists()):
        raise HTTPException(404, "no such playlist")
    return {"added": h.index.add_to_playlist(pid, body.track_ids)}


@router.delete("/playlists/{pid}/tracks/{pos}")
async def playlist_remove(request: Request, pid: str, pos: int):
    return {"removed": hub(request).index.remove_from_playlist(pid, pos)}


# -- settings -----------------------------------------------------------------------------------
class MusicSettings(BaseModel):
    online_enabled: bool | None = None
    downloads_enabled: bool | None = None
    download_folder: str | None = None  # "" = the default (Music\\KOCHERLA Downloads)
    max_download_mb: int | None = Field(default=None, ge=1, le=500)
    monitor_enabled: bool | None = None
    media_keys_enabled: bool | None = None


@router.get("/settings")
async def settings(request: Request):
    s = request.app.state.services
    out = hub(request).settings()
    keys = getattr(request.app.state, "media_keys", None)
    out["media_keys"] = keys.status() if keys else {"supported": False, "running": False}
    from ..services import music_folders

    out["music_folders"] = [str(p) for p in music_folders(s.store)]
    return out


@router.put("/settings")
async def save_settings(request: Request, body: MusicSettings):
    s = request.app.state.services
    store = s.store
    if body.download_folder is not None:
        if body.download_folder.strip():
            p = Path(body.download_folder).expanduser()
            if not p.is_absolute():
                raise HTTPException(400, "give the full path of the folder")
            p = p.resolve()
            if p == Path(p.anchor).resolve():
                raise HTTPException(400, "an entire drive cannot be the download folder")
            if p.exists() and not p.is_dir():
                raise HTTPException(400, "that path is a file, not a folder")
            if not p.parent.is_dir():
                raise HTTPException(400, "the folder's parent does not exist")
            store.set_setting("music_download_folder", str(p))
        else:
            store.set_setting("music_download_folder", "")
    for key, val in (("music_online_enabled", body.online_enabled), ("music_downloads_enabled", body.downloads_enabled),
                     ("music_max_download_mb", body.max_download_mb), ("music_monitor", body.monitor_enabled),
                     ("music_media_keys", body.media_keys_enabled)):
        if val is not None:
            store.set_setting(key, val)
            store.audit("music_settings", {key: val}, "setting", f"{key}={val}", True, "ui")
    return await settings(request)


# -- online search and downloads --------------------------------------------------------------------
@router.get("/online/search")
async def online_search(request: Request, q: str):
    if not q.strip():
        raise HTTPException(400, "what should I search for?")
    try:
        return await asyncio.to_thread(hub(request).online_search, q.strip()[:120])
    except ToolError as e:
        raise HTTPException(409 if e.code == "music_online_off" else 400, str(e)) from None


class DownloadBody(BaseModel):
    provider: str = Field(max_length=40)
    item_id: str = Field(max_length=120)


@router.post("/downloads")
async def download(request: Request, body: DownloadBody):
    try:
        return hub(request).download(body.provider, body.item_id)
    except ToolError as e:
        raise HTTPException(409 if e.code in ("music_downloads_off",) else 400, str(e)) from None


@router.get("/downloads")
async def downloads(request: Request):
    return hub(request).downloader.list()


@router.delete("/downloads/{jid}")
async def download_cancel(request: Request, jid: str):
    return {"cancelled": hub(request).downloader.cancel(jid)}


@router.get("/providers")
async def providers(request: Request):
    return hub(request).settings()["providers"]


# -- live updates --------------------------------------------------------------------------------------
@ws_router.websocket("/ws/music")
async def music_ws(ws: WebSocket):
    """Pushes {"type": "status", ...} when playback changes and {"type": "downloads", ...} while
    downloads run. Read-only: controls go through the REST endpoints."""
    await ws.accept()
    h = ws.app.state.services.music
    last_status = last_dl = None
    try:
        while True:
            st = json.dumps(h.status(), sort_keys=True, default=str)
            if st != last_status:
                await ws.send_text('{"type": "status", "data": ' + st + "}")
                last_status = st
            dl = json.dumps(h.downloader.list(), default=str)
            if dl != last_dl:
                await ws.send_text('{"type": "downloads", "data": ' + dl + "}")
                last_dl = dl
            try:
                await asyncio.wait_for(ws.receive_text(), timeout=0.5)  # pings, or a closed socket
            except asyncio.TimeoutError:
                pass
    except (WebSocketDisconnect, RuntimeError):
        return

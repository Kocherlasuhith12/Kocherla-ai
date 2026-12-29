"""Connecting the user's Spotify account (backend/actions/spotify.py).

/api/spotify/* is protected like the rest of the local API. /spotify/callback is where Spotify's
login page sends the browser back; it carries no KOCHERLA token (a top-level navigation from
accounts.spotify.com), so it only accepts a single-use ``state`` created by /api/spotify/connect
in the last 10 minutes, and does nothing else.
"""
from __future__ import annotations

import asyncio
import html

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from ..actions.spotify import CALLBACK_PATH, SpotifyError

router = APIRouter(prefix="/api/spotify")
callback_router = APIRouter()


def _sp(request: Request):
    s = request.app.state.services
    sp = s.devices.spotify if s.devices else None
    if sp is None:
        raise HTTPException(503, "Spotify is not available")
    return s, sp


@router.get("/status")
def status(request: Request):
    return _sp(request)[1].status()


class ClientIdBody(BaseModel):
    client_id: str


@router.put("/client_id")
def set_client_id(body: ClientIdBody, request: Request):
    s, sp = _sp(request)
    try:
        sp.set_client_id(body.client_id)
    except SpotifyError as e:
        raise HTTPException(400, str(e)) from None
    s.store.audit("spotify_open", {}, "setting", "spotify client id " + ("saved" if body.client_id.strip() else
                                                                          "removed"), True, "ui")
    return sp.status()


@router.post("/connect")
def connect(request: Request):
    """Open Spotify's login page in the user's default browser."""
    from ..actions import system

    s, sp = _sp(request)
    try:
        url = sp.login_url()
    except SpotifyError as e:
        raise HTTPException(400, str(e)) from None
    opened = system.open_url(url)
    s.store.audit("spotify_open", {}, "setting", "spotify login page opened", True, "ui")
    return {"opened": bool(opened.get("verified", True)), "url": url}


@router.post("/disconnect")
def disconnect(request: Request):
    s, sp = _sp(request)
    sp.disconnect()
    s.store.audit("spotify_open", {}, "setting", "spotify disconnected", True, "ui")
    return sp.status()


_PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>KOCHERLA AI · Spotify</title>
<style>body{{font-family:system-ui,sans-serif;background:#0b0b0c;color:#eee;display:grid;place-items:center;
height:100vh;margin:0}}div{{max-width:28rem;text-align:center}}h1{{font-size:1.3rem}}p{{color:#aaa}}</style>
</head><body><div><h1>{title}</h1><p>{body}</p></div></body></html>"""


@callback_router.get(CALLBACK_PATH, include_in_schema=False)
async def callback(request: Request, code: str = "", state: str = "", error: str = ""):
    s, sp = _sp(request)
    if error or not code:
        msg = "You cancelled the Spotify login." if error == "access_denied" else "Spotify did not log you in."
        return HTMLResponse(_PAGE.format(title="Not connected", body=html.escape(msg)), status_code=400)
    try:
        res = await asyncio.to_thread(sp.finish_login, code, state)
    except SpotifyError as e:
        return HTMLResponse(_PAGE.format(title="Not connected", body=html.escape(str(e))), status_code=400)
    s.store.audit("spotify_open", {}, "setting", "spotify connected", True, "ui")
    note = " Your account is not Premium, so Spotify does not let KOCHERLA start songs." if res["premium"] is False else ""
    return HTMLResponse(_PAGE.format(title="Spotify is connected",
                                     body=html.escape("You can close this tab and say “play Believer on Spotify”."
                                                      + note)))

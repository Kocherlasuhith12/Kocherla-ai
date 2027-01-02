"""KOCHERLA Companion (Android): the PC's Mobile page API, app pairing, and the phone's WebSocket.

/api/phone/*    - PC only (the home-network guard refuses it from the network).
/lan/pair-app   - home-network listener only: the Companion app redeems a pairing code.
/ws/phone       - home-network listener only, for devices paired as the Companion app.
"""
from __future__ import annotations

import asyncio
import socket

from fastapi import APIRouter, HTTPException, Request, WebSocket
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/phone", tags=["phone"])
pages = APIRouter(include_in_schema=False)


def _hub(request: Request):
    hub = request.app.state.services.phone
    if hub is None:
        raise HTTPException(503, "phone control is not available")
    return hub


def _audit(request: Request, action: str, args: dict, result: str, origin: str = "settings") -> None:
    request.app.state.services.store.audit(action, args, "ok", result, True, origin)


def _status(request: Request) -> dict:
    lan = getattr(request.app.state, "lan", None)
    paired = lan.pairing.devices() if lan is not None else []
    return _hub(request).status([d for d in paired if d["kind"] == "android_app"])


@router.get("/status")
async def status(request: Request):
    return {**_status(request), "apps": _hub(request).apps()}


class Enabled(BaseModel):
    enabled: bool


@router.put("/enabled")
async def set_enabled(body: Enabled, request: Request):
    hub = _hub(request)
    hub.set_enabled(body.enabled)
    if not body.enabled:
        await hub.disconnect_all("phone control was turned off on the PC")
    _audit(request, "phone_control", {"enabled": body.enabled}, "on" if body.enabled else "off")
    return _status(request)


@router.post("/disconnect")
async def emergency_disconnect(request: Request):
    """Emergency stop: phone control off, every phone cut off now, any pairing code cancelled."""
    hub = _hub(request)
    hub.set_enabled(False)
    n = await hub.disconnect_all("emergency disconnect on the PC")
    lan = getattr(request.app.state, "lan", None)
    if lan is not None:
        lan.pairing.cancel_code()
    _audit(request, "phone_emergency_disconnect", {}, f"{n} phone(s) disconnected; phone control off")
    return {**_status(request), "disconnected": n}


class Command(BaseModel):
    tool: str = Field(pattern=r"^phone_[a-z_]{2,30}$")
    args: dict = {}


@router.post("/command")
async def command(body: Command, request: Request):
    """Run a phone action from the Mobile page (validated and audited like a voice command)."""
    tools = request.app.state.services.tools
    if body.tool not in tools.tools:
        raise HTTPException(404, "no such phone action")
    return await asyncio.to_thread(tools.request, body.tool, body.args, "ui")


# -- the Companion app, on the home-network listener -------------------------------------

class PairApp(BaseModel):
    code: str = Field(min_length=1, max_length=100)
    name: str = Field(default="Android phone", max_length=60)


@pages.post("/lan/pair-app")
async def pair_app(body: PairApp, request: Request):
    if not request.scope.get("kocherla_lan"):
        raise HTTPException(404)
    lan = request.app.state.lan
    got = lan.pairing.redeem(body.code, body.name, kind="android_app")
    security, address = request.app.state.services.security, request.client.host if request.client else ""
    if got is None:
        security.bad_pairing_code(address, request.headers.get("user-agent", ""))
        raise HTTPException(403, "That pairing code did not work. On the PC, press Pair the Android app again.")
    dev, key = got
    request.app.state.services.store.audit("lan_device_paired", {"device": dev["name"], "kind": "android_app"},
                                           "ok", "paired", True, "network")
    security.paired(dev, address)
    return {"device_id": dev["id"], "key": key, "pc_name": socket.gethostname()[:40]}


@pages.websocket("/ws/phone")
async def phone_socket(ws: WebSocket):
    dev = ws.scope.get("kocherla_device")
    if not ws.scope.get("kocherla_lan") or not dev:
        await ws.close(code=4404)
        return
    if dev.get("kind") != "android_app":
        await ws.close(code=4403, reason="only the KOCHERLA Companion app can connect here")
        return
    await ws.app.state.services.phone.serve(ws, dev)

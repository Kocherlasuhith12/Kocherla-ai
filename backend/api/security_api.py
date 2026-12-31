"""The Security page (backend/security/center.py). For this computer only: the home-network guard refuses
/api/security from every paired device."""
from __future__ import annotations

import asyncio

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from ..security import secretbox, sensors
from ..security.center import CATEGORIES, UNUSED_CHOICES, SecurityError
from ..security.guard import LOOPBACK_HOSTS
from ..security.phrases import event_text

router = APIRouter(prefix="/api/security", tags=["security"])


def _s(request: Request):
    return request.app.state.services


def _center(request: Request):
    return _s(request).security


def _audit(request: Request, action: str, args: dict, result: str) -> None:
    _s(request).store.audit(action, args, "setting", result, True, "ui")


def _event(e: dict) -> dict:
    return {**{k: e[k] for k in ("id", "ts", "last_ts", "kind", "severity", "count", "seen")}, "text": event_text(e)}


@router.get("/status")
async def status(request: Request):
    """Light: the page asks for it every few seconds, for the side bar and the alerts."""
    c = _center(request)
    unseen = await asyncio.to_thread(c.unseen)
    return {"level": c.level(), "stopped": c.stopped, "show_alerts": c.policies()["show_alerts"],
            "unseen": [_event(e) for e in unseen],
            "connected": sum(d["connected"] for d in c.devices())}


def _credentials(request: Request) -> list[dict]:
    store = _s(request).store
    return [{"id": k, "name": name, "state": store.secret_state(k)} for k, name in secretbox.SECRET_SETTINGS.items()]


def _checks(request: Request, credentials: list[dict]) -> list[dict]:
    """What is protected right now, read from the running program (nothing here is assumed)."""
    s, lan = _s(request), getattr(request.app.state, "lan", None)
    saved = [c for c in credentials if c["state"] != "none"]
    sealed = [c for c in saved if c["state"] == "encrypted"]
    local = s.settings.host in LOOPBACK_HOSTS | {"::1"}
    out = [
        {"id": "local_only", "ok": local, "values": {}},
        {"id": "keys", "ok": len(sealed) == len(saved), "values": {"n": len(sealed), "of": len(saved)}},
        {"id": "asks_first", "ok": True,
         "values": {"n": sum(1 for t in s.tools.tools.values() if t.confirm or t.confirm_if)}},
        {"id": "sharing", "ok": True, "values": {"on": bool(lan and lan.running), "n": len(s.security.pairing.devices())}},
    ]
    if s.security.pairing.code_active():
        out.append({"id": "pairing_open", "ok": False, "values": {}})
    return out


@router.get("/overview")
async def overview(request: Request):
    c = _center(request)
    creds = await asyncio.to_thread(_credentials, request)
    policies = c.policies()
    return {
        "level": c.level(), "stopped": c.stopped, "watching_since": c.store.get_setting("security_watch_since"),
        "checks": _checks(request, creds),
        "devices": c.devices(), "local_sessions": c.local_sessions(),
        "events": [_event(e) for e in await asyncio.to_thread(c.events, 50)],
        "history": (await asyncio.to_thread(c.history))[:100],
        "categories": [{"id": k, "name": v, "mode": m} for (k, v), m in zip(CATEGORIES.items(), c.modes().values())],
        "policies": policies, "unused_choices": list(UNUSED_CHOICES),
        "sensors_now": [u for u in await asyncio.to_thread(sensors.uses) if u["now"]] if policies["watch_sensors"] else [],
        "credentials": creds,
    }


@router.post("/events/seen")
async def events_seen(request: Request):
    return {"seen": await asyncio.to_thread(_center(request).mark_seen)}


# -- emergency stop -------------------------------------------------------------------------------------
@router.post("/stop")
async def stop(request: Request):
    s = _s(request)
    res = await asyncio.to_thread(s.tools.request, "security_stop", {}, "ui")
    for sess in list(s.sessions):
        await sess.halt()
    return res


@router.post("/resume")
async def resume(request: Request):
    """The button is the owner's yes, so it does not ask again."""
    c = _center(request)
    res = await asyncio.to_thread(c.resume)
    _s(request).store.audit("security_resume", {}, "ok", res["verification"], True, "ui")
    return res


# -- devices ----------------------------------------------------------------------------------------------
async def _device_call(request: Request, action: str, fn, *args) -> dict:
    try:
        res = await asyncio.to_thread(fn, *args)
    except SecurityError as e:
        raise HTTPException(404 if e.code == "sec_no_such_device" else 400, str(e)) from None
    name = res.get("device") or res.get("name") or ""
    _s(request).store.audit(action, {"device": name}, "ok", res.get("verification", "saved"), True, "ui")
    return res


@router.post("/devices/{dev_id}/disconnect")
async def disconnect(dev_id: str, request: Request):
    return await _device_call(request, "security_disconnect", _center(request).disconnect, dev_id)


@router.post("/devices/{dev_id}/allow")
async def allow(dev_id: str, request: Request):
    return await _device_call(request, "security_allow", _center(request).allow, dev_id)


class DevicePermissions(BaseModel):
    voice: bool | None = None
    actions: bool | None = None
    data: bool | None = None
    settings: bool | None = None


@router.put("/devices/{dev_id}/permissions")
async def device_permissions(dev_id: str, body: DevicePermissions, request: Request):
    changes = {k: v for k, v in body.model_dump().items() if v is not None}
    return await _device_call(request, "device_permissions", _center(request).set_device_permissions, dev_id, changes)


@router.delete("/sessions/{session_id}")
async def end_session(session_id: str, request: Request):
    if not _center(request).end_session(session_id):
        raise HTTPException(404, "That connection is closed already, or belongs to this computer.")
    _audit(request, "device_session", {}, "one connection closed")
    return {"closed": True}


# -- permissions and policies -------------------------------------------------------------------------------
@router.put("/permissions")
async def permissions(body: dict[str, str], request: Request):
    try:
        modes = _center(request).set_modes(body)
    except ValueError as e:
        raise HTTPException(422, str(e)) from None
    _audit(request, "security_permissions", body, "saved")
    return modes


@router.put("/policies")
async def policies(body: dict[str, bool | int], request: Request):
    try:
        new = await asyncio.to_thread(_center(request).set_policies, body)
    except ValueError as e:
        raise HTTPException(422, str(e)) from None
    _audit(request, "security_policies", body, "saved")
    return new


# -- keys and tokens ---------------------------------------------------------------------------------------------
@router.delete("/credentials/{key}")
async def remove_credential(key: str, request: Request):
    """Forget a saved key. Whoever issued it still accepts it: it must be revoked there too if it leaked."""
    s = _s(request)
    if key not in secretbox.SECRET_SETTINGS:
        raise HTTPException(404, "There is no such key.")
    if key == "spotify_tokens" and s.devices and s.devices.spotify:
        s.devices.spotify.disconnect()
    else:
        s.store.set_setting(key, "")
    s.security.record("key_removed", "info", key, {"name": secretbox.SECRET_SETTINGS[key]})
    _audit(request, "credential", {"name": key}, "removed")
    return {"credentials": await asyncio.to_thread(_credentials, request)}


@router.post("/local-key/renew")
async def renew_local_key(request: Request):
    """A new key for other programs on this computer (Open WebUI, scripts). The old one stops working at once."""
    s, guard = _s(request), getattr(request.app.state, "local_guard", None)
    if guard is None:
        raise HTTPException(503, "The local key cannot be changed right now.")
    guard.token = s.settings.renew_api_token()
    s.security.record("key_renewed", "info", "local", {})
    _audit(request, "local_key", {}, "replaced")
    return {"renewed": True}

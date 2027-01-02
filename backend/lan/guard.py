"""ASGI guard for the home-network listener (iPad / phone).

The localhost listener keeps its own guard (backend/security/guard.py). This
one protects the HTTPS listener that is open to the home network, and it is
stricter, because anyone on the same Wi-Fi can reach that port:

* The Host header must name this computer (one of its home-network addresses
  or <hostname>.local) on the right port, which blocks DNS rebinding.
* Every request needs the cookie of a paired device, except the pairing page,
  the certificate download and /health.
* A browser Origin, when sent, must be this same address (no cross-site use).
* /api/lan (turning sharing on, making pairing codes, removing devices), /api/security, Sound
  Sense and the developer endpoints are refused here: they are for the PC only.
* A paired browser may do what its permissions allow (needed_permission). The Companion app
  gets the phone connection and nothing else.
* An open connection is re-checked as it runs, so removing or blocking a device on the PC
  cuts it off; the Security page closes it at once (backend/security/center.py).

Every refusal is reported to the security centre, which counts and shows them.
"""
from __future__ import annotations

import json
import time
from http.cookies import SimpleCookie
from typing import Callable

from starlette.types import ASGIApp, Receive, Scope, Send

from ..security.context import current_device

COOKIE = "kocherla_device"
OPEN_PATHS = {"/health", "/lan/pair", "/lan/pair-app", "/lan/ca.cer", "/lan/welcome", "/favicon.svg"}
PC_ONLY_PREFIXES = ("/api/lan", "/api/phone", "/api/security", "/docs", "/redoc", "/openapi.json", "/tools-api", "/v1",
                    "/spotify/callback", "/ws/sounds", "/api/sound-sense", "/api/system-check")
RECHECK_S = 2.0
PHONE_WS = "/ws/phone"
BLOCKED = "disconnected on the PC"
NOT_ALLOWED = "not allowed for this device"

# Personal data, to see or to change: the "data" permission
DATA_PREFIXES = ("/api/memory", "/api/conversations", "/api/notes", "/api/reminders", "/api/tasks", "/api/contacts",
                 "/api/expenses", "/api/tools/audit")
# Things that act on the PC without going through the action engine: the "actions" permission. The engine
# itself (/api/tools/request, /confirm, running a routine) checks the permission for each action.
ACTION_PREFIXES = ("/api/music", "/api/media", "/api/email")
ENGINE_PATHS = ("/api/tools/request", "/api/tools/confirm")
HARMLESS_POSTS = ("/api/language/detect",)


def needed_permission(path: str, method: str) -> str | None:
    """The permission a paired browser needs for this request; None: every paired device may.
    Any change that is not listed here needs "settings", so a new endpoint is never open by accident."""
    write = method not in ("GET", "HEAD", "OPTIONS")
    if path == "/ws/voice" or path in ("/api/speech/transcribe", "/api/speech/speak", "/api/attachments"):
        return "voice"
    if path.startswith("/api/privacy") or path.startswith("/api/memory-settings"):
        return "settings"
    if path.startswith(DATA_PREFIXES):
        return "data"
    if not write or path in ENGINE_PATHS or path in HARMLESS_POSTS or not path.startswith("/api/"):
        return None
    if path.startswith("/api/routines/") and path.endswith("/run"):
        return None
    if path.startswith(ACTION_PREFIXES) and not path.startswith(("/api/music/settings", "/api/music/scan")):
        return "actions"
    return "settings"


def _headers(scope: Scope) -> dict[str, str]:
    return {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}


def device_cookie(headers: dict[str, str]) -> str | None:
    raw = headers.get("cookie")
    if not raw:
        return None
    try:
        c = SimpleCookie()
        c.load(raw)
    except Exception:  # noqa: BLE001
        return None
    m = c.get(COOKIE)
    return m.value if m else None


def check(headers: dict[str, str], path: str, allowed_hosts: set[str], port: int, pairing,
          method: str = "GET") -> tuple[str | None, dict | None]:
    """(reason it is refused or None, paired device or None)."""
    host = headers.get("host", "").lower()
    if host.startswith("["):
        return "host not allowed", None
    name, _, p = host.partition(":")
    if name not in allowed_hosts or (p or "443") != str(port):
        return "host not allowed", None
    origin = headers.get("origin")
    if origin and origin.lower() != f"https://{host}":
        return "origin not allowed", None
    dev = pairing.check(device_cookie(headers))
    if path.startswith(PC_ONLY_PREFIXES):
        return "only from the PC", dev
    if path in OPEN_PATHS:
        return None, None if dev and dev["blocked"] else dev
    if dev is None:
        return "not paired", None
    if dev["blocked"]:
        return BLOCKED, dev
    if dev["kind"] == "android_app":  # the Companion app uses its own connection only
        return (None if path == PHONE_WS else NOT_ALLOWED), dev
    need = needed_permission(path, method)
    if need and not dev["permissions"][need]:
        return NOT_ALLOWED, dev
    return None, dev


_PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>KOCHERLA AI</title>
<style>body{font-family:-apple-system,system-ui,sans-serif;background:#000;color:#eee;max-width:34rem;margin:3rem auto;padding:0 1.2rem;line-height:1.5}
h1{font-size:1.4rem}p{color:#aaa}</style></head><body>
{body}
</body></html>"""
NOT_PAIRED_PAGE = _PAGE.replace("{body}", """<h1>This device is not paired</h1>
<p>On your PC, open KOCHERLA AI &rarr; <b>Settings</b> &rarr; <b>iPad &amp; phone</b>, press <b>Pair a device</b>, and scan the QR code with this device&rsquo;s camera.</p>""")
BLOCKED_PAGE = _PAGE.replace("{body}", """<h1>This device was disconnected on the PC</h1>
<p>It is still paired. To use it again, open KOCHERLA AI on your PC &rarr; <b>Security</b>, and press <b>Allow again</b> next to this device.</p>""")


class LanGuard:
    def __init__(self, app: ASGIApp, pairing, hosts: Callable[[], set[str]], port: int, center=None) -> None:
        self.app = app
        self.pairing = pairing
        self.hosts = hosts
        self.port = port
        self.center = center  # backend/security/center.py: refused requests and open connections

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket"):
            return await self.app(scope, receive, send)
        headers = _headers(scope)
        path = scope.get("path", "")
        method = scope.get("method", "GET")
        address = (scope.get("client") or ("", 0))[0]
        reason, dev = check(headers, path, self.hosts(), self.port, self.pairing, method)
        if reason is None:
            scope = dict(scope)
            scope["kocherla_lan"] = True
            scope["kocherla_device"] = dev
            asking = current_device.set(dev)
            session = None
            try:
                if scope["type"] == "websocket" and dev is not None:
                    receive, send, close = self._watch(receive, send, headers)
                    if self.center is not None:
                        session = self.center.open_session(path, dev, address, close)
                elif dev is not None and self.center is not None:
                    self.center.device_active(dev, address)
                return await self.app(scope, receive, send)
            finally:
                if session is not None:
                    self.center.close_session(session)
                current_device.reset(asking)
        if self.center is not None:
            self.center.network_refused(reason, dev, address, headers.get("user-agent", ""), path, method,
                                        device_cookie(headers))
        if scope["type"] == "websocket":
            if reason == BLOCKED and path == PHONE_WS:
                # accepted first, so the Companion app sees the reason, keeps its pairing and tries again later
                await receive()
                await send({"type": "websocket.accept"})
                await send({"type": "websocket.close", "code": 4403, "reason": reason})
                return
            await send({"type": "websocket.close", "code": 4401 if reason == "not paired" else 4403, "reason": reason})
            return
        accept = headers.get("accept", "")
        if reason in ("not paired", BLOCKED) and method == "GET" and "text/html" in accept:
            page, status = (BLOCKED_PAGE, 403) if reason == BLOCKED else (NOT_PAIRED_PAGE, 401)
            body, ctype = page.encode(), b"text/html; charset=utf-8"
        else:
            body = json.dumps({"error": "forbidden", "detail": reason}).encode()
            ctype, status = b"application/json", 401 if reason == "not paired" else 403
        await send({"type": "http.response.start", "status": status,
                    "headers": [(b"content-type", ctype), (b"cache-control", b"no-store")]})
        await send({"type": "http.response.body", "body": body})

    def _watch(self, receive: Receive, send: Send, headers: dict[str, str]):
        """Re-check the device as messages come and go; end the connection once it is removed or blocked.
        Returns (receive, send, close); ``close`` ends it from outside, at once."""
        token = device_cookie(headers)
        state = {"last": time.monotonic(), "ended": 0, "closed": False}

        def ended() -> int:
            """The close code once the device may not go on, else 0."""
            if not state["ended"] and time.monotonic() - state["last"] > RECHECK_S:
                state["last"] = time.monotonic()
                dev = self.pairing.check(token)
                state["ended"] = 4401 if dev is None else 4403 if dev["blocked"] else 0
            return state["ended"]

        async def close(code: int, reason: str = "") -> None:
            if state["closed"]:
                return
            state["ended"], state["closed"] = code, True
            reason = reason or ("device removed" if code == 4401 else BLOCKED)
            try:
                await send({"type": "websocket.close", "code": code, "reason": reason})
            except Exception:  # noqa: BLE001 - it is closed already
                pass

        async def wrapped_receive():
            msg = await receive()
            if msg["type"] == "websocket.receive" and (code := ended()):
                await close(code)
                return {"type": "websocket.disconnect", "code": code}
            return msg

        async def wrapped_send(msg):
            if msg["type"] == "websocket.send" and (code := ended()):
                await close(code)
                raise OSError("this device was cut off")
            await send(msg)

        return wrapped_receive, wrapped_send, close

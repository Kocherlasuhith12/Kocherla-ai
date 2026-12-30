"""ASGI guard for the home-network listener (iPad / phone).

The localhost listener keeps its own guard (backend/security/guard.py). This
one protects the HTTPS listener that is open to the home network, and it is
stricter, because anyone on the same Wi-Fi can reach that port:

* The Host header must name this computer (one of its home-network addresses
  or <hostname>.local) on the right port, which blocks DNS rebinding.
* Every request needs the cookie of a paired device, except the pairing page,
  the certificate download and /health.
* A browser Origin, when sent, must be this same address (no cross-site use).
* /api/lan (turning sharing on, making pairing codes, removing devices) and the
  developer endpoints are refused here: they are for the PC only.
* An open voice connection is re-checked as it runs, so removing a device on
  the PC cuts it off within seconds.
"""
from __future__ import annotations

import json
import time
from http.cookies import SimpleCookie
from typing import Callable

from starlette.types import ASGIApp, Receive, Scope, Send

COOKIE = "kocherla_device"
OPEN_PATHS = {"/health", "/lan/pair", "/lan/pair-app", "/lan/ca.cer", "/lan/welcome", "/favicon.svg"}
PC_ONLY_PREFIXES = ("/api/lan", "/api/phone", "/docs", "/redoc", "/openapi.json", "/tools-api", "/v1", "/spotify/callback")
RECHECK_S = 2.0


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


def check(headers: dict[str, str], path: str, allowed_hosts: set[str], port: int, pairing) -> tuple[str | None, dict | None]:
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
    if path.startswith(PC_ONLY_PREFIXES):
        return "only from the PC", None
    dev = pairing.check(device_cookie(headers))
    if path in OPEN_PATHS:
        return None, dev
    if dev is None:
        return "not paired", None
    return None, dev


NOT_PAIRED_PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>KOCHERLA AI</title>
<style>body{font-family:-apple-system,system-ui,sans-serif;background:#000;color:#eee;max-width:34rem;margin:3rem auto;padding:0 1.2rem;line-height:1.5}
h1{font-size:1.4rem}p{color:#aaa}</style></head><body>
<h1>This device is not paired</h1>
<p>On your PC, open KOCHERLA AI &rarr; <b>Settings</b> &rarr; <b>iPad &amp; phone</b>, press <b>Pair a device</b>, and scan the QR code with this device&rsquo;s camera.</p>
</body></html>"""


class LanGuard:
    def __init__(self, app: ASGIApp, pairing, hosts: Callable[[], set[str]], port: int) -> None:
        self.app = app
        self.pairing = pairing
        self.hosts = hosts
        self.port = port

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket"):
            return await self.app(scope, receive, send)
        headers = _headers(scope)
        path = scope.get("path", "")
        reason, dev = check(headers, path, self.hosts(), self.port, self.pairing)
        if reason is None:
            scope = dict(scope)
            scope["kocherla_lan"] = True
            scope["kocherla_device"] = dev
            if scope["type"] == "websocket" and dev is not None:
                receive, send = self._watch(receive, send, headers)
            return await self.app(scope, receive, send)
        if scope["type"] == "websocket":
            await send({"type": "websocket.close", "code": 4401 if reason == "not paired" else 4403, "reason": reason})
            return
        accept = headers.get("accept", "")
        if reason == "not paired" and scope.get("method") == "GET" and "text/html" in accept:
            body, ctype, status = NOT_PAIRED_PAGE.encode(), b"text/html; charset=utf-8", 401
        else:
            body = json.dumps({"error": "forbidden", "detail": reason}).encode()
            ctype, status = b"application/json", 401 if reason == "not paired" else 403
        await send({"type": "http.response.start", "status": status,
                    "headers": [(b"content-type", ctype), (b"cache-control", b"no-store")]})
        await send({"type": "http.response.body", "body": body})

    def _watch(self, receive: Receive, send: Send, headers: dict[str, str]) -> tuple[Receive, Send]:
        """Re-check the device as messages come and go; end the connection once it is removed."""
        token = device_cookie(headers)
        state = {"last": time.monotonic(), "removed": False}

        def removed() -> bool:
            if not state["removed"] and time.monotonic() - state["last"] > RECHECK_S:
                state["last"] = time.monotonic()
                state["removed"] = self.pairing.check(token) is None
            return state["removed"]

        async def close() -> None:
            try:
                await send({"type": "websocket.close", "code": 4401, "reason": "device removed"})
            except Exception:  # noqa: BLE001
                pass

        async def wrapped_receive():
            msg = await receive()
            if msg["type"] == "websocket.receive" and removed():
                await close()
                return {"type": "websocket.disconnect", "code": 4401}
            return msg

        async def wrapped_send(msg):
            if msg["type"] in ("websocket.send",) and removed():
                await close()
                raise OSError("device removed")
            await send(msg)

        return wrapped_receive, wrapped_send

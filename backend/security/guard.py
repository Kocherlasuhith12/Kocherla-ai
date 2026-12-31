"""ASGI middleware protecting the localhost API.

Threats addressed
-----------------
* DNS rebinding  -> the Host header must be a loopback name.
* Cross-site requests from web pages (CSRF / drive-by) -> a browser request
  must come from an allowed Origin, or be same-origin according to the
  unforgeable ``Sec-Fetch-Site`` header.
* Other local programs -> non-browser clients (Open WebUI's server, scripts)
  must present the per-install bearer token stored in the data directory.

Refused requests and open connections are reported to the security centre
(backend/security/center.py), for the Security page and its alerts.
"""
from __future__ import annotations

import asyncio
import hmac
import json

from starlette.types import ASGIApp, Receive, Scope, Send

LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "[::1]"}
OPEN_PATHS = {"/health"}
PROTECTED_PREFIXES = ("/api", "/v1", "/ws", "/tools-api", "/docs", "/redoc", "/openapi.json")


def _headers(scope: Scope) -> dict[str, str]:
    return {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}


def check_request(headers: dict[str, str], path: str, allowed_origins: list[str], token: str) -> str | None:
    """Return None when allowed, otherwise a reason string."""
    host = headers.get("host", "")
    hostname = host.rsplit(":", 1)[0] if not host.startswith("[") else host.split("]")[0] + "]"
    if hostname not in LOOPBACK_HOSTS:
        return "host not allowed"
    if path in OPEN_PATHS:
        return None
    origin = headers.get("origin")
    if origin:
        return None if origin in allowed_origins else "origin not allowed"
    if headers.get("sec-fetch-site") in ("same-origin", "none"):
        return None
    auth = headers.get("authorization", "")
    if auth.lower().startswith("bearer ") and hmac.compare_digest(auth[7:].strip(), token):
        return None
    # Static UI assets are harmless to serve without a token.
    if not path.startswith(PROTECTED_PREFIXES):
        return None
    return "missing or invalid token"


class LocalGuard:
    def __init__(self, app: ASGIApp, allowed_origins: list[str], token: str) -> None:
        self.app = app
        self.allowed_origins = allowed_origins
        self.token = token

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket"):
            return await self.app(scope, receive, send)
        headers = _headers(scope)
        address, port = (scope.get("client") or ("", 0))[:2]
        center = getattr(getattr(getattr(self.app, "state", None), "services", None), "security", None)
        reason = check_request(headers, scope.get("path", ""), self.allowed_origins, self.token)
        if reason is None:
            if scope["type"] != "websocket" or center is None:
                return await self.app(scope, receive, send)
            session = center.open_session(scope.get("path", ""), None, address)
            try:
                return await self.app(scope, receive, send)
            finally:
                center.close_session(session)
        if center is not None:
            await asyncio.to_thread(center.local_refused, reason, headers.get("origin", ""), port)
        if scope["type"] == "websocket":
            await send({"type": "websocket.close", "code": 4403, "reason": reason})
            return
        body = json.dumps({"error": "forbidden", "detail": reason}).encode()
        await send({"type": "http.response.start", "status": 403,
                    "headers": [(b"content-type", b"application/json")]})
        await send({"type": "http.response.body", "body": body})

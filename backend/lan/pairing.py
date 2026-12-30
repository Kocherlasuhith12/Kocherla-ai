"""Pairing iPads and phones with this computer.

The PC shows a QR code holding a one-time pairing code (random, 128 bits,
valid for 5 minutes, usable once). A device that opens it and presses "Pair"
receives its own random device key in a secure, HTTP-only cookie. Only a
SHA-256 hash of each device key is stored, in the local database, so the
database alone cannot be used to pose as a device. Removing a device on the PC
locks it out at once.
"""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import time
import uuid

CODE_TTL_S = 300
MAX_BAD_CODES = 20  # wrong codes before the current code is thrown away
SEEN_EVERY_S = 600  # how often "last used" is written to the database
NAME_RE = re.compile(r"[^\w .'()-]", re.UNICODE)
SETTING = "lan_devices"
KINDS = ("browser", "android_app")


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def clean_name(name: str) -> str:
    name = NAME_RE.sub("", (name or "").strip())[:40].strip()
    return name or "Device"


class Pairing:
    def __init__(self, store, clock=time.time) -> None:
        self.store = store
        self.clock = clock
        self._code: str | None = None
        self._code_expires = 0.0
        self._bad = 0
        self._seen: dict[str, float] = {}

    # -- pairing codes ----------------------------------------------------------
    def new_code(self) -> dict:
        """A fresh one-time code; any earlier code stops working."""
        self._code = secrets.token_urlsafe(16)
        self._code_expires = self.clock() + CODE_TTL_S
        self._bad = 0
        return {"code": self._code, "expires_in": CODE_TTL_S}

    def code_active(self) -> bool:
        return self._code is not None and self.clock() < self._code_expires

    def cancel_code(self) -> None:
        self._code = None

    def code_valid(self, code: str) -> bool:
        return bool(code) and self.code_active() and hmac.compare_digest(code.encode(), self._code.encode())  # type: ignore[union-attr]

    def redeem(self, code: str, name: str, kind: str = "browser") -> tuple[dict, str] | None:
        """Pair a device. Returns (device, device key) or None for a wrong or expired code.
        kind: "browser" (iPad / phone browser) or "android_app" (the KOCHERLA Companion app)."""
        if not self.code_valid(code):
            if self.code_active():
                self._bad += 1
                if self._bad >= MAX_BAD_CODES:
                    self._code = None
            return None
        self._code = None  # single use
        token = secrets.token_urlsafe(32)
        now = self.clock()
        dev = {"id": uuid.uuid4().hex[:12], "name": clean_name(name), "hash": _hash(token),
               "paired_at": now, "last_seen": now, "kind": kind if kind in KINDS else "browser"}
        self.store.set_setting(SETTING, self._all() + [dev])
        return self._public(dev), token

    # -- devices ----------------------------------------------------------------
    def _all(self) -> list[dict]:
        v = self.store.get_setting(SETTING, [])
        return v if isinstance(v, list) else []

    @staticmethod
    def _public(d: dict) -> dict:
        return {**{k: d[k] for k in ("id", "name", "paired_at", "last_seen") if k in d},
                "kind": d.get("kind", "browser")}

    def devices(self) -> list[dict]:
        return [self._public(d) for d in self._all()]

    def check(self, token: str | None) -> dict | None:
        """The paired device holding this key, or None."""
        if not token or len(token) > 100:
            return None
        h = _hash(token)
        for d in self._all():
            if hmac.compare_digest(h, d.get("hash", "")):
                self._touch(d["id"])
                return self._public(d)
        return None

    def _touch(self, dev_id: str) -> None:
        now = self.clock()
        if now - self._seen.get(dev_id, 0) < SEEN_EVERY_S:
            return
        self._seen[dev_id] = now
        devs = self._all()
        for d in devs:
            if d["id"] == dev_id:
                d["last_seen"] = now
        self.store.set_setting(SETTING, devs)

    def remove(self, dev_id: str) -> dict | None:
        devs = self._all()
        gone = next((d for d in devs if d["id"] == dev_id), None)
        if gone:
            self.store.set_setting(SETTING, [d for d in devs if d["id"] != dev_id])
            return self._public(gone)
        return None

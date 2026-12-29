"""Spotify through its official Web API, with the user's own account.

* Login: Authorization Code with PKCE, the flow Spotify documents for apps that cannot keep a
  secret. The user registers a free Spotify developer app, enters its Client ID in KOCHERLA
  (Tools & Permissions) and logs in on accounts.spotify.com in their browser; KOCHERLA never
  sees the password, and there is no client secret. Tokens stay in the local database.
* Starting playback is a Premium feature of the Web API (Spotify's rule): on a Free account
  KOCHERLA says so instead of trying to get round it.
* Playback happens in the user's own Spotify app on this PC (started if needed). Every play is
  verified by reading the player state back from Spotify; a play is reported as done only when
  Spotify says that item is playing.
* Uses the internet (api.spotify.com, accounts.spotify.com) only after the user connects.
"""
from __future__ import annotations

import base64
import hashlib
import logging
import os
import random
import re
import secrets
import socket
import time
from typing import Callable
from urllib.parse import urlencode

import httpx

log = logging.getLogger("kocherla.spotify")

AUTH = "https://accounts.spotify.com"
API = "https://api.spotify.com/v1"
SCOPES = ("user-read-playback-state user-modify-playback-state user-read-currently-playing "
          "user-library-read user-library-modify playlist-read-private")
CALLBACK_PATH = "/spotify/callback"
LOGIN_TTL_S = 600
DEVICE_WAIT_S = 15.0


class SpotifyError(RuntimeError):
    def __init__(self, message: str, code: str) -> None:
        super().__init__(message)
        self.code = code


def redirect_uri(port: int) -> str:
    # Spotify accepts loopback IP addresses (not "localhost") for desktop apps.
    return f"http://127.0.0.1:{port}{CALLBACK_PATH}"


def _pkce() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(64)[:96]
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    return verifier, challenge


_FILLER = re.compile(r"\b(?:the|song|songs|track|music|by|please|some)\b", re.I)


class Spotify:
    def __init__(self, store, port: int, client: Callable[[], httpx.Client], start_app: Callable[[], None],
                 sleep: Callable[[float], None] = time.sleep) -> None:
        self.store = store
        self.port = port
        self._client = client
        self._start_app = start_app
        self._sleep = sleep
        self._logins: dict[str, tuple[str, float]] = {}  # state -> (code verifier, created)

    # -- settings ----------------------------------------------------------------------------
    @property
    def client_id(self) -> str:
        return str(self.store.get_setting("spotify_client_id", "") or "")

    def set_client_id(self, cid: str) -> None:
        cid = cid.strip()
        if cid and not re.fullmatch(r"[0-9a-fA-F]{32}", cid):
            raise SpotifyError("A Spotify Client ID is 32 letters and digits (0-9, a-f).", "spotify_bad_client_id")
        if cid != self.client_id:
            self.disconnect()  # tokens belong to the old app
        self.store.set_setting("spotify_client_id", cid)

    @property
    def connected(self) -> bool:
        return bool((self.store.get_setting("spotify_tokens", None) or {}).get("refresh_token"))

    def status(self) -> dict:
        acc = self.store.get_setting("spotify_account", None) or {}
        return {"client_id_set": bool(self.client_id), "connected": self.connected,
                "premium": (acc["product"] == "premium") if acc.get("product") else None,
                "redirect_uri": redirect_uri(self.port)}

    def disconnect(self) -> None:
        self.store.set_setting("spotify_tokens", None)
        self.store.set_setting("spotify_account", None)

    # -- login (PKCE) --------------------------------------------------------------------------
    def login_url(self) -> str:
        if not self.client_id:
            raise SpotifyError("Add your Spotify Client ID first.", "spotify_no_client_id")
        now = time.time()
        self._logins = {s: v for s, v in self._logins.items() if now - v[1] < LOGIN_TTL_S}
        verifier, challenge = _pkce()
        state = secrets.token_urlsafe(24)
        self._logins[state] = (verifier, now)
        return f"{AUTH}/authorize?" + urlencode({
            "client_id": self.client_id, "response_type": "code", "redirect_uri": redirect_uri(self.port),
            "code_challenge_method": "S256", "code_challenge": challenge, "state": state, "scope": SCOPES})

    def finish_login(self, code: str, state: str) -> dict:
        entry = self._logins.pop(state or "", None)  # single use
        if entry is None or time.time() - entry[1] > LOGIN_TTL_S:
            raise SpotifyError("This login link is old or was not started from KOCHERLA. Press Connect again.",
                               "spotify_bad_state")
        tok = self._token_request({"grant_type": "authorization_code", "code": code,
                                   "redirect_uri": redirect_uri(self.port), "code_verifier": entry[0]})
        me = self._api("GET", "/me")
        # Only the plan is kept, and Spotify gives it only with the user-read-private scope, which
        # KOCHERLA does not ask for (it also covers e-mail and country): usually unknown here. A Free
        # account is then found out when a play returns PREMIUM_REQUIRED.
        product = me.get("product") or ""
        self.store.set_setting("spotify_account", {"product": product})
        return {"connected": True, "premium": (product == "premium") if product else None,
                "scopes": tok.get("scope", "")}

    def _token_request(self, form: dict) -> dict:
        try:
            with self._client() as c:
                r = c.post(f"{AUTH}/api/token", data={**form, "client_id": self.client_id})
        except httpx.HTTPError as e:
            raise SpotifyError(f"Spotify could not be reached ({type(e).__name__}).", "spotify_offline") from None
        if r.status_code != 200:
            if form.get("grant_type") == "refresh_token":
                self.disconnect()  # revoked or expired: the user must connect again
            raise SpotifyError("Spotify did not accept the login. Connect Spotify again in Tools & Permissions.",
                               "spotify_login_failed")
        tok = r.json()
        old = self.store.get_setting("spotify_tokens", None) or {}
        self.store.set_setting("spotify_tokens", {
            "access_token": tok["access_token"], "expires_at": time.time() + int(tok.get("expires_in", 3600)) - 60,
            "refresh_token": tok.get("refresh_token") or old.get("refresh_token", "")})
        return tok

    def _access_token(self) -> str:
        tok = self.store.get_setting("spotify_tokens", None) or {}
        if not tok.get("refresh_token"):
            raise SpotifyError("Spotify is not connected. Connect it in Tools & Permissions.", "spotify_not_connected")
        if time.time() >= float(tok.get("expires_at", 0)):
            self._token_request({"grant_type": "refresh_token", "refresh_token": tok["refresh_token"]})
            tok = self.store.get_setting("spotify_tokens", None) or {}
        return tok["access_token"]

    # -- Web API ---------------------------------------------------------------------------------
    def _api(self, method: str, path: str, params: dict | None = None, body: dict | None = None,
             retry: bool = True) -> dict:
        headers = {"Authorization": f"Bearer {self._access_token()}"}
        try:
            with self._client() as c:
                r = c.request(method, API + path, params=params, json=body, headers=headers)
        except httpx.HTTPError as e:
            raise SpotifyError(f"Spotify could not be reached ({type(e).__name__}).", "spotify_offline") from None
        if r.status_code == 401 and retry:
            tok = self.store.get_setting("spotify_tokens", None) or {}
            self.store.set_setting("spotify_tokens", {**tok, "expires_at": 0})
            return self._api(method, path, params, body, retry=False)
        if r.status_code in (200, 201):
            return r.json() if r.content else {}
        if r.status_code in (202, 204):
            return {}
        reason = ""
        try:
            reason = (r.json().get("error") or {}).get("reason", "")
        except Exception:  # noqa: BLE001
            pass
        if r.status_code == 403 and (reason == "PREMIUM_REQUIRED" or "premium" in r.text.lower()):
            self.store.set_setting("spotify_account", {"product": "free"})  # learnt from Spotify's answer
            raise SpotifyError("Starting songs from KOCHERLA needs Spotify Premium (Spotify's rule).",
                               "spotify_premium")
        if r.status_code == 404 and reason == "NO_ACTIVE_DEVICE":
            raise SpotifyError("No Spotify player is open.", "spotify_no_device")
        if r.status_code == 429:
            raise SpotifyError("Spotify asked KOCHERLA to slow down; try again in a minute.", "spotify_rate_limited")
        raise SpotifyError(f"Spotify returned an error ({r.status_code}).", "spotify_error")

    # -- device ----------------------------------------------------------------------------------
    def _device(self) -> dict:
        """This PC's Spotify app as a Spotify Connect device; starts the app when it is not open."""
        started = False
        deadline = time.monotonic() + DEVICE_WAIT_S
        while True:
            devices = self._api("GET", "/me/player/devices").get("devices", [])
            pick = _pick_device(devices)
            if pick:
                return pick
            if not started:
                self._start_app()
                started = True
            if time.monotonic() > deadline:
                raise SpotifyError("The Spotify app did not show up as a player. Open Spotify and try again.",
                                   "spotify_no_device")
            self._sleep(1.0)

    # -- actions ---------------------------------------------------------------------------------
    def find(self, query: str, kind: str = "") -> dict:
        """The best match: a track by default; a playlist, artist or album when asked for one."""
        q = re.sub(r"\s+", " ", query).strip()
        if not kind:
            m = re.search(r"\b(playlist|artist|album)\b", q, re.I)
            kind = m.group(1).lower() if m else "track"
            if m:
                q = re.sub(rf"\b{kind}\b", " ", q, flags=re.I)
        q = re.sub(r"\s+", " ", _FILLER.sub(" ", q)).strip() or q
        if not q:
            raise SpotifyError("What should I play on Spotify?", "bad_args")
        res = self._api("GET", "/search", {"q": q, "type": kind, "limit": 5})
        items = [i for i in (res.get(kind + "s") or {}).get("items", []) if i]
        if not items:
            raise SpotifyError(f"Spotify found nothing for “{q}”.", "spotify_not_found")
        it = items[0]
        out = {"kind": kind, "uri": it["uri"], "title": it.get("name", "")}
        if kind == "track":
            out["artist"] = ", ".join(a["name"] for a in it.get("artists", [])[:2])
        elif kind == "album":
            out["artist"] = ", ".join(a["name"] for a in it.get("artists", [])[:2])
        elif kind == "playlist":
            out["artist"] = (it.get("owner") or {}).get("display_name", "")
        return out

    def play(self, query: str = "", liked: bool = False, shuffle: bool | None = None) -> dict:
        if liked:
            tracks = [i["track"]["uri"] for i in self._api("GET", "/me/tracks", {"limit": 50}).get("items", [])
                      if i.get("track")]
            if not tracks:
                raise SpotifyError("Your Liked Songs list is empty.", "spotify_not_found")
            random.shuffle(tracks) if shuffle is not False else None
            item = {"kind": "liked", "uri": tracks[0], "title": "Liked Songs", "artist": ""}
            body = {"uris": tracks}
        elif query.strip():
            item = self.find(query)
            body = {"uris": [item["uri"]]} if item["kind"] == "track" else {"context_uri": item["uri"]}
        else:
            item, body = {"kind": "resume", "uri": "", "title": "", "artist": ""}, {}
        dev = self._device()
        if shuffle is not None:
            self._api("PUT", "/me/player/shuffle", {"state": str(bool(shuffle)).lower(), "device_id": dev["id"]})
        self._api("PUT", "/me/player/play", {"device_id": dev["id"]}, body or None)
        self.store.set_setting("spotify_account", {"product": "premium"})  # Spotify accepted a play: Premium
        return {**item, "device": dev.get("name", ""), **self._verify(item)}

    def _verify(self, item: dict) -> dict:
        """Read the player back: done only if Spotify reports the requested item playing."""
        st = {}
        for _ in range(6):
            self._sleep(0.5)
            st = self._api("GET", "/me/player") or {}
            playing = st.get("is_playing")
            uri = (st.get("item") or {}).get("uri", "")
            ctx = (st.get("context") or {}).get("uri", "")
            if playing and (item["kind"] in ("resume", "liked") or uri == item["uri"] or ctx == item["uri"]):
                now = st.get("item") or {}
                return {"verified": True, "now_title": now.get("name", ""),
                        "now_artist": ", ".join(a["name"] for a in now.get("artists", [])[:2]),
                        "verification": "Spotify reports it playing"}
        return {"verified": False, "verification": "Spotify did not report it playing"}

    def now_playing(self) -> dict:
        st = self._api("GET", "/me/player/currently-playing") or {}
        it = st.get("item") or {}
        if not it:
            return {"playing": False, "title": "", "artist": ""}
        return {"playing": bool(st.get("is_playing")), "title": it.get("name", ""),
                "artist": ", ".join(a["name"] for a in it.get("artists", [])[:2])}

    def set_shuffle(self, on: bool) -> dict:
        dev = self._device()
        self._api("PUT", "/me/player/shuffle", {"state": str(bool(on)).lower(), "device_id": dev["id"]})
        st = self._api("GET", "/me/player") or {}
        ok = st.get("shuffle_state") is bool(on)
        return {"shuffle": bool(on), "verified": ok,
                "verification": "Spotify reports the shuffle setting" if ok else "Spotify did not confirm shuffle"}

    def like_current(self) -> dict:
        it = (self._api("GET", "/me/player/currently-playing") or {}).get("item") or {}
        if not it:
            raise SpotifyError("Nothing is playing on Spotify.", "spotify_nothing_playing")
        self._api("PUT", "/me/tracks", {"ids": it["id"]})
        saved = self._api("GET", "/me/tracks/contains", {"ids": it["id"]})
        ok = isinstance(saved, list) and bool(saved) and saved[0] is True
        return {"title": it.get("name", ""), "verified": ok,
                "verification": "in your Liked Songs" if ok else "Spotify did not confirm it was saved"}


def _pick_device(devices: list[dict]) -> dict | None:
    """This computer's Spotify: the active one, else a 'Computer' named like this PC, else any computer."""
    if not devices:
        return None
    host = socket.gethostname().lower()
    comps = [d for d in devices if (d.get("type") or "").lower() == "computer" and not d.get("is_restricted")]
    for d in comps:
        if (d.get("name") or "").lower() == host:
            return d
    act = [d for d in devices if d.get("is_active") and not d.get("is_restricted")]
    return (act or comps or [None])[0]


def start_spotify_app() -> None:
    """Open the user's Spotify app (the official spotify: URI)."""
    if os.name == "nt":
        os.startfile("spotify:")  # type: ignore[attr-defined]  # noqa: S606

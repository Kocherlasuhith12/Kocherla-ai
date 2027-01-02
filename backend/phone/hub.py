"""The PC side of the KOCHERLA Companion Android app.

The app (apps/android) pairs like an iPad (one-time code from Settings > iPad & phone, see
backend/lan/pairing.py), pins this PC's home certificate, and keeps one WebSocket open to
``/ws/phone`` on the home-network listener. Only devices paired as ``android_app`` may open it.

Over that socket the PC sends commands from a fixed list, each with validated arguments; the
phone answers each one. Nothing the phone sends is treated as an instruction: app names, device
names and errors are trimmed text, shown or spoken, never run.

Protocol (JSON text frames):
  phone -> PC  {"type": "hello", "app_version": "...", "info": {...}}
               {"type": "status", "info": {...}}             (battery or screen changed)
               {"type": "apps", "apps": [{"label", "package"}]}
               {"type": "call", "state": "ringing|active|idle", ...}   (the phone rings, a call starts or ends;
                   while ringing: "number", or "hidden": true for a private caller, only if the user allowed
                   "Say who is calling" on the phone; "quiet": true on vibrate, silent or Do Not Disturb)
               {"type": "notification", "note": {...}, "quiet": false}   (a new notification, only after the PC
                   sent "notify" on, and only if the user allowed "Read notifications" on the phone; see clean_note)
               {"type": "result", "id": "...", "ok": true, "result": {...}}
               {"type": "result", "id": "...", "ok": false, "code": "...", "error": "..."}
  PC -> phone  {"type": "cmd", "id": "...", "cmd": "wake", "args": {}}
               ("reply" sends words into one chat, only after the user said yes to them: reply.py;
               "ring" on makes the phone ring at full volume so that it is found, until "off", "Found it" on the
               phone, or two minutes: the phone ends it by itself, also when this PC is gone)

The phone itself enforces its lock screen: "unlock" only asks Android to dismiss the keyguard,
which succeeds without a PIN only when Smart Lock (a trusted device) or face recognition allows
it. No PIN or password is ever sent, stored or typed by KOCHERLA.

Who is calling is kept in memory only while the phone rings: it is not in the command history, the
audit log or the status the Mobile page shows. Notifications and the text of the phone's screen are passed on to
be read out (notes.py) and kept nowhere here.
"""
from __future__ import annotations

import asyncio
import collections
import difflib
import json
import logging
import re
import time
import uuid
from collections.abc import Callable

from .chats import Chats

log = logging.getLogger("kocherla.phone")

PACKAGE_RX = re.compile(r"^[A-Za-z][\w]*(?:\.[A-Za-z_][\w]*)+$")
NUMBER_RX = re.compile(r"^\+?\d{3,15}$")
STORE_RX = re.compile(r"^(?:swiggy|instamart|zomato|blinkit|zepto)\Z")  # the phone builds the search link itself
QUERY_RX = re.compile(r"^(?=.*\S)[^\x00-\x1f\x7f]{1,80}\Z")
MEDIA_RX = re.compile(r"^(?:play|pause|next|previous)\Z")
TORCH_RX = re.compile(r"^(?:on|off)\Z")
CLOCK_TAB_RX = re.compile(r"^(?:alarms|timers)\Z")
NOTE_KEY_RX = re.compile(r"^[0-9a-f]{1,8}\Z")
WHO_RX = re.compile(r"^(?=.*\S)[^\x00-\x1f\x7f]{1,200}\Z")
ANSWER_RX = re.compile(r"^(?=.*\S)[^\x00-\x1f\x7f-\x9f]{1,1000}\Z")
LEVEL = range(0, 101)
DELTA = range(-100, 101)
# command -> allowed argument names and their checks: a pattern for text, a range for whole numbers
COMMANDS: dict[str, dict] = {
    "status": {},
    "wake": {},
    "unlock": {},
    "lock": {},
    "list_apps": {},
    "open_app": {"package": PACKAGE_RX},
    "close_app": {"package": PACKAGE_RX},
    "volume": {"level": LEVEL, "delta": DELTA},
    "brightness": {"level": LEVEL, "delta": DELTA},
    "dial": {"number": NUMBER_RX},
    "call": {"number": NUMBER_RX},
    "end_call": {},
    "shop": {"store": STORE_RX, "query": QUERY_RX},
    # from Companion 0.6.0
    "answer_call": {},
    "media": {"action": MEDIA_RX},
    "torch": {"state": TORCH_RX},
    "set_alarm": {"hour": range(0, 24), "minute": range(0, 60)},
    "set_timer": {"seconds": range(1, 24 * 3600 + 1)},
    "show_clock": {"tab": CLOCK_TAB_RX},
    # from Companion 0.7.0
    "notify": {"state": TORCH_RX},
    "notifications": {},
    "read_screen": {},
    # from Companion 0.8.0
    "reply": {"key": NOTE_KEY_RX, "who": WHO_RX, "text": ANSWER_RX},
    # from Companion 0.9.0
    "ring": {"state": TORCH_RX},
}
PRIVATE = {"reply"}  # commands whose arguments are not kept in the history
# arguments that may be left out; "level" / "delta" are a pair of which exactly one is given
OPTIONAL = {"volume": {"level", "delta"}, "brightness": {"level", "delta"}, "dial": {"number"}, "shop": {"query"}}
EXACTLY_ONE = {"volume": ("level", "delta"), "brightness": ("level", "delta")}
CALL_TIMEOUT_S = 15.0
UNLOCK_TIMEOUT_S = 20.0
REPLY_TIMEOUT_S = 12.0  # the phone watches for up to 6 seconds whether the app took the answer
HISTORY = 50
MAX_APPS = 500
SETTING_ENABLED = "phone_control_enabled"
SETTING_NOTES = "phone_read_notifications"  # read new notifications out as they come; on unless turned off
HIDDEN = "••••"  # stands where a one-time code was; the phone blanks it out (Notes.kt)
INFO_KEYS = {"model": str, "manufacturer": str, "android": str, "sdk": int, "battery": int, "charging": bool,
             "network": str, "wifi": bool, "screen_on": bool, "locked": bool, "secure": bool,
             "can_lock": bool, "can_side_lock": bool, "can_wake": bool, "can_see_apps": bool, "can_call": bool,
             "can_see_caller": bool, "can_brightness": bool, "can_read_notifications": bool, "can_read_screen": bool,
             "can_reply": bool, "can_ring": bool, "ringing": bool, "app_version": str}
CALL_STATES = ("ringing", "active", "idle")
CALLER_RX = re.compile(r"^\+?\d{3,15}\Z")


class PhoneError(RuntimeError):
    def __init__(self, message: str, code: str) -> None:
        super().__init__(message)
        self.code = code


def _text(v, n: int = 80) -> str:
    return re.sub(r"[\x00-\x1f\x7f]", " ", str(v))[:n].strip()


def clean_info(raw) -> dict:
    """Keep only known fields of the expected types from what the phone reports."""
    out: dict = {}
    if not isinstance(raw, dict):
        return out
    for k, t in INFO_KEYS.items():
        v = raw.get(k)
        if t is bool and isinstance(v, bool):
            out[k] = v
        elif t is int and isinstance(v, int) and not isinstance(v, bool):
            out[k] = max(-1, min(v, 1000))
        elif t is str and isinstance(v, (str, int, float)) and not isinstance(v, bool):
            out[k] = _text(v, 60)
    return out


def clean_apps(raw) -> list[dict]:
    apps, seen = [], set()
    if not isinstance(raw, list):
        return apps
    for a in raw[:MAX_APPS]:
        if not isinstance(a, dict):
            continue
        pkg, label = _text(a.get("package", ""), 150), _text(a.get("label", ""), 60)
        if PACKAGE_RX.match(pkg) and label and pkg not in seen:
            seen.add(pkg)
            apps.append({"label": label, "package": pkg})
    return sorted(apps, key=lambda a: a["label"].lower())


def clean_call(m: dict) -> dict | None:
    """The phone's "call" message, trimmed: the caller's number only as digits, and only while it rings."""
    state = m.get("state")
    if state not in CALL_STATES:
        return None
    out: dict = {"state": state}
    if state == "ringing":
        number = re.sub(r"[\s\-().]", "", m["number"]) if isinstance(m.get("number"), str) else ""
        if CALLER_RX.match(number):
            out["number"] = number
        elif m.get("hidden") is True:
            out["hidden"] = True
        out["quiet"] = m.get("quiet") is True
    return out


def _line(v, n: int) -> str:
    """One line somebody else wrote: also without the characters that change the direction of text."""
    return re.sub(r"[\u200b\u200e\u200f\u202a-\u202e\u2060-\u2069\ufeff]", "", _text(v, n)).strip() if isinstance(v, str) else ""


def clean_note(raw) -> dict | None:
    """One notification, trimmed: {"app", "package", "title", "lines", "message" (a chat), "reply" (it takes an answer),
    "group", "at" (ms), "key"}."""
    if not isinstance(raw, dict):
        return None
    lines = raw.get("lines")
    lines = [x for x in (_line(v, 600) for v in (lines[:6] if isinstance(lines, list) else [])) if x]
    title, pkg, at = _line(raw.get("title"), 200), _line(raw.get("package"), 150), raw.get("at")
    if not (title or lines):
        return None
    return {"app": _line(raw.get("app"), 60) or pkg.rsplit(".", 1)[-1] or "app", "package": pkg, "title": title, "lines": lines,
            "message": raw.get("message") is True, "reply": raw.get("reply") is True, "group": raw.get("group") is True, "key": _line(raw.get("key"), 20),
            "at": at if isinstance(at, int) and not isinstance(at, bool) else 0}


def clean_screen(raw: dict) -> dict:
    """The text of the app on the phone's screen: {"state", "app", "pieces": [{"t": text, "c": is it a control}]}."""
    state = raw.get("state") if raw.get("state") in ("ok", "home", "locked", "off", "empty") else "empty"
    pieces = raw.get("pieces") if isinstance(raw.get("pieces"), list) else []
    pieces = [{"t": t, "c": p.get("c") is True} for p in pieces[:600] if isinstance(p, dict) and (t := _line(p.get("t"), 600))]
    return {"state": "empty" if state == "ok" and not pieces else state, "app": _line(raw.get("app"), 60),
            "pieces": pieces if state == "ok" else [], "cut": raw.get("cut") is True}


def check_command(cmd: str, args: dict | None) -> dict:
    spec = COMMANDS.get(cmd)
    if spec is None:
        raise PhoneError(f"unknown phone command '{cmd}'", "phone_bad_command")
    args = args or {}
    if set(args) - set(spec):
        raise PhoneError(f"unexpected arguments for {cmd}: {sorted(set(args) - set(spec))}", "phone_bad_command")
    if cmd in EXACTLY_ONE and sum(k in args for k in EXACTLY_ONE[cmd]) != 1:
        raise PhoneError(f"{cmd} takes exactly one of {list(EXACTLY_ONE[cmd])}", "phone_bad_command")
    for k, check in spec.items():
        if k not in args and k in OPTIONAL.get(cmd, ()):
            continue
        v = args.get(k)
        if isinstance(check, range):
            if not isinstance(v, int) or isinstance(v, bool) or v not in check:
                raise PhoneError(f"bad value for {k}", "phone_bad_command")
        elif not isinstance(v, str) or not check.match(v):
            raise PhoneError(f"bad value for {k}", "phone_bad_command")
    return args


class PhoneConn:
    def __init__(self, ws, device: dict, loop: asyncio.AbstractEventLoop) -> None:
        self.ws = ws
        self.device = device
        self.loop = loop
        self.info: dict = {}
        self.apps: list[dict] = []
        self.connected_at = time.time()
        self.last_msg = time.time()
        self.pending: dict[str, asyncio.Future] = {}
        self.app_version = ""
        self.call: dict = {"state": "idle"}  # see clean_call; "waiting": it rings while another call is on
        self.notes_on = False  # the phone was asked to pass new notifications on


class PhoneHub:
    def __init__(self, store) -> None:
        self.store = store
        self.conns: dict[str, PhoneConn] = {}  # device id -> live connection
        self.history: collections.deque = collections.deque(maxlen=HISTORY)
        self.last_seen: dict[str, dict] = {}  # device id -> last info, kept after a disconnect
        # called in the event loop when the phone starts to ring, a call starts, or it is over (announce.py)
        self.on_call: Callable[[PhoneConn], None] | None = None
        self.on_note: Callable[[PhoneConn, dict], None] | None = None  # a new notification (notes.py)
        self.chats = Chats()  # those read out lately, for "reply ..." (reply.py)

    # -- settings -------------------------------------------------------------------
    @property
    def enabled(self) -> bool:
        return bool(self.store.get_setting(SETTING_ENABLED, True))

    def set_enabled(self, on: bool) -> None:
        self.store.set_setting(SETTING_ENABLED, bool(on))

    @property
    def reads_notes(self) -> bool:
        return bool(self.store.get_setting(SETTING_NOTES, True))

    def set_reads_notes(self, on: bool) -> None:
        self.store.set_setting(SETTING_NOTES, bool(on))
        for conn in list(self.conns.values()):
            self._sync_notes(conn)

    def _sync_notes(self, conn: PhoneConn) -> None:
        """Ask the phone to pass new notifications on, or to stop: it sends none that nobody reads."""
        want = self.reads_notes and conn.info.get("can_read_notifications") is True
        if want == conn.notes_on or conn.loop is None:
            return
        conn.notes_on = want

        async def ask() -> None:
            try:
                await self.call("notify", {"state": "on" if want else "off"}, device_id=conn.device["id"])
            except PhoneError as e:  # asked again when the phone next says something about itself
                conn.notes_on = not want
                log.info("the phone did not take 'notify': %s", e.code)

        asyncio.run_coroutine_threadsafe(ask(), conn.loop)

    # -- the phone's connection -----------------------------------------------------
    async def serve(self, ws, device: dict) -> None:
        """Run one phone's WebSocket until it closes. ``ws`` is a Starlette WebSocket."""
        await ws.accept()  # accepted first, so the app sees why it is closed (a refused handshake has no code)
        if not self.enabled:
            await ws.close(code=4403, reason="phone control is turned off on the PC")
            return
        conn = PhoneConn(ws, device, asyncio.get_running_loop())
        old = self.conns.get(device["id"])
        self.conns[device["id"]] = conn
        if old is not None:
            await self._close(old, 4000, "replaced by a newer connection")
        self._log("connected", "", "ok", device=device)
        try:
            while True:
                raw = await ws.receive_text()
                conn.last_msg = time.time()
                self._on_message(conn, raw)
        except Exception as e:  # noqa: BLE001 - WebSocketDisconnect or a broken socket
            log.info("phone %s disconnected: %s", device.get("name"), type(e).__name__)
        finally:
            if self.conns.get(device["id"]) is conn:
                del self.conns[device["id"]]
                self.last_seen[device["id"]] = {"name": device.get("name"), "info": conn.info, "at": time.time()}
                self._log("disconnected", "", "ok", device=device)
            self._call_changed(conn, {"state": "idle"})
            for f in conn.pending.values():
                if not f.done():
                    f.set_exception(PhoneError("the phone disconnected", "phone_offline"))

    def _on_message(self, conn: PhoneConn, raw: str) -> None:
        if len(raw) > 512 * 1024:
            return
        try:
            m = json.loads(raw)
        except ValueError:
            return
        if not isinstance(m, dict):
            return
        kind = m.get("type")
        if kind in ("hello", "status"):
            conn.info.update(clean_info(m.get("info")))
            if kind == "hello":
                conn.app_version = _text(m.get("app_version", ""), 20)
            self._sync_notes(conn)
        elif kind == "apps":
            conn.apps = clean_apps(m.get("apps"))
        elif kind == "call":
            if (call := clean_call(m)) is not None:
                self._call_changed(conn, call)
        elif kind == "notification":
            if conn.notes_on and self.on_note is not None and (note := clean_note(m.get("note"))) is not None:
                self.on_note(conn, {**note, "quiet": m.get("quiet") is True})
        elif kind == "result":
            f = conn.pending.pop(str(m.get("id", "")), None)
            if f is None or f.done():
                return
            if m.get("ok") is True:
                res = m.get("result")
                f.set_result(res if isinstance(res, dict) else {})
            else:
                code = _text(m.get("code", ""), 40)
                f.set_exception(PhoneError(_text(m.get("error", "the phone could not do that"), 200),
                                           "phone_" + code if code and not code.startswith("phone_") else
                                           (code or "phone_failed")))

    def _call_changed(self, conn: PhoneConn, call: dict) -> None:
        prev, conn.call = conn.call, call
        if call["state"] == "ringing":
            call["waiting"] = prev["state"] == "active" or prev.get("waiting", False)
        # the number can come a moment after the first ring: that is not a new call
        if call["state"] != prev["state"] and self.on_call is not None:
            self.on_call(conn)

    def call_state(self) -> str:
        """"ringing", "active" (a call is on, even if another one is waiting) or "idle", over every phone."""
        states = {"active" if c.call.get("waiting") else c.call["state"] for c in self.conns.values()}
        return next((s for s in CALL_STATES if s in states), "idle")

    # -- commands -------------------------------------------------------------------
    def phone(self, device_id: str | None = None) -> PhoneConn:
        if not self.enabled:
            raise PhoneError("Phone control is turned off in KOCHERLA.", "phone_off")
        if device_id:
            c = self.conns.get(device_id)
        else:
            c = max(self.conns.values(), key=lambda x: x.connected_at, default=None)
        if c is None:
            raise PhoneError("Your phone is not connected. Open the KOCHERLA Companion app on it.", "phone_offline")
        return c

    async def call(self, cmd: str, args: dict | None = None, timeout: float = CALL_TIMEOUT_S,
                   device_id: str | None = None) -> dict:
        args = check_command(cmd, args)
        conn = self.phone(device_id)
        rid = uuid.uuid4().hex[:12]
        fut = conn.loop.create_future()
        conn.pending[rid] = fut
        t0 = time.monotonic()
        try:
            await conn.ws.send_text(json.dumps({"type": "cmd", "id": rid, "cmd": cmd, "args": args}))
            res = await asyncio.wait_for(fut, timeout)
        except asyncio.TimeoutError:
            self._log(cmd, args, "timeout", device=conn.device)
            raise PhoneError("The phone did not answer in time.", "phone_timeout") from None
        except PhoneError as e:
            self._log(cmd, args, "error", str(e), device=conn.device)
            raise
        except Exception as e:  # noqa: BLE001 - the socket broke while sending
            self._log(cmd, args, "error", str(e), device=conn.device)
            raise PhoneError("The phone disconnected.", "phone_offline") from e
        finally:
            conn.pending.pop(rid, None)
        if isinstance(res.get("info"), dict):
            conn.info.update(clean_info(res["info"]))
        if cmd == "list_apps":
            conn.apps = clean_apps(res.get("apps"))
        self._log(cmd, args, "ok", _text(res.get("state", ""), 40), device=conn.device,
                  ms=round((time.monotonic() - t0) * 1000))
        return res

    def drop_pending(self) -> int:
        """The emergency stop: stop waiting for the phone's answers. A command it already got may still run there."""
        n = 0
        for conn in list(self.conns.values()):
            for fut in list(conn.pending.values()):
                if not fut.done():
                    n += 1
                    conn.loop.call_soon_threadsafe(
                        lambda f=fut: None if f.done() else f.set_exception(PhoneError("Automation is stopped.",
                                                                                       "automation_stopped")))
        return n

    def rung(self) -> list[PhoneConn]:
        """The phones that ring right now because they are looked for ("where's my phone?"), not for a call."""
        return [c for c in list(self.conns.values()) if c.info.get("ringing") is True]

    def hush(self) -> int:
        """The emergency stop: tell them to be quiet, without waiting for the answer."""
        async def ask(conn: PhoneConn) -> None:
            try:
                await self.call("ring", {"state": "off"}, device_id=conn.device["id"])
            except PhoneError as e:  # it ends by itself after two minutes
                log.info("the phone did not take 'ring off': %s", e.code)

        rung = self.rung()
        for conn in rung:
            asyncio.run_coroutine_threadsafe(ask(conn), conn.loop)
        return len(rung)

    def call_sync(self, cmd: str, args: dict | None = None, timeout: float = CALL_TIMEOUT_S, device_id: str | None = None) -> dict:
        """For the action engine, whose tools run in worker threads."""
        conn = self.phone(device_id)
        fut = asyncio.run_coroutine_threadsafe(self.call(cmd, args, timeout, conn.device["id"]), conn.loop)
        try:
            return fut.result(timeout + 2)
        except TimeoutError:
            fut.cancel()
            raise PhoneError("The phone did not answer in time.", "phone_timeout") from None

    def find_app(self, name: str) -> dict:
        """The installed app the user named ("Instagram", "insta", "whats app")."""
        apps = self.phone().apps
        if not apps:
            raise PhoneError("The phone has not sent its app list yet.", "phone_no_apps")
        want = re.sub(r"[^\w]+", "", name.lower())
        if not want:
            raise PhoneError("Which app?", "phone_app_not_found")
        norm = {re.sub(r"[^\w]+", "", a["label"].lower()): a for a in apps}
        if want in norm:
            return norm[want]
        starts = [a for k, a in norm.items() if k.startswith(want) and len(want) >= 3]
        if len(starts) == 1:
            return starts[0]
        close = difflib.get_close_matches(want, list(norm), n=1, cutoff=0.8)
        if close:
            return norm[close[0]]
        raise PhoneError(f"There is no app called {name} on your phone.", "phone_app_not_found")

    # -- disconnect -----------------------------------------------------------------
    async def _close(self, conn: PhoneConn, code: int, reason: str) -> None:
        try:
            await conn.ws.close(code=code, reason=reason)
        except Exception:  # noqa: BLE001
            pass

    async def disconnect_all(self, reason: str = "disconnected from the PC") -> int:
        conns = list(self.conns.values())
        for c in conns:
            await self._close(c, 4403, reason)
        return len(conns)

    # -- state ----------------------------------------------------------------------
    def _log(self, action: str, args, status: str, detail: str = "", device: dict | None = None, ms: int | None = None):
        self.history.appendleft({"at": time.time(), "action": action, "args": {} if action in PRIVATE else args or {}, "status": status,
                                 "detail": detail, "device": (device or {}).get("name", ""), "ms": ms})

    def status(self, paired: list[dict] | None = None) -> dict:
        """``paired``: the phones that are paired with this PC, so that one that has not been here since the start is
        shown as not connected, instead of missing."""
        phones = [{"id": d, "name": c.device.get("name", ""), "connected": True, "since": c.connected_at,
                   "app_version": c.app_version, "info": c.info, "apps": len(c.apps)} for d, c in self.conns.items()]
        for d, v in self.last_seen.items():
            if d not in self.conns:
                phones.append({"id": d, "name": v["name"], "connected": False, "since": v["at"], "info": v["info"],
                               "apps": 0, "app_version": ""})
        known = {p["id"] for p in phones}
        away = sorted((d for d in paired or [] if d["id"] not in known), key=lambda d: -d["last_seen"])
        phones += [{"id": d["id"], "name": d["name"], "connected": False, "since": d["last_seen"], "info": {}, "apps": 0,
                    "app_version": ""} for d in away]
        return {"enabled": self.enabled, "phones": phones, "history": list(self.history), "reads_notes": self.reads_notes}

    def apps(self) -> list[dict]:
        try:
            return self.phone().apps
        except PhoneError:
            return []

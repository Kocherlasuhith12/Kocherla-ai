"""The security centre: the one place that knows who is connected, what is allowed and what was refused.

* **Devices.** Paired devices, their open connections and their pairing history. A device can be blocked
  (it stays paired, but is refused), allowed again, limited, or removed.
* **Permissions.** Every action goes through the action engine (backend/tools/registry.py), which asks
  ``refusal`` and ``must_ask`` here. A rule can only make KOCHERLA stricter: an action that always asks
  first asks whatever the settings say.
* **Emergency stop.** ``stop_all`` halts automation and keeps it halted, also after a restart, until the
  owner resumes it on this computer.
* **Events.** Refused connections, bursts of actions and the like, counted together, so a phone that
  retries every minute is one line and not sixty.

It sees only what reaches KOCHERLA: connections to its own two ports, actions it was asked to do and, if
the owner turns that on, which programs Windows says are using the camera or microphone. It does not watch
the network, read other programs' data or look at what is typed.
"""
from __future__ import annotations

import asyncio
import collections
import logging
import re
import threading
import time
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

from ..lan.pairing import PERMISSIONS, Pairing
from . import sensors
from .context import current_device, device_may

log = logging.getLogger("kocherla.security")

# -- permissions -----------------------------------------------------------------------------------
# Action categories (Tool.category) the owner can set to "allow", "ask" or "block" on the Security page.
CATEGORIES = {
    "apps": "Open and close apps",
    "desktop": "Windows, typing, screenshots, lock and power",
    "system": "Volume and brightness",
    "files": "Files in the folders you approved",
    "messages": "WhatsApp messages and saved contacts",
    "phone": "Your phone",
    "media": "Music",
    "online": "Internet: search, weather, news, YouTube, Spotify, Gmail",
    "shopping": "Food and grocery searches",
    "routines": "Routines",
}
MODES = ("allow", "ask", "block")
# never limited: the time and sums, the security commands themselves
ALWAYS = {"info", "security"}
LOCAL_DATA = {"productivity"}  # notes, reminders and tasks: a device needs the "data" permission
# still possible while automation is stopped: these only look, or make things safer
STOPPED_OK = {"phone_end_call", "phone_lock", "lock_pc", "power_cancel", "phone_status", "phone_who_calling",
              "phone_stop_ringing", "phone_list_apps", "media_status", "window_list", "list_routines", "spotify_now_playing"}
# never asked about, also where the owner chose "ask": it only ends the ringing that "where's my phone?" began
UNASKED = {"phone_stop_ringing"}
RESUME = "resume automations"

# -- policies ---------------------------------------------------------------------------------------
POLICIES = {
    "show_alerts": True,  # a card in the KOCHERLA window
    "speak_alerts": False,  # say it too, when nobody is talking to KOCHERLA
    "watch_sensors": False,  # tell when a program uses the camera or microphone for the first time
    "remove_unused_days": 0,  # unpair devices not used for this long; 0 = never
}
UNUSED_CHOICES = (0, 30, 60, 90, 180)

S_STOP, S_MODES, S_POLICIES = "security_stop", "security_permissions", "security_policies"
S_SENSORS, S_SINCE = "security_sensor_known", "security_watch_since"

# -- events -------------------------------------------------------------------------------------------
GROUP_S = 30 * 60  # refusals from the same place within this time are one event
WRITE_EVERY_S = 5.0
MAX_GROUPS = 40  # above this, new sources are counted together ("many")
BURST_N, BURST_S = 30, 60.0  # the busiest minute of the owner's own use had 14 actions (2026-12-31)
REFUSED_N, REFUSED_S = 8, 600.0
ACTIVE_S = 90.0  # a device without an open connection counts as connected this long after a request
ALERTS = ("notice", "warning")  # shown as a card; "info" is only listed
# asked for by browsers by themselves: not somebody trying to get in
_BROWSER_EXTRAS = re.compile(r"^/(?:favicon\.\w+|apple-touch-icon[\w.-]*|robots\.txt|manifest\.\w+|\.well-known/.*)$")
SESSION_KINDS = {"/ws/voice": "voice", "/ws/phone": "phone", "/ws/music": "music"}


def device_label(user_agent: str) -> str:
    """What kind of device a request says it is, from a fixed list: the text itself is not kept."""
    ua = user_agent.lower()
    for word, label in (("iphone", "an iPhone"), ("ipad", "an iPad"), ("android", "an Android device"),
                        ("okhttp", "an Android app"), ("windows", "a Windows PC"), ("macintosh", "a Mac or iPad"),
                        ("linux", "a Linux computer"), ("curl", "a program"), ("python", "a program"),
                        ("postman", "a program")):
        if word in ua:
            return label
    return "an unknown device"


def clean_host(origin: str) -> str:
    """The site name in an Origin header, or "" (it is text from outside)."""
    m = re.match(r"^[a-z][a-z0-9+.-]{0,20}://([a-z0-9.-]{1,60})(?::\d{1,5})?$", origin.strip().lower())
    return m.group(1) if m else ""


class SecurityError(RuntimeError):
    def __init__(self, message: str, code: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass
class Session:
    """One open connection."""
    kind: str  # voice | phone | music
    device: dict | None  # None: this computer
    address: str
    close: Callable[[int, str], Awaitable[None]] | None = None
    since: float = field(default_factory=time.time)
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:10])

    def to_dict(self) -> dict:
        d = self.device
        return {"id": self.id, "kind": self.kind, "since": self.since, "address": self.address,
                "device_id": d["id"] if d else None, "device": d["name"] if d else None}


class SecurityCenter:
    def __init__(self, store, clock: Callable[[], float] = time.time) -> None:
        self.store = store
        self.clock = clock
        self.pairing = Pairing(store, clock)
        self.loop: asyncio.AbstractEventLoop | None = None  # the server's, set when it starts
        self.sessions: dict[str, Session] = {}
        self.active: dict[str, float] = {}  # device id -> its last page request
        self.seen_at: dict[str, tuple[float, str]] = {}  # device id -> (last time it was here, address)
        self.halts: list[Callable[[], str | None]] = []  # run by the emergency stop; each says what it stopped
        self.on_alert: Callable[[dict], None] | None = None
        self._lock = threading.RLock()
        self._groups: dict[tuple[str, str], dict] = {}
        self._acts: dict[str, collections.deque] = {}
        self._refused: collections.deque = collections.deque(maxlen=REFUSED_N)
        if store.get_setting(S_SINCE) is None:
            store.set_setting(S_SINCE, clock())
        self._sync_history()

    # -- emergency stop -------------------------------------------------------------------------------
    @property
    def stopped(self) -> dict | None:
        """{"at", "by"} while automation is stopped, else None."""
        return self.store.get_setting(S_STOP, None) or None

    def stop_all(self, by: str = "this computer") -> dict:
        """Halt automation now. Safe to call twice."""
        already = self.stopped is not None
        if not already:
            self.store.set_setting(S_STOP, {"at": self.clock(), "by": by})
        done = []
        for halt in self.halts:
            try:
                if said := halt():
                    done.append(said)
            except Exception as e:  # noqa: BLE001 - one part failing must not keep the others running
                log.warning("emergency stop: %s", e)
                done.append(f"failed: {type(e).__name__}")
        if not already:
            self.record("emergency_stop", "notice", by, {"by": by, "stopped": done}, seen=True)
        return {"stopped": True, "already": already, "halted": done, "verified": self.stopped is not None,
                "verification": "automation is stopped"}

    def resume(self) -> dict:
        from ..actions import desktop

        was = self.stopped
        self.store.set_setting(S_STOP, None)
        desktop.HALT.clear()
        if was:
            self.record("resumed", "info", "", {"after_s": round(self.clock() - was["at"])}, seen=True)
        return {"stopped": False, "was_stopped": was is not None, "verified": self.stopped is None,
                "verification": "automation is on"}

    # -- permissions, asked by the action engine for every action ----------------------------------------
    def modes(self) -> dict[str, str]:
        saved = self.store.get_setting(S_MODES, {}) or {}
        return {c: saved[c] if saved.get(c) in MODES else "allow" for c in CATEGORIES}

    def set_modes(self, changes: dict[str, str]) -> dict[str, str]:
        bad = [c for c, m in changes.items() if c not in CATEGORIES or m not in MODES]
        if bad:
            raise ValueError(f"unknown permission: {bad}")
        new = {**self.modes(), **changes}
        self.store.set_setting(S_MODES, new)
        return new

    def refusal(self, tool, args: dict) -> tuple[str, str] | None:
        """Why this action may not run now: (code, message), or None when it may."""
        if tool.category in ALWAYS:
            return None
        if self.stopped and tool.category not in LOCAL_DATA and tool.name not in STOPPED_OK and not (
                tool.name in ("media_control", "phone_media", "youtube_control") and args.get("action") in ("pause", "stop")):
            return "automation_stopped", f"Automation is stopped. Say “{RESUME}” on your computer to turn it back on."
        need = "data" if tool.category in LOCAL_DATA else "actions"
        if not device_may(need):
            return "device_not_allowed", "This device may not do that. You can allow it on your computer, on the Security page."
        if self.modes().get(tool.category) == "block":
            return "permission_blocked", (f"“{CATEGORIES[tool.category]}” is blocked. You can allow it on the Security page.")
        return None

    def must_ask(self, tool, origin: str) -> bool:
        """Ask first although the action itself would not. A click in the app on this computer is already
        the owner's own yes."""
        if tool.name in UNASKED or origin in ("ui", "media_key") and current_device.get() is None:
            return False
        return self.modes().get(tool.category) == "ask"

    # -- policies -----------------------------------------------------------------------------------------
    def policies(self) -> dict:
        saved = self.store.get_setting(S_POLICIES, {}) or {}
        return {k: saved.get(k, v) for k, v in POLICIES.items()}

    def set_policies(self, changes: dict) -> dict:
        for k, v in changes.items():
            if k not in POLICIES:
                raise ValueError(f"unknown policy: {k}")
            if k == "remove_unused_days":
                if isinstance(v, bool) or v not in UNUSED_CHOICES:
                    raise ValueError(f"remove_unused_days must be one of {list(UNUSED_CHOICES)}")
            elif not isinstance(v, bool):
                raise ValueError(f"{k} must be true or false")
        before = self.policies()
        new = {**before, **changes}
        self.store.set_setting(S_POLICIES, new)
        if new["watch_sensors"] and not before["watch_sensors"]:
            # start from what has used them until now; only a program that is new after this is told
            self.store.set_setting(S_SENSORS, sorted({f"{u['sensor']}:{u['app']}" for u in sensors.uses()}))
        return new

    # -- connections ----------------------------------------------------------------------------------------
    def open_session(self, path: str, device: dict | None, address: str, close=None) -> Session:
        s = Session(SESSION_KINDS.get(path, "page"), device, address, close, self.clock())
        with self._lock:
            self.sessions[s.id] = s
        if device:
            self.seen_at[device["id"]] = (s.since, address)
        return s

    def close_session(self, s: Session) -> None:
        with self._lock:
            self.sessions.pop(s.id, None)
        if s.device:
            self.seen_at[s.device["id"]] = (self.clock(), s.address)

    def device_active(self, device: dict, address: str) -> None:
        """A page of this device asked for something."""
        now = self.clock()
        self.active[device["id"]] = now
        self.seen_at[device["id"]] = (now, address)

    def _device_sessions(self, dev_id: str) -> list[Session]:
        with self._lock:
            return [s for s in self.sessions.values() if s.device and s.device["id"] == dev_id]

    def devices(self) -> list[dict]:
        """Every paired device, with what it has open now. The connected ones come first."""
        now, out = self.clock(), []
        for d in self.pairing.devices():
            open_now = self._device_sessions(d["id"])
            at, address = self.seen_at.get(d["id"], (0.0, ""))
            connected = not d["blocked"] and (bool(open_now) or now - self.active.get(d["id"], 0.0) < ACTIVE_S)
            out.append({**d, "connected": connected, "sessions": [s.to_dict() for s in open_now],
                        "address": address, "last_seen": max(d.get("last_seen") or 0, at)})
        return sorted(out, key=lambda d: (not d["connected"], -d["last_seen"]))

    def local_sessions(self) -> list[dict]:
        with self._lock:
            return [s.to_dict() for s in self.sessions.values() if s.device is None]

    async def _close_all(self, sessions: list[Session], code: int, reason: str) -> None:
        for s in sessions:
            if s.close is not None:
                await s.close(code, reason)

    def _cut_off(self, dev_id: str, code: int, reason: str, wait_s: float = 4.0) -> bool:
        """Close everything this device has open. From a worker thread: also waits until it is closed.
        True: nothing of it is open any more."""
        todo = self._device_sessions(dev_id)
        if not todo or self.loop is None:
            return not todo
        try:
            here = asyncio.get_running_loop()
        except RuntimeError:
            here = None
        if here is self.loop:
            task = here.create_task(self._close_all(todo, code, reason))
            task.add_done_callback(lambda t: t.exception())
            return False
        asyncio.run_coroutine_threadsafe(self._close_all(todo, code, reason), self.loop)
        end = time.monotonic() + wait_s
        while self._device_sessions(dev_id) and time.monotonic() < end:
            time.sleep(0.05)
        return not self._device_sessions(dev_id)

    def end_session(self, session_id: str) -> bool:
        """Close one connection of a paired device. It may connect again; blocking the device stops that."""
        s = self.sessions.get(session_id)
        if s is None or s.device is None or self.loop is None:
            return False
        asyncio.run_coroutine_threadsafe(self._close_all([s], 4000, "closed on the PC"), self.loop)
        return True

    # -- devices -----------------------------------------------------------------------------------------------
    def find_device(self, name: str = "") -> dict:
        """The paired device the owner named ("the iPad", "my phone"). Without a name: the one that is
        asking, else the only one connected."""
        devs = self.devices()
        asking = current_device.get()
        if not name:
            if asking:
                return next((d for d in devs if d["id"] == asking["id"]), None) or {**asking, "connected": True}
            live = [d for d in devs if d["connected"]]
            if len(live) == 1:
                return live[0]
            if not live:
                raise SecurityError("No paired device is connected right now.", "sec_none_connected")
            raise SecurityError("Which one? " + ", ".join(d["name"] for d in live), "sec_which_device")
        want = re.sub(r"[^\w]+", " ", name.lower()).strip()
        phones = [d for d in devs if d["kind"] == "android_app"]
        exact = [d for d in devs if re.sub(r"[^\w]+", " ", d["name"].lower()).strip() == want]
        part = [d for d in devs if want in re.sub(r"[^\w]+", " ", d["name"].lower())]
        kind = (phones if want in ("phone", "mobile", "android phone", "android", "cell phone") else
                [d for d in devs if d["kind"] == "browser"] if want in ("tablet", "ipad") else [])
        for found in (exact, part, kind):
            if len(found) == 1:
                return found[0]
            if len(found) > 1:
                live = [d for d in found if d["connected"]]
                if len(live) == 1:
                    return live[0]
                raise SecurityError("Which one? " + ", ".join(d["name"] for d in found), "sec_which_device")
        raise SecurityError(f"No paired device is called {name}.", "sec_no_such_device")

    def disconnect(self, dev_id: str) -> dict:
        """Cut a device off and refuse it until it is allowed again. It stays paired."""
        dev = self.pairing.set_blocked(dev_id, True)
        if dev is None:
            raise SecurityError("There is no such device.", "sec_no_such_device")
        closed = self._cut_off(dev_id, 4403, "disconnected on the PC")
        self.active.pop(dev_id, None)
        self._history(dev, "disconnected")
        self.record("device_disconnected", "info", dev_id, {"device": dev["name"]}, seen=True)
        now = self.pairing.get(dev_id)
        return {"device": dev["name"], "id": dev_id, "verified": bool(now and now["blocked"]),
                "verification": "its connections are closed and new ones are refused" if closed else
                "new connections are refused; the open one is closing"}

    def allow(self, dev_id: str) -> dict:
        dev = self.pairing.set_blocked(dev_id, False)
        if dev is None:
            raise SecurityError("There is no such device.", "sec_no_such_device")
        self._history(dev, "allowed")
        return {"device": dev["name"], "id": dev_id, "kind": dev["kind"], "verified": not dev["blocked"],
                "verification": "it may connect again"}

    def set_device_permissions(self, dev_id: str, changes: dict[str, bool]) -> dict:
        before = self.pairing.get(dev_id)
        if before is None:
            raise SecurityError("There is no such device.", "sec_no_such_device")
        if before["kind"] != "browser":
            raise SecurityError("The Companion app only has the phone connection.", "sec_not_a_browser")
        dev = self.pairing.set_permissions(dev_id, changes)
        diff = [f"{p}: {'on' if dev['permissions'][p] else 'off'}" for p in PERMISSIONS
                if dev["permissions"][p] != before["permissions"][p]]
        if diff:
            self._history(dev, "permissions", ", ".join(diff))
            self._cut_off(dev_id, 4000, "permissions changed", wait_s=0.0)  # it connects again with the new ones
        return dev

    def paired(self, dev: dict, address: str) -> None:
        """A device was paired with a code from this computer."""
        self._history(dev, "paired")
        with self._lock:  # its tries just before that were the owner setting it up
            for (kind, who), g in list(self._groups.items()):
                if kind == "unknown_device" and who == address:
                    g.update(severity="info", seen=True, dirty=True)
                    g["data"]["then_paired"] = dev["name"]
                    self._write(g)
                    del self._groups[(kind, who)]
        self.record("device_paired", "notice", dev["id"], {"device": dev["name"], "address": address})

    def remove(self, dev_id: str, why: str = "removed") -> dict | None:
        dev = self.pairing.remove(dev_id)
        if dev is None:
            return None
        self._cut_off(dev_id, 4401, "device removed", wait_s=0.0)
        self.active.pop(dev_id, None)
        self._history(dev, why)
        return dev

    def _history(self, dev: dict, event: str, detail: str = "", ts: float | None = None) -> None:
        self.store.add_device_history(self.clock() if ts is None else ts, dev["id"], dev["name"],
                                      dev.get("kind", "browser"), event, detail)

    def _sync_history(self) -> None:
        """Devices paired or removed before this history existed: the action log and the devices know when."""
        try:
            rows = self.store.device_history(1)
            if not rows:
                import json

                for a in reversed(self.store.audit_entries(100_000)):
                    if a["tool"] in ("lan_device_paired", "lan_device_removed"):
                        args = json.loads(a["args"] or "{}")
                        kind = args.get("kind", "browser") if a["tool"].endswith("paired") else ""
                        self.store.add_device_history(a["ts"], "", args.get("device", ""), kind,
                                                      a["tool"].rsplit("_", 1)[1], "")
            known = self.store.device_history(10_000)
            for d in self.pairing.devices():
                if not any(h["device_id"] == d["id"] or (h["event"] == "paired" and h["name"] == d["name"] and
                                                         abs(h["ts"] - d["paired_at"]) < 10) for h in known):
                    self._history(d, "paired", ts=d["paired_at"])
        except (AttributeError, ValueError) as e:  # a store without these tables (tests)
            log.debug("no pairing history: %s", e)

    def history(self) -> list[dict]:
        self._sync_history()
        return self.store.device_history()

    # -- events ---------------------------------------------------------------------------------------------------
    def record(self, kind: str, severity: str, who: str, data: dict, seen: bool = False, group: bool = False) -> dict:
        """Write an event down. ``group``: the same kind from the same source soon after is counted, not repeated."""
        now = self.clock()
        with self._lock:
            if group:
                if (kind, who) not in self._groups and len(self._groups) >= MAX_GROUPS:
                    who, data = "many", {**data, "address": "", "many": True}
                g = self._groups.get((kind, who))
                if g is not None and now - g["last_ts"] < GROUP_S:
                    g["count"] += 1
                    g["last_ts"] = now
                    g["dirty"] = True
                    if now - g["written"] >= WRITE_EVERY_S:
                        self._write(g)
                    return g
            e = {"kind": kind, "severity": severity, "who": who, "data": data, "count": 1, "ts": now, "last_ts": now,
                 "seen": seen or severity not in ALERTS, "written": now, "dirty": False}
            e["id"] = self.store.add_event(now, kind, severity, data, e["seen"])
            if group:
                self._groups[(kind, who)] = e
        log.info("security event: %s (%s)", kind, severity)  # no names or addresses in the log file
        if severity in ALERTS and not e["seen"] and self.on_alert is not None:
            try:
                self.on_alert(e)
            except Exception as err:  # noqa: BLE001 - telling about it must not break what is running
                log.warning("security alert not announced: %s", err)
        return e

    def _write(self, g: dict) -> None:
        self.store.update_event(g["id"], g["last_ts"], g["count"], g["severity"], g["data"], g["seen"])
        g.update(written=self.clock(), dirty=False)

    def flush(self) -> None:
        now = self.clock()
        with self._lock:
            for key, g in list(self._groups.items()):
                if g["dirty"]:
                    self._write(g)
                if now - g["last_ts"] >= GROUP_S:
                    del self._groups[key]

    def events(self, limit: int = 100, since: float = 0.0) -> list[dict]:
        self.flush()
        return self.store.events(limit, since)

    def forget_events(self) -> None:
        """The owner erased their data: start counting afresh."""
        with self._lock:
            self._groups.clear()
        self.store.set_setting(S_SINCE, self.clock())

    def mark_seen(self) -> int:
        with self._lock:
            self.flush()
            for g in self._groups.values():
                g["seen"] = True
            return self.store.mark_events_seen()

    # -- what is noticed ----------------------------------------------------------------------------------------------
    def network_refused(self, reason: str, dev: dict | None, address: str, user_agent: str, path: str, method: str,
                        token: str | None) -> None:
        """The home-network listener refused a request (backend/lan/guard.py)."""
        if _BROWSER_EXTRAS.match(path):
            return
        data = {"address": address, "device": device_label(user_agent)}
        if dev is not None:
            if dev["blocked"]:
                self.record("blocked_device", "info", dev["id"], {**data, "device": dev["name"]}, group=True)
            elif method not in ("GET", "HEAD", "OPTIONS") or path.startswith("/ws/"):
                # its page only asking for a status it may not have is not worth a line
                self.record("device_overreach", "info", dev["id"], {**data, "device": dev["name"]}, group=True)
        elif reason == "not paired" and (name := self.pairing.was_removed(token)):
            self.record("removed_device", "info", f"removed:{name}", {**data, "device": name}, group=True)
        elif reason in ("host not allowed", "origin not allowed"):
            self.record("wrong_address", "warning", address, data, group=True)
        else:
            self.record("unknown_device", "warning", address, data, group=True)

    def bad_pairing_code(self, address: str, user_agent: str) -> None:
        self.record("bad_pair_code", "warning", address, {"address": address, "device": device_label(user_agent)},
                    group=True)

    def local_refused(self, reason: str, origin: str, port: int) -> None:
        """The listener on this computer refused a request (backend/security/guard.py). Runs in a worker
        thread, before the refusal is sent: afterwards the program may be gone and have no name any more."""
        if reason == "origin not allowed" or reason == "host not allowed":
            site = clean_host(origin)
            self.record("web_page", "warning", site or "a web page", {"site": site}, group=True)
            return
        with self._lock:
            known = next((g for (k, _), g in self._groups.items()
                          if k == "local_program" and self.clock() - g["last_ts"] < 2.0), None)
        if known is not None:  # tries in quick succession: finding the name again each time is not worth it
            self.record("local_program", "warning", known["who"], known["data"], group=True)
            return
        app = sensors.program_on_port(port)
        self.record("local_program", "warning", app or "a program", {"app": app}, group=True)

    def on_audit(self, tool: str, status: str, origin: str, confirmed: bool) -> None:
        """Called for every line of the action history: a burst of actions or of refusals is unusual."""
        if status == "setting" or origin in ("settings", "network"):
            return
        now = time.monotonic()
        dev = current_device.get()
        who = dev["name"] if dev else origin.split(":")[0]
        data = {"device": dev["name"] if dev else "", "origin": origin.split(":")[0]}
        if status in ("rejected", "blocked"):
            with self._lock:
                self._refused.append(now)
                many = len(self._refused) == REFUSED_N and now - self._refused[0] < REFUSED_S
                if many:
                    self._refused.clear()
            if many:
                self.record("many_refused", "warning", who, {**data, "n": REFUSED_N}, group=True)
        elif status in ("ok", "unverified", "error"):
            with self._lock:
                acts = self._acts.setdefault(who, collections.deque(maxlen=BURST_N))
                acts.append(now)
                burst = len(acts) == BURST_N and now - acts[0] < BURST_S
                if burst:
                    acts.clear()
            if burst:
                self.record("action_burst", "warning", who, {**data, "n": BURST_N}, group=True)

    def check_sensors(self) -> None:
        """Programs that use the camera or microphone for the first time since the owner turned this on."""
        if not self.policies()["watch_sensors"]:
            return
        known = set(self.store.get_setting(S_SENSORS, []) or [])
        new = [u for u in sensors.uses() if f"{u['sensor']}:{u['app']}" not in known]
        if new:
            self.store.set_setting(S_SENSORS, sorted(known | {f"{u['sensor']}:{u['app']}" for u in new}))
        for u in new:
            self.record("sensor_use", "warning", f"{u['sensor']}:{u['app']}", {"app": u["app"], "sensor": u["sensor"]})

    def housekeeping(self) -> None:
        """Every few seconds, in a worker thread."""
        self.flush()
        self.check_sensors()
        days = self.policies()["remove_unused_days"]
        if days:
            for d in self.devices():
                if not d["connected"] and self.clock() - d["last_seen"] > days * 86400:
                    self.remove(d["id"], "expired")
                    self.record("device_expired", "notice", d["id"], {"device": d["name"], "days": days})

    # -- the whole picture ------------------------------------------------------------------------------------------------
    def level(self) -> str:
        if self.stopped:
            return "stopped"
        return "attention" if any(e["severity"] == "warning" for e in self.unseen()) else "ok"

    def unseen(self) -> list[dict]:
        return [e for e in self.events(100) if not e["seen"]]

"""The system check: the computer, and what KOCHERLA itself needs. Everything is measured when it is asked for.

A check is {"id", "state", "value", ...}. ``state``: "ok", "bad" (worth telling), or "info": it is not there, which is no
fault, such as a phone that is not connected. ``value`` is a word the page and the voice have a text for, with a number in
``n`` where there is one."""
from __future__ import annotations

import asyncio
import ctypes
import os
import sys
import threading
import time
from collections.abc import Callable
from contextvars import ContextVar

import psutil

from ..network import LOCAL, NET, NONE, SIGN_IN

ORDER = ("memory", "processor", "disk", "battery", "internet", "security", "microphone", "ai", "phone")
MEMORY_FULL, CPU_BUSY, BATTERY_LOW = 85, 90, 20  # percent
DISK_GB, DISK_SHARE = 10, 0.05  # less free than either is "nearly full"
CPU_S = 0.6
GB = 1024 ** 3

# Told of each check as soon as it is done, so the page can show them one by one
progress: ContextVar[Callable[[dict], None] | None] = ContextVar("check_progress", default=None)


def _item(name: str, state: str, value: str, n: float | None = None, **more) -> dict:
    return {"id": name, "state": state, "value": value, **({} if n is None else {"n": n}), **more}


def memory() -> dict:
    p = round(psutil.virtual_memory().percent)
    return _item("memory", "bad" if p >= MEMORY_FULL else "ok", "full", p)


def processor() -> dict:
    p = round(psutil.cpu_percent(CPU_S))
    return _item("processor", "bad" if p >= CPU_BUSY else "ok", "busy", p)


def disk() -> dict:
    d = psutil.disk_usage((os.environ.get("SystemDrive") or "C:") + "\\" if os.name == "nt" else "/")
    low = d.free < DISK_GB * GB or d.free < DISK_SHARE * d.total
    return _item("disk", "bad" if low else "ok", "free", round(d.free / GB))


def charging() -> bool:
    """The battery fills up; it may also be plugged in and full."""
    class Status(ctypes.Structure):
        _fields_ = [("line", ctypes.c_ubyte), ("flag", ctypes.c_ubyte), ("percent", ctypes.c_ubyte), ("saver", ctypes.c_ubyte),
                    ("left", ctypes.c_ulong), ("full", ctypes.c_ulong)]

    s = Status()
    return bool(sys.platform == "win32" and ctypes.WinDLL("kernel32").GetSystemPowerStatus(ctypes.byref(s)) and s.flag != 255 and s.flag & 8)


def battery(now: tuple[float, bool] | None) -> dict | None:
    if now is None:  # a computer without one
        return None
    p, plugged = round(now[0]), now[1]
    value = ("charging" if charging() else "plugged") if plugged else "left"
    return _item("battery", "bad" if p <= BATTERY_LOW and not plugged else "ok", value, p)


def internet() -> dict:
    value = {NONE: "none", LOCAL: "local", SIGN_IN: "sign_in"}.get(NET.level(), "yes")
    return _item("internet", "ok" if value == "yes" else "bad", value)


def security_health(provider: int) -> int | None:
    """Windows Security's own verdict: 0 good, 1 not watched, 2 poor, 3 switched off for a while. None: it does not say."""
    if sys.platform != "win32":
        return None
    health = ctypes.c_int(-1)
    try:
        failed = ctypes.WinDLL("wscapi").WscGetSecurityProviderHealth(provider, ctypes.byref(health))
    except (AttributeError, OSError):
        return None
    return None if failed else health.value


def security() -> dict | None:
    virus, firewall = security_health(4), security_health(1)
    if virus is None and firewall is None:
        return None
    for health, what in ((virus, "virus"), (firewall, "firewall")):
        if health:
            return _item("security", "bad", f"{what}_look" if health == 1 else f"{what}_off")
    return _item("security", "ok", "on")


def microphone_state() -> str:
    """"ready", "none", "blocked" (Windows' privacy settings) or "muted". Nothing is recorded to find out."""
    if sys.platform != "win32":
        return ""
    import winreg

    from ..security.sensors import STORE

    for path in (f"{STORE}\\microphone", f"{STORE}\\microphone\\NonPackaged"):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as k:
                if winreg.QueryValueEx(k, "Value")[0] == "Deny":
                    return "blocked"
        except OSError:
            pass
    if not ctypes.WinDLL("winmm").waveInGetNumDevs():
        return "none"
    from ..actions.system import _com

    try:
        with _com():
            from ctypes import POINTER, cast

            from comtypes import CLSCTX_ALL
            from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume

            mic = AudioUtilities.GetMicrophone()
            vol = cast(mic.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None), POINTER(IAudioEndpointVolume))
            return "muted" if vol.GetMute() else "ready"
    except Exception:  # noqa: BLE001 - there is one, but Windows does not tell its volume
        return "ready"


def microphone() -> dict | None:
    state = microphone_state()
    return _item("microphone", "ok" if state == "ready" else "bad", state) if state else None


def ai(router) -> dict:
    """Does the engine that answers questions run? It is asked itself; no question is put to the model."""
    p = router.providers.get(router.default_provider)
    if p is None:
        return _item("ai", "bad", "off")
    h = asyncio.run(p.health_check())
    sleeper = getattr(p, "sleeper", None)
    if h.available:
        return _item("ai", "ok", "asleep" if sleeper is not None and sleeper.asleep else "ready")
    return _item("ai", "info", "starting") if getattr(h, "starting", False) else _item("ai", "bad", "off")


def phone(hub, store) -> dict | None:
    """None when no phone is paired."""
    if hub is not None and hub.conns:
        return _item("phone", "ok", "connected")
    from ..lan.pairing import Pairing

    return _item("phone", "info", "away") if any(d["kind"] == "android_app" for d in Pairing(store).devices()) else None


class Checkup:
    """"Check the system": every check, and the open apps that are not being used."""

    def __init__(self, services, watch) -> None:
        self.s, self.watch = services, watch
        self.last: dict | None = None
        self._one = threading.Lock()

    def _checks(self) -> dict[str, Callable[[], dict | None]]:
        s = self.s
        return {"memory": memory, "processor": processor, "disk": disk, "battery": lambda: battery(s.monitor.battery()),
                "internet": internet, "security": security, "microphone": microphone, "ai": lambda: ai(s.router),
                "phone": lambda: phone(s.phone, s.store)}

    def run(self, apps: bool = True) -> dict:
        tell = progress.get() or (lambda item: None)
        with self._one:  # asked by voice and on the page at once: one after the other
            found: list[dict] = []
            lister = threading.Thread(target=self._list, args=(found,), name="unused-apps", daemon=True)
            if apps:
                lister.start()
            items = []
            for name, look in self._checks().items():
                try:
                    item = look()
                except Exception as e:  # noqa: BLE001 - the other checks go on; this one says that it failed
                    self.s.monitor.record_error("system_check", f"{name}: {e}")
                    item = _item(name, "info", "unknown")
                if item is not None:
                    items.append(item)
                    tell(item)
            if apps:
                lister.join(20)
            done = {"checks": items, "apps": list(found), "apps_mb": sum(a["mb"] for a in found), "at": time.time()}
            if apps:
                self.last = done
            return done

    def _list(self, found: list[dict]) -> None:
        try:
            found += self.watch.unused()
        except Exception as e:  # noqa: BLE001
            self.s.monitor.record_error("system_check", f"apps: {e}")

    def finish(self, names: list[str], end: bool) -> dict:
        r = self.watch.end(names) if end else self.watch.close(names)
        if self.last is not None:  # the page shows what is left
            gone = {a["name"] for a in r["closed"]}
            left = [a for a in self.last["apps"] if a["name"] not in gone]
            checks = [memory() if c["id"] == "memory" else c for c in self.last["checks"]]
            self.last = {**self.last, "checks": checks, "apps": left, "apps_mb": sum(a["mb"] for a in left)}
        return r

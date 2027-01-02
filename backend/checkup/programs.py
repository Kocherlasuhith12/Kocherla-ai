"""The programs that run on this computer: which are the user's apps, when each was last in front, and how to close one.

Windows keeps no record of when an app was last used, so KOCHERLA looks every few seconds which window is in front and
remembers the time. That is the program's file and a time, kept in memory only, and gone when KOCHERLA closes.

An app is listed as unused when it has a window that was not in front for IDLE_S, or runs without any window. Never listed:
Windows itself, drivers and security programs, file sync and VPNs, KOCHERLA with what it needs, programs that are working
(busy, playing sound, using the microphone or camera).

Closing asks the app's windows to close, like clicking X, so it can still ask to save work. Only ``end`` stops a program
whatever it is doing, and the action engine always asks before that."""
from __future__ import annotations

import contextlib
import os
import re
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

import psutil

from ..actions import system
from ..actions.system import IS_WINDOWS, ActionError, _wait

LOOK_S = 5.0
IDLE_S = 30 * 60.0  # a window that was not in front for so long is not being used
SETTLED_S = 120.0  # a program without a window may still be starting
SMALL_MB = 50  # smaller ones without a window are not worth a question
SAMPLE_S = 0.5
BUSY_CPU, BUSY_BYTES = 0.15, 1_000_000  # of one processor core, and read, written or sent per second
CLOSE_S, END_S = 8.0, 5.0
LISTED_S = 15 * 60.0  # the list of the last check can be answered for so long
MOST = 8

_MB = 1024 * 1024
WINDOWS_DIR = os.environ.get("SystemRoot", r"C:\Windows").lower().rstrip("\\") + "\\"
# Not apps somebody opened: parts of KOCHERLA or what it uses, and programs that run other programs.
_NOT_APPS = re.compile(r"^(?:kocherla.*|ollama.*|llama-.*|whisper-.*|python\w*|node|java\w*|deno|ruby|php|git|ssh|adb|conhost|openconsole|docker.*|"
                       r"com\.docker.*|wsl\w*|vmmem\w*|crashpad_handler|.*crash(?:handler|reporter)\w*|.*updat(?:e|er)\w*|setup|uninstall\w*)$", re.I)
# What they do is not seen in a window: protection, drivers, a connection, files being synchronised.
_KEEP = re.compile(r"avast|avg\b|mcafee|norton|symantec|gen digital|kaspersky|bitdefender|malwarebytes|\beset\b|sophos|trend micro|reasonlabs|"
                   r"reason cyber|webroot|f-secure|withsecure|quick heal|k7 comp|crowdstrike|sentinelone|defender|\bintel\b|nvidia|"
                   r"advanced micro|\bamd\b|realtek|synaptics|\belan\b|\bhp\b|hewlett|\bomen\b|\bdell\b|lenovo|asus|\bacer\b|micro-star|logitech|logi\b|razer|"
                   r"qualcomm|mediatek|goodix|dolby|waves audio|conexant|\bdts\b|nahimic|fxsound|steelseries|corsair|elgato|wacom|"
                   r"\bvpn\b|proton|wireguard|openvpn|tailscale|zerotier|cloudflare|onedrive|dropbox|google drive|drivefs|icloud|"
                   r"1password|bitwarden|keepass|powertoys|autohotkey|screen reader|nvaccess", re.I)
# Microsoft's own packages run in the background as part of Windows, except these
_MS_APPS = re.compile(r"\\windowsapps\\(?!microsoft\.|microsoftwindows\.)|\\windowsapps\\(?:msteams_|microsoft\.(?:outlookforwindows|skypeapp|copilot)_)", re.I)
_HELPER = "msedgewebview2.exe"  # shows web pages inside another program, and belongs to that one


@dataclass
class App:
    """One app with all its programs: a browser or chat app runs as many."""
    key: str  # the file of its main program, in lower case
    name: str
    procs: list[psutil.Process] = field(default_factory=list)
    windows: list[int] = field(default_factory=list)
    mb: int = 0
    started: float = 0.0
    files: set[str] = field(default_factory=set)


# -- what Windows says ------------------------------------------------------------------------------------------------
def file_text(exe: str) -> dict[str, str]:
    """{"FileDescription", "ProductName", "CompanyName"} from the program's file, as Explorer shows them."""
    if exe in _TEXTS:
        return _TEXTS[exe]
    import ctypes
    from ctypes import wintypes

    out = {"FileDescription": "", "ProductName": "", "CompanyName": ""}
    with contextlib.suppress(Exception):
        v = ctypes.WinDLL("version")
        if size := v.GetFileVersionInfoSizeW(exe, None):
            buf = ctypes.create_string_buffer(size)
            v.GetFileVersionInfoW(exe, 0, size, buf)
            ptr, n = ctypes.c_void_p(), wintypes.UINT()
            if v.VerQueryValueW(buf, "\\VarFileInfo\\Translation", ctypes.byref(ptr), ctypes.byref(n)) and n.value:
                lang, cp = ctypes.cast(ptr, ctypes.POINTER(wintypes.WORD * 2)).contents
                for k in out:
                    if v.VerQueryValueW(buf, f"\\StringFileInfo\\{lang:04x}{cp:04x}\\{k}", ctypes.byref(ptr), ctypes.byref(n)) and n.value:
                        out[k] = ctypes.wstring_at(ptr, n.value).strip("\x00 ")
    _TEXTS[exe] = out
    return out


_TEXTS: dict[str, dict[str, str]] = {}


def app_name(exe: str) -> str:
    """"Microsoft Teams". The product's name when the description only adds to it ("Steam Client Bootstrapper")."""
    t = file_text(exe)
    what, product = t["FileDescription"], t["ProductName"]
    if product and what.lower().startswith(product.lower() + " "):
        what = product
    what = re.sub(r"[®™©]|\s*\((?:R|TM)\)|\.exe$", "", what or product, flags=re.I).strip()
    return what[:40] or Path(exe).stem.replace("_", " ").title()[:40]


def in_front() -> int:
    """The program (its number) whose window is in front, or 0."""
    if not IS_WINDOWS:
        return 0
    import ctypes
    from ctypes import wintypes

    u, pid = ctypes.WinDLL("user32"), wintypes.DWORD()
    u.GetForegroundWindow.restype = wintypes.HWND
    u.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    u.GetWindowThreadProcessId(u.GetForegroundWindow(), ctypes.byref(pid))
    return int(pid.value)


def own_session() -> set[int]:
    """The programs of this user's desktop. Services and other users' programs are left alone."""
    if not IS_WINDOWS:
        return set()
    import ctypes
    from ctypes import wintypes

    k, sid, out = ctypes.WinDLL("kernel32"), wintypes.DWORD(), set()
    k.ProcessIdToSessionId(os.getpid(), ctypes.byref(sid))
    own = sid.value
    for pid in psutil.pids():
        if k.ProcessIdToSessionId(pid, ctypes.byref(sid)) and sid.value == own:
            out.add(pid)
    return out


def app_windows() -> dict[int, list[int]]:
    """Each program's windows that have a title, also minimised ones and those on another desktop."""
    from ..actions.desktop import _SKIP_CLASSES

    out: dict[int, list[int]] = {}
    for hwnd, pid, _title, cls in system._top_windows():
        if cls not in _SKIP_CLASSES:
            out.setdefault(pid, []).append(hwnd)
    return out


def heard() -> set[int]:
    """The programs that play sound now."""
    if not IS_WINDOWS:
        return set()
    from pycaw.pycaw import AudioUtilities

    with contextlib.suppress(Exception), system._com():
        return {s.ProcessId for s in AudioUtilities.GetAllSessions() if s.State == 1 and s.ProcessId}
    return set()


def recording() -> set[str]:
    """The names of the programs that use the microphone or the camera now: "zoom.exe", or a package: "MSTeams"."""
    from ..security.sensors import uses

    return {u["app"].lower() for u in uses() if u["now"]}


def ask_to_close(hwnds: list[int], pids: list[int]) -> None:
    """Ask these windows to close; without any, every hidden window of the programs, as ``taskkill`` without /F does."""
    import ctypes
    from ctypes import wintypes

    u = ctypes.WinDLL("user32")
    u.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    todo = list(hwnds)
    if not todo:
        want, pid = set(pids), wintypes.DWORD()
        u.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]

        def each(hwnd, _):
            u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value in want:
                todo.append(hwnd)
            return True

        u.EnumWindows(ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)(each), 0)
    for h in todo:
        u.PostMessageW(h, 0x0010, 0, 0)  # WM_CLOSE


def stop_program(p: psutil.Process) -> None:
    p.terminate()


# -- which programs make up one app -------------------------------------------------------------------------------------
def _home(exe: str) -> str:
    """The folder an app is installed in, as far as its path tells: "c:\\program files\\edrawsoft\\edrawmax"."""
    parts = exe.split("\\")
    for i, part in enumerate(parts[:-1]):
        if part in ("program files", "program files (x86)", "programs", "windowsapps", "local", "roaming"):
            return "\\".join(parts[:min(i + 3, len(parts) - 1)])
    return "\\".join(parts[:-1])


def running_apps() -> list[App]:
    """The user's apps that run now, whether used or not."""
    here, windows, mine = own_session(), app_windows(), _own_programs()
    procs: dict[int, tuple[psutil.Process, str, int, float]] = {}
    for p in psutil.process_iter():
        if p.pid not in here:
            continue
        with contextlib.suppress(psutil.Error, OSError):
            with p.oneshot():
                exe = p.exe()
                if exe and not exe.lower().startswith(WINDOWS_DIR):
                    procs[p.pid] = (p, exe, p.ppid(), p.create_time())
    apps: dict[str, App] = {}
    ours: set[str] = set()
    for pid, (p, exe, _, _) in procs.items():
        top, seen = pid, {pid}
        while True:  # up to the program that the user started
            _, file, parent, born = procs[top]
            if parent not in procs or parent in seen or procs[parent][3] > born + 1:  # Windows uses numbers again
                break
            up = procs[parent][1]
            helper = Path(file).name.lower() == _HELPER
            if not helper and (top in windows and file.lower() != up.lower() or _home(file.lower()) != _home(up.lower())):
                break
            top = parent
            seen.add(top)
        file = procs[top][1]
        if Path(file).name.lower() == _HELPER:  # of a part of Windows
            continue
        if pid in mine or top in mine:
            ours.add(file.lower())
        a = apps.setdefault(file.lower(), App(file.lower(), app_name(file), started=procs[top][3]))
        a.started = min(a.started, procs[top][3])
        a.procs.append(p)
        a.files.add(exe.lower())
        a.windows += windows.get(pid, [])
        with contextlib.suppress(psutil.Error, OSError):
            m = p.memory_info()
            a.mb += min(m.rss, getattr(m, "private", m.rss)) // _MB  # what would be free without it, about
    return [a for a in apps.values() if a.key not in ours and not _kept(a)]


def _own_programs() -> set[int]:
    """KOCHERLA: this program, those that started it (its window, a terminal) and those it started."""
    out = {os.getpid()}
    with contextlib.suppress(psutil.Error, OSError):
        me = psutil.Process()
        out |= {p.pid for p in me.parents()} | {p.pid for p in me.children(recursive=True)}
        if "kocherla" in me.parent().name().lower():  # the window's own pages
            out |= {p.pid for p in me.parent().children(recursive=True)}
    return out


def _kept(a: App) -> bool:
    """Not offered, whatever it does."""
    t = file_text(a.key)
    words = f"{t['CompanyName']} {t['ProductName']} {t['FileDescription']} {Path(a.key).stem}"
    if _NOT_APPS.match(Path(a.key).stem) or _KEEP.search(words) or "kocherla" in words.lower():
        return True
    if a.windows:
        return False
    return not (t["FileDescription"] or t["ProductName"]) or "\\windowsapps\\" in a.key and not _MS_APPS.search(a.key)


def _work(a: App) -> tuple[float, int]:
    cpu, n = 0.0, 0
    for p in a.procs:
        with contextlib.suppress(psutil.Error, OSError):
            t, io = p.cpu_times(), p.io_counters()
            cpu += t.user + t.system
            n += io.read_bytes + io.write_bytes + getattr(io, "other_bytes", 0)
    return cpu, n


class AppWatch:
    """When each app was last in front, the list of the last check, and closing what is on it."""

    def __init__(self) -> None:
        self.since = time.time()
        self.front: dict[str, float] = {}
        self.listed: dict[str, dict] = {}  # by name
        self.listed_at = -1e9
        self._files: dict[int, tuple[float, str]] = {}
        self._lock = threading.Lock()

    def look(self) -> None:
        pid = in_front()
        if not pid:
            return
        with contextlib.suppress(psutil.Error, OSError):
            p = psutil.Process(pid)
            born = p.create_time()
            if self._files.get(pid, (0, ""))[0] != born:
                if len(self._files) > 300:
                    self._files.clear()  # programs that ended long ago
                self._files[pid] = (born, p.exe().lower())
            self.front[self._files[pid][1]] = time.time()

    def unused(self) -> list[dict]:
        """[{"name", "why": "idle" | "background", "minutes", "mb"}], the largest first."""
        self.look()
        apps = running_apps()
        before = {a.key: _work(a) for a in apps}
        time.sleep(SAMPLE_S)
        loud, rec, now, out = heard(), recording(), time.time(), []
        for a in apps:
            cpu, n = (y - x for x, y in zip(before[a.key], _work(a)))
            if cpu / SAMPLE_S > BUSY_CPU or n / SAMPLE_S > BUSY_BYTES:
                continue
            if any(p.pid in loud for p in a.procs) or any(Path(f).name in rec or f"\\{r}_" in f for f in a.files for r in rec or [""] if r):
                continue
            last = max((t for f, t in self.front.items() if f in a.files), default=0.0)
            idle = now - max(last, self.since, a.started)
            if a.windows and idle < IDLE_S or not a.windows and (now - a.started < SETTLED_S or a.mb < SMALL_MB or now - last < IDLE_S):
                continue
            out.append({"name": a.name, "key": a.key, "mb": int(a.mb), "minutes": int(idle // 60),
                        "why": "idle" if a.windows else "background"})
        out.sort(key=lambda x: -x["mb"])
        with self._lock:
            self.listed = {}
            for x in out[:MOST]:
                name, i = x["name"], 2
                while x["name"] in self.listed:  # two programs with one name
                    x["name"], i = f"{name} {i}", i + 1
                self.listed[x["name"]] = {**x, "at": now}
            self.listed_at = now
            return [{k: x[k] for k in ("name", "why", "minutes", "mb")} for x in self.listed.values()]

    def names(self) -> list[str]:
        """What the last check listed and is not closed, while that is recent."""
        return list(self.listed) if time.time() - self.listed_at < LISTED_S else []

    def _chosen(self, names: list[str]) -> list[dict]:
        known = {n.lower(): x for n, x in self.listed.items()} if self.names() else {}
        if not names or any(n.lower() not in known for n in names):
            raise ActionError("that app is not on the list of the last system check", "check_not_listed")
        return [known[n.lower()] for n in dict.fromkeys(names)]

    def close(self, names: list[str]) -> dict:
        """Ask the apps to close, and look what became of them."""
        return self._finish(self._chosen(names), end=False)

    def end(self, names: list[str]) -> dict:
        """Stop the apps' programs, without asking them."""
        return self._finish(self._chosen(names), end=True)

    def _finish(self, chosen: list[dict], end: bool) -> dict:
        before = psutil.virtual_memory().percent
        apps = {a.key: a for a in running_apps()}
        used = {x["key"] for x in chosen if len(chosen) > 1 and not end and x["key"] in apps
                and any(t > x["at"] + 1 for f, t in self.front.items() if f in apps[x["key"]].files)}  # came to the front since
        todo = [apps[x["key"]] for x in chosen if x["key"] in apps and x["key"] not in used]
        for a in todo:
            if end:
                for p in a.procs:
                    with contextlib.suppress(psutil.Error, OSError):
                        stop_program(p)
            else:
                ask_to_close(a.windows, [p.pid for p in a.procs])
        gone = lambda a: not any(p.is_running() for p in a.procs)  # noqa: E731 - is_running also compares the start time
        _wait(lambda: all(gone(a) for a in todo), END_S if end else CLOSE_S, 0.25)
        left = app_windows() if todo else {}
        closed, still = [], []
        for x in chosen:
            a = apps.get(x["key"])
            if a is None or x["key"] not in used and gone(a):
                closed.append({"name": x["name"], "mb": x["mb"]})
                self.listed.pop(x["name"], None)
                continue
            why = ("in_use" if x["key"] in used else "not_ended" if end
                   else "asking" if any(p.pid in left for p in a.procs) else "background")
            still.append({"name": x["name"], "mb": x["mb"], "why": why})
        return {"closed": closed, "open": still, "memory_before": round(before), "memory": round(psutil.virtual_memory().percent),
                "ended": end, "verified": not still,
                "verification": f"{len(closed)} of {len(chosen)} no longer run"}

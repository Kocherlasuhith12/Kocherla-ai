"""Windows device actions: system volume, applications, browser links and media keys.

Every action reports whether its effect was **verified**:
* volume: the new level / mute state is read back from Windows Core Audio;
* opening an app: its process (or window) is seen running afterwards;
* closing an app: its windows are gone afterwards (apps are asked to close, like clicking X,
  so they can still ask to save work; nothing is force-killed);
* links (YouTube, Spotify web): the default browser's process is seen running. The page itself
  cannot be checked, and the spoken reply says only that it was opened;
* media keys (for players KOCHERLA does not control): Windows does not report whether a player
  reacted, so these are always reported as **not verified**.

No shell is used: executables come from a fixed list, URLs are built from fixed templates.
"""
from __future__ import annotations

import contextlib
import os
import platform
import re
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote, quote_plus

import psutil

IS_WINDOWS = platform.system() == "Windows"


class ActionError(RuntimeError):
    def __init__(self, message: str, code: str = "") -> None:
        super().__init__(message)
        self.code = code


def _wait(pred, timeout: float, step: float = 0.15) -> bool:
    end = time.monotonic() + timeout
    while True:
        if pred():
            return True
        if time.monotonic() >= end:
            return False
        time.sleep(step)


# -- volume (Windows Core Audio via pycaw) ------------------------------------------------
@contextlib.contextmanager
def _com():
    import comtypes

    init = False
    try:
        comtypes.CoInitialize()
        init = True
    except OSError:
        pass  # already initialised in another mode on this thread
    try:
        yield
    finally:
        if init:
            comtypes.CoUninitialize()


def _endpoint():
    from pycaw.pycaw import AudioUtilities

    return AudioUtilities.GetSpeakers().EndpointVolume


def get_volume() -> dict:
    if not IS_WINDOWS:
        raise ActionError("volume control is implemented for Windows only", "unsupported")
    with _com():
        ev = _endpoint()
        return {"level": int(round(ev.GetMasterVolumeLevelScalar() * 100)), "muted": bool(ev.GetMute())}


def workstation_locked() -> bool:
    """Is this computer's lock screen up? False when Windows does not say."""
    if not IS_WINDOWS:
        return False
    import ctypes

    buf, n = ctypes.c_void_p(), ctypes.c_ulong()
    wts = ctypes.windll.wtsapi32
    wts.WTSQuerySessionInformationW.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p),
                                                ctypes.POINTER(ctypes.c_ulong)]
    wts.WTSFreeMemory.argtypes = [ctypes.c_void_p]
    # this session's WTSINFOEX: the level, then (8 bytes in) id, state and SessionFlags: 0 locked, 1 unlocked
    if not wts.WTSQuerySessionInformationW(None, 0xFFFFFFFF, 25, ctypes.byref(buf), ctypes.byref(n)) or not buf:
        return False
    try:
        return n.value >= 20 and ctypes.cast(buf.value + 16, ctypes.POINTER(ctypes.c_long))[0] == 0
    finally:
        wts.WTSFreeMemory(buf)


def output_peak() -> float:
    """How loud the sound is that this computer is playing right now, 0..1 (any program; 0 when muted)."""
    if not IS_WINDOWS:
        return 0.0
    from comtypes import CLSCTX_ALL
    from pycaw.pycaw import AudioUtilities, IAudioMeterInformation

    with _com():
        speakers = AudioUtilities.GetSpeakers()
        if speakers.EndpointVolume.GetMute():
            return 0.0
        meter = speakers._dev.Activate(IAudioMeterInformation._iid_, CLSCTX_ALL, None)
        return float(meter.QueryInterface(IAudioMeterInformation).GetPeakValue())


def set_volume(level: int) -> dict:
    level = max(0, min(100, int(level)))
    if not IS_WINDOWS:
        raise ActionError("volume control is implemented for Windows only", "unsupported")
    with _com():
        ev = _endpoint()
        before = int(round(ev.GetMasterVolumeLevelScalar() * 100))
        ev.SetMasterVolumeLevelScalar(level / 100.0, None)
        if level > 0 and ev.GetMute():
            ev.SetMute(0, None)  # "volume 40" while muted should be audible
        after = int(round(ev.GetMasterVolumeLevelScalar() * 100))
        muted = bool(ev.GetMute())
    ok = abs(after - level) <= 1
    return {"before": before, "level": after, "muted": muted, "verified": ok,
            "verification": f"Windows reports {after}%" + (" (muted)" if muted else "")}


def change_volume(delta: int) -> dict:
    cur = get_volume()["level"]
    return set_volume(max(0, min(100, cur + int(delta))))


def set_mute(muted: bool) -> dict:
    if not IS_WINDOWS:
        raise ActionError("volume control is implemented for Windows only", "unsupported")
    with _com():
        ev = _endpoint()
        ev.SetMute(1 if muted else 0, None)
        now = bool(ev.GetMute())
        level = int(round(ev.GetMasterVolumeLevelScalar() * 100))
    return {"muted": now, "level": level, "verified": now == muted,
            "verification": "Windows reports " + ("muted" if now else "unmuted")}


# -- screen brightness (WMI, built-in laptop displays) -------------------------------------
# External monitors usually do not expose brightness to Windows this way; they are reported as
# unsupported rather than pretending.
def _wmi():
    import comtypes.client as cc

    return cc.CoGetObject("winmgmts:{impersonationLevel=impersonate}!\\\\.\\root\\WMI", dynamic=True)


def _read_brightness(wmi) -> int | None:
    for r in wmi.ExecQuery("SELECT CurrentBrightness, Active FROM WmiMonitorBrightness"):
        p = r.Properties_
        if p.Item("Active").Value:
            return int(p.Item("CurrentBrightness").Value)
    return None


def get_brightness() -> dict:
    if not IS_WINDOWS:
        raise ActionError("brightness control is implemented for Windows only", "unsupported")
    with _com():
        try:
            level = _read_brightness(_wmi())
        except OSError:
            level = None
    if level is None:
        raise ActionError("this screen does not let Windows change its brightness", "brightness_unsupported")
    return {"level": level}


def set_brightness(level: int) -> dict:
    level = max(0, min(100, int(level)))
    if not IS_WINDOWS:
        raise ActionError("brightness control is implemented for Windows only", "unsupported")
    with _com():
        try:
            wmi = _wmi()
            before = _read_brightness(wmi)
            methods = list(wmi.ExecQuery("SELECT * FROM WmiMonitorBrightnessMethods WHERE Active=TRUE"))
        except OSError:
            before, methods = None, []
        if before is None or not methods:
            raise ActionError("this screen does not let Windows change its brightness", "brightness_unsupported")
        for m in methods:
            inp = m.Methods_.Item("WmiSetBrightness").InParameters.SpawnInstance_()
            inp.Properties_.Item("Brightness").Value = level
            inp.Properties_.Item("Timeout").Value = 0
            m.ExecMethod_("WmiSetBrightness", inp)
        # the panel driver applies the change asynchronously; read it back until it settles
        after = before
        end = time.monotonic() + 1.5
        while time.monotonic() < end:
            after = _read_brightness(wmi)
            if after is not None and abs(after - level) <= 1:
                break
            time.sleep(0.1)
    ok = after is not None and abs(after - level) <= 1
    return {"before": before, "level": after, "verified": ok, "verification": f"Windows reports {after}%"}


def change_brightness(delta: int) -> dict:
    cur = get_brightness()["level"]
    return set_brightness(max(0, min(100, cur + int(delta))))


# -- windows (ctypes) ---------------------------------------------------------------------
def _top_windows() -> list[tuple[int, int, str, str]]:
    """Visible top-level windows with a title: (hwnd, pid, title, class)."""
    if not IS_WINDOWS:
        return []
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    out: list[tuple[int, int, str, str]] = []
    proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(hwnd, _):
        if not user32.IsWindowVisible(hwnd):
            return True
        n = user32.GetWindowTextLengthW(hwnd)
        if n == 0:
            return True
        buf = ctypes.create_unicode_buffer(n + 1)
        user32.GetWindowTextW(hwnd, buf, n + 1)
        cls = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(hwnd, cls, 256)
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        out.append((int(hwnd), int(pid.value), buf.value, cls.value))
        return True

    user32.EnumWindows(proc(cb), 0)
    return out


# -- applications ------------------------------------------------------------------------
@dataclass(frozen=True)
class AppSpec:
    label: str
    candidates: tuple[str, ...]  # exe path (env vars allowed), exe name, or URI scheme like "ms-settings:"
    processes: tuple[str, ...] = ()  # process names that show the app is running
    window_class: str = ""  # used when the process is always running (File Explorer)
    uwp: bool = False  # window hosted by ApplicationFrameHost; matched by title


APPS: dict[str, AppSpec] = {
    "notepad": AppSpec("Notepad", ("notepad.exe",), ("notepad.exe",)),
    "calculator": AppSpec("Calculator", ("calc.exe",), ("calculatorapp.exe", "calculator.exe"), uwp=True),
    "paint": AppSpec("Paint", ("mspaint.exe",), ("mspaint.exe",)),
    "explorer": AppSpec("File Explorer", ("explorer.exe",), window_class="CabinetWClass"),
    "settings": AppSpec("Settings", ("ms-settings:",), ("systemsettings.exe",), uwp=True),
    "task_manager": AppSpec("Task Manager", ("taskmgr.exe",), ("taskmgr.exe",)),
    "vscode": AppSpec("VS Code", (r"%LOCALAPPDATA%\Programs\Microsoft VS Code\Code.exe",
                                  r"%ProgramFiles%\Microsoft VS Code\Code.exe"), ("code.exe",)),
    "chrome": AppSpec("Chrome", (r"%ProgramFiles%\Google\Chrome\Application\chrome.exe",
                                 r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe",
                                 r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"), ("chrome.exe",)),
    "edge": AppSpec("Edge", (r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe",
                             r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"), ("msedge.exe",)),
    "spotify": AppSpec("Spotify", (r"%APPDATA%\Spotify\Spotify.exe", "spotify:"), ("spotify.exe",)),
    "camera": AppSpec("Camera", ("microsoft.windows.camera:",), ("windowscamera.exe",), uwp=True),
    "whatsapp": AppSpec("WhatsApp", ("whatsapp:",), ("whatsapp.root.exe", "whatsapp.exe")),
}
_URI = re.compile(r"^[a-z][a-z0-9.+-]*:$", re.I)


def _uri_registered(scheme: str) -> bool:
    if not IS_WINDOWS:
        return False
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, scheme.rstrip(":")):
            return True
    except OSError:
        return False


def resolve_app(app: str) -> str | None:
    spec = APPS.get(app)
    if spec is None:
        return None
    for c in spec.candidates:
        if _URI.match(c):
            if _uri_registered(c):
                return c
        elif "\\" in c:
            p = Path(os.path.expandvars(c))
            if p.is_file():
                return str(p)
        else:
            found = shutil.which(c) or (Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / c)
            if Path(found).is_file():
                return str(found)
    return None


def installed_apps() -> list[str]:
    return [a for a in APPS if resolve_app(a)]


def _pids(names: tuple[str, ...]) -> set[int]:
    want = {n.lower() for n in names}
    out = set()
    for p in psutil.process_iter(["name"]):
        with contextlib.suppress(Exception):
            if (p.info["name"] or "").lower() in want:
                out.add(p.pid)
    return out


def _app_windows(spec: AppSpec) -> list[tuple[int, int, str, str]]:
    pids = _pids(spec.processes) if spec.processes else set()
    wins = []
    for w in _top_windows():
        hwnd, pid, title, cls = w
        if pid in pids or (spec.window_class and cls == spec.window_class) or \
                (spec.uwp and cls == "ApplicationFrameWindow" and spec.label.lower() in title.lower()):
            wins.append(w)
    return wins


def open_app(app: str) -> dict:
    spec = APPS.get(app)
    target = resolve_app(app)
    if spec is None or target is None:
        raise ActionError(f"'{app}' is not installed on this computer", "app_missing")
    if not IS_WINDOWS:
        raise ActionError("application launching is implemented for Windows only", "unsupported")
    was_running = bool(_pids(spec.processes)) if spec.processes else False
    wins_before = len(_app_windows(spec)) if spec.window_class else 0
    if _URI.match(target):
        os.startfile(target)  # type: ignore[attr-defined]  # noqa: S606 - fixed URI scheme
    else:
        subprocess.Popen([target], close_fds=True)  # noqa: S603 - fixed allowlist, no shell, no arguments
    if spec.window_class:
        ok = _wait(lambda: len(_app_windows(spec)) > wins_before, 6)
        note = "a new window appeared" if ok else "no new window was seen"
    else:
        ok = _wait(lambda: bool(_pids(spec.processes)), 8)
        note = ("it was already running" if was_running else "its process started") if ok else "its process was not seen"
    return {"opened": app, "label": spec.label, "verified": ok, "verification": note}


def close_app(app: str) -> dict:
    spec = APPS.get(app)
    if spec is None:
        raise ActionError(f"unknown application '{app}'", "app_missing")
    if not IS_WINDOWS:
        raise ActionError("closing applications is implemented for Windows only", "unsupported")
    wins = _app_windows(spec)
    if not wins:
        raise ActionError(f"{spec.label} is not open", "app_not_running")
    import ctypes

    WM_CLOSE = 0x0010
    for hwnd, *_ in wins:
        ctypes.windll.user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
    closed = _wait(lambda: not _app_windows(spec), 6)
    return {"closed": app, "label": spec.label, "windows": len(wins), "verified": closed,
            "verification": "its windows are gone" if closed else
            "it is still open; it may be asking whether to save your work"}


# -- browser links -------------------------------------------------------------------------
def default_browser_exe() -> str | None:
    if not IS_WINDOWS:
        return None
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\Shell\Associations"
                                                      r"\UrlAssociations\https\UserChoice") as k:
            prog = winreg.QueryValueEx(k, "ProgId")[0]
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, rf"{prog}\shell\open\command") as k:
            cmd = winreg.QueryValueEx(k, "")[0]
    except OSError:
        return None
    m = re.match(r'\s*"([^"]+)"|\s*(\S+)', cmd)
    return (m.group(1) or m.group(2)) if m else None


def open_url(url: str) -> dict:
    """Open an https URL (built from a fixed template) in the default browser."""
    if not url.startswith("https://"):
        raise ActionError("only https links can be opened", "bad_url")
    if not IS_WINDOWS:
        raise ActionError("opening links is implemented for Windows only", "unsupported")
    exe = default_browser_exe()
    os.startfile(url)  # type: ignore[attr-defined]  # noqa: S606 - https URL from a fixed template
    if exe:
        name = Path(exe).name
        ok = _wait(lambda: bool(_pids((name,))), 6)
        note = f"{Path(exe).stem} is running; the page itself cannot be checked" if ok else f"{name} was not seen running"
    else:
        ok, note = False, "the default browser could not be identified"
    return {"url": url, "verified": ok, "verification": note}


GMAIL_URL = "https://mail.google.com/mail/"
BROWSERS = ("chrome", "edge")  # browsers that can be named: "open gmail in chrome"
# The tab title of Gmail (inbox: "Inbox (3) - ... - Gmail") or of Google's sign-in page.
# Only a yes/no is kept: the title can hold the user's email address.
_GMAIL_TITLE = re.compile(r"\bgmail\b|google accounts|sign in", re.I)


def _title_seen(proc_names: tuple[str, ...], pattern: re.Pattern) -> bool:
    pids = _pids(proc_names)
    return any(pid in pids and pattern.search(title) for _, pid, title, _ in _top_windows())


def open_gmail(browser: str = "default", url: str = GMAIL_URL) -> dict:
    """Open the Gmail web app (a fixed https URL) in the default browser, Chrome or Edge.

    url may be a Gmail compose link (mail.google.com only; email_draft.compose_url builds it).
    It only opens the page: the browser keeps the user's own Google sign-in, and KOCHERLA
    never sees the inbox. Verification looks for a browser window whose title shows Gmail
    (or Google's sign-in page); the title itself is not stored.
    """
    if not url.startswith(GMAIL_URL):
        raise ActionError("only Gmail links can be opened here", "bad_args")
    if not IS_WINDOWS:
        raise ActionError("opening links is implemented for Windows only", "unsupported")
    if browser in BROWSERS:
        spec, exe = APPS[browser], resolve_app(browser)
        if exe is None:
            raise ActionError(f"{spec.label} is not installed on this computer", "app_missing")
        subprocess.Popen([exe, url], close_fds=True)  # noqa: S603 - allowlisted exe, Gmail https URL, no shell
        label, procs = spec.label, spec.processes
    else:
        exe = default_browser_exe()
        os.startfile(url)  # type: ignore[attr-defined]  # noqa: S606 - Gmail https URL
        stem = Path(exe).stem if exe else ""
        label = {"chrome": "Chrome", "msedge": "Edge", "firefox": "Firefox", "brave": "Brave"}.get(
            stem.lower(), stem or "your browser")
        procs = (Path(exe).name,) if exe else ()
    if not procs:
        return {"browser": browser, "label": label, "page_seen": False, "verified": False,
                "verification": "the default browser could not be identified"}
    running = _wait(lambda: bool(_pids(procs)), 8)
    seen = running and _wait(lambda: _title_seen(procs, _GMAIL_TITLE), 12, step=0.4)
    note = ("a Gmail window is showing" if seen else
            f"{label} is running, but a Gmail window was not seen yet" if running else f"{label} was not seen running")
    return {"browser": browser, "label": label, "page_seen": seen, "verified": running, "verification": note}


def open_mailto(url: str) -> dict:
    """Hand a mailto: draft to the default mail app. Whether it opened cannot be checked."""
    if not IS_WINDOWS:
        raise ActionError("opening links is implemented for Windows only", "unsupported")
    if not url.startswith("mailto:"):
        raise ActionError("only mailto: links can be opened here", "bad_args")
    os.startfile(url)  # type: ignore[attr-defined]  # noqa: S606 - mailto: link
    return {"verified": False, "verification": "handed to the default mail app"}


# -- WhatsApp (the user's own WhatsApp Desktop app) ------------------------------------------
# The chat is opened with WhatsApp's documented click-to-chat link (whatsapp://send). Windows UI
# Automation (the accessibility interface screen readers use) then confirms that the message is
# in the chat's typing box, clicks WhatsApp's own Send button, and confirms that the box no longer
# holds it. Delivery (the ticks) cannot be checked. Only that one box and button are read: no chat
# names or messages.
WA_PROCS = ("whatsapp.root.exe", "whatsapp.exe")
UIA_EDIT, UIA_BUTTON = 50004, 50000
UIA_INVOKE, UIA_VALUE, UIA_TEXT = 10000, 10002, 10014
_SEND_NAMES = {"send", "పంపు", "పంపండి", "भेजें", "भेजो"}


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").replace("\u200b", "")).strip().casefold()


def _uia():
    import comtypes.client

    comtypes.client.GetModule("UIAutomationCore.dll")
    from comtypes.gen.UIAutomationClient import CUIAutomation, IUIAutomation

    return comtypes.client.CreateObject(CUIAutomation, interface=IUIAutomation)


def _wa_window() -> int | None:
    pids = _pids(WA_PROCS)
    for hwnd, pid, _title, _cls in _top_windows():
        if pid in pids:
            return hwnd
    return None


def _el_text(el) -> str:
    from comtypes.gen.UIAutomationClient import IUIAutomationTextPattern, IUIAutomationValuePattern

    with contextlib.suppress(Exception):
        p = el.GetCurrentPattern(UIA_VALUE)
        if p:
            return p.QueryInterface(IUIAutomationValuePattern).CurrentValue or ""
    with contextlib.suppress(Exception):
        p = el.GetCurrentPattern(UIA_TEXT)
        if p:
            return p.QueryInterface(IUIAutomationTextPattern).DocumentRange.GetText(-1) or ""
    return ""


def _find(auto, root, control_type: int) -> list:
    found = root.FindAll(4, auto.CreatePropertyCondition(30003, control_type))  # descendants, ControlType
    return [found.GetElement(i) for i in range(found.Length)]


def _compose_box(auto, root, text: str):
    """The chat's typing box, recognised by holding the message (the search box never does)."""
    want = _norm(text)
    for el in _find(auto, root, UIA_EDIT):
        if want and want in _norm(_el_text(el)):
            return el
    return None


def whatsapp_send(phone: str, text: str) -> dict:
    """Open the chat for ``phone`` (digits with country code) with ``text`` typed in, then press Send."""
    if not IS_WINDOWS:
        raise ActionError("WhatsApp messages are implemented for Windows only", "unsupported")
    if not re.fullmatch(r"[1-9]\d{7,14}", phone or ""):
        raise ActionError("not a phone number", "bad_phone")
    if not (text or "").strip() or len(text) > 1000:
        raise ActionError("a message needs 1 to 1000 characters", "bad_args")
    if not _uri_registered("whatsapp:"):
        raise ActionError("WhatsApp is not installed on this computer", "whatsapp_missing")
    os.startfile(f"whatsapp://send?phone={phone}&text={quote(text)}")  # type: ignore[attr-defined]  # noqa: S606
    with _com():
        auto = _uia()
        box, root = None, None

        def ready() -> bool:
            nonlocal box, root
            hwnd = _wa_window()
            if hwnd is None:
                return False
            root = auto.ElementFromHandle(hwnd)
            box = _compose_box(auto, root, text)
            return box is not None

        if not _wait(ready, 20, step=0.8):
            raise ActionError("WhatsApp did not open the chat with the message. The number may not be on WhatsApp, "
                              "or WhatsApp is not signed in.", "whatsapp_not_ready")
        how = "send_button"
        buttons = [b for b in _find(auto, root, UIA_BUTTON) if _norm(b.CurrentName) in _SEND_NAMES]
        if buttons:
            from comtypes.gen.UIAutomationClient import IUIAutomationInvokePattern

            buttons[0].GetCurrentPattern(UIA_INVOKE).QueryInterface(IUIAutomationInvokePattern).Invoke()
        else:  # no Send button found: press Enter in the typing box, with WhatsApp in front
            import ctypes

            how = "enter_key"
            hwnd = _wa_window()
            if hwnd is None or not ctypes.windll.user32.SetForegroundWindow(hwnd):
                raise ActionError("WhatsApp could not be brought to the front to send", "whatsapp_not_ready")
            box.SetFocus()
            time.sleep(0.3)
            VK_RETURN, KEYUP = 0x0D, 0x0002
            ctypes.windll.user32.keybd_event(VK_RETURN, 0, 0, 0)
            ctypes.windll.user32.keybd_event(VK_RETURN, 0, KEYUP, 0)
        want = _norm(text)

        def emptied() -> bool:  # the same typing box, still there, no longer holding the message
            try:
                _ = box.CurrentControlType
            except Exception:  # noqa: BLE001 - the box is gone (window closed?): not a confirmation
                return False
            return want not in _norm(_el_text(box))

        left = _wait(emptied, 6, step=0.5)
    return {"sent_with": how, "verified": left,
            "verification": "the message left WhatsApp's typing box; delivery itself cannot be checked" if left
            else "the message is still in WhatsApp's typing box"}


def youtube_url(query: str) -> str:
    q = query.strip()
    return f"https://www.youtube.com/results?search_query={quote_plus(q)}" if q else "https://www.youtube.com/"


def youtube_watch_url(video_id: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id or ""):
        raise ActionError("not a YouTube video id", "bad_url")
    return f"https://www.youtube.com/watch?v={video_id}"


def spotify_open(query: str) -> dict:
    """Show Spotify search results: in the Spotify app if installed (spotify: URI), else on the web."""
    q = query.strip()
    if not IS_WINDOWS:
        raise ActionError("Spotify is implemented for Windows only", "unsupported")
    if resolve_app("spotify"):
        uri = f"spotify:search:{quote(q)}" if q else "spotify:"
        was = bool(_pids(("spotify.exe",)))
        os.startfile(uri)  # type: ignore[attr-defined]  # noqa: S606 - official spotify: URI scheme
        ok = _wait(lambda: bool(_pids(("spotify.exe",))), 8)
        return {"where": "app", "query": q, "verified": ok,
                "verification": ("Spotify was already running" if was else "Spotify started") if ok
                else "Spotify was not seen running"}
    url = f"https://open.spotify.com/search/{quote(q)}" if q else "https://open.spotify.com/"
    return {"where": "web", "query": q, **open_url(url)}


# -- media keys (for players KOCHERLA does not control) ----------------------------------------
_VK = {"play_pause": 0xB3, "next": 0xB0, "previous": 0xB1, "stop": 0xB2}


def media_key(key: str) -> dict:
    if key not in _VK:
        raise ActionError(f"unknown media key '{key}'", "bad_key")
    if not IS_WINDOWS:
        raise ActionError("media keys are implemented for Windows only", "unsupported")
    import ctypes

    ext, up = 0x0001, 0x0002
    ctypes.windll.user32.keybd_event(_VK[key], 0, ext, 0)
    ctypes.windll.user32.keybd_event(_VK[key], 0, ext | up, 0)
    return {"key": key, "verified": False,
            "verification": "media key sent; Windows does not report whether a player reacted"}

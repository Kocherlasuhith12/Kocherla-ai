"""Desktop control on Windows: windows, system settings, power, typing and key presses.

Every action checks its own effect where Windows lets it (``verified`` in the result):

* windows: the window is read back as in front / minimised / maximised / at the new place;
* lock: Windows' lock screen (LogonUI.exe) is seen running;
* screenshot: the PNG file is on disk with the screen's size;
* dark mode: the setting is read back from the registry;
* shutdown / restart: Windows' own ``shutdown.exe`` accepted the timer (it shows its own notice and
  ``shutdown /a`` cancels it); sleep runs after a short delay, so the reply can be spoken first;
* typing: the text is read back from the focused box with UI Automation (the accessibility
  interface screen readers use). Apps that do not expose their text are reported as not verified;
* key presses: Windows does not report what an app did with a key, so these are reported as sent,
  except copy / cut, which are checked by the clipboard changing.

Safety rules (no shell, fixed lists only):

* Typing and keys never go to a terminal or the Run box (typed text there could run commands), nor
  into a password field, nor anywhere while KOCHERLA cannot bring the window to the front.
* Typing never presses Enter: line breaks become spaces. Enter is a separate, explicit key press.
* Keys come from a fixed list. Windows-key shortcuts, Alt+F4, Ctrl+Alt+Del and Task Manager keys
  are not on it.
* Power actions always ask first (registry ``confirm=True``) and start with a delay that can be
  cancelled.
"""
from __future__ import annotations

import contextlib
import ctypes
import datetime as dt
import os
import re
import subprocess
import threading
import time
import zlib
from ctypes import wintypes
from pathlib import Path

import numpy as np
import psutil

from . import system
from .system import IS_WINDOWS, ActionError, _wait


def _need_windows(what: str) -> None:
    if not IS_WINDOWS:
        raise ActionError(f"{what} is implemented for Windows only", "unsupported")


def _user32():
    u = ctypes.windll.user32
    u.GetForegroundWindow.restype = wintypes.HWND
    u.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    u.GetWindowThreadProcessId.restype = wintypes.DWORD
    u.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    u.IsIconic.argtypes = u.IsZoomed.argtypes = u.IsWindow.argtypes = [wintypes.HWND]
    u.SetForegroundWindow.argtypes = u.BringWindowToTop.argtypes = [wintypes.HWND]
    u.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    u.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                               ctypes.c_int, ctypes.c_uint]
    u.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
    u.MonitorFromWindow.restype = wintypes.HMONITOR
    u.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    u.GetWindow.argtypes = [wintypes.HWND, ctypes.c_uint]
    u.GetWindow.restype = wintypes.HWND
    return u


@contextlib.contextmanager
def _dpi_aware():
    """Real pixel sizes for this thread (the backend itself is not DPI aware)."""
    u = ctypes.windll.user32
    prev = None
    with contextlib.suppress(Exception):
        u.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
        u.SetThreadDpiAwarenessContext.argtypes = [ctypes.c_void_p]
        prev = u.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))  # PER_MONITOR_AWARE_V2
    try:
        yield
    finally:
        if prev:
            u.SetThreadDpiAwarenessContext(ctypes.c_void_p(prev))


# -- windows ------------------------------------------------------------------------------------
_SKIP_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd", "NotifyIconOverflowWindow",
                 "Windows.UI.Core.CoreWindow", "IME", "MSCTFIME UI", "TopLevelWindowForOverflowXamlIsland",
                 "XamlExplorerHostIslandWindow", "ForegroundStaging", "MultitaskingViewFrame"}
# KOCHERLA's own window: "this window" means the one the user was using before it.
_SELF_TITLE = re.compile(r"^KOCHERLA AI\b", re.I)
_SELF_PROCS = {"kocherla-ai.exe", "kocherla ai.exe", "kocherla-desktop.exe", "kocherla.exe"}


def _cloaked(hwnd: int) -> bool:
    val = ctypes.c_int(0)
    with contextlib.suppress(Exception):
        ctypes.windll.dwmapi.DwmGetWindowAttribute(wintypes.HWND(hwnd), 14, ctypes.byref(val), 4)  # DWMWA_CLOAKED
    return val.value != 0


def _proc_name(pid: int) -> str:
    try:
        return (psutil.Process(pid).name() or "").lower()
    except Exception:  # noqa: BLE001 - gone, or a protected process
        return ""


def windows() -> list[dict]:
    """The user's open windows, front first (those in the taskbar; not tool or hidden windows)."""
    if not IS_WINDOWS:
        return []
    u = _user32()
    out = []
    for hwnd, pid, title, cls in system._top_windows():
        if cls in _SKIP_CLASSES or _cloaked(hwnd):
            continue
        ex = u.GetWindowLongW(hwnd, -20)  # GWL_EXSTYLE
        if ex & 0x80 or u.GetWindow(hwnd, 4):  # WS_EX_TOOLWINDOW, or owned by another window (dialogs)
            continue
        proc = _proc_name(pid)
        out.append({"hwnd": hwnd, "pid": pid, "title": title, "class": cls, "process": proc,
                    "self": bool(_SELF_TITLE.match(title)) or proc in _SELF_PROCS,
                    "minimized": bool(u.IsIconic(hwnd))})
    return out


_DESCRIPTIONS: dict[str, str] = {}


def _exe_description(pid: int) -> str:
    """The program's own name from its file ("Microsoft Word", "Antigravity IDE"), cached per exe."""
    try:
        exe = psutil.Process(pid).exe()
    except Exception:  # noqa: BLE001
        return ""
    if exe in _DESCRIPTIONS:
        return _DESCRIPTIONS[exe]
    desc = ""
    with contextlib.suppress(Exception):
        v = ctypes.windll.version
        size = v.GetFileVersionInfoSizeW(exe, None)
        if size:
            buf = ctypes.create_string_buffer(size)
            v.GetFileVersionInfoW(exe, 0, size, buf)
            ptr, n = ctypes.c_void_p(), wintypes.UINT()
            if v.VerQueryValueW(buf, r"\VarFileInfo\Translation", ctypes.byref(ptr), ctypes.byref(n)) and n.value:
                lang, cp = ctypes.cast(ptr, ctypes.POINTER(wintypes.WORD * 2)).contents
                sub = rf"\StringFileInfo\{lang:04x}{cp:04x}\FileDescription"
                if v.VerQueryValueW(buf, sub, ctypes.byref(ptr), ctypes.byref(n)) and n.value:
                    desc = ctypes.wstring_at(ptr, n.value).strip("\x00 ")
    _DESCRIPTIONS[exe] = desc[:40]
    return _DESCRIPTIONS[exe]


def _label(w: dict) -> str:
    """A short spoken name: the known app's name, the program's own name, or its file name."""
    for spec in system.APPS.values():
        if w["process"] in spec.processes or (spec.window_class and w["class"] == spec.window_class):
            return spec.label
    if w["class"] == "ApplicationFrameWindow":  # Store apps: the title is the app's name
        return w["title"][:40]
    return _exe_description(w["pid"]) or Path(w["process"]).stem.title() or w["title"][:40]


_THIS = re.compile(r"^(?:|this|it|that|current|the current|this one|the window|this window|current window|"
                   r"ee window|is window|ఈ విండో|ఇది|इस विंडो|यह|ये)$", re.I)


def find_window(target: str = "") -> dict:
    """``target``: an app KOCHERLA knows ("chrome"), words of a window title, or "" / "this" for the
    window the user was using (the front one, or the one behind KOCHERLA's own window)."""
    _need_windows("window control")
    t = (target or "").strip().lower().replace(" ", "_")
    wins = windows()
    if _THIS.match((target or "").strip()):
        for w in wins:
            if not w["self"]:
                return w
        raise ActionError("no other window is open", "window_none")
    spec = system.APPS.get(t)
    if spec is not None:
        pids = system._pids(spec.processes) if spec.processes else set()
        for w in wins:
            if w["pid"] in pids or (spec.window_class and w["class"] == spec.window_class) or (
                    spec.uwp and w["class"] == "ApplicationFrameWindow" and spec.label.lower() in w["title"].lower()):
                return w
        raise ActionError(f"{spec.label} is not open", "window_not_found")
    words = (target or "").strip().lower()
    if len(words) >= 3:
        for w in wins:
            if not w["self"] and (words in w["title"].lower() or words == Path(w["process"]).stem
                                  or words in _label(w).lower()):
                return w
    raise ActionError(f"no open window matches '{target}'", "window_not_found")


def _foreground() -> int:
    return int(_user32().GetForegroundWindow() or 0)


def _bring_to_front(hwnd: int) -> bool:
    """Windows lets only the front app change the front window; these are the documented ways round
    that for a helper the user asked (attach to the front window's input, then a single Alt tap)."""
    u = _user32()
    if u.IsIconic(hwnd):
        u.ShowWindow(hwnd, 9)  # SW_RESTORE
    if u.SetForegroundWindow(hwnd) and _wait(lambda: _foreground() == hwnd, 0.6, 0.05):
        return True
    k32 = ctypes.windll.kernel32
    fg = _foreground()
    fg_tid = u.GetWindowThreadProcessId(fg, None) if fg else 0
    me = k32.GetCurrentThreadId()
    attached = bool(fg_tid and fg_tid != me and u.AttachThreadInput(me, fg_tid, True))
    try:
        u.BringWindowToTop(hwnd)
        u.SetForegroundWindow(hwnd)
    finally:
        if attached:
            u.AttachThreadInput(me, fg_tid, False)
    if _wait(lambda: _foreground() == hwnd, 0.6, 0.05):
        return True
    _send([_key(0x12), _key(0x12, up=True)])  # Alt tap: Windows then allows the change
    u.SetForegroundWindow(hwnd)
    return _wait(lambda: _foreground() == hwnd, 1.0, 0.05)


BROWSERS = {"chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe", "vivaldi.exe"}
_YT_TITLE = re.compile(r"(?<![\w-])YouTube(?![\w-])", re.I)


def _title(hwnd: int) -> str:
    u = _user32()
    n = u.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(n + 1)
    u.GetWindowTextW(hwnd, buf, n + 1)
    return buf.value


def close_youtube() -> dict:
    """Close the YouTube tab: in each browser window whose open tab is YouTube (the title shows the open
    tab), bring it to the front, check it is still that tab, and press Ctrl+W, which closes only that tab.
    A YouTube tab behind another tab cannot be seen in the title, so it is left alone."""
    _need_windows("closing YouTube")
    wins = [w for w in windows() if w["process"] in BROWSERS and not w["self"] and _YT_TITLE.search(w["title"])]
    if not wins:
        raise ActionError("YouTube is not the open tab in any browser window", "youtube_not_open")
    u = _user32()
    closed = 0
    for w in wins:
        hwnd, before = w["hwnd"], w["title"]
        if not _bring_to_front(hwnd):
            continue
        time.sleep(0.15)
        if _foreground() != hwnd or _title(hwnd) != before:  # something else is in front now: press nothing
            continue
        _send([_key(0x11), _key(0x57), _key(0x57, up=True), _key(0x11, up=True)])  # Ctrl+W
        if _wait(lambda h=hwnd, b=before: not u.IsWindow(h) or not u.IsWindowVisible(h) or _title(h) != b, 2.0, 0.05):
            closed += 1
    if closed == 0:
        return {"closed_tabs": 0, "browser": _label(wins[0]), "verified": False,
                "verification": "the YouTube tab could not be brought to the front, or did not close"}
    return {"closed_tabs": closed, "browser": _label(wins[0]), "verified": closed == len(wins),
            "verification": f"{closed} of {len(wins)} YouTube tab(s) closed: the window's title changed or it closed"}


def focus_window(target: str) -> dict:
    w = find_window(target)
    ok = _bring_to_front(w["hwnd"])
    return {"window": _label(w), "verified": ok,
            "verification": "it is the front window now" if ok else "Windows did not let it come to the front"}


def _rect(hwnd: int) -> tuple[int, int, int, int]:
    r = wintypes.RECT()
    _user32().GetWindowRect(hwnd, ctypes.byref(r))
    return r.left, r.top, r.right, r.bottom


class _MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                ("dwFlags", wintypes.DWORD)]


def _work_area(hwnd: int) -> tuple[int, int, int, int]:
    u = _user32()
    mon = u.MonitorFromWindow(hwnd, 2)  # MONITOR_DEFAULTTONEAREST
    mi = _MONITORINFO()
    mi.cbSize = ctypes.sizeof(_MONITORINFO)
    u.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(_MONITORINFO)]
    u.GetMonitorInfoW(mon, ctypes.byref(mi))
    r = mi.rcWork
    return r.left, r.top, r.right, r.bottom


WINDOW_ACTIONS = ("minimize", "maximize", "restore", "left", "right")


def window_action(target: str, action: str) -> dict:
    if action not in WINDOW_ACTIONS:
        raise ActionError(f"unknown window action '{action}'", "bad_args")
    w = find_window(target)
    hwnd, u = w["hwnd"], _user32()
    with _dpi_aware():
        if action == "minimize":
            u.ShowWindow(hwnd, 6)  # SW_MINIMIZE
            ok = _wait(lambda: bool(u.IsIconic(hwnd)), 1.5, 0.05)
        elif action == "maximize":
            u.ShowWindow(hwnd, 3)  # SW_MAXIMIZE
            ok = _wait(lambda: bool(u.IsZoomed(hwnd)), 1.5, 0.05)
            _bring_to_front(hwnd)
        elif action == "restore":
            u.ShowWindow(hwnd, 9)  # SW_RESTORE
            ok = _wait(lambda: not u.IsIconic(hwnd) and not u.IsZoomed(hwnd), 1.5, 0.05)
            _bring_to_front(hwnd)
        else:  # left / right half of the screen the window is on
            u.ShowWindow(hwnd, 9)
            _wait(lambda: not u.IsZoomed(hwnd) and not u.IsIconic(hwnd), 1.0, 0.05)
            left, top, right, bottom = _work_area(hwnd)
            half = (right - left) // 2
            x = left if action == "left" else left + half
            u.SetWindowPos(hwnd, 0, x, top, half, bottom - top, 0x0004 | 0x0040)  # NOZORDER | SHOWWINDOW
            want = (x, top, x + half, bottom)
            ok = _wait(lambda: all(abs(a - b) <= 24 for a, b in zip(_rect(hwnd), want)), 1.5, 0.05)
            _bring_to_front(hwnd)
    notes = {"minimize": "Windows reports it minimised", "maximize": "Windows reports it maximised",
             "restore": "Windows reports it restored", "left": "it is on the left half of the screen",
             "right": "it is on the right half of the screen"}
    return {"window": _label(w), "action": action, "verified": ok,
            "verification": notes[action] if ok else "Windows did not report the change"}


def show_desktop(show: bool = True) -> dict:
    """Minimise every window (like Win+D), or bring them back (``show=False``)."""
    _need_windows("window control")
    import comtypes.client

    before = [w for w in windows() if not w["minimized"]]
    with system._com():
        shell = comtypes.client.CreateObject("Shell.Application", dynamic=True)
        if show:
            shell.MinimizeAll()
        else:
            shell.UndoMinimizeALL()
    if show:
        ok = _wait(lambda: not [w for w in windows() if not w["minimized"]], 2.5, 0.15)
        left = [w for w in windows() if not w["minimized"]]
        ok = ok or len(left) < len(before)
        note = f"{len(before) - len(left)} window(s) minimised" + (f", {len(left)} stayed open" if left else "")
    else:
        ok = _wait(lambda: any(not w["minimized"] for w in windows()), 2.5, 0.15)
        note = "windows are back" if ok else "no window came back"
    return {"show": show, "verified": ok, "verification": note}


def list_windows() -> dict:
    _need_windows("window control")
    names, seen = [], set()
    for w in windows():
        if w["self"]:
            continue
        n = _label(w)
        if n.lower() not in seen:
            seen.add(n.lower())
            names.append(n)
    return {"windows": names[:12], "count": len(names)}


# -- system --------------------------------------------------------------------------------------
def lock_pc() -> dict:
    _need_windows("locking the PC")
    if not ctypes.windll.user32.LockWorkStation():
        raise ActionError("Windows did not lock the PC", "lock_failed")
    ok = _wait(lambda: bool(system._pids(("logonui.exe",))), 4, 0.2)
    return {"verified": ok, "verification": "the lock screen is showing" if ok else "the lock screen was not seen"}


def screenshot_dir() -> Path:
    from ..config import get_settings

    return get_settings().data_dir / "screenshots"


class _BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
                ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
                ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD)]


def _grab() -> tuple[int, int, np.ndarray]:
    """All screens as one RGB image (GDI, no extra library)."""
    u, g = ctypes.windll.user32, ctypes.windll.gdi32
    for f in (u.GetDC, g.CreateCompatibleDC, g.CreateCompatibleBitmap, g.SelectObject):
        f.restype = ctypes.c_void_p
    u.GetDC.argtypes = [ctypes.c_void_p]
    u.ReleaseDC.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    g.CreateCompatibleDC.argtypes = [ctypes.c_void_p]
    g.CreateCompatibleBitmap.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
    g.SelectObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    g.BitBlt.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_void_p,
                         ctypes.c_int, ctypes.c_int, wintypes.DWORD]
    g.GetDIBits.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p,
                            ctypes.c_void_p, ctypes.c_uint]
    g.DeleteObject.argtypes = g.DeleteDC.argtypes = [ctypes.c_void_p]
    with _dpi_aware():
        x, y = u.GetSystemMetrics(76), u.GetSystemMetrics(77)  # SM_XVIRTUALSCREEN, SM_YVIRTUALSCREEN
        w, h = u.GetSystemMetrics(78), u.GetSystemMetrics(79)
        hdc = u.GetDC(None)
        mem = g.CreateCompatibleDC(hdc)
        bmp = g.CreateCompatibleBitmap(hdc, w, h)
        old = g.SelectObject(mem, bmp)
        try:
            if not g.BitBlt(mem, 0, 0, w, h, hdc, x, y, 0x00CC0020 | 0x40000000):  # SRCCOPY | CAPTUREBLT
                raise ActionError("Windows did not give the screen image", "screenshot_failed")
            bi = _BITMAPINFOHEADER(ctypes.sizeof(_BITMAPINFOHEADER), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
            buf = ctypes.create_string_buffer(w * h * 4)
            if g.GetDIBits(mem, bmp, 0, h, buf, ctypes.byref(bi), 0) != h:
                raise ActionError("Windows did not give the screen image", "screenshot_failed")
        finally:
            g.SelectObject(mem, old)
            g.DeleteObject(bmp)
            g.DeleteDC(mem)
            u.ReleaseDC(None, hdc)
    bgra = np.frombuffer(buf.raw, dtype=np.uint8).reshape(h, w, 4)
    return w, h, bgra[:, :, 2::-1]


def png_bytes(rgb: np.ndarray) -> bytes:
    """A minimal PNG writer (8-bit RGB), so no image library is needed."""
    h, w, _ = rgb.shape
    raw = np.concatenate([np.zeros((h, 1), dtype=np.uint8), rgb.reshape(h, w * 3)], axis=1).tobytes()

    def chunk(kind: bytes, data: bytes) -> bytes:
        return len(data).to_bytes(4, "big") + kind + data + zlib.crc32(kind + data).to_bytes(4, "big")

    ihdr = w.to_bytes(4, "big") + h.to_bytes(4, "big") + bytes([8, 2, 0, 0, 0])
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")


def screenshot() -> dict:
    """Save all screens as a PNG in KOCHERLA's own data folder (on this PC only, never uploaded)."""
    _need_windows("screenshots")
    w, h, rgb = _grab()
    folder = screenshot_dir()
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"Screenshot {dt.datetime.now():%Y-%m-%d %H-%M-%S}.png"
    path.write_bytes(png_bytes(rgb))
    ok = path.is_file() and path.stat().st_size > 100
    return {"path": str(path), "folder": str(folder), "width": w, "height": h, "verified": ok,
            "verification": f"saved a {w}×{h} image" if ok else "the file was not saved"}


_PERSONALIZE = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"


def _theme() -> tuple[int | None, int | None]:
    import winreg

    vals = []
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _PERSONALIZE) as k:
        for name in ("AppsUseLightTheme", "SystemUsesLightTheme"):
            try:
                vals.append(int(winreg.QueryValueEx(k, name)[0]))
            except OSError:
                vals.append(None)
    return vals[0], vals[1]


def set_dark_mode(on: bool) -> dict:
    """Windows' own dark / light mode for apps and the taskbar (the Settings > Colours switch)."""
    _need_windows("dark mode")
    import winreg

    light = 0 if on else 1
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _PERSONALIZE, 0, winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k, "AppsUseLightTheme", 0, winreg.REG_DWORD, light)
        winreg.SetValueEx(k, "SystemUsesLightTheme", 0, winreg.REG_DWORD, light)
    res = ctypes.c_size_t()
    u = ctypes.windll.user32
    u.SendMessageTimeoutW.argtypes = [wintypes.HWND, ctypes.c_uint, wintypes.WPARAM, ctypes.c_wchar_p,
                                      ctypes.c_uint, ctypes.c_uint, ctypes.POINTER(ctypes.c_size_t)]
    # tell open apps that the colours changed (Settings does the same)
    u.SendMessageTimeoutW(wintypes.HWND(0xFFFF), 0x001A, 0, "ImmersiveColorSet", 0x0002, 1500, ctypes.byref(res))
    apps, sys_ = _theme()
    ok = apps == light and sys_ == light
    return {"dark": on, "verified": ok,
            "verification": ("Windows reports dark mode" if on else "Windows reports light mode") if ok
            else "the setting did not change"}


# Settings pages that can be opened (fixed ms-settings: links; Windows has no public switch for Wi-Fi,
# Bluetooth or Focus, so those open their page instead)
SETTINGS_PAGES = {
    "wifi": "ms-settings:network-wifi", "bluetooth": "ms-settings:bluetooth", "display": "ms-settings:display",
    "sound": "ms-settings:sound", "battery": "ms-settings:batterysaver", "update": "ms-settings:windowsupdate",
    "notifications": "ms-settings:notifications", "night_light": "ms-settings:nightlight",
    "apps": "ms-settings:appsfeatures", "personalization": "ms-settings:personalization",
    "privacy": "ms-settings:privacy", "network": "ms-settings:network-status", "focus": "ms-settings:quiethours",
    "storage": "ms-settings:storagesense", "mouse": "ms-settings:mousetouchpad", "keyboard": "ms-settings:typing",
}


def open_settings_page(page: str) -> dict:
    _need_windows("opening Settings")
    uri = SETTINGS_PAGES.get(page)
    if uri is None:
        raise ActionError(f"unknown Settings page '{page}'", "bad_args")
    os.startfile(uri)  # type: ignore[attr-defined]  # noqa: S606 - fixed ms-settings: link
    # Windows keeps SystemSettings.exe running in the background, so look for its window instead
    ok = _wait(lambda: any(w["class"] == "ApplicationFrameWindow" and _SETTINGS_TITLE.search(w["title"])
                           for w in windows()), 6, 0.3)
    return {"page": page, "verified": ok, "verification": "the Settings window is open" if ok
            else "no Settings window was seen"}


_SETTINGS_TITLE = re.compile(r"settings|సెట్టింగ్|सेटिंग", re.I)


# -- power ---------------------------------------------------------------------------------------
POWER_ACTIONS = ("shutdown", "restart", "sleep")
SLEEP_DELAY_S = 10
_sleep_timer: threading.Timer | None = None


def _shutdown_exe() -> str:
    return str(Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "shutdown.exe")


def _suspend() -> None:
    ctypes.windll.powrprof.SetSuspendState(0, 0, 0)  # sleep (not hibernate), wake events allowed


HALT = threading.Event()  # set by the emergency stop (backend/security/center.py): typing ends at once
_power_until = 0.0  # when the shutdown or restart KOCHERLA scheduled happens (time.time)


def power_pending() -> bool:
    """A shutdown, restart or sleep that KOCHERLA started is waiting to happen."""
    return time.time() < _power_until or bool(_sleep_timer is not None and _sleep_timer.is_alive())


def power(action: str, minutes: float = 1) -> dict:
    """Shut down / restart after ``minutes`` (Windows' own timer, cancellable), or sleep after a few seconds."""
    global _sleep_timer, _power_until
    _need_windows("power control")
    if action not in POWER_ACTIONS:
        raise ActionError(f"unknown power action '{action}'", "bad_args")
    if action == "sleep":
        if _sleep_timer is not None:
            _sleep_timer.cancel()
        _sleep_timer = threading.Timer(SLEEP_DELAY_S, _suspend)
        _sleep_timer.daemon = True
        _sleep_timer.start()
        return {"action": action, "seconds": SLEEP_DELAY_S, "verified": _sleep_timer.is_alive(),
                "verification": f"sleep starts in {SLEEP_DELAY_S} seconds; say cancel to stop it"}
    secs = int(max(30, min(24 * 3600, round(float(minutes) * 60))))
    flag = "/s" if action == "shutdown" else "/r"
    r = subprocess.run([_shutdown_exe(), flag, "/t", str(secs)], capture_output=True, text=True,  # noqa: S603
                       timeout=15, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    ok = r.returncode == 0
    if not ok and r.returncode == 1190:  # ERROR_SHUTDOWN_IS_SCHEDULED
        raise ActionError("a shutdown or restart is already scheduled; say cancel shutdown first", "power_scheduled")
    if ok:
        _power_until = time.time() + secs
    return {"action": action, "seconds": secs, "verified": ok,
            "verification": f"Windows accepted it, in {secs} seconds" if ok
            else f"Windows refused it (code {r.returncode})"}


def power_cancel() -> dict:
    global _sleep_timer, _power_until
    _need_windows("power control")
    _power_until = 0.0
    cancelled_sleep = False
    if _sleep_timer is not None and _sleep_timer.is_alive():
        _sleep_timer.cancel()
        cancelled_sleep = True
    _sleep_timer = None
    r = subprocess.run([_shutdown_exe(), "/a"], capture_output=True, text=True, timeout=15,  # noqa: S603
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode != 0 and not cancelled_sleep:
        if r.returncode == 1116:  # ERROR_NO_SHUTDOWN_IN_PROGRESS
            raise ActionError("no shutdown, restart or sleep is scheduled", "power_nothing")
        raise ActionError(f"Windows did not cancel it (code {r.returncode})", "power_cancel_failed")
    return {"verified": True, "verification": "cancelled" + (" (sleep)" if cancelled_sleep else "")}


# -- keyboard ------------------------------------------------------------------------------------
class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("ki", _KEYBDINPUT), ("mi", _MOUSEINPUT)]


class _INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]


_KEYUP, _UNICODE, _EXTENDED = 0x0002, 0x0004, 0x0001
_EXT_VK = {0x25, 0x26, 0x27, 0x28, 0x2D, 0x2E, 0x24, 0x23, 0x21, 0x22}  # arrows, ins, del, home, end, pgup/dn


def _key(vk: int, up: bool = False) -> _INPUT:
    flags = (_KEYUP if up else 0) | (_EXTENDED if vk in _EXT_VK else 0)
    return _INPUT(1, _INPUTUNION(ki=_KEYBDINPUT(vk, 0, flags, 0, 0)))


def _char(unit: int, up: bool = False) -> _INPUT:
    return _INPUT(1, _INPUTUNION(ki=_KEYBDINPUT(0, unit, _UNICODE | (_KEYUP if up else 0), 0, 0)))


def _send(events: list[_INPUT]) -> int:
    if not events:
        return 0
    arr = (_INPUT * len(events))(*events)
    return int(ctypes.windll.user32.SendInput(len(events), arr, ctypes.sizeof(_INPUT)))


CTRL, SHIFT, ALT = 0x11, 0x10, 0x12
# The only keys KOCHERLA presses. No Windows-key shortcuts, no Alt+F4, no Ctrl+Alt+Del, no Task Manager.
KEYS: dict[str, tuple[int, ...]] = {
    "enter": (0x0D,), "tab": (0x09,), "escape": (0x1B,), "backspace": (0x08,), "delete": (0x2E,), "space": (0x20,),
    "up": (0x26,), "down": (0x28,), "left": (0x25,), "right": (0x27,), "home": (0x24,), "end": (0x23,),
    "page_up": (0x21,), "page_down": (0x22,), "f5": (0x74,), "f11": (0x7A,),
    "copy": (CTRL, 0x43), "paste": (CTRL, 0x56), "cut": (CTRL, 0x58), "select_all": (CTRL, 0x41),
    "undo": (CTRL, 0x5A), "redo": (CTRL, 0x59), "save": (CTRL, 0x53), "find": (CTRL, 0x46), "new": (CTRL, 0x4E),
    "new_tab": (CTRL, 0x54), "close_tab": (CTRL, 0x57), "reopen_tab": (CTRL, SHIFT, 0x54), "print": (CTRL, 0x50),
    "bold": (CTRL, 0x42), "italic": (CTRL, 0x49), "underline": (CTRL, 0x55),
    "zoom_in": (CTRL, 0xBB), "zoom_out": (CTRL, 0xBD), "zoom_reset": (CTRL, 0x30),
    "next_tab": (CTRL, 0x09), "previous_tab": (CTRL, SHIFT, 0x09), "switch_window": (ALT, 0x09),
    "refresh": (0x74,), "fullscreen": (0x7A,),
}
KEY_LABELS = {"enter": "Enter", "tab": "Tab", "escape": "Escape", "backspace": "Backspace", "delete": "Delete",
              "space": "Space", "up": "Up", "down": "Down", "left": "Left", "right": "Right", "home": "Home",
              "end": "End", "page_up": "Page Up", "page_down": "Page Down", "f5": "F5", "f11": "F11",
              "copy": "Ctrl+C", "paste": "Ctrl+V", "cut": "Ctrl+X", "select_all": "Ctrl+A", "undo": "Ctrl+Z",
              "redo": "Ctrl+Y", "save": "Ctrl+S", "find": "Ctrl+F", "new": "Ctrl+N", "new_tab": "Ctrl+T",
              "close_tab": "Ctrl+W", "reopen_tab": "Ctrl+Shift+T", "print": "Ctrl+P", "bold": "Ctrl+B",
              "italic": "Ctrl+I", "underline": "Ctrl+U", "zoom_in": "Ctrl+Plus", "zoom_out": "Ctrl+Minus",
              "zoom_reset": "Ctrl+0", "next_tab": "Ctrl+Tab", "previous_tab": "Ctrl+Shift+Tab",
              "switch_window": "Alt+Tab", "refresh": "F5", "fullscreen": "F11"}

# Windows where typed text or Enter could run a command.
_TERMINALS = {"cmd.exe", "powershell.exe", "pwsh.exe", "windowsterminal.exe", "wt.exe", "conhost.exe",
              "openconsole.exe", "bash.exe", "wsl.exe", "wslhost.exe", "mintty.exe", "putty.exe", "kitty.exe",
              "alacritty.exe", "wezterm-gui.exe", "powershell_ise.exe", "regedit.exe", "mmc.exe"}
_TERMINAL_CLASSES = {"ConsoleWindowClass", "CASCADIA_HOSTING_WINDOW_CLASS", "PseudoConsoleWindow"}


def _blocked(w: dict) -> bool:
    return (w["process"] in _TERMINALS or w["class"] in _TERMINAL_CLASSES
            or (w["class"] == "#32770" and w["title"].strip().lower() in ("run", "రన్", "चलाएँ")))


def _target(app: str) -> dict:
    """The window to type into: the named app, or the one the user was using. A named app that is
    still starting ("open notepad and type hello") gets a few seconds to show its window."""
    found: list[dict] = []

    def look() -> bool:
        try:
            found[:] = [find_window(app or "")]
            return True
        except ActionError as e:
            if e.code != "window_not_found":
                raise
            return False

    if not _wait(look, 6 if app else 0, 0.3):
        find_window(app or "")  # raises the not-found error
    w = found[0]
    if w["self"]:
        raise ActionError("that is KOCHERLA's own window", "typing_self")
    if _blocked(w):
        raise ActionError("I don't type or press keys in terminals or the Run box: it could run commands",
                          "typing_blocked")
    if not _bring_to_front(w["hwnd"]):
        raise ActionError(f"{_label(w)} could not be brought to the front", "window_focus_failed")
    time.sleep(0.15)
    if _foreground() != w["hwnd"]:  # something else took the front in the meantime
        raise ActionError(f"{_label(w)} is not the front window", "window_focus_failed")
    return w


def _focused_element():
    with contextlib.suppress(Exception):
        return system._uia().GetFocusedElement()
    return None


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").replace("\u200b", "").replace("\r", " ")).strip().casefold()


TYPE_DELAY_S = 0.012  # measured: Windows 11 Notepad lost most of a 36-character burst, none at 10 ms apart


def type_text(text: str, app: str = "") -> dict:
    """Type ``text`` (any language) into the named app, or the window the user was using."""
    _need_windows("typing")
    text = re.sub(r"[\r\n]+", " ", text or "").strip()  # typing never presses Enter
    if not text or len(text) > 500:
        raise ActionError("the text to type needs 1 to 500 characters", "bad_args")
    with system._com():
        w = _target(app)
        el = _focused_element()
        is_password = False
        with contextlib.suppress(Exception):
            is_password = bool(el is not None and el.CurrentIsPassword)
        if is_password:
            raise ActionError("that is a password box; I don't type there", "typing_password")
        before = _norm(system._el_text(el)) if el is not None else ""
        units = []
        for b in range(0, len(enc := text.encode("utf-16-le")), 2):
            units.append(int.from_bytes(enc[b:b + 2], "little"))
        sent = 0
        for u in units:  # one character at a time: Notepad and others drop keys that arrive in a burst
            if HALT.is_set():
                raise ActionError("typing was stopped", "automation_stopped")
            sent += _send([_char(u), _char(u, up=True)])
            time.sleep(TYPE_DELAY_S)
        if sent != len(units) * 2:
            raise ActionError("Windows did not accept the keys (the app may be running as administrator)",
                              "typing_refused")
        want = _norm(text)
        el = _focused_element() or el

        def landed() -> bool:
            now = _norm(system._el_text(el)) if el is not None else ""
            return want in now and (want not in before or now.count(want) > before.count(want))

        ok = _wait(landed, 2.0, 0.15)
    return {"window": _label(w), "chars": len(text), "verified": ok,
            "verification": "the text is in the box" if ok else "typed, but this app does not let me read its text back"}


def _clipboard_seq() -> int:
    return int(ctypes.windll.user32.GetClipboardSequenceNumber())


def press_keys(key: str, app: str = "", times: int = 1) -> dict:
    _need_windows("key presses")
    combo = KEYS.get(key)
    if combo is None:
        raise ActionError(f"'{key}' is not a key KOCHERLA presses", "bad_key")
    times = max(1, min(20, int(times)))
    w = _target(app)
    seq = _clipboard_seq()
    *mods, main = combo
    sent = 0
    for _ in range(times):
        ev = [_key(m) for m in mods] + [_key(main), _key(main, up=True)] + [_key(m, up=True) for m in reversed(mods)]
        sent += _send(ev)
        time.sleep(0.04)
    if sent == 0:
        raise ActionError("Windows did not accept the keys (the app may be running as administrator)",
                          "typing_refused")
    label = KEY_LABELS.get(key, key)
    if key in ("copy", "cut"):
        ok = _wait(lambda: _clipboard_seq() != seq, 1.0, 0.05)
        note = "the clipboard changed" if ok else "the clipboard did not change (was anything selected?)"
    else:  # Windows does not report what an app did with a key
        ok, note = False, "keys sent; Windows does not report what the app did with them"
    return {"key": key, "label": label, "times": times, "window": _label(w), "sent": True, "verified": ok,
            "verification": note}

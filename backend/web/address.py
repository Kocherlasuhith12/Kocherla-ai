"""Which page is meant when nobody can say its address: the link the user copied, or the page open in the browser.
Both are looked at only when the user asks for them, and nothing but a web address is taken."""
from __future__ import annotations

import contextlib
import ctypes
import re
import sys

from ..actions import desktop, system
from ..actions.system import ActionError
from ..tools.online import OnlineError

_LINK = re.compile(r"https?://[^\s<>\"']+", re.I)
_BARE = re.compile(r"(?:[a-z0-9-]+\.)+[a-z]{2,}(?:/[^\s<>\"']*)?", re.I)
_EDIT, _CONTROL_TYPE, _ACCELERATOR, _AUTOMATION_ID = 50004, 30003, 30006, 30011


def first_link(text: str) -> str:
    """The web address in this text, "" if there is none."""
    t = (text or "").strip()[:4000]
    if m := _LINK.search(t):
        return m.group().rstrip(".,;:!?)]}'’”")
    return t if _BARE.fullmatch(t) else ""


def _clipboard_text() -> str:
    if sys.platform != "win32":
        return ""
    u, k = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
    u.OpenClipboard.argtypes, u.GetClipboardData.restype = [ctypes.c_void_p], ctypes.c_void_p
    k.GlobalLock.argtypes, k.GlobalLock.restype, k.GlobalUnlock.argtypes = [ctypes.c_void_p], ctypes.c_void_p, [ctypes.c_void_p]
    if not system._wait(lambda: bool(u.OpenClipboard(None)), 0.5, 0.05):
        return ""
    try:
        h = u.GetClipboardData(13)  # CF_UNICODETEXT
        p = k.GlobalLock(h) if h else None
        if not p:
            return ""
        try:
            return ctypes.wstring_at(p)
        finally:
            k.GlobalUnlock(h)
    finally:
        u.CloseClipboard()


def copied_link() -> str:
    link = first_link(_clipboard_text())
    if not link:
        raise OnlineError("No link was copied.", "page_no_link")
    return link


def _address_bar(hwnd: int) -> str:
    """What the browser's address bar shows. Found by what it is in every language: Ctrl+L (Edge, Chrome, Brave) or its
    name inside Firefox. Nothing else in the window is read."""
    with system._com():
        auto = system._uia()
        bar = auto.CreateAndCondition(
            auto.CreatePropertyCondition(_CONTROL_TYPE, _EDIT),
            auto.CreateOrCondition(auto.CreatePropertyCondition(_ACCELERATOR, "Ctrl+L"),
                                   auto.CreatePropertyCondition(_AUTOMATION_ID, "urlbar-input")))
        el = auto.ElementFromHandle(hwnd).FindFirst(4, bar)
        return system._el_text(el) if el else ""


def open_page() -> str:
    """The address of the page in the browser window that the user is using."""
    try:
        w = desktop.find_window("")
    except ActionError:
        w = None
    text = ""
    if w and w["process"].lower() in desktop.BROWSERS:
        with contextlib.suppress(Exception):
            text = _address_bar(w["hwnd"])
    link = first_link(text)
    if not link:
        raise OnlineError("No web page is open in front.", "page_no_tab")
    return link

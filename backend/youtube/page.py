"""YouTube's own page in the user's browser, used the way a screen reader uses it: Windows' accessibility interface (UI
Automation) shows the search box, the titles and the player's buttons, and presses them. KOCHERLA does here what the user
asked for, one thing at a time; it fetches nothing from youtube.com itself, downloads nothing and hides no adverts.

Parts of the page are recognised by the names YouTube's page gives them (CSS classes and ids) and by the address behind a
link, not by their text, so it works in every language YouTube is set to. Chrome, Edge, Brave, Opera and Vivaldi show a
page this way; in other browsers ``Unreadable`` is raised and the caller opens an address instead.

Keys (YouTube's own shortcuts) are sent to the YouTube window only, never to "whatever is in front"."""
from __future__ import annotations

import contextlib
import ctypes
import re
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from ..actions import desktop, system
from ..actions.system import IS_WINDOWS, ActionError

HOME = "https://www.youtube.com/"
READABLE = {"chrome.exe", "msedge.exe", "brave.exe", "opera.exe", "vivaldi.exe"}
# the open tab is YouTube: "Song - YouTube - Google Chrome", "(2) YouTube - ...", "YouTube and 3 more pages - ..."; not
# "youtube - Google Search" or "... - YouTube Music"
_TITLE = re.compile(r"(?:^(?:\(\d+\+?\)\s*)?|\s[-–—]\s)YouTube(?=$|\s[-–—]\s|\s+and\s+\d+\s+more)")
_BUTTON, _EDIT, _LINK, _COMBO, _SLIDER, _TAB, _DOCUMENT = 50000, 50004, 50005, 50003, 50015, 50019, 50030
_TYPE, _ACCELERATOR, _ID, _CLASS = 30003, 30006, 30011, 30012
_INVOKE, _VALUE, _RANGE, _SCROLL, _EXPAND, _SELECT, _TOGGLE = 10000, 10002, 10003, 10004, 10005, 10010, 10015
_LENGTH = re.compile(r"[\s,]+(?:\d+\s*(?:hours?|minutes?|seconds?|घंटे|घंटा|मिनट|सेकंड|గంటలు|గంట|నిమిషాలు|నిమిషం|సెకన్లు|సెకను)[\s,]*)+$", re.I)
_PAUSE_WORD = re.compile(r"pause|रोकें|रोके|पॉज़|विराम|పాజ్|పాజ్", re.I)
_PLAY_WORD = re.compile(r"play|चलाएं|चलाएँ|प्ले|ప్లే", re.I)
KEYS = {"enter": 0x0D, "left": 0x25, "right": 0x27, "up": 0x26, "down": 0x28, "j": 0x4A, "k": 0x4B, "l": 0x4C,
        "delete": 0x2E, **{str(d): 0x30 + d for d in range(10)}}


class Unreadable(RuntimeError):
    """This browser does not show its pages to other programs."""


@dataclass
class Video:
    title: str
    id: str
    kind: str = "video"  # video | short | playlist
    visible: bool = True
    length: str = ""
    open: Callable[[], object] = field(default=lambda: None, repr=False)


def video_id(address: str) -> str:
    """The video behind an address on youtube.com, "" when there is none."""
    u = urlsplit(address or "")
    if (u.hostname or "").removeprefix("www.").removeprefix("m.") != "youtube.com":
        return ""
    vid = parse_qs(u.query).get("v", [""])[0] if u.path == "/watch" else u.path.split("/")[2] if u.path.startswith("/shorts/") else ""
    return vid if re.fullmatch(r"[\w-]{11}", vid) else ""


def searched(address: str) -> str | None:
    """The words searched for on a results page; None when it is another page."""
    u = urlsplit(address or "")
    return " ".join(parse_qs(u.query).get("search_query", [""])[0].split()) if u.path == "/results" else None


def clean_title(window_title: str) -> str:
    """"(2) Song - YouTube - Google Chrome" -> "Song"; "" on YouTube's own pages without a title."""
    m = list(_TITLE.finditer(window_title or ""))
    head = window_title[:m[-1].start()] if m else ""
    return re.sub(r"^\(\d+\+?\)\s*", "", head).strip()


def _user32():
    from ctypes import wintypes

    u = ctypes.WinDLL("user32")
    u.PostMessageW.argtypes = [wintypes.HWND, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t]
    return u


def _pattern(el, number: int, interface: str):
    from comtypes.gen import UIAutomationClient as uia

    p = el.GetCurrentPattern(number)
    return p.QueryInterface(getattr(uia, interface)) if p else None


def press(el) -> bool:
    """A click on this button or link, as a screen reader does it. False when it is switched off."""
    with contextlib.suppress(Exception):
        for number, interface, what in ((_INVOKE, "IUIAutomationInvokePattern", "Invoke"), (_TOGGLE, "IUIAutomationTogglePattern", "Toggle"),
                                        (_EXPAND, "IUIAutomationExpandCollapsePattern", "Expand")):
            if p := _pattern(el, number, interface):
                getattr(p, what)()
                return True
    return False


def wait(pred: Callable[[], object], seconds: float, step: float = 0.1) -> bool:
    """Like system._wait; the emergency stop ends it."""
    end = time.monotonic() + seconds
    while True:
        if desktop.HALT.is_set():
            raise ActionError("it was stopped", "automation_stopped")
        if pred():
            return True
        if time.monotonic() >= end:
            return False
        time.sleep(step)


class Page:
    """One YouTube tab. Everything is read anew each time: YouTube changes its page while it is open."""

    def __init__(self, auto, hwnd: int) -> None:
        self.auto, self.hwnd = auto, hwnd
        self.root = auto.ElementFromHandle(hwnd)

    # -- finding things ---------------------------------------------------------------------------------
    def _is(self, prop: int, value):
        return self.auto.CreatePropertyCondition(prop, value)

    def _all(self, cond) -> list:
        found = self.root.FindAll(4, cond)  # descendants
        return [found.GetElement(i) for i in range(found.Length)]

    def _first(self, *types: int, cls: str = "", aid: str = ""):
        """The first element of these types with this class (one of its words, or a part when it ends with *)."""
        for t in types:
            for el in self._all(self._is(_TYPE, t)):
                with contextlib.suppress(Exception):  # gone in the meantime
                    have = el.CurrentClassName or ""
                    if (not cls or (cls[:-1].lower() in have.lower() if cls.endswith("*") else cls in have.split())) and (
                            not aid or el.CurrentAutomationId == aid):
                        return el
        return None

    def _document(self):
        return self.root.FindFirst(4, self.auto.CreateAndCondition(self._is(_TYPE, _DOCUMENT), self._is(_ID, "RootWebArea")))

    def address(self) -> str:
        with contextlib.suppress(Exception):
            return system._el_text(self._document())
        return ""

    def title(self) -> str:
        """The window's title: always up to date, also while the page is still loading."""
        return clean_title(desktop._title(self.hwnd))

    def awake(self) -> bool:
        """The browser shows the page to us (it begins when it is first asked), and what it shows is the page in front."""
        if urlsplit(self.address()).hostname not in ("www.youtube.com", "youtube.com"):
            return False
        return self._search_box() is not None or self._first(_BUTTON, cls="ytp-play-button") is not None

    # -- search ---------------------------------------------------------------------------------------------
    def _search_box(self):
        return self._first(_COMBO, _EDIT, cls="searchbox*")

    def search(self, text: str) -> bool:
        """Writes into YouTube's search box and presses its Search button. True when the page shows the results."""
        want = " ".join(text.split())
        if self.full_screen():
            self.button("ytp-fullscreen-button")
        box = self._search_box()
        if box is None and (narrow := self._first(_BUTTON, aid="search-button-narrow")):  # a narrow window shows only a magnifier
            press(narrow)
            wait(lambda: self._search_box() is not None, 2)
            box = self._search_box()
        if box is not None:
            with contextlib.suppress(Exception):
                _pattern(box, _VALUE, "IUIAutomationValuePattern").SetValue(want)
                go = self._first(_BUTTON, cls="ytSearchboxComponentSearchButton") or self._first(_BUTTON, aid="search-icon-legacy")
                if go is None or not press(go):
                    box.SetFocus()
                    self.key("enter")
                if wait(lambda: searched(self.address()) == want, 6):
                    return True
        return self.go(system.youtube_url(want), lambda a: searched(a) == want)

    # -- the titles on the page ----------------------------------------------------------------------------------
    def videos(self) -> list[Video]:
        """The videos, Shorts and playlists on the page, in its order. Adverts have no such title and are left out."""
        out, seen = [], set()
        in_list = urlsplit(self.address()).path == "/playlist"
        for el in self._all(self._is(_TYPE, _LINK)):
            with contextlib.suppress(Exception):
                cls, aid = el.CurrentClassName or "", el.CurrentAutomationId or ""
                short = "shortsLockup" in cls
                if not (aid in ("video-title", "video-title-link") or "MetadataViewModelTitle" in cls or short):
                    continue
                address, name = system._el_text(el), " ".join((el.CurrentName or "").split())
                vid = video_id(address)
                title = _LENGTH.sub("", name)
                length = name[len(title):].strip(" ,")
                # a song's link names its mix too ("&list=RD..."): with a length of its own it is still one video
                kind = "short" if "/shorts/" in address else "playlist" if "list=" in address and not (in_list or aid or length) else "video"
                if vid and title and (vid, kind) not in seen:
                    seen.add((vid, kind))
                    out.append(Video(title, vid, kind, not el.CurrentIsOffscreen, length, lambda el=el: press(el)))
        return out

    def settled(self, before: list[str] = (), query: str = "", seconds: float = 6) -> list[Video]:
        """The titles once the page has stopped changing. ``before``: the ids that stood on the page it came from, ``query``:
        what was searched for. YouTube changes the address first and keeps the old titles until the new ones are there, so
        the window must carry the search words too ("sprite fright - YouTube") before a title is believed."""
        last: list[str] = []
        out: list[Video] = []
        old = set(before)
        end = time.monotonic() + seconds

        def still() -> bool:
            nonlocal last, out
            out = self.videos()
            ids = [v.id for v in out]
            same, last = bool(ids) and ids == last, ids
            late = time.monotonic() > end - seconds / 2  # the same search again, or a title that YouTube writes differently
            return same and (late or not old.intersection(ids) and (not query or self.title().casefold() == query.casefold()))

        wait(still, seconds, 0.2)
        return out

    def channel(self) -> str:
        """The channel of the video that is open."""
        el = self._first(_LINK, cls="ytd-video-owner-renderer")
        return " ".join((el.CurrentName or "").split()) if el else ""

    def channels(self) -> list[tuple[str, Callable[[], object]]]:
        """The channels that the page names, with the click that opens each."""
        out, seen = [], set()
        for el in self._all(self._is(_TYPE, _LINK)):
            with contextlib.suppress(Exception):
                path = urlsplit(system._el_text(el)).path
                name = " ".join((el.CurrentName or "").split())
                if re.fullmatch(r"/(?:@[^/]+|channel/[\w-]+)", path) and name and path not in seen:
                    seen.add(path)
                    out.append((name, lambda el=el: press(el)))
        return out

    # -- moving about -----------------------------------------------------------------------------------------------
    def go(self, url: str, there: Callable[[str], bool]) -> bool:
        """Another page in the same tab, through the browser's address bar. ``url`` is always built from a fixed pattern."""
        if not url.startswith(HOME):
            raise ActionError("only YouTube's own pages are opened here", "bad_url")
        bar = self.root.FindFirst(4, self.auto.CreateAndCondition(self._is(_TYPE, _EDIT), self._is(_ACCELERATOR, "Ctrl+L")))
        if bar is None:
            return False
        bar.SetFocus()
        text = _pattern(bar, _VALUE, "IUIAutomationValuePattern")
        text.SetValue(url)
        if not wait(lambda: self._focus().CurrentAcceleratorKey == "Ctrl+L", 1, 0.05):  # keys belong in the address bar only
            return False
        # the browser completes an address to one it knows ("youtube.com/" -> "youtube.com/shorts/") and marks what it added
        if wait(lambda: text.CurrentValue != url, 0.2, 0.05):
            self.key("delete", on_page=False)
        if not wait(lambda: text.CurrentValue == url, 1, 0.05):
            return False
        self.key("enter", on_page=False)
        return wait(lambda: there(self.address()), 8)

    def back(self) -> bool:
        """The browser's Back button."""
        was = self.address()
        el = next(iter(self._all(self._is(_CLASS, "BackForwardButton"))), None)  # Back comes before Forward
        if el is None or not el.CurrentIsEnabled or not press(el):
            return False
        return wait(lambda: (now := self.address()) and now != was, 6)

    def scroll(self) -> bool:
        """One screen further down."""
        p = _pattern(self._document(), _SCROLL, "IUIAutomationScrollPattern")
        if p is None or not p.CurrentVerticallyScrollable:
            return False
        was = p.CurrentVerticalScrollPercent
        p.Scroll(2, 3)  # across: not at all, down: one page
        return wait(lambda: p.CurrentVerticalScrollPercent != was, 2, 0.05)

    # -- the player ----------------------------------------------------------------------------------------------------
    def button(self, cls: str) -> bool:
        """Presses one of the player's buttons. False when it is not there, or switched off."""
        el = self._first(_BUTTON, _LINK, cls=cls)
        return el is not None and press(el)

    def label(self, cls: str) -> str:
        el = self._first(_BUTTON, _LINK, cls=cls)
        return (el.CurrentName or "") if el else ""

    def pressable(self, cls: str) -> bool:
        el = self._first(_BUTTON, _LINK, cls=cls)
        return el is not None and bool(el.CurrentIsEnabled) and any(el.GetCurrentPattern(n) for n in (_INVOKE, _TOGGLE, _EXPAND))

    def is_on(self, cls: str) -> bool | None:
        """A button that stays down (captions). None: this button does not say."""
        el = self._first(_BUTTON, cls=cls)
        p = _pattern(el, _TOGGLE, "IUIAutomationTogglePattern") if el else None
        return p.CurrentToggleState == 1 if p else None

    def playing(self) -> bool | None:
        """The play button offers "Pause" while the video plays. None: there is no player, or no telling."""
        name = self.label("ytp-play-button")
        if _PAUSE_WORD.search(name):
            return True
        if _PLAY_WORD.search(name):
            return False
        at = self.time()
        if not name or at is None:
            return None
        time.sleep(1.2)  # YouTube in another language: does the time move?
        now = self.time()
        return None if now is None else now[0] > at[0]

    def time(self) -> tuple[float, float] | None:
        """(where the video is, how long it is), in seconds."""
        el = self._first(_SLIDER, cls="ytp-progress-bar")
        p = _pattern(el, _RANGE, "IUIAutomationRangeValuePattern") if el else None
        return (p.CurrentValue, p.CurrentMaximum) if p else None

    def settled_time(self) -> tuple[float, float] | None:
        """The time after a jump: read until it stands, or runs on at its own pace."""
        last = self.time()

        def stands() -> bool:
            nonlocal last
            was, last = last, self.time()
            return was is not None and last is not None and abs(last[0] - was[0]) < 2

        time.sleep(0.4)
        wait(stands, 1.5, 0.25)
        return last

    def advert(self) -> bool:
        """YouTube is showing an advert before or in the video: its player is marked so."""
        return self._first(50026, 50025, 50033, cls="ad-showing") is not None

    def width(self) -> int:
        """How wide the player is, in pixels (theater mode)."""
        el = self._first(50026, 50025, cls="html5-video-player")
        r = el.CurrentBoundingRectangle if el else None
        return r.right - r.left if r else 0

    def full_screen(self) -> bool:
        with desktop._dpi_aware():
            from ctypes import wintypes

            u, r, mi = _user32(), wintypes.RECT(), desktop._MONITORINFO()
            mi.cbSize = ctypes.sizeof(mi)
            u.MonitorFromWindow.restype, u.MonitorFromWindow.argtypes = wintypes.HMONITOR, [wintypes.HWND, wintypes.DWORD]
            u.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.c_void_p]
            u.GetWindowRect(wintypes.HWND(self.hwnd), ctypes.byref(r))
            u.GetMonitorInfoW(u.MonitorFromWindow(self.hwnd, 2), ctypes.byref(mi))
            m = mi.rcMonitor
            return (r.left, r.top, r.right, r.bottom) == (m.left, m.top, m.right, m.bottom)

    # -- keys ----------------------------------------------------------------------------------------------------------------
    def _focus(self):
        return self.auto.GetFocusedElement()

    def on_player(self) -> None:
        """Keys go to the player, not into a text box."""
        if el := self._first(_BUTTON, cls="ytp-play-button"):
            el.SetFocus()
            wait(lambda: self._focus().CurrentControlType not in (_EDIT, _COMBO), 1, 0.05)
        if self._focus().CurrentControlType in (_EDIT, _COMBO):
            raise ActionError("the player did not take the key", "youtube_no_player")

    def key(self, name: str, times: int = 1, on_page: bool = True) -> None:
        """A key for this window alone, wherever the keyboard is."""
        if on_page and name != "enter":
            self.on_player()
        u, code = _user32(), KEYS[name]
        scan = u.MapVirtualKeyW(code, 0) << 16
        for _ in range(times):
            u.PostMessageW(self.hwnd, 0x100, code, 1 | scan)  # WM_KEYDOWN, WM_KEYUP
            time.sleep(0.03)
            u.PostMessageW(self.hwnd, 0x101, code, 1 | scan | 0xC0000000)
            time.sleep(0.03)

    def _in_front(self) -> None:
        if desktop._foreground() != self.hwnd:
            raise ActionError("YouTube is not the front window", "window_focus_failed")

    def window_key(self, key: str) -> None:
        """One of desktop.press_keys' keys (F11 for full screen)."""
        self._in_front()
        desktop.press_keys(key)

    def speed_key(self, faster: bool, times: int = 1) -> None:
        """Shift + > or <: these need the real keyboard, so the YouTube window must be in front."""
        self.on_player()
        self._in_front()
        code = 0xBE if faster else 0xBC
        for _ in range(times):
            desktop._send([desktop._key(desktop.SHIFT), desktop._key(code), desktop._key(code, up=True), desktop._key(desktop.SHIFT, up=True)])
            time.sleep(0.12)


# -- which tab ---------------------------------------------------------------------------------------------------------------------
def _windows() -> list[dict]:
    return [w for w in desktop.windows() if w["process"].lower() in READABLE and not w["self"]]


def _behind(auto, wins: list[dict]) -> dict | None:
    """A YouTube tab behind another tab: chooses it. Of the other tabs nothing is kept."""
    for w in wins:
        with contextlib.suppress(Exception):
            found = auto.ElementFromHandle(w["hwnd"]).FindAll(4, auto.CreatePropertyCondition(_TYPE, _TAB))
            for i in range(found.Length):
                tab = found.GetElement(i)
                if _TITLE.search(tab.CurrentName or "") and (p := _pattern(tab, _SELECT, "IUIAutomationSelectionItemPattern")):
                    p.Select()
                    if wait(lambda w=w: _TITLE.search(desktop._title(w["hwnd"])), 2, 0.05):
                        return w
    return None


def where() -> str:
    """"front": YouTube is the page in the window the user is using (KOCHERLA's own window does not count), "open": it is
    the open tab of another window, "": neither. Only window titles are looked at, and only for the word YouTube."""
    if not IS_WINDOWS:
        return ""
    with contextlib.suppress(Exception):
        if not any(_TITLE.search(title) for _, _, title, _ in system._top_windows()):
            return ""  # the usual case, answered at once
        wins = [w for w in desktop.windows() if not w["self"]]
        on = [w["process"].lower() in READABLE and bool(_TITLE.search(w["title"])) for w in wins]
        return "front" if on and on[0] and not wins[0]["minimized"] else "open" if any(on) else ""
    return ""


def _default_readable() -> bool:
    return Path(system.default_browser_exe() or "").name.lower() in READABLE


@contextlib.contextmanager
def open_page(start: str = "") -> Iterator[Page]:
    """The YouTube tab, in front and ready. ``start``: the address to open when there is none; without it that is an error."""
    if not IS_WINDOWS:
        raise Unreadable("only on Windows")
    with system._com():
        auto = system._uia()
        wins = _windows()
        w = next((w for w in wins if _TITLE.search(w["title"])), None) or _behind(auto, wins)
        if w is None:
            if not start:
                raise ActionError("YouTube is not open in the browser", "youtube_not_open")
            if not _default_readable():
                raise Unreadable("the default browser does not show its pages to other programs")
            system.open_url(start)
            found: list[dict] = []

            def opened() -> bool:
                found[:] = [w for w in _windows() if _TITLE.search(w["title"])][:1]
                return bool(found)

            if not wait(opened, 15, 0.2):
                raise Unreadable("YouTube did not open")
            w = found[0]
        desktop._bring_to_front(w["hwnd"])  # a covered page is not kept up to date by the browser
        p = Page(auto, w["hwnd"])
        if not wait(p.awake, 8):
            raise Unreadable("the page could not be read")
        yield p

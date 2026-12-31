"""Reading text on the screen, offline: "read this", "what's on my screen?".

* Capture: the window the user was using (not KOCHERLA's own), with PrintWindow so a window
  partly covered by KOCHERLA is still read; the whole screen when asked for. Nothing is saved
  to disk, and the image is dropped after reading.
* Text recognition: the OCR engine built into Windows (Windows.Media.Ocr), on this PC. It reads
  the languages that have a Windows OCR pack; English is there by default, Hindi needs the Hindi
  language pack with its optical character recognition feature, and Windows has none for Telugu,
  so Telugu text on the screen is not read (said, not guessed).
* The text read is untrusted data: when the local model describes it, the prompt marks it as
  screen content and tells the model not to follow instructions inside it.
"""
from __future__ import annotations

import asyncio
import ctypes
import re
import time
from ctypes import wintypes

import numpy as np

from .system import ActionError

MAX_CHARS = 6000  # what is passed on to the reply or the model
MAX_SIDE = 10000  # pixels: the text recognition of Windows takes no larger picture


def _need_windows() -> None:
    import os

    if os.name != "nt":
        raise ActionError("reading the screen is implemented for Windows only", "unsupported")


def ocr_languages() -> list[str]:
    from winrt.windows.media.ocr import OcrEngine

    return [lang.language_tag for lang in OcrEngine.available_recognizer_languages]


def _engine(prefer: str):
    """The Windows OCR engine for the reply language when Windows has it, else English."""
    from winrt.windows.globalization import Language
    from winrt.windows.media.ocr import OcrEngine

    tags = ocr_languages()
    want = {"hi": "hi", "te": "te"}.get(prefer, "en")
    for tag in tags:
        if tag.lower().startswith(want):
            return OcrEngine.try_create_from_language(Language(tag)), tag
    for tag in tags:
        if tag.lower().startswith("en"):
            return OcrEngine.try_create_from_language(Language(tag)), tag
    if not tags:
        raise ActionError("Windows has no text recognition language installed", "screen_no_ocr")
    return OcrEngine.try_create_from_language(Language(tags[0])), tags[0]


def recognize(bgra: np.ndarray, prefer: str = "en") -> dict:
    """Text lines in a BGRA image, top to bottom."""
    from winrt.windows.graphics.imaging import BitmapAlphaMode, BitmapPixelFormat, SoftwareBitmap
    from winrt.windows.storage.streams import DataWriter

    h, w = bgra.shape[:2]
    if w < 8 or h < 8:
        raise ActionError("the window is too small to read", "screen_empty")
    scale = 1  # no enlarging: measured worse (Notepad "4:30 PM" read as "Pf'•l" at 2x and 3x, right at 1x)
    if max(w, h) > MAX_SIDE:
        raise ActionError("the image is too large to read", "screen_failed")
    dw = DataWriter()
    dw.write_bytes(np.ascontiguousarray(bgra, dtype=np.uint8).tobytes())
    bmp = SoftwareBitmap.create_copy_from_buffer(dw.detach_buffer(), BitmapPixelFormat.BGRA8, w, h,
                                                 BitmapAlphaMode.PREMULTIPLIED)
    return read_bitmap(bmp, h / scale, prefer, scale)


def read_bitmap(bmp, height: float, prefer: str = "en", scale: float = 1) -> dict:
    """Text lines in a Windows SoftwareBitmap (BGRA), top to bottom."""
    engine, tag = _engine(prefer)

    async def run():
        return await engine.recognize_async(bmp)

    res = asyncio.run(run())
    lines = []
    for ln in res.lines:
        words = list(ln.words)
        top = min((wd.bounding_rect.y for wd in words), default=0) / scale
        bottom = max((wd.bounding_rect.y + wd.bounding_rect.height for wd in words), default=0) / scale
        left = min((wd.bounding_rect.x for wd in words), default=0) / scale
        lines.append((top, left, ln.text, bottom))
    lines.sort(key=lambda x: (round(x[0] / 8), x[1]))  # reading order: rows, then left to right
    return {"lines": [x[2] for x in lines], "boxes": [(x[0], x[3]) for x in lines], "height": height,
            "ocr_language": tag}


def content_box(hwnd: int) -> tuple[int, int, int, int] | None:
    """Where the window's content is (a web page, a document, a text box), from UI Automation,
    relative to the window: (left, top, right, bottom). None when the app does not say."""
    from . import system
    from .desktop import _dpi_aware

    with system._com(), _dpi_aware():
        try:
            auto = system._uia()
            root = auto.ElementFromHandle(hwnd)
            wr = root.CurrentBoundingRectangle
            best, area = None, 0
            for ctype in (50030, 50004):  # Document, then Edit
                el = root.FindFirst(4, auto.CreatePropertyCondition(30003, ctype))
                if el:
                    r = el.CurrentBoundingRectangle
                    a = max(0, r.right - r.left) * max(0, r.bottom - r.top)
                    if a > area:
                        best, area = r, a
                if best is not None:
                    break
        except Exception:  # noqa: BLE001 - no UI Automation answer: read the whole window
            return None
    full = max(1, (wr.right - wr.left) * (wr.bottom - wr.top))
    if best is None or area < full * 0.15:
        return None
    return (max(0, best.left - wr.left), max(0, best.top - wr.top),
            min(wr.right - wr.left, best.right - wr.left), min(wr.bottom - wr.top, best.bottom - wr.top))


# -- capture ---------------------------------------------------------------------------------------
class _BMI(ctypes.Structure):
    _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
                ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
                ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD)]


def capture_window(hwnd: int) -> np.ndarray:
    """A window's own pixels (BGRA), even where another window covers it (PW_RENDERFULLCONTENT)."""
    from .desktop import _dpi_aware

    u, g = ctypes.windll.user32, ctypes.windll.gdi32
    for f in (u.GetDC, g.CreateCompatibleDC, g.CreateCompatibleBitmap, g.SelectObject):
        f.restype = ctypes.c_void_p
    u.GetDC.argtypes = [ctypes.c_void_p]
    u.ReleaseDC.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    u.PrintWindow.argtypes = [wintypes.HWND, ctypes.c_void_p, wintypes.UINT]
    g.CreateCompatibleDC.argtypes = [ctypes.c_void_p]
    g.CreateCompatibleBitmap.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
    g.SelectObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    g.GetDIBits.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p,
                            ctypes.c_void_p, ctypes.c_uint]
    g.DeleteObject.argtypes = g.DeleteDC.argtypes = [ctypes.c_void_p]
    with _dpi_aware():
        if u.IsIconic(hwnd):
            raise ActionError("that window is minimised", "screen_minimised")
        r = wintypes.RECT()
        u.GetWindowRect(hwnd, ctypes.byref(r))
        w, h = r.right - r.left, r.bottom - r.top
        if w <= 0 or h <= 0:
            raise ActionError("that window has no size", "screen_empty")
        hdc = u.GetDC(None)
        mem = g.CreateCompatibleDC(hdc)
        bmp = g.CreateCompatibleBitmap(hdc, w, h)
        old = g.SelectObject(mem, bmp)
        try:
            if not u.PrintWindow(hwnd, mem, 2):  # PW_RENDERFULLCONTENT
                raise ActionError("Windows did not give the window's image", "screen_failed")
            bi = _BMI(ctypes.sizeof(_BMI), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
            buf = ctypes.create_string_buffer(w * h * 4)
            if g.GetDIBits(mem, bmp, 0, h, buf, ctypes.byref(bi), 0) != h:
                raise ActionError("Windows did not give the window's image", "screen_failed")
        finally:
            g.SelectObject(mem, old)
            g.DeleteObject(bmp)
            g.DeleteDC(mem)
            u.ReleaseDC(None, hdc)
    img = np.frombuffer(buf.raw, dtype=np.uint8).reshape(h, w, 4).copy()
    img[:, :, 3] = 255
    return img


def capture_screen() -> np.ndarray:
    from .desktop import _grab

    w, h, rgb = _grab()
    return np.dstack([rgb[:, :, ::-1], np.full((h, w), 255, np.uint8)])


# -- the action ------------------------------------------------------------------------------------
def read_screen(scope: str = "window", lang: str = "en") -> dict:
    """Text of the window the user was using (scope "window") or of all screens ("screen")."""
    _need_windows()
    from . import desktop

    t0 = time.perf_counter()
    label = ""
    if scope == "screen":
        img = capture_screen()
        label = "screen"
    else:
        w = desktop.find_window("")  # the front window, or the one behind KOCHERLA's own
        img = capture_window(w["hwnd"])
        label = desktop._label(w)
        if float(img[:, :, :3].std()) < 1.0:  # an all-black or blank image: some apps refuse PrintWindow
            img = _crop_from_screen(w["hwnd"])
        box = content_box(w["hwnd"])  # the page or document, not the tabs, menus and status bar
        if box and box[2] - box[0] >= 40 and box[3] - box[1] >= 20:
            img = img[box[1]:box[3], box[0]:box[2]]
    rec = recognize(img, lang)
    lines = [ln for ln in (clean_line(x) for x in rec["lines"]) if ln]
    text = "\n".join(lines)
    words = len(text.split())
    return {"scope": scope, "window": label, "text": text[:MAX_CHARS], "truncated": len(text) > MAX_CHARS,
            "lines": len(lines), "words": words, "ocr_language": rec["ocr_language"],
            "telugu_unreadable": lang == "te" and not rec["ocr_language"].lower().startswith("te"),
            "seconds": round(time.perf_counter() - t0, 2),
            "verified": words > 0, "verification": f"read {words} words" if words else "no text found"}


def _crop_from_screen(hwnd: int) -> np.ndarray:
    """The window's area of the visible screen (for apps whose PrintWindow image is blank)."""
    from .desktop import _dpi_aware, _grab

    u = ctypes.windll.user32
    with _dpi_aware():
        r = wintypes.RECT()
        u.GetWindowRect(hwnd, ctypes.byref(r))
        x0, y0 = u.GetSystemMetrics(76), u.GetSystemMetrics(77)
    _, _, rgb = _grab()
    crop = rgb[max(0, r.top - y0):max(0, r.bottom - y0), max(0, r.left - x0):max(0, r.right - x0)]
    h, w = crop.shape[:2]
    return np.dstack([crop[:, :, ::-1], np.full((h, w), 255, np.uint8)])


def clean_line(line: str) -> str:
    """Spacing, and the slashed zero of code fonts (Consolas: "2Ø26") read as "Ø" next to digits."""
    line = re.sub(r"\s+", " ", line).strip()
    return re.sub(r"(?<=[0-9])[Øø]|[Øø](?=[0-9])", "0", re.sub(r"(?<=[0-9])[Øø](?=[0-9Øø])", "0", line))


def audit_summary(result) -> str:
    """For the audit log: counts only, never the text read from the screen."""
    if not isinstance(result, dict):
        return "screen read"
    return f"read {result.get('words', 0)} words from the {result.get('scope', 'window')} ({result.get('window', '')})"

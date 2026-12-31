"""A file attached to a question on Home: its text, read offline.

* PDF (the text in it, with pypdf), Word (.docx, with python-docx), pictures (the text in them, with the
  recognition built into Windows, as for "read this" in screen.py) and any plain text file.
* Nothing is stored or logged. The file is read in memory; the page keeps the text until the question is
  asked, and after that only the open conversation holds it.
* The model has room for about MAX_TOKENS of it, so of a longer file only the beginning is used, and the
  page says so. The text is untrusted data: voice/session.py marks it as such for the model.
"""
from __future__ import annotations

import asyncio
import re
import time
import unicodedata
import zipfile
from io import BytesIO
from pathlib import PurePath

from ..inference.base import estimate_tokens

MAX_BYTES = 20 * 1024 * 1024
MAX_TOKENS = 1500
MAX_SECONDS = 15.0  # for the pages of one PDF; what is read by then is used
MAX_UNPACKED = 100 * 1024 * 1024  # a .docx is a ZIP file, and a small one can unpack to gigabytes
MAX_PIXELS = 24_000_000  # a larger photo is made smaller before its text is read
PICTURES = {".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tif", ".tiff", ".webp", ".heic"}


class Unreadable(Exception):
    """status: 413 too large, 415 not a file that can be read, 422 there is no text in it, 423 it has a password."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


def beginning(text: str, room: float = MAX_TOKENS) -> tuple[str, bool]:
    """The part of a text that fits into this many tokens, up to a whole word, and whether that cut it."""
    for i, c in enumerate(text):
        room -= estimate_tokens(c)
        if room < 0:
            return (text[:i].rsplit(None, 1) or [""])[0], True
    return text, False


def clean_name(name: str) -> str:
    """The file's name for one line of text: no folders, line breaks or other control characters."""
    name = PurePath(name.replace("\\", "/")).name
    name = "".join(" " if unicodedata.category(c)[0] in "CZ" else c for c in name).strip()
    return name if len(name) <= 80 else name[:60] + "…" + name[-19:]


def read(name: str, data: bytes, lang: str = "en") -> dict:
    """{"name", "text", "cut"}; cut: the file goes on after this text. Raises Unreadable."""
    ext = PurePath(name).suffix.lower()
    if len(data) > MAX_BYTES:
        raise Unreadable(413, "the file is too large")
    try:
        if ext == ".pdf":
            text, whole = _pdf(data)
        elif ext == ".docx":
            text, whole = _word(data), True
        elif ext in PICTURES:
            text, whole = _picture(data, lang), True
        else:
            text, whole = _plain(data), True
    except Unreadable:
        raise
    except Exception as e:  # noqa: BLE001 - damaged files fail in many ways; the text of the error may quote the file
        raise Unreadable(415, f"this file cannot be read ({type(e).__name__})") from None
    text = re.sub(r"[ \t\u00a0]+", " ", text.replace("\r\n", "\n").replace("\r", "\n"))
    text = re.sub(r" ?\n(?: ?\n)+", "\n\n", text).strip()
    if not text:
        raise Unreadable(422, "there is no text in this file")
    text, cut = beginning(text)
    return {"name": clean_name(name), "text": text, "cut": cut or not whole}


def _plain(data: bytes) -> str:
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        text = data.decode("utf-16")
    else:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("cp1252", errors="replace")
    strange = sum(unicodedata.category(c) == "Cc" and c not in "\t\n\r\f" or c == "\ufffd" for c in text[:20000])
    if strange > len(text[:20000]) / 200:  # a program, an archive, a song: not text
        raise Unreadable(415, "this kind of file cannot be read")
    return text


def _pdf(data: bytes) -> tuple[str, bool]:
    from pypdf import PdfReader

    reader = PdfReader(BytesIO(data))
    if reader.is_encrypted and not reader.decrypt(""):
        raise Unreadable(423, "this PDF is protected with a password")
    out, room, end = [], float(MAX_TOKENS), time.monotonic() + MAX_SECONDS
    for page in reader.pages:
        if room < 0 or time.monotonic() > end:
            return "\n\n".join(out), False
        out.append(page.extract_text() or "")
        room -= estimate_tokens(out[-1])
    return "\n\n".join(out), True


def _word(data: bytes) -> str:
    import docx

    with zipfile.ZipFile(BytesIO(data)) as z:
        if sum(i.file_size for i in z.infolist()) > MAX_UNPACKED:
            raise Unreadable(413, "the file is too large")
    out: list[str] = []
    for block in docx.Document(BytesIO(data)).iter_inner_content():  # paragraphs and tables, as they follow
        if not hasattr(block, "rows"):
            out.append(block.text)
            continue
        for row in block.rows:
            cells: list[str] = []
            for cell in row.cells:  # a merged cell comes once for every column it covers
                if not cells or cells[-1] != cell.text.strip():
                    cells.append(cell.text.strip())
            out.append(" | ".join(cells))
    return "\n".join(out)


def _picture(data: bytes, lang: str) -> str:
    from .screen import _need_windows, clean_line, read_bitmap

    _need_windows()
    bmp = asyncio.run(_decode(data))
    return "\n".join(clean_line(x) for x in read_bitmap(bmp, bmp.pixel_height, lang)["lines"])


async def _decode(data: bytes):
    """A picture file as a bitmap, turned the way it was taken. Windows reads the format."""
    from winrt.windows.graphics.imaging import (BitmapAlphaMode, BitmapDecoder, BitmapInterpolationMode,
                                                BitmapPixelFormat, BitmapTransform, ColorManagementMode,
                                                ExifOrientationMode)
    from winrt.windows.storage.streams import DataWriter, InMemoryRandomAccessStream

    from .screen import MAX_SIDE

    stream = InMemoryRandomAccessStream()
    writer = DataWriter(stream.get_output_stream_at(0))
    writer.write_bytes(data)
    await writer.store_async()
    await writer.flush_async()
    decoder = await BitmapDecoder.create_async(stream)
    w, h = decoder.pixel_width, decoder.pixel_height
    if w * h > 10 * MAX_PIXELS:
        raise Unreadable(413, "the picture is too large")
    size, scale = BitmapTransform(), min(1, MAX_SIDE / max(w, h), (MAX_PIXELS / (w * h)) ** 0.5)
    if scale < 1:
        size.scaled_width, size.scaled_height = int(w * scale), int(h * scale)
        size.interpolation_mode = BitmapInterpolationMode.FANT
    return await decoder.get_software_bitmap_async(
        BitmapPixelFormat.BGRA8, BitmapAlphaMode.PREMULTIPLIED, size,
        ExifOrientationMode.RESPECT_EXIF_ORIENTATION, ColorManagementMode.DO_NOT_COLOR_MANAGE)

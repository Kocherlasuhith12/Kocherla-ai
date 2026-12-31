"""Encryption of saved keys and tokens, and keeping them out of the logs.

Windows' own Data Protection API (DPAPI) encrypts with a key tied to the user's Windows account. A copy of
the database (a backup, another account, a stolen disk image) then holds nothing usable. It is no
protection against a program that already runs as this user: Windows decrypts for it too.
"""
from __future__ import annotations

import base64
import ctypes
import json
import logging
import os
import re
from typing import Any

log = logging.getLogger("kocherla")

# settings that hold a key or a token (backend/memory/store.py encrypts them)
SECRET_SETTINGS = {
    "youtube_api_key": "YouTube Data API key",
    "serpapi_api_key": "SerpApi key (Google results)",
    "brave_api_key": "Brave Search key",
    "spotify_tokens": "Spotify sign-in",
}
MARK = "dpapi"  # {"dpapi": "<base64>"} is an encrypted value
_NO_UI = 0x1  # CRYPTPROTECT_UI_FORBIDDEN


def available() -> bool:
    return os.name == "nt"


class _Blob(ctypes.Structure):
    _fields_ = [("cbData", ctypes.c_uint32), ("pbData", ctypes.c_void_p)]


def _crypt(name: str, data: bytes) -> bytes:
    if not available():
        raise OSError("Windows data protection is not available on this system")
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    buf = ctypes.create_string_buffer(data, len(data))
    src, out = _Blob(len(data), ctypes.addressof(buf)), _Blob()
    if not getattr(crypt32, name)(ctypes.byref(src), None, None, None, None, _NO_UI, ctypes.byref(out)):
        raise OSError(f"{name} failed (Windows error {ctypes.get_last_error()})")
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        kernel32.LocalFree(out.pbData)


def is_sealed(value: Any) -> bool:
    return isinstance(value, dict) and set(value) == {MARK} and isinstance(value[MARK], str)


def seal(value: Any) -> dict:
    """An encrypted copy of a JSON value. Raises OSError when it could not be made and read back."""
    plain = json.dumps(value).encode()
    sealed = {MARK: base64.b64encode(_crypt("CryptProtectData", plain)).decode()}
    if unseal(sealed) != value:
        raise OSError("the encrypted value could not be read back")
    return sealed


def unseal(sealed: dict) -> Any:
    try:
        return json.loads(_crypt("CryptUnprotectData", base64.b64decode(sealed[MARK])))
    except ValueError as e:
        raise OSError("the saved value is damaged") from e


# -- keeping secrets out of the audit log -----------------------------------------------------------
_SECRET_NAME = re.compile(r"(?:(?:^|_)(?:api_?key|token|secret|password|passwd|passcode|pin|cookie|credential)|_key)s?$", re.I)
_SECRET_TEXT = re.compile(
    r"\b(?:AIza[0-9A-Za-z_-]{30,}|sk-[0-9A-Za-z_-]{20,}|gh[pousr]_[0-9A-Za-z]{30,}|BSA[0-9A-Za-z_-]{20,}|[0-9a-f]{64})\b|"
    r"\bBearer\s+[0-9A-Za-z._~+/=-]{16,}", re.I)
HIDDEN = "[hidden]"


def redact_text(text: str) -> str:
    return _SECRET_TEXT.sub(HIDDEN, text)


def redact(value: Any) -> Any:
    """The value without anything that looks like a key, token or password."""
    if isinstance(value, dict):
        return {k: HIDDEN if isinstance(k, str) and _SECRET_NAME.search(k) and isinstance(v, str) and v else redact(v)
                for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact(v) for v in value]
    return redact_text(value) if isinstance(value, str) else value

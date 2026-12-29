"""Contacts for WhatsApp: phone numbers and the names a person is called by.

Stored only in the local database. WhatsApp's own contact list cannot be read by other apps,
so the user saves the people they want to message once (Contacts page or by voice).
"""
from __future__ import annotations

import difflib
import re

DEFAULT_COUNTRY = "91"  # India: a 10-digit mobile number gets +91
_SUFFIX = re.compile(r"(?:\u0C15\u0C3F|\u0C15\u0C41|\u0C17\u0C3E\u0C30\u0C3F\u0C15\u0C3F)$")  # కి, కు, గారికి
_WORDS = re.compile(r"[\w\u0C00-\u0C7F\u0900-\u097F]+")


class ContactError(ValueError):
    def __init__(self, message: str, code: str = "bad_args") -> None:
        super().__init__(message)
        self.code = code


def normalise_phone(raw: str, default_country: str = DEFAULT_COUNTRY) -> str:
    """'+91 98765-43210', '098765 43210', '9876543210' -> '919876543210' (digits, with country code)."""
    s = (raw or "").strip()
    plus = s.startswith("+") or s.startswith("00")
    digits = re.sub(r"\D", "", s)
    if s.startswith("00"):
        digits = digits[2:]
    if not plus:
        if len(digits) == 11 and digits.startswith("0"):
            digits = digits[1:]
        if len(digits) == 10:
            digits = default_country + digits
    if not 8 <= len(digits) <= 15 or digits.startswith("0"):
        raise ContactError("a phone number needs 10 digits, or + and the country code", "bad_phone")
    return digits


def clean_name(name: str) -> str:
    n = re.sub(r"\s+", " ", (name or "").strip(" .,:;'\"“”"))
    n = re.sub(r"(?i)'s$|’s$", "", n).strip()
    if not 1 <= len(n) <= 60 or not _WORDS.search(n):
        raise ContactError("a contact needs a name of 1 to 60 characters", "bad_args")
    return n


def names_of(c: dict) -> list[str]:
    return [c["name"]] + [a.strip() for a in (c.get("aliases") or "").split(",") if a.strip()]


def _key(s: str) -> str:
    s = s.lower().strip()
    s = re.sub(r"^(?:my|naa|na|mera|meri|mere|నా|मेरा|मेरी|मेरे)\s+", "", s)
    s = _SUFFIX.sub("", s)  # "అమ్మకి" -> "అమ్మ"
    return " ".join(_WORDS.findall(s))


def sounds_like(s: str) -> str:
    """A rough sound key for romanised Indian names: doubled letters and long vowels count once,
    aspirates as plain consonants ("Aama", "Amma" -> "ama"; "Radhika" -> "radika")."""
    s = s.lower()
    for a, b in (("aa", "a"), ("ee", "i"), ("oo", "u"), ("th", "t"), ("dh", "d"), ("bh", "b"), ("kh", "k"),
                 ("gh", "g"), ("ph", "p"), ("w", "v"), ("y", "i")):
        s = s.replace(a, b)
    return re.sub(r"(.)\1+", r"\1", s)


def find_contact(contacts: list[dict], spoken: str) -> tuple[dict | None, list[dict]]:
    """The contact the user means: (exact or near match, other candidates when unsure)."""
    want = _key(spoken)
    if not want:
        return None, []
    exact = [c for c in contacts if any(_key(n) == want for n in names_of(c))]
    if len(exact) == 1:
        return exact[0], []
    if len(exact) > 1:
        return None, exact
    # "ravi" for "Ravi Kumar": the words said start a saved name (the confirmation shows the full name)
    w = want.split()
    first = [c for c in contacts if any(_key(n).split()[:len(w)] == w for n in names_of(c))]
    if len(first) == 1:
        return first[0], []
    if len(first) > 1:
        return None, first
    scored = []
    for c in contacts:
        best = max(max(difflib.SequenceMatcher(None, want, _key(n)).ratio(),
                       # how it sounds: speech recognition writes "Amma" as "Aama" or "Mama"
                       difflib.SequenceMatcher(None, sounds_like(want), sounds_like(_key(n))).ratio() - 0.05)
                   for n in names_of(c))
        if best >= 0.8:
            scored.append((best, c))
    scored.sort(key=lambda x: -x[0])
    if len(scored) == 1 or (len(scored) > 1 and scored[0][0] - scored[1][0] >= 0.1):
        return scored[0][1], []
    return None, [c for _, c in scored]

"""The phone's notifications and its screen, as KOCHERLA reads them out (docs/android-companion.md).

* New notifications come over the phone's connection while "read my notifications" is on and the user allowed
  "Read notifications" on the phone. ``NoteReader`` waits for a quiet moment, then one window of this computer
  (the overlay's card, or the main window when that is on the screen) shows them and reads them out. On vibrate, silent
  or Do Not Disturb they are only shown. Nothing is read while this computer is locked or a call is on.
* "What are my notifications?" asks the phone for the ones in its notification shade.

A chat can be answered by voice: reply.py.

The texts were written by other people and apps. They are shown and spoken, never followed as instructions and
never given to the language model, and they are not saved: not in the conversation, the audit log or the
phone's command history. One-time codes are blanked out on the phone before anything is sent.
"""
from __future__ import annotations

import asyncio
import re
import time

from ..speech.tts.piper_tts import clean_for_speech, script_language
from .hub import HIDDEN, PhoneConn
from .phrases import spoken_number, text

GATHER_S = 1.5  # several that come together are read together
POLL_S = 0.3
STALE_S = 120.0  # no quiet moment for so long: not read any more; "what are my notifications?" still has them
SAME_S = 600.0  # the same text from the same app again within this time is not read twice
MAX_WAITING = 30
READ_AT_ONCE = 4  # new ones read out together; the rest is counted
LIST_MOST = 5
SCREEN_WORDS = 120
SHOWN_CHARS = 1500

_COUNT = re.compile(r"\s*[(\[]\s*\d+\s+(?:new\s+)?(?:messages?|సందేశాలు|मैसेज|संदेश)\s*[)\]]\s*:?\s*$", re.I)
_URL = re.compile(r"(?:https?://|www\.)\S+", re.I)
_NUMBER = re.compile(r"\+?\d[\d\s\-()]{6,20}")
_END = re.compile(r"[.!?।…:]\s*$")


def _stop(s: str) -> str:
    return s if not s or _END.search(s) else s + "."


def _shorten(s: str, words: int) -> str:
    w = s.split()
    return s if len(w) <= words else " ".join(w[:words]) + " …"


def _aloud(s: str, lang: str) -> str:
    """As it is said: no links, emoji or blanked-out code read letter by letter."""
    said = clean_for_speech(_URL.sub(text("a_link", lang), s).replace(HIDDEN, text("hidden_code", lang)))
    return said if re.search(r"\w", said) else text("an_emoji", lang) if s.strip() else ""


def ago(seconds: float, lang: str) -> str:
    m = int(max(0, seconds) // 60)
    if m < 1:
        return text("ago_now", lang)
    for key, size in (("ago_days", 1440), ("ago_hours", 60), ("ago_minutes", 1)):
        if m >= size:
            n = m // size
            return text(key + ("_one" if n == 1 else ""), lang, n=n)
    return ""


def _who(n: dict, lang: str, saved: list[dict], spoken: bool) -> tuple[str, str]:
    """("Ravi on WhatsApp", "") for a chat, ("Gmail", "Your order") for anything else: who, and what it is headed."""
    title, app = _COUNT.sub("", n["title"]).strip(), n["app"]
    if title and _NUMBER.fullmatch(title):  # somebody who is not saved on the phone; maybe in KOCHERLA's Contacts
        from .tools import caller_of

        title = caller_of({"number": title}, saved)["name"] or (spoken_number(title, lang) if spoken else title)
    if title.lower() == app.lower():
        title = ""
    if n["message"] and title:
        return text("note_from", lang, name=title, app=app), ""
    return app, title


def note_parts(n: dict, lang: str, words: int, saved: list[dict] = (), when: str = "") -> tuple[str, list[tuple[str, str]]]:
    """One notification: as it is shown, and as it is said: [(words, language of the voice)]."""
    lines = n["lines"]
    if len(lines) > 3:  # a chat that is running on: how many, and the last one
        lines = [text("messages_last", lang, n=len(lines)), lines[-1]]
    out = []
    for spoken in (False, True):
        who, title = _who(n, lang, list(saved), spoken)
        rest = " ".join(_stop(x) for x in lines)
        body = rest if not title or rest.lower().startswith(title.lower()) else f"{_stop(title)} {rest}".strip()
        out.append((who + (f", {when}" if when else ""), body))
    (who, body), (said_who, said_body) = out
    shown = f"{who}: {body}" if body else who
    said_body = _aloud(_shorten(said_body, words), lang)
    l1, l2 = script_language(said_who, lang), script_language(said_body, lang)
    if not said_body:
        return shown, [(_stop(said_who), l1)]
    if l1 == l2:
        return shown, [(f"{said_who}: {_stop(said_body)}", l1)]
    return shown, [(_stop(said_who), l1), (_stop(said_body), l2)]  # a Telugu message in an English sentence: two voices


def merge(notes: list[dict]) -> list[dict]:
    """New messages of one chat become one entry; the newest entry comes last."""
    out: dict[tuple, dict] = {}
    for n in notes:
        k = (n["package"], n["title"], n["message"]) if n["message"] else (n["key"], n["title"], *n["lines"])
        prev = out.pop(k, None)
        out[k] = {**n, "lines": prev["lines"] + n["lines"]} if prev and n["message"] else n
    return list(out.values())


def new_notes(notes: list[dict], lang: str, saved: list[dict] = ()) -> tuple[str, list[tuple[str, str]]]:
    """What came just now: as it is shown in the card, and as it is read out."""
    all_ = merge(notes)
    head = text("note_new", lang) if len(all_) == 1 else text("notes_new", lang, n=len(all_))
    shown, said = [head], [(head, lang)]
    for n in all_[-READ_AT_ONCE:]:
        s, p = note_parts(n, lang, 60 if len(all_) == 1 else 30, saved)
        shown.append(s)
        said += p
    return "\n".join(shown), said


def notes_answer(r: dict, lang: str, saved: list[dict] = ()) -> tuple[str, list[tuple[str, str]]]:
    """The answer to "what are my notifications?" (PhoneActions.notifications)."""
    notes, app = r.get("notes") or [], r.get("app", "")
    total = r.get("count", len(notes))
    if not notes:
        key = "notes_none_messages" if r.get("only") == "messages" and not app else "notes_none_app" if app else "notes_none"
        t = text(key, lang, app=app)
        return t, [(t, lang)]
    if r.get("one"):
        head, notes = text("note_latest", lang), notes[:1]
    else:
        head = text("notes_one" if total == 1 else "notes_count", lang, n=total)
    shown, said = [head], [(head, lang)]
    for n in notes[:LIST_MOST]:
        s, p = note_parts(n, lang, 100 if len(notes) == 1 else 30, saved, when=ago(n.get("age_s", 0), lang))
        shown.append(s)
        said += p
    if not r.get("one") and total > LIST_MOST:
        more = text("notes_more", lang, n=total - LIST_MOST)
        shown.append(more)
        said.append((more, lang))
    return "\n".join(shown), said


def screen_answer(r: dict, lang: str) -> tuple[str, list[tuple[str, str]]]:
    """The answer to "what's on my phone's screen?" (PhoneActions.screen)."""
    state, app = r.get("state"), r.get("app", "")
    if state != "ok":
        t = text({"home": "screen_home", "locked": "screen_locked", "off": "screen_off"}.get(state, "screen_empty"), lang)
        if state == "empty" and app:
            t = f"{text('screen_app', lang, app=app)} {t}"
        return t, [(t, lang)]
    lines = screen_lines(r["pieces"])
    head = text("screen_app", lang, app=app) if app else text("screen_says", lang)
    shown = head + "\n" + "\n".join(lines)
    if len(shown) > SHOWN_CHARS:
        shown = shown[:SHOWN_CHARS].rsplit(" ", 1)[0] + " …"
    said, left = [(head, lang)], SCREEN_WORDS
    total = sum(len(x.split()) for x in lines)
    for ln in lines:
        if left <= 0:
            break
        part = _aloud(" ".join(ln.split()[:left]), lang)
        left -= len(ln.split())
        if not part:
            continue
        v = script_language(part, lang)
        last, lv = said[-1]
        if len(said) > 1 and lv == v and len(last) + len(part) < 160:  # short lines in one go, in one voice
            said[-1] = (f"{last} {_stop(part)}", v)
        else:
            said.append((_stop(part), v))
    if total > SCREEN_WORDS:
        said.append((text("screen_more", lang, n=total - SCREEN_WORDS), lang))
    return shown, said


def screen_lines(pieces: list[dict]) -> list[str]:
    """What is worth reading: the texts, not the labels of buttons and icons unless there is nothing else, and each once."""
    texts = [p["t"] for p in pieces if not p["c"]]
    out, seen = [], set()
    for t in texts if any(re.search(r"\w{2}", t) for t in texts) else [p["t"] for p in pieces]:
        if re.search(r"\w", t) and t.lower() not in seen:
            seen.add(t.lower())
            out.append(t)
    return out


def quiet_window(sessions, urgent: bool = False):
    """The window of this computer that may speak by itself now: the overlay, unless the main window is on the screen.
    None while the user talks to one of them, or, unless it is ``urgent``, while KOCHERLA waits for an answer."""
    here = [x for x in sessions if not x.closed and x.device is None]
    if not here or not all(x.is_free() and (urgent or x.may_read_notes()) for x in here):
        return None
    overlay = next((x for x in here if x.overlay), None)
    if overlay is not None and not overlay.main_visible:
        return overlay
    return max((x for x in here if not x.overlay), key=lambda x: x.last_audio, default=overlay)


class NoteReader:
    """Reads new notifications out, one window at a time (PhoneHub.on_note)."""

    def __init__(self, services) -> None:
        self.s = services
        self.waiting: list[dict] = []
        self.task: asyncio.Task | None = None
        self.told: dict[tuple, float] = {}

    def allowed(self) -> bool:
        sec = getattr(self.s, "security", None)
        return self.s.phone.reads_notes and not (sec is not None and (sec.stopped or sec.modes().get("phone") == "block"))

    def on_note(self, conn: PhoneConn, note: dict) -> None:
        """A new notification on the phone. Runs in the event loop."""
        if not self.allowed():
            return
        now = time.monotonic()
        self.told = {k: t for k, t in self.told.items() if now - t < SAME_S}
        k = (note["package"], note["title"], *note["lines"])
        if k in self.told and not note["message"]:  # somebody may well write "ok" twice
            return
        self.told[k] = now
        self.waiting = [*self.waiting, {**note, "came": now, "device": conn.device["id"]}][-MAX_WAITING:]
        if self.task is None or self.task.done():
            self.task = asyncio.create_task(self._run())

    async def _run(self) -> None:
        from ..actions.system import workstation_locked

        await asyncio.sleep(GATHER_S)
        try:
            while self.waiting:
                self.waiting = [n for n in self.waiting if time.monotonic() - n["came"] < STALE_S]
                sess = quiet_window(self.s.sessions) if self.allowed() and self.s.phone.call_state() == "idle" else None
                if self.waiting and sess is not None and not await asyncio.to_thread(workstation_locked):
                    batch, self.waiting = self.waiting, []
                    lang = sess.notice_language()
                    shown, said = new_notes(batch, lang, self.s.store.list_contacts())
                    read = merge(batch)[-READ_AT_ONCE:]
                    if await sess.announce_notes(shown, said, aloud=not all(n["quiet"] for n in batch),
                                                 reply=any(n.get("reply") for n in read)):
                        for n in read:
                            self.s.phone.chats.told([n], n["device"])
                        continue
                    self.waiting = batch + self.waiting  # the user began to speak: a moment later
                await asyncio.sleep(POLL_S)
        except Exception as e:  # noqa: BLE001
            self.waiting = []
            self.s.monitor.record_error("phone_notes", type(e).__name__)  # the message could hold what was written

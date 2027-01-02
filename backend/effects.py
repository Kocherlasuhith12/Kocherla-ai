"""KOCHERLA's sound effects: which files there are, the switch in Settings, and which moments have a sound.

The sounds are the user's own files in <data_dir>/sounds (alarm.wav, done.mp3, ...), never shipped with KOCHERLA. A moment
without a file stays silent, except an alarm or reminder: the page then beeps (apps/desktop/src/lib/sfx.ts).

Turned off, a file named "off" lies beside them. The switch is that file, and not a row in the database, because the desktop
app plays the opening's sound (start.wav) before this service runs (src-tauri/src/main.rs, play_start)."""
from __future__ import annotations

from pathlib import Path

WAKE = "wake"  # "Hey Kocherla" was heard (chime.ts); it has its own built-in sound and is not one of the effects
EFFECTS = ("start", "alarm", "reminder", "notify", "done", "error", "rest", "click")
TYPES = {".mp3": "audio/mpeg", ".wav": "audio/wav", ".ogg": "audio/ogg"}
MAX_BYTES = 5_000_000
NEVER_SILENT = ("alarm", "reminder")
OFF = "off"

# Done without a yes or no first, and worth a sound: something was sent, set or kept. What shows by itself (an app that opens,
# music, the volume) has none.
KEPT = {"whatsapp_send", "set_alarm", "set_timer", "set_reminder", "phone_alarm", "phone_timer", "task_add", "task_done",
        "create_note", "contact_save", "expense_add", "expense_change", "expense_remove"}
CALLS = {"phone_call", "phone_answer_call", "phone_end_call", "phone_dialer"}  # the phone itself is heard
# KOCHERLA asks back: nothing went wrong
QUESTIONS = {"wa_no_message", "phone_alarm_when", "phone_timer_how_long", "sec_which_device", "weather_no_city"}


def folder(data_dir: Path) -> Path:
    return Path(data_dir) / "sounds"


def find(data_dir: Path, name: str) -> Path | None:
    """The file of one sound. Only the names above are looked for, so no request can read any other file."""
    if name != WAKE and name not in EFFECTS:
        return None
    for ending in TYPES:
        f = folder(data_dir) / f"{name}{ending}"
        if f.is_file() and f.stat().st_size <= MAX_BYTES:
            return f
    return None


def is_on(data_dir: Path) -> bool:
    return not (folder(data_dir) / OFF).exists()


def switch(data_dir: Path, on: bool) -> None:
    mark = folder(data_dir) / OFF
    if on:
        mark.unlink(missing_ok=True)
    else:
        mark.parent.mkdir(parents=True, exist_ok=True)
        mark.write_text("KOCHERLA's sound effects are off. Settings > Sounds turns them on again.\n", encoding="utf-8")


def status(data_dir: Path) -> dict:
    """``files``: each sound there is, with a mark that changes when its file does."""
    have = {n: f.stat() for n in EFFECTS if (f := find(data_dir, n)) is not None}
    return {"on": is_on(data_dir), "files": {n: f"{s.st_mtime_ns:x}-{s.st_size:x}" for n, s in have.items()},
            "folder": str(folder(data_dir))}


def for_result(res: dict, confirmed: bool = False) -> str | None:
    """The sound of an action's result. ``confirmed``: the user said yes to it."""
    if res.get("status") == "error":
        return None if res.get("code") in QUESTIONS else "error"
    tool = res.get("tool")
    return "done" if res.get("status") == "ok" and tool not in CALLS and (confirmed or tool in KEPT) else None

"""Device actions registered into the action engine (backend/tools/registry.py)."""
from __future__ import annotations

import datetime as dt
import re
import time

from ..tools.registry import Tool, ToolError, ToolRegistry
from . import system
from .media import MediaActions
from .routines import DEFAULT_ROUTINES, validate_routine

MEDIA_ACTIONS = ["pause", "resume", "next", "previous", "stop"]
_KEY_FOR = {"pause": "play_pause", "resume": "play_pause", "next": "next", "previous": "previous", "stop": "stop"}


class DeviceActions:
    def __init__(self, reg: ToolRegistry, media: MediaActions) -> None:
        self.reg = reg
        self.media = media

    # -- routines (stored in settings) ----------------------------------------------
    def routines(self) -> list[dict]:
        return self.reg.store.get_setting("routines", None) or DEFAULT_ROUTINES

    def save_routines(self, routines: list[dict]) -> list[dict]:
        clean, ids = [], set()
        for r in routines:
            c = validate_routine(r, self.reg.tools)
            if c["id"] in ids:
                raise ValueError(f"duplicate routine id '{c['id']}'")
            ids.add(c["id"])
            clean.append(c)
        self.reg.store.set_setting("routines", clean)
        return clean

    def _find_routine(self, routine: str) -> dict:
        key = routine.strip().lower().replace(" ", "_")
        for r in self.routines():
            if r["id"] == key or r["name"].lower() == routine.strip().lower():
                return r
        raise ToolError(f"no routine called '{routine}'", "routine_unknown")

    def _routine_needs_confirm(self, args: dict) -> bool:
        try:
            r = self._find_routine(args.get("routine", ""))
        except ToolError:
            return False
        for st in r["steps"]:
            t = self.reg.tools.get(st.get("tool", ""))
            if t and self.reg.needs_confirmation(t, st.get("args", {})):
                return True
        return False

    def _routine_summary(self, args: dict) -> str:
        try:
            r = self._find_routine(args.get("routine", ""))
        except ToolError:
            return f"run {args.get('routine')}"
        steps = [f"{s['tool'].replace('_', ' ')} {' '.join(str(v) for v in s.get('args', {}).values() if v != '')}".strip()
                 for s in r["steps"] if "tool" in s]
        return f"run {r['name']}: " + ", ".join(steps)

    def run_routine(self, routine: str) -> dict:
        r = self._find_routine(routine)
        confirmed = self.reg.confirmed
        out, ok = [], True
        for st in r["steps"]:
            if "say" in st:
                out.append({"say": st["say"]})
                continue
            res = self.reg.run_step(st["tool"], st.get("args", {}), origin=f"routine:{r['id']}", confirmed=confirmed)
            if res["status"] != "ok" and st.get("optional"):
                res["skipped"] = True  # e.g. weather while it is off, or no music to stop
            elif res["status"] != "ok":
                ok = False
            out.append(res)
        done = sum(1 for s in out if s.get("status") == "ok")
        return {"routine": r["name"], "id": r["id"], "steps": out, "verified": ok,
                "verification": f"{done} step(s) verified" + ("" if ok else "; some steps failed")}

    # -- media ------------------------------------------------------------------------
    def media_play(self, query: str = "", shuffle: bool = False) -> dict:
        return self.media.play(query, shuffle)

    def media_control(self, action: str) -> dict:
        if self.media.player.active:
            return self.media.control(action)
        # Not playing in KOCHERLA: send the key to whatever player has media focus
        # (Spotify, a YouTube tab...). Windows cannot report whether it reacted.
        return {"action": action, **system.media_key(_KEY_FOR[action])}

    # -- system (looked up at call time, so tests can replace the device layer) ------------
    def volume_set(self, level: int) -> dict:
        return system.set_volume(level)

    def volume_change(self, delta: int) -> dict:
        return system.change_volume(delta)

    def volume_mute(self, muted: bool) -> dict:
        return system.set_mute(muted)

    def close_app(self, app: str) -> dict:
        app = app.lower().strip().replace(" ", "_")
        if app not in system.APPS:
            raise ToolError(f"'{app}' is not an application KOCHERLA knows", "app_missing")
        if app not in self.reg.enabled_apps:
            raise ToolError(f"'{app}' is not in your approved applications", "app_disabled")
        return system.close_app(app)

    def youtube_open(self, query: str = "") -> dict:
        if not self.reg.youtube_enabled:
            raise ToolError("Opening YouTube is turned off.", "youtube_off")
        return {"query": query, **system.open_url(system.youtube_url(query))}

    def spotify_open(self, query: str = "") -> dict:
        if not self.reg.youtube_enabled:  # same "open media sites in my browser" permission
            raise ToolError("Opening media sites is turned off.", "youtube_off")
        return system.spotify_open(query)

    # -- timers / alarms (stored as reminders, announced by the reminder loop) ----------
    def set_timer(self, minutes: float, label: str = "") -> dict:
        r = self.reg.store.add_reminder(label or "Timer", time.time() + float(minutes) * 60)
        saved = any(x["id"] == r["id"] for x in self.reg.store.list_reminders())
        return {"id": r["id"], "minutes": float(minutes), "label": label, "due_at": r["due_at"], "verified": saved,
                "verification": "saved in the local reminder list" if saved else "the timer was not saved"}

    def set_alarm(self, at: str, label: str = "") -> dict:
        m = re.fullmatch(r"(\d{1,2}):(\d{2})", at.strip())
        if not m or int(m.group(1)) > 23 or int(m.group(2)) > 59:
            raise ToolError("time must be HH:MM in 24-hour form", "bad_args")
        now = dt.datetime.now()
        due = now.replace(hour=int(m.group(1)), minute=int(m.group(2)), second=0, microsecond=0)
        if due <= now:
            due += dt.timedelta(days=1)
        r = self.reg.store.add_reminder(label or "Alarm", due.timestamp())
        saved = any(x["id"] == r["id"] for x in self.reg.store.list_reminders())
        return {"id": r["id"], "time": at, "label": label, "due_at": r["due_at"], "verified": saved,
                "verification": "saved in the local reminder list" if saved else "the alarm was not saved"}


def register_device_actions(reg: ToolRegistry, media: MediaActions) -> DeviceActions:
    d = DeviceActions(reg, media)
    app_enum = sorted(system.APPS)
    query = {"type": "string", "maxLength": 200}
    tools = [
        Tool("media_play", "Play music from the user's local music folders (song, artist, album or folder name; "
             "empty = everything)", {"query": query, "shuffle": {"type": "boolean"}}, d.media_play,
             verifies=True, category="media"),
        Tool("media_control", "Pause, resume, skip, go back or stop music. Controls KOCHERLA's player; otherwise "
             "sends a media key to the active player (Spotify, browser)",
             {"action": {"type": "string", "enum": MEDIA_ACTIONS}}, d.media_control, verifies=True, category="media"),
        Tool("media_status", "What is playing now", {}, media.status, category="media"),
        Tool("music_rescan", "Rescan the music folders", {}, lambda: {"tracks": media.library.scan()},
             category="media", routable=False),
        Tool("volume_set", "Set the system volume to a percentage",
             {"level": {"type": "integer", "minimum": 0, "maximum": 100}}, d.volume_set,
             verifies=True, category="system"),
        Tool("volume_change", "Raise or lower the system volume by percentage points (negative = lower)",
             {"delta": {"type": "integer", "minimum": -100, "maximum": 100}}, d.volume_change,
             verifies=True, category="system"),
        Tool("volume_mute", "Mute or unmute the system sound", {"muted": {"type": "boolean"}}, d.volume_mute,
             verifies=True, category="system"),
        Tool("close_app", "Ask an approved application to close (it can still ask to save work)",
             {"app": {"type": "string", "enum": app_enum}}, d.close_app, confirm=True, risk="sensitive",
             verifies=True, category="apps", summarize=lambda a: f"close {a.get('app', '')}"),
        Tool("youtube_open", "Open YouTube search results (or the home page) in the user's browser",
             {"query": query}, d.youtube_open, verifies=True, online=True, category="online"),
        Tool("spotify_open", "Open Spotify search results in the Spotify app or on the web",
             {"query": query}, d.spotify_open, verifies=True, online=True, category="online"),
        Tool("set_timer", "Start a countdown timer", {"minutes": {"type": "number", "minimum": 0.1, "maximum": 1440},
                                                      "label": {"type": "string", "maxLength": 60}},
             d.set_timer, verifies=True, category="productivity"),
        Tool("set_alarm", "Set an alarm for a time of day (HH:MM, 24-hour)",
             {"at": {"type": "string", "maxLength": 5}, "label": {"type": "string", "maxLength": 60}},
             d.set_alarm, verifies=True, category="productivity"),
        Tool("run_routine", "Run a named routine (Good Morning, Good Night, Coding Mode, Study Mode, "
             "Entertainment Mode, or a custom one)", {"routine": {"type": "string", "maxLength": 60}},
             d.run_routine, verifies=True, category="routines", confirm_if=d._routine_needs_confirm,
             summarize=d._routine_summary),
        Tool("list_routines", "List the available routines", {},
             lambda: {"routines": [{"id": r["id"], "name": r["name"]} for r in d.routines()]},
             category="routines", routable=False),
    ]
    for t in tools:
        reg.register(t)
    return d

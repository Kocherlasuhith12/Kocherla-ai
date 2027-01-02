"""Device actions registered into the action engine (backend/tools/registry.py)."""
from __future__ import annotations

import datetime as dt
import difflib
import re
import time

from ..network import NET
from ..tools.registry import Tool, ToolError, ToolRegistry
from .. import youtube
from . import contacts, screen, desktop, system
from .media import MediaActions
from .routines import DEFAULT_ROUTINES, validate_routine

NEWS_KEPT_S = 2 * 86400  # without internet, headlines up to this old are read, with their time

MEDIA_ACTIONS = ["pause", "resume", "next", "previous", "stop"]
_KEY_FOR = {"pause": "play_pause", "resume": "play_pause", "next": "next", "previous": "previous", "stop": "stop"}


_LIKED = re.compile(r"\b(?:my\s+)?(?:liked|favou?rite|saved)\s+(?:songs?|tracks?|music)\b|లైక్డ్ సాంగ్స్|"
                    r"నా\s*ఇష్టమైన\s*పాటలు|लाइक्ड सॉन्ग्स|मेरे\s*पसंदीदा\s*गाने", re.I)


class DeviceActions:
    def __init__(self, reg: ToolRegistry, media: MediaActions) -> None:
        self.reg = reg
        self.media = media
        self.hub = None  # MusicHub (backend/music/hub.py), attached by services.build_services
        self.spotify = None  # Spotify Web API client (backend/actions/spotify.py), attached by services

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

    def run_routine(self, routine: str, lang: str = "") -> dict:
        r = self._find_routine(routine)
        confirmed = self.reg.confirmed
        out, ok = [], True
        for st in r["steps"]:
            if "say" in st:
                if st.get("by_time"):  # "Good morning!" in the morning, "Good evening!" in the evening
                    from ..voice.greetings import briefing_opener

                    out.append({"say": briefing_opener()})
                else:
                    out.append({"say": st["say"]})
                continue
            args = dict(st.get("args", {}))
            if st["tool"] == "news" and not args.get("lang") and lang:
                args["lang"] = lang  # headlines in the language KOCHERLA is answering in
            res = self.reg.run_step(st["tool"], args, origin=f"routine:{r['id']}", confirmed=confirmed)
            if res.get("code") == "automation_stopped":  # the emergency stop: none of the later steps either
                raise ToolError(res["error"], "automation_stopped")
            if res["status"] != "ok" and st.get("optional"):
                res["skipped"] = True  # e.g. weather while it is off, or no music to stop
            elif res["status"] != "ok":
                ok = False
            out.append(res)
        done = sum(1 for s in out if s.get("status") == "ok")
        return {"routine": r["name"], "id": r["id"], "steps": out, "verified": ok,
                "verification": f"{done} step(s) verified" + ("" if ok else "; some steps failed")}

    # -- media ------------------------------------------------------------------------
    def media_play(self, query: str = "", shuffle: bool = False, favourites: bool = False, playlist: str = "",
                   language: str = "") -> dict:
        if self.hub is not None:
            return self.hub.play_request(query, shuffle, favourites, playlist, language)
        return self.media.play(query, shuffle)

    def _hub(self):
        if self.hub is None:
            raise ToolError("The music library is not available.", "unsupported")
        return self.hub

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

    def _without_internet(self, query: str = "") -> dict:
        """What is left of "play X on YouTube" or "on Spotify": X from the user's own music, if it is there."""
        own = self.hub.play_own(query) if self.hub is not None and query else None
        if own is None:
            raise ToolError("There is no internet connection right now.", "no_internet")
        return {"query": query, "mode": "own", **own}

    def youtube_open(self, query: str = "") -> dict:
        if not self.reg.youtube_enabled:
            raise ToolError("Opening YouTube is turned off.", "youtube_off")
        if not NET.reach("www.youtube.com"):
            return self._without_internet()
        query = query.strip()
        return youtube.search_or_open(query) or {"query": query, **system.open_url(system.youtube_url(query))}

    def spotify_open(self, query: str = "") -> dict:
        """"Play X on Spotify": plays it in the Spotify app through the user's connected account
        (verified with Spotify); not connected, or Spotify unreachable: shows the search results."""
        from .spotify import SpotifyError

        q, fallback = query.strip(), ""
        if q and not NET.reach("api.spotify.com"):
            return self._without_internet(q)
        sp = self.spotify
        if sp is not None and sp.connected and q:
            liked = bool(_LIKED.search(q))
            try:
                return {"query": q, "mode": "play", **sp.play("" if liked else q, liked=liked,
                                                              shuffle=True if liked else None)}
            except SpotifyError as e:
                if e.code not in ("spotify_offline", "spotify_error", "spotify_rate_limited",
                                  "spotify_login_failed", "spotify_not_connected"):
                    raise ToolError(str(e), e.code) from None
                fallback = e.code
        if not self.reg.youtube_enabled:  # same "open media sites in my browser" permission
            raise ToolError("Opening media sites is turned off.", "youtube_off")
        return {**system.spotify_open(q), "mode": "search", "reason": fallback}

    def _spotify(self):
        if self.spotify is None or not self.spotify.connected:
            raise ToolError("Spotify is not connected. Connect it in Tools & Permissions.", "spotify_not_connected")
        return self.spotify

    def _sp_call(self, fn, *a):
        from .spotify import SpotifyError

        try:
            return fn(*a)
        except SpotifyError as e:
            raise ToolError(str(e), e.code) from None

    def screen_read(self, scope: str = "window", mode: str = "read", lang: str = "") -> dict:
        try:
            return {"mode": mode, **screen.read_screen(scope, lang or "en")}
        except system.ActionError as e:
            raise ToolError(str(e), e.code) from None

    def spotify_now_playing(self) -> dict:
        return self._sp_call(self._spotify().now_playing)

    def spotify_shuffle(self, on: bool = True) -> dict:
        return self._sp_call(self._spotify().set_shuffle, on)

    def spotify_like(self) -> dict:
        return self._sp_call(self._spotify().like_current)

    def gmail_open(self, browser: str = "default") -> dict:
        # Same "open websites in my browser, only when asked" permission as YouTube and Spotify.
        if not self.reg.youtube_enabled:
            raise ToolError("Opening websites in your browser is turned off.", "sites_off")
        if not NET.reach("mail.google.com"):
            return self._without_internet()
        return system.open_gmail(browser)

    # -- contacts and WhatsApp ---------------------------------------------------------------
    def _resolve_contact(self, contact: str) -> dict:
        c, others = contacts.find_contact(self.reg.store.list_contacts(), contact)
        if c is None and others:
            raise ToolError(f"more than one contact matches '{contact}': "
                            + ", ".join(x["name"] for x in others[:4]), "contact_ambiguous")
        if c is None:
            raise ToolError(f"no saved number for '{contact}'", "contact_not_found")
        return c

    def _whatsapp_ready(self, args: dict) -> bool:
        """Ask "shall I send …?" only when the message can actually go; otherwise fail at once."""
        try:
            self._resolve_contact(args.get("contact", ""))
        except ToolError:
            return False
        return bool((args.get("message") or "").strip())

    def _whatsapp_summary(self, args: dict) -> str:
        try:
            name = self._resolve_contact(args.get("contact", ""))["name"]
        except ToolError:
            name = args.get("contact", "")
        return f"send “{args.get('message', '')}” to {name} on WhatsApp"

    def whatsapp_send(self, contact: str, message: str) -> dict:
        message = message.strip()
        if not contact.strip():
            raise ToolError("who should get the message?", "wa_no_contact")
        c = self._resolve_contact(contact)
        if not message:
            raise ToolError("what should the message say?", "wa_no_message")
        if not c.get("phone"):
            raise ToolError(f"{c['name']} has no WhatsApp number saved", "wa_no_phone")
        res = system.whatsapp_send(c["phone"], message)
        return {"contact": contact, "name": c["name"], "names": contacts.names_of(c), "message": message, **res}

    def contact_save(self, name: str, phone: str) -> dict:
        try:
            name, phone = contacts.clean_name(name), contacts.normalise_phone(phone)
        except contacts.ContactError as e:
            raise ToolError(str(e), e.code) from None
        same = [c for c in self.reg.store.list_contacts()
                if any(n.lower() == name.lower() for n in contacts.names_of(c))]
        if same:
            saved, action = self.reg.store.update_contact(same[0]["id"], phone=phone), "updated"
        else:
            saved, action = self.reg.store.add_contact(name, phone), "added"
        ok = bool(saved) and saved["phone"] == phone
        return {"contact": saved, "action": action, "verified": ok,
                "verification": "saved in the local contact list" if ok else "the contact was not saved"}

    def _contact_overwrites(self, args: dict) -> bool:
        """Changing the number of a saved contact asks first; a new contact does not."""
        name = (args.get("name") or "").strip().lower()
        try:
            phone = contacts.normalise_phone(args.get("phone", ""))
        except contacts.ContactError:
            return False
        return any(c["phone"] != phone and any(n.lower() == name for n in contacts.names_of(c))
                   for c in self.reg.store.list_contacts())

    # -- screen brightness -------------------------------------------------------------
    def brightness_set(self, level: int) -> dict:
        return system.set_brightness(level)

    def brightness_change(self, delta: int) -> dict:
        return system.change_brightness(delta)

    # -- desktop: windows, system, power, keyboard (backend/actions/desktop.py) ------------------
    def window_focus(self, app: str) -> dict:
        return desktop.focus_window(app)

    def youtube_close(self) -> dict:
        return desktop.close_youtube()

    def window_action(self, action: str, app: str = "") -> dict:
        return desktop.window_action(app, action)

    def show_desktop(self, show: bool = True) -> dict:
        return desktop.show_desktop(show)

    def window_list(self) -> dict:
        return desktop.list_windows()

    def lock_pc(self) -> dict:
        return desktop.lock_pc()

    def screenshot(self) -> dict:
        return desktop.screenshot()

    def dark_mode(self, on: bool) -> dict:
        return desktop.set_dark_mode(on)

    def open_settings(self, page: str) -> dict:
        return desktop.open_settings_page(page)

    def _power_allowed(self) -> None:
        if not self.reg.power_control_enabled:
            raise ToolError("Shutdown, restart and sleep are turned off in Tools & Permissions.", "power_off")

    def power(self, action: str, minutes: float = 1) -> dict:
        self._power_allowed()
        return desktop.power(action, minutes)

    def power_cancel(self) -> dict:
        return desktop.power_cancel()

    def _typing_allowed(self) -> None:
        if not self.reg.typing_enabled:
            raise ToolError("Typing in other apps is turned off in Tools & Permissions.", "typing_off")

    def type_text(self, text: str, app: str = "") -> dict:
        self._typing_allowed()
        return desktop.type_text(text, app)

    def press_keys(self, key: str, app: str = "", times: int = 1) -> dict:
        self._typing_allowed()
        return desktop.press_keys(key, app, times)

    # -- YouTube: play the video for a search (backend/youtube) ----------------------------
    def youtube_play(self, query: str) -> dict:
        """Searches on YouTube's own page and opens the video there. Only where the browser does not show its pages to
        other programs: the first video through the user's API key, or the results."""
        from ..tools import online

        if not self.reg.youtube_enabled:
            raise ToolError("Opening YouTube is turned off.", "youtube_off")
        query = query.strip()
        if not query:
            raise ToolError("what should I play on YouTube?", "bad_args")
        if not NET.reach("www.youtube.com"):
            return self._without_internet(query)
        if done := youtube.find_and_play(query):
            return done
        key = self.reg.youtube_api_key
        fallback = ""
        if key:
            lang = "te" if re.search(r"[\u0C00-\u0C7F]", query) else "hi" if re.search(r"[\u0900-\u097F]", query) \
                else "en"
            try:
                v = online.youtube_find(query, key, lang)
                return {"query": query, "mode": "video", "title": v["title"], "channel": v["channel"],
                        **system.open_url(system.youtube_watch_url(v["video_id"]))}
            except online.OnlineError as e:
                if e.code == "youtube_not_found":
                    raise ToolError(str(e), e.code) from None
                fallback = e.code  # key rejected, quota used up, or offline: show the results page instead
        res = system.open_url(system.youtube_url(query))
        return {"query": query, "mode": "results", "reason": fallback or "no_key", **res}

    # -- web search (optional, online) ------------------------------------------------------
    def web_search(self, query: str) -> dict:
        from ..tools import online

        if not self.reg.web_search_enabled:
            raise ToolError("Web search uses the internet and is turned off. Turn it on in Tools & Permissions.",
                            "websearch_off")
        q = query.strip()
        if not q:
            raise ToolError("what should I search for?", "bad_args")
        lang = "te" if re.search(r"[\u0C00-\u0C7F]", q) else "hi" if re.search(r"[\u0900-\u097F]", q) else "en"
        from ..config import get_settings

        st = get_settings()
        limits = {"serpapi": st.serpapi_monthly_limit, "brave": st.brave_monthly_limit}
        try:
            return online.web_search(q, lang, serpapi_key=self.reg.serpapi_api_key, brave_key=self.reg.brave_api_key,
                                     allow=lambda p: self.reg.search_usage().get(p, 0) < limits[p],
                                     used=self.reg.count_search)
        except online.OnlineError as e:
            raise ToolError(str(e), e.code) from None

    # -- news headlines (optional, online) -------------------------------------------------------
    def news(self, topic: str = "", lang: str = "") -> dict:
        from ..tools import online

        if not self.reg.news_enabled:
            raise ToolError("News uses the internet and is turned off. Turn it on in Tools & Permissions.",
                            "news_off")
        topic = topic.strip()
        if lang not in ("en", "te", "hi"):
            lang = "te" if re.search(r"[\u0C00-\u0C7F]", topic) else "hi" if re.search(r"[\u0900-\u097F]", topic) \
                else "en"
        try:
            found = online.news_headlines(topic, lang, limit=5)
        except online.OnlineError as e:
            old = self.reg.store.get_setting("news_saved", {}).get(lang)
            if e.code == "news_offline" and not topic and old and time.time() - old["saved_at"] < NEWS_KEPT_S:
                return old  # says itself how old it is
            raise ToolError(str(e), e.code) from None
        if not topic:
            saved = self.reg.store.get_setting("news_saved", {})
            self.reg.store.set_setting("news_saved", {**saved, lang: {**found, "saved_at": time.time()}})
        return found

    # -- tasks (local to-do list) -------------------------------------------------------------
    def task_add(self, text: str) -> dict:
        text = text.strip()
        if not text:
            raise ToolError("what is the task?", "bad_args")
        t = self.reg.store.add_task(text)
        ok = bool(t) and not t["done"]
        return {"task": t, "open_tasks": len(self.reg.store.list_tasks()), "verified": ok,
                "verification": "saved in the local task list" if ok else "the task was not saved"}

    def task_list(self) -> dict:
        tasks = self.reg.store.list_tasks()
        return {"tasks": [{"n": i + 1, "id": t["id"], "text": t["text"]} for i, t in enumerate(tasks)]}

    def _find_task(self, task: str) -> dict:
        tasks = self.reg.store.list_tasks()
        if not tasks:
            raise ToolError("there are no open tasks", "task_empty")
        q = task.strip().lower()
        m = re.fullmatch(r"#?\s*(\d{1,3})", q)
        if m and 1 <= int(m.group(1)) <= len(tasks):  # "task 2 done"
            return tasks[int(m.group(1)) - 1]
        if q in ("last", "the last one", "chivaridi", "aakhri", "చివరిది", "आख़िरी", "आखिरी"):
            return tasks[-1]
        words = set(re.findall(r"[\w\u0C00-\u0C7F\u0900-\u097F]+", q))
        best, score = None, 0.0
        for t in tasks:
            tw = set(re.findall(r"[\w\u0C00-\u0C7F\u0900-\u097F]+", t["text"].lower()))
            overlap = len(words & tw) / max(1, len(words))
            s = max(overlap, difflib.SequenceMatcher(None, q, t["text"].lower()).ratio())
            if s > score:
                best, score = t, s
        if best is None or score < 0.6:
            raise ToolError(f"no open task matches '{task}'", "task_not_found")
        return best

    def task_done(self, task: str) -> dict:
        t = self._find_task(task)
        after = self.reg.store.set_task_done(t["id"], True)
        ok = bool(after and after["done"])
        return {"task": after or t, "open_tasks": len(self.reg.store.list_tasks()), "verified": ok,
                "verification": "marked done in the local task list" if ok else "the task was not updated"}

    def task_remove(self, task: str) -> dict:
        t = self._find_task(task)
        self.reg.store.delete_task(t["id"])
        ok = self.reg.store.get_task(t["id"]) is None
        return {"task": t, "verified": ok, "verification": "deleted" if ok else "the task is still there"}

    # -- timers / alarms (stored as reminders, announced by the reminder loop) ----------
    def set_timer(self, minutes: float, label: str = "") -> dict:
        r = self.reg.store.add_reminder(label or "Timer", time.time() + float(minutes) * 60, kind="timer")
        saved = any(x["id"] == r["id"] for x in self.reg.store.list_reminders())
        return {"id": r["id"], "minutes": float(minutes), "label": label, "due_at": r["due_at"], "verified": saved,
                "verification": "saved in the local reminder list" if saved else "the timer was not saved"}

    def set_alarm(self, at: str, label: str = "", date: str = "") -> dict:
        m = re.fullmatch(r"(\d{1,2}):(\d{2})", at.strip())
        if not m or int(m.group(1)) > 23 or int(m.group(2)) > 59:
            raise ToolError("time must be HH:MM in 24-hour form", "bad_args")
        now = dt.datetime.now()
        due = now.replace(hour=int(m.group(1)), minute=int(m.group(2)), second=0, microsecond=0)
        if date:  # a day was said
            try:
                due = dt.datetime.combine(dt.date.fromisoformat(date), due.time())
            except ValueError:
                raise ToolError("date must be YYYY-MM-DD", "bad_args") from None
            if not now < due <= now + dt.timedelta(days=366):
                raise ToolError("that time has passed, or is more than a year away", "bad_args")
        elif due <= now:
            due += dt.timedelta(days=1)
        r = self.reg.store.add_reminder(label or "Alarm", due.timestamp(), kind="alarm")
        saved = any(x["id"] == r["id"] for x in self.reg.store.list_reminders())
        return {"id": r["id"], "time": at, "label": label, "due_at": r["due_at"], "day_said": bool(date), "verified": saved,
                "verification": "saved in the local reminder list" if saved else "the alarm was not saved"}


def register_device_actions(reg: ToolRegistry, media: MediaActions) -> DeviceActions:
    d = DeviceActions(reg, media)
    app_enum = sorted(system.APPS)
    query = {"type": "string", "maxLength": 200}
    tools = [
        Tool("media_play", "Play music: the user's local music library first (song, artist, movie/album, composer "
             "or folder; empty = everything); online sources only if the user allowed online music. "
             "favourites=true plays favourite songs; playlist plays a saved playlist; language is te, hi, en or ta",
             {"query": query, "shuffle": {"type": "boolean"}, "favourites": {"type": "boolean"},
              "playlist": {"type": "string", "maxLength": 80},
              "language": {"type": "string", "enum": ["", "te", "hi", "en", "ta"]}}, d.media_play,
             verifies=True, category="media"),
        Tool("music_volume", "Set or change the music player's own volume (not the system volume)",
             {"level": {"type": "integer", "minimum": 0, "maximum": 100},
              "delta": {"type": "integer", "minimum": -100, "maximum": 100}},
             lambda level=None, delta=None: d._hub().set_volume(level, delta), verifies=True, category="media"),
        Tool("music_mode", "Turn shuffle on or off, or set repeat to off, one (this song) or all",
             {"shuffle": {"type": "boolean"}, "repeat": {"type": "string", "enum": ["off", "one", "all"]}},
             lambda shuffle=None, repeat=None: d._hub().set_mode(shuffle, repeat), verifies=True, category="media"),
        Tool("music_seek", "Jump to a position (seconds) in the song that is playing",
             {"position_s": {"type": "number", "minimum": 0, "maximum": 36000}},
             lambda position_s: d._hub().seek(position_s), verifies=True, category="media", routable=False),
        Tool("music_favourite", "Add the song that is playing to favourites, or remove it (on=false)",
             {"on": {"type": "boolean"}}, lambda on=True: d._hub().favourite_current(on), verifies=True,
             category="media"),
        Tool("playlist_create", "Create a music playlist with a name",
             {"name": {"type": "string", "minLength": 1, "maxLength": 80}},
             lambda name: d._hub().playlist_create(name), verifies=True, category="media"),
        Tool("playlist_add", "Add the song that is playing to a playlist (created if it does not exist)",
             {"name": {"type": "string", "minLength": 1, "maxLength": 80}},
             lambda name: d._hub().playlist_add_current(name), verifies=True, category="media"),
        Tool("music_queue_add", "Add a song from the local library to the play queue",
             {"query": {"type": "string", "minLength": 1, "maxLength": 200}, "play_next": {"type": "boolean"}},
             lambda query, play_next=False: d._hub().queue_add(query, play_next), verifies=True, category="media"),
        Tool("music_download", "Download a song for offline use, only from a source whose licence allows it "
             "(empty query = the song just found online). Needs online music and downloads turned on",
             {"query": {"type": "string", "maxLength": 200}}, lambda query="": d._hub().download_request(query),
             verifies=True, online=True, category="media"),
        Tool("music_play_tracks", "Play library tracks by id (Music page)",
             {"track_ids": {"type": "array", "items": {"type": "string", "maxLength": 40}, "maxItems": 5000},
              "start": {"type": "integer", "minimum": 0}, "shuffle": {"type": "boolean"}},
             lambda track_ids, start=0, shuffle=False: d._hub().play_tracks(track_ids, start, shuffle),
             verifies=True, category="media", routable=False),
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
        Tool("youtube_open", "Search in YouTube's own search box (or open YouTube) in the user's browser",
             {"query": query}, d.youtube_open, verifies=True, online=True, category="online"),
        Tool("spotify_open", "Play a song, artist, album, playlist or the user's Liked Songs in the Spotify app "
             "(with a connected Spotify account; otherwise opens Spotify search results)",
             {"query": query}, d.spotify_open, verifies=True, online=True, category="online"),
        Tool("spotify_now_playing", "Say what is playing on Spotify (connected account)", {}, d.spotify_now_playing,
             online=True, category="online"),
        Tool("spotify_shuffle", "Turn Spotify shuffle on or off (connected account)", {"on": {"type": "boolean"}},
             d.spotify_shuffle, verifies=True, online=True, category="online"),
        Tool("spotify_like", "Save the song playing on Spotify to the user's Liked Songs (connected account)", {},
             d.spotify_like, verifies=True, online=True, category="online"),
        Tool("gmail_open", "Open Gmail (the user's inbox) in the default browser, Chrome or Edge. It only opens "
             "the page; it does not read or send email", {"browser": {"type": "string",
                                                                    "enum": ["default", *system.BROWSERS]}},
             d.gmail_open, verifies=True, online=True, category="online"),
        Tool("whatsapp_send", "Send a WhatsApp message to a saved contact through the user's own WhatsApp app "
             "(always asks first)", {"contact": {"type": "string", "maxLength": 60},
                                     "message": {"type": "string", "maxLength": 1000}},
             d.whatsapp_send, confirm_if=d._whatsapp_ready, risk="sensitive", verifies=True, online=True,
             category="messages", summarize=d._whatsapp_summary),
        Tool("contact_save", "Save a contact's phone number (for WhatsApp) on this device",
             {"name": {"type": "string", "maxLength": 60}, "phone": {"type": "string", "maxLength": 20}},
             d.contact_save, confirm_if=d._contact_overwrites, risk="sensitive", verifies=True,
             category="messages", routable=False,
             summarize=lambda a: f"change {a.get('name', '')}'s number to {a.get('phone', '')}"),
        Tool("brightness_set", "Set the screen brightness to a percentage (built-in laptop screens)",
             {"level": {"type": "integer", "minimum": 0, "maximum": 100}}, d.brightness_set,
             verifies=True, category="system"),
        Tool("brightness_change", "Raise or lower the screen brightness by percentage points (negative = lower)",
             {"delta": {"type": "integer", "minimum": -100, "maximum": 100}}, d.brightness_change,
             verifies=True, category="system"),
        Tool("youtube_play", "Play a video on YouTube: searches for it in the user's browser, opens it and checks that "
             "it plays", {"query": query}, d.youtube_play,
             verifies=True, online=True, category="online"),
        Tool("web_search", "Search the web (Google via SerpApi, then Brave Search; Wikipedia when neither "
             "is set up) and answer from the results "
             "(uses the internet: sends only the search words; off unless enabled)", {"query": query},
             d.web_search, online=True, category="online"),
        Tool("news", "Read the latest news headlines, top stories or about a topic, in English, Telugu or "
             "Hindi (uses the internet: Google News / BBC RSS; off unless enabled)",
             {"topic": {"type": "string", "maxLength": 100}, "lang": {"type": "string", "enum": ["en", "te", "hi"]}},
             d.news, online=True, category="online"),
        Tool("task_add", "Add a task to the local to-do list", {"text": {"type": "string", "maxLength": 300}},
             d.task_add, verifies=True, category="productivity"),
        Tool("task_list", "Read the open tasks on the to-do list", {}, d.task_list, category="productivity"),
        Tool("task_done", "Mark a task as done (by its words or its number in the list)",
             {"task": {"type": "string", "maxLength": 300}}, d.task_done, verifies=True, category="productivity"),
        Tool("task_remove", "Delete a task from the to-do list", {"task": {"type": "string", "maxLength": 300}},
             d.task_remove, verifies=True, confirm=True, risk="destructive", category="productivity",
             summarize=lambda a: f"delete the task {a.get('task', '')}"),
        Tool("set_timer", "Start a countdown timer", {"minutes": {"type": "number", "minimum": 0.1, "maximum": 1440},
                                                      "label": {"type": "string", "maxLength": 60}},
             d.set_timer, verifies=True, category="productivity"),
        Tool("set_alarm", "Set an alarm for a time of day (HH:MM, 24-hour)",
             {"at": {"type": "string", "maxLength": 5}, "label": {"type": "string", "maxLength": 60}},
             d.set_alarm, verifies=True, category="productivity"),
        # desktop control (backend/actions/desktop.py)
        Tool("youtube_close", "Close the YouTube tab in the browser (only a tab that is showing YouTube)", {},
             d.youtube_close, verifies=True, category="desktop"),
        Tool("window_focus", "Bring an open app's window to the front (switch to it)",
             {"app": {"type": "string", "maxLength": 80}}, d.window_focus, verifies=True, category="desktop"),
        Tool("window_action", "Minimise, maximise or restore a window, or snap it to the left or right half of the "
             "screen (app empty = the window the user was using)",
             {"action": {"type": "string", "enum": list(desktop.WINDOW_ACTIONS)},
              "app": {"type": "string", "maxLength": 80}}, d.window_action, verifies=True, category="desktop"),
        Tool("show_desktop", "Minimise all windows to show the desktop (show=false brings them back)",
             {"show": {"type": "boolean"}}, d.show_desktop, verifies=True, category="desktop"),
        Tool("window_list", "List the open windows", {}, d.window_list, category="desktop"),
        Tool("lock_pc", "Lock the computer (the Windows lock screen)", {}, d.lock_pc, verifies=True,
             category="desktop"),
        Tool("screenshot", "Take a screenshot of all screens, saved on this computer only", {}, d.screenshot,
             verifies=True, category="desktop"),
        Tool("screen_read", "Read the text in the window the user is using (scope window) or on all screens "
             "(scope screen) with offline text recognition; mode read = read it aloud, describe = say what it is",
             {"scope": {"type": "string", "enum": ["window", "screen"]},
              "mode": {"type": "string", "enum": ["read", "describe"]},
              "lang": {"type": "string", "enum": ["", "en", "te", "hi"]}},
             d.screen_read, verifies=True, category="desktop", audit_result=screen.audit_summary),
        Tool("dark_mode", "Turn Windows dark mode on (on=true) or light mode (on=false)", {"on": {"type": "boolean"}},
             d.dark_mode, verifies=True, category="desktop"),
        Tool("open_settings", "Open a Windows Settings page (Wi-Fi, Bluetooth, display, sound, battery...)",
             {"page": {"type": "string", "enum": sorted(desktop.SETTINGS_PAGES)}}, d.open_settings, verifies=True,
             category="desktop"),
        Tool("power", "Shut down or restart the computer after some minutes, or put it to sleep (always asks first)",
             {"action": {"type": "string", "enum": list(desktop.POWER_ACTIONS)},
              "minutes": {"type": "number", "minimum": 0.5, "maximum": 1440}}, d.power, confirm=True,
             risk="destructive", verifies=True, category="desktop", routable=False,
             summarize=lambda a: f"{a.get('action', '')} the computer"
             + (f" in {a.get('minutes', 1):g} minute(s)" if a.get("action") != "sleep" else "")),
        Tool("power_cancel", "Cancel a scheduled shutdown, restart or sleep", {}, d.power_cancel, verifies=True,
             category="desktop"),
        Tool("type_text", "Type text into an app (app empty = the window the user was using). Never into terminals "
             "or password boxes, and never presses Enter", {"text": {"type": "string", "minLength": 1, "maxLength": 500},
                                                            "app": {"type": "string", "maxLength": 80}},
             d.type_text, verifies=True, category="desktop", routable=False),
        Tool("press_keys", "Press a key or shortcut from a fixed list (enter, copy, paste, undo, save, new tab...)",
             {"key": {"type": "string", "enum": sorted(desktop.KEYS)}, "app": {"type": "string", "maxLength": 80},
              "times": {"type": "integer", "minimum": 1, "maximum": 20}}, d.press_keys, verifies=True,
             category="desktop", routable=False),
        Tool("run_routine", "Run a named routine (Good Morning, Good Night, Coding Mode, Study Mode, "
             "Entertainment Mode, or a custom one)", {"routine": {"type": "string", "maxLength": 60},
                                                     "lang": {"type": "string", "enum": ["", "en", "te", "hi"]}},
             d.run_routine, verifies=True, category="routines", confirm_if=d._routine_needs_confirm,
             summarize=d._routine_summary),
        Tool("list_routines", "List the available routines", {},
             lambda: {"routines": [{"id": r["id"], "name": r["name"]} for r in d.routines()]},
             category="routines", routable=False),
    ]
    for t in tools:
        reg.register(t)
    return d

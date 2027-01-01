"""Phone actions in the action engine: validated, audited, and verified by what the phone reports."""
from __future__ import annotations

import datetime as dt
import re
import time

from ..actions import contacts
from ..tools.registry import Tool, ToolError, ToolRegistry
from ..security.context import current_device
from .hub import REPLY_TIMEOUT_S, UNLOCK_TIMEOUT_S, PhoneError, PhoneHub, clean_note, clean_screen

SETTING_ANNOUNCE = "phone_announce_calls"  # say who is calling when the phone rings; on unless turned off


def _run(hub: PhoneHub, cmd: str, args: dict | None = None, timeout: float | None = None) -> dict:
    try:
        return hub.call_sync(cmd, args, **({"timeout": timeout} if timeout else {}))
    except PhoneError as e:
        # the arguments are checked before they get here, so a refused command means that the
        # Companion app on the phone is older than the command
        raise ToolError(str(e), "phone_needs_update" if e.code == "phone_bad_command" else e.code) from None


# What the phone reports for "close X on my phone". Android does not let one app close another,
# so "closed" means the app left the screen (like the Home button) and stays in Recent apps.
CLOSE_NOTES = {
    "closed": "the app was in front, and the phone reports the home screen is now",
    "home": "the phone went to the home screen; without Usage access it cannot check which app was open",
    "home_failed": "the phone was asked to go to the home screen, but the home screen was not seen",
    "not_in_front": "the app is not on the phone's screen, so nothing was done",
    "on_home": "the phone is already on the home screen, so nothing was done",
    "locked": "the phone is locked, so nothing was done",
}
CALL_NOTES = {
    "calling": "the phone reports a call is on",
    "not_started": "the phone was asked to call, but no call started (it may be asking which SIM to use)",
    "busy": "a call is already on, so nothing was done",
    "locked": "the phone is locked and Android did not unlock it, so nothing was called",
}
END_NOTES = {
    "declined": "the call was ringing, and the phone reports it stopped",
    "ended": "the phone reports the call ended",
    "no_call": "no call was ringing or on",
    "still_on": "the phone was asked to end the call, but it is still on",
}
ANSWER_NOTES = {
    "answered": "the call was ringing, and the phone reports it is on now",
    "no_call": "no call was ringing",
    "already_on": "a call was already on, so nothing was done",
    "not_answered": "the phone was asked to answer, but the call did not start",
}
MEDIA_NOTES = {
    "playing": "the phone reports that music or a video is playing",
    "already_playing": "something was already playing on the phone, so nothing was done",
    "not_started": "the phone was asked to play, but nothing started",
    "paused": "something was playing, and the phone reports that nothing is now",
    "still_playing": "the phone was asked to pause, but something is still playing",
    "not_playing": "nothing was playing on the phone, so nothing was done",
    "sent": "the phone passed it to its player; Android does not say whether the song changed",
}
ALARM_NOTES = {
    "set": "the phone reports that its next alarm is at this time",
    "set_unseen": "the phone's clock was asked; an earlier alarm, maybe another app's, hides whether it was saved",
    "not_seen": "the phone's clock was asked, but the phone reports no alarm at this time",
    "waiting_for_unlock": "the phone shows its lock screen; its clock is asked if it is unlocked now",
    "locked": "the phone stayed locked, so its clock was not asked",
}
REPLY_NOTES = {
    "sent": "the phone reports that the app shows the answer, or took the notification away",
    "passed": "the phone gave the answer to the app, but did not see that it was sent",
}
FIND_NOTES = {
    "ringing": "the phone reports that it rings at full volume",
    "low": "the phone rings, but it reports less than full volume",
    "muted": "the phone plays its ringtone, but Do Not Disturb there mutes even alarms",
    "in_call": "there is a call on the phone, so nothing was done",
    "no_sound": "the phone was asked to ring, but it could not play a sound",
    "offline": "the phone is not connected, so nothing was done",
}
RING_OFF_NOTES = {
    "stopped": "the phone reports that it stopped ringing",
    "not_ringing": "the phone was not ringing, so nothing was done",
    "call": "a call is ringing on the phone, so nothing was done",
    "offline": "the phone is not connected, so nothing was done",
}
_NUMBER = re.compile(r"\+?[\d\s\-()]{3,25}")


def caller_of(call: dict, saved: list[dict]) -> dict:
    """Who is ringing (hub.clean_call): the name only from KOCHERLA's own Contacts, by the same number."""
    number = call.get("number", "")
    try:
        key = contacts.normalise_phone(number)
    except contacts.ContactError:  # a private caller, or a short service number
        key = ""
    c = next((x for x in saved if key and x.get("phone") == key), None)
    return {"number": number, "hidden": call.get("hidden") is True, "name": c["name"] if c else "",
            "names": contacts.names_of(c) if c else []}


def _pc_only() -> None:
    """Private messages are read out on the owner's computer, not on every tablet that is paired with it."""
    if current_device.get() is not None:
        raise ToolError("That can only be done on your computer.", "sec_pc_only")


def _level_args(level: int | None, delta: int | None) -> dict:
    if (level is None) == (delta is None):
        raise ToolError("give a level or a change, not both", "bad_args")
    return {"level": int(level)} if level is not None else {"delta": int(delta)}


class PhoneActions:
    def __init__(self, hub: PhoneHub, store=None) -> None:
        self.hub = hub
        self.store = store

    def status(self) -> dict:
        res = _run(self.hub, "status")
        return {**self.hub.phone().info, **(res.get("info") or {})}

    def wake(self) -> dict:
        r = _run(self.hub, "wake")
        on = bool(r.get("screen_on"))
        return {"screen_on": on, "verified": on,
                "verification": "the phone reports its screen is on" if on else "the screen did not turn on"}

    def unlock(self) -> dict:
        r = _run(self.hub, "unlock", timeout=UNLOCK_TIMEOUT_S)
        state = str(r.get("state", ""))
        ok = state in ("unlocked", "already_unlocked")
        note = {"unlocked": "Android dismissed the lock screen (trusted device or face)",
                "already_unlocked": "the phone was already unlocked",
                "needs_you": "the phone is asking for your PIN, pattern or face",
                "cancelled": "the unlock was cancelled on the phone"}.get(state, "unknown answer from the phone")
        return {"state": state, "verified": ok, "verification": note}

    def lock(self) -> dict:
        r = _run(self.hub, "lock")
        locked = bool(r.get("locked"))
        # "side_key" keeps Extend Unlock working; "admin" makes Android ask for the PIN next time.
        method = r.get("method") if r.get("method") in ("side_key", "admin") else ""
        return {"locked": locked, "method": method, "verified": locked,
                "verification": "the phone reports it is locked" if locked else "the phone did not lock"}

    def open_app(self, app: str) -> dict:
        try:
            found = self.hub.find_app(app)
        except PhoneError as e:
            raise ToolError(str(e), e.code) from None
        r = _run(self.hub, "open_app", {"package": found["package"]})
        # Verified only with the phone's Usage access, which tells which app is in front.
        if r.get("in_front") is True:
            ok, note = True, "the phone reports the app is on its screen"
        elif r.get("in_front") is False:
            ok, note = False, "the phone started the app, but it was not seen on the screen"
        else:
            ok, note = False, "the phone started the app; without Usage access it cannot check the screen"
        return {"app": found["label"], "package": found["package"], "state": r.get("state", ""), "verified": ok,
                "verification": note}

    def close_app(self, app: str) -> dict:
        try:
            found = self.hub.find_app(app)
        except PhoneError as e:
            raise ToolError(str(e), e.code) from None
        r = _run(self.hub, "close_app", {"package": found["package"]})
        state = r.get("state") if r.get("state") in CLOSE_NOTES else "unknown"
        return {"app": found["label"], "package": found["package"], "state": state, "verified": state == "closed",
                "verification": CLOSE_NOTES.get(state, "the phone did not say what happened")}

    def volume(self, level: int | None = None, delta: int | None = None) -> dict:
        r = _run(self.hub, "volume", _level_args(level, delta))
        ok = r.get("set") is True and isinstance(r.get("level"), int)
        return {"level": r.get("level"), "before": r.get("before"), "verified": ok,
                "verification": "the phone reports the new media volume" if ok else
                "the phone kept a different volume (with headphones in, Android may hold it at the safe level)"}

    def brightness(self, level: int | None = None, delta: int | None = None) -> dict:
        r = _run(self.hub, "brightness", _level_args(level, delta))
        ok = r.get("set") is True and isinstance(r.get("level"), int)
        return {"level": r.get("level"), "before": r.get("before"), "auto_off": r.get("auto_off") is True,
                "verified": ok, "verification": "the phone reports the new brightness setting" if ok else
                "the phone did not keep the new brightness"}

    def dialer(self, number: str | None = None) -> dict:
        args = {}
        if number and number.strip():
            if not _NUMBER.fullmatch(number.strip()):
                raise ToolError("that is not a phone number", "phone_bad_number")
            digits = re.sub(r"\D", "", number)
            if len(digits) >= 8:
                try:
                    digits = contacts.normalise_phone(number)
                except contacts.ContactError as e:
                    raise ToolError(str(e), "phone_bad_number") from None
                args["number"] = "+" + digits
            elif len(digits) >= 3:  # short service numbers are typed as said
                args["number"] = digits
            else:
                raise ToolError("that is not a phone number", "phone_bad_number")
        r = _run(self.hub, "dial", args, timeout=UNLOCK_TIMEOUT_S)
        state = r.get("state") if r.get("state") in ("started", "locked") else "unknown"
        ok = state == "started" and r.get("in_front") is True
        note = ("the phone reports its dialer is on the screen" if ok else
                "the phone is locked and Android did not unlock it" if state == "locked" else
                "the phone started its dialer; without Usage access it cannot check the screen"
                if state == "started" and "in_front" not in r else "the dialer was not seen on the screen")
        return {"number": args.get("number", ""), "state": state, "verified": ok, "verification": note}

    def callee(self, contact: str) -> dict:
        """Who "call X" means: a number said aloud, or a contact saved in KOCHERLA (Contacts page)."""
        said = (contact or "").strip()
        if not said:
            raise ToolError("who should I call?", "phone_contact_not_found")
        if _NUMBER.fullmatch(said):
            try:
                return {"name": "", "names": [], "number": "+" + contacts.normalise_phone(said)}
            except contacts.ContactError as e:
                raise ToolError(str(e), "phone_bad_number") from None
        found, others = contacts.find_contact(self.store.list_contacts() if self.store else [], said)
        if found is None and others:
            raise ToolError(f"more than one contact matches '{said}': " + ", ".join(x["name"] for x in others[:4]),
                            "phone_contact_ambiguous")
        if found is None:
            raise ToolError(f"no saved number for '{said}'", "phone_contact_not_found")
        if not found.get("phone"):
            raise ToolError(f"{found['name']} has no phone number saved", "phone_contact_not_found")
        return {"name": found["name"], "names": contacts.names_of(found), "number": "+" + found["phone"]}

    def _can_call(self, args: dict) -> bool:
        """Ask "shall I call …?" only when there is someone to call; otherwise say why at once."""
        try:
            self.callee(args.get("contact", ""))
        except ToolError:
            return False
        return True

    def _call_summary(self, args: dict) -> str:
        try:
            c = self.callee(args.get("contact", ""))
        except ToolError:
            return f"call {args.get('contact', '')} on your phone"
        who = f"{c['name']} ({c['number']})" if c["name"] else c["number"]
        return f"call {who} on your phone"

    def call(self, contact: str) -> dict:
        c = self.callee(contact)
        r = _run(self.hub, "call", {"number": c["number"]}, timeout=UNLOCK_TIMEOUT_S)
        state = r.get("state") if r.get("state") in CALL_NOTES else "unknown"
        return {"contact": contact, **c, "state": state, "verified": state == "calling",
                "verification": CALL_NOTES.get(state, "the phone did not say what happened")}

    def end_call(self) -> dict:
        r = _run(self.hub, "end_call")
        state = r.get("state") if r.get("state") in END_NOTES else "unknown"
        return {"state": state, "verified": state in ("declined", "ended"),
                "verification": END_NOTES.get(state, "the phone did not say what happened")}

    def answer_call(self) -> dict:
        r = _run(self.hub, "answer_call")
        state = r.get("state") if r.get("state") in ANSWER_NOTES else "unknown"
        return {"state": state, "verified": state == "answered",
                "verification": ANSWER_NOTES.get(state, "the phone did not say what happened")}

    def who_calling(self) -> dict:
        try:
            conn = self.hub.phone()
        except PhoneError as e:
            raise ToolError(str(e), e.code) from None
        if "can_see_caller" not in conn.info:
            raise ToolError("the Companion app on the phone is too old to say who is calling", "phone_needs_update")
        if conn.info.get("can_call") is False and not conn.info["can_see_caller"]:  # either one shows it that it rings
            raise ToolError("'Phone calls' is not allowed in the Companion app", "phone_needs_call_permission")
        return {"state": conn.call["state"], "can_see": conn.info["can_see_caller"],
                **caller_of(conn.call, self.store.list_contacts() if self.store else [])}

    def announce_calls(self, on: bool = True) -> dict:
        self.store.set_setting(SETTING_ANNOUNCE, bool(on))
        saved = bool(self.store.get_setting(SETTING_ANNOUNCE, True)) is bool(on)
        return {"on": bool(on), "verified": saved,
                "verification": "saved in KOCHERLA's settings" if saved else "the setting was not saved"}

    def media(self, action: str, song: str = "") -> dict:
        if song.strip():
            raise ToolError("a song cannot be chosen on the phone yet", "phone_media_song")
        r = _run(self.hub, "media", {"action": action})
        state = r.get("state") if r.get("state") in MEDIA_NOTES else "unknown"
        return {"action": action, "state": state, "verified": state in ("playing", "already_playing", "paused"),
                "verification": MEDIA_NOTES.get(state, "the phone did not say what happened")}

    def flashlight(self, on: bool) -> dict:
        r = _run(self.hub, "torch", {"state": "on" if on else "off"})
        ok = r.get("set") is True and r.get("on") is bool(on)
        return {"on": bool(on), "verified": ok, "verification": f"the phone reports its flashlight is {'on' if on else 'off'}"
                if ok else "the phone's flashlight did not change"}

    def _reachable(self) -> bool:
        """Is a phone connected? (Raises when phone control is off.)"""
        try:
            self.hub.phone()
        except PhoneError as e:
            if e.code != "phone_offline":
                raise ToolError(str(e), e.code) from None
            return False
        return True

    def find(self) -> dict:
        """"Where's my phone?": let it ring at full volume, also on silent, until it is found. It ends by itself
        after two minutes (Ringer.kt)."""
        if not self._reachable():
            seen = max((x.get("at", 0) for x in self.hub.last_seen.values()), default=0)
            return {"state": "offline", **({"ago_s": round(max(0.0, time.time() - seen))} if seen else {}),
                    "verified": False, "verification": FIND_NOTES["offline"]}
        self._asks_new_app("can_ring")
        r = _run(self.hub, "ring", {"state": "on"})
        state = r.get("state") if r.get("state") in ("ringing", "in_call", "no_sound") else "unknown"
        level = r.get("level") if isinstance(r.get("level"), int) else 0
        if state == "ringing" and (r.get("muted") is True or level < 100):
            state = "muted" if r.get("muted") is True else "low"
        return {"state": state, "level": level, "lit": r.get("lit") is True, "verified": state == "ringing",
                "verification": FIND_NOTES.get(state, "the phone did not say what happened")}

    def stop_ringing(self) -> dict:
        """End what ``find`` began. A call that rings is left alone: "decline the call" is for that."""
        if not self._reachable():
            state = "offline"
        elif self.hub.call_state() == "ringing":
            state = "call"
        else:
            self._asks_new_app("can_ring")
            r = _run(self.hub, "ring", {"state": "off"})
            state = r.get("state") if r.get("state") in ("stopped", "not_ringing") else "unknown"
        return {"state": state, "verified": state == "stopped",
                "verification": RING_OFF_NOTES.get(state, "the phone did not say what happened")}

    def alarm(self, at: str = "", day: str = "") -> dict:
        """A one-time alarm in the phone's own Clock app, the next time the clock shows ``at`` ("HH:MM")."""
        if day == "other":
            raise ToolError("phone alarms ring once, within 24 hours", "phone_alarm_once")
        m = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", at.strip())
        if not m:
            raise ToolError("what time?", "phone_alarm_when")
        now = dt.datetime.now()
        due = now.replace(hour=int(m[1]), minute=int(m[2]), second=0, microsecond=0)
        due += dt.timedelta(days=due <= now)
        days = (due.date() - now.date()).days
        if day == "today" and days:
            raise ToolError("that time has passed today", "phone_alarm_past")
        # "tomorrow 6 pm" at 3 pm: the phone's clock would ring today. Soon after midnight, "tomorrow
        # morning" is the morning that is coming; the reply says "today".
        if day == "tomorrow" and not days and now.hour >= 4:
            raise ToolError("that is more than 24 hours away", "phone_alarm_once")
        r = _run(self.hub, "set_alarm", {"hour": due.hour, "minute": due.minute}, timeout=UNLOCK_TIMEOUT_S)
        state = r.get("state") if r.get("state") in ALARM_NOTES else "unknown"
        return {"at": f"{due:%H:%M}", "day": "tomorrow" if days else "today", "state": state, "verified": state == "set",
                "verification": ALARM_NOTES.get(state, "the phone did not say what happened")}

    def timer(self, minutes: float = 0) -> dict:
        seconds = round(float(minutes) * 60)
        if seconds < 1:
            raise ToolError("how long?", "phone_timer_how_long")
        if seconds > 24 * 3600:
            raise ToolError("a timer on the phone runs for 24 hours at most", "phone_timer_too_long")
        r = _run(self.hub, "set_timer", {"seconds": seconds}, timeout=UNLOCK_TIMEOUT_S)
        state = r.get("state") if r.get("state") in ("started", "waiting_for_unlock", "locked") else "unknown"
        # Android tells apps about alarms, not timers, so a timer is never reported as checked
        return {"minutes": float(minutes), "state": state, "verified": False, "verification":
                ALARM_NOTES[state] if state in ALARM_NOTES else "the phone's clock was asked; Android does not report timers"}

    def clock(self, tab: str = "alarms", change: bool = False) -> dict:
        """Open the alarms or timers in the phone's Clock app. ``change``: the user asked to turn one off."""
        r = _run(self.hub, "show_clock", {"tab": tab}, timeout=UNLOCK_TIMEOUT_S)
        state = r.get("state") if r.get("state") in ("started", "waiting_for_unlock", "locked") else "unknown"
        ok = state == "started" and r.get("in_front") is True
        note = ("the phone reports its clock is on the screen" if ok else ALARM_NOTES[state] if state in ALARM_NOTES else
                "the clock was not seen on the screen" if r.get("in_front") is False else
                "the phone opened its clock; without Usage access it cannot check the screen")
        return {"tab": tab, "change": change, "state": state, "verified": ok, "verification": note}

    def _asks_new_app(self, flag: str) -> None:
        try:
            info = self.hub.phone().info
        except PhoneError as e:
            raise ToolError(str(e), e.code) from None
        if flag not in info:
            raise ToolError("the Companion app on the phone is too old for this", "phone_needs_update")

    def notifications(self, app: str = "", only: str = "", one: bool = False) -> dict:
        """What is in the phone's notification shade, newest first. ``app``: only from this app, or this person."""
        _pc_only()
        self._asks_new_app("can_read_notifications")
        r = _run(self.hub, "notifications")
        raw, now = r.get("notes"), r.get("now")
        notes = [n for n in (clean_note(x) for x in (raw[:40] if isinstance(raw, list) else [])) if n]
        for n in notes:
            n["age_s"] = max(0, (now - n["at"]) / 1000) if isinstance(now, int) and n["at"] else 0
        if only == "messages":
            notes = [n for n in notes if n["message"]]
        name = app.strip()
        if name:
            key = re.sub(r"[^\w]+", "", name.lower())
            plain = lambda s: re.sub(r"[^\w]+", "", s.lower())  # noqa: E731
            hit = [n for n in notes if key and key in plain(n["app"])]
            if hit:
                name = hit[0]["app"]
            else:  # "any message from Amma?": who it is from
                hit = [n for n in notes if key and (key in plain(n["title"]) or any(key in plain(x.split(":")[0]) for x in n["lines"] if ":" in x))]
            notes = hit
        return {"notes": notes, "count": len(notes), "app": name, "only": only, "one": one, "device": self.hub.phone().device["id"]}

    def _reply_summary(self, args: dict) -> str:
        from .reply import who

        c = self.hub.chats.get(args.get("chat", ""))
        to = who(c, "en", self.store.list_contacts(), spoken=False) if c else "a chat that is no longer known"
        return f"reply “{args.get('message', '')}” to {to}"

    def reply(self, chat: str, message: str) -> dict:
        """Answer a chat that was read out (reply.py), through the "Reply" box of its notification. The user
        has said yes to the words and the person; the phone checks that the chat is still that person's."""
        from .reply import name_of

        _pc_only()
        c = self.hub.chats.get(chat)
        if c is None:
            raise ToolError("that message is no longer known", "phone_reply_gone")
        try:
            if "can_reply" not in self.hub.phone(c["device"]).info:
                raise ToolError("the Companion app on the phone is too old for this", "phone_needs_update")
        except PhoneError as e:
            raise ToolError(str(e), e.code) from None
        try:
            r = self.hub.call_sync("reply", {"key": c["key"], "who": c["title"], "text": message}, timeout=REPLY_TIMEOUT_S,
                                   device_id=c["device"])
        except PhoneError as e:
            if e.code in ("phone_timeout", "phone_offline"):  # it may have gone: never say that it did not
                raise ToolError("the phone did not say whether the answer was sent", "phone_reply_unknown") from None
            raise ToolError(str(e), "phone_needs_update" if e.code == "phone_bad_command" else e.code) from None
        state = r.get("state")
        if state not in REPLY_NOTES:
            raise ToolError(f"nothing was sent: {state if state in ('gone', 'other', 'locked') else 'unknown answer from the phone'}",
                            "phone_reply_locked" if state == "locked" else "phone_reply_gone")
        named = name_of(c, "en", self.store.list_contacts(), spoken=False)
        return {"state": state, "chat": {**c, "title": named}, "verified": state == "sent", "verification": REPLY_NOTES[state]}

    def read_notifications(self, on: bool = True) -> dict:
        _pc_only()
        if on:
            self._asks_new_app("can_read_notifications")
            if not self.hub.phone().info["can_read_notifications"]:
                self.hub.set_reads_notes(True)
                raise ToolError("'Read notifications' is not allowed in the Companion app", "phone_needs_notifications")
        self.hub.set_reads_notes(on)
        saved = self.hub.reads_notes is bool(on)
        return {"on": bool(on), "verified": saved,
                "verification": "saved in KOCHERLA's settings" if saved else "the setting was not saved"}

    def screen(self) -> dict:
        """The text of the app on the phone's screen, read once."""
        _pc_only()
        self._asks_new_app("can_read_screen")
        r = clean_screen(_run(self.hub, "read_screen"))
        return {**r, "verified": r["state"] == "ok", "verification":
                f"read {len(r['pieces'])} pieces of text" if r["state"] == "ok" else f"nothing read ({r['state']})"}

    def list_apps(self) -> dict:
        r = _run(self.hub, "list_apps")
        return {"apps": [a["label"] for a in self.hub.phone().apps], "count": len(r.get("apps") or [])}


def register_phone_actions(reg: ToolRegistry, hub: PhoneHub) -> PhoneActions:
    a = PhoneActions(hub, reg.store)
    level = {"type": "integer", "minimum": 0, "maximum": 100}
    delta = {"type": "integer", "minimum": -100, "maximum": 100}
    for t in (
        Tool("phone_status", "Battery, charging, network and screen state of the user's paired Android phone",
             {}, a.status, category="phone"),
        Tool("phone_wake", "Turn on (wake) the screen of the user's paired Android phone", {}, a.wake,
             verifies=True, category="phone"),
        Tool("phone_unlock", "Wake the user's phone and ask Android to open its lock screen. It opens only when "
             "Smart Lock (trusted device) or face recognition allows it; otherwise the phone asks for the PIN. "
             "KOCHERLA never types a PIN", {}, a.unlock, verifies=True, category="phone"),
        Tool("phone_lock", "Lock the user's paired Android phone and turn its screen off", {}, a.lock,
             verifies=True, category="phone"),
        Tool("phone_open_app", "Open an app installed on the user's paired Android phone, by its name",
             {"app": {"type": "string", "minLength": 1, "maxLength": 60}}, a.open_app, verifies=True,
             category="phone"),
        Tool("phone_close_app", "Close an app on the user's paired Android phone (takes it off the screen, like "
             "the Home button; Android keeps it in Recent apps)",
             {"app": {"type": "string", "minLength": 1, "maxLength": 60}}, a.close_app, verifies=True,
             category="phone"),
        Tool("phone_volume", "Set (level, percent) or raise/lower (delta, percentage points) the media volume of "
             "the user's paired Android phone", {"level": level, "delta": delta}, a.volume, verifies=True,
             category="phone"),
        Tool("phone_brightness", "Set (level, percent) or raise/lower (delta, percentage points) the screen "
             "brightness of the user's paired Android phone", {"level": level, "delta": delta}, a.brightness,
             verifies=True, category="phone"),
        Tool("phone_dialer", "Open the dialer (Phone app) on the user's paired Android phone, with a number typed "
             "in if one is given. It does not call", {"number": {"type": "string", "maxLength": 25}}, a.dialer,
             verifies=True, category="phone"),
        Tool("phone_call", "Call a number, or a contact saved in KOCHERLA, from the user's paired Android phone "
             "(always asks first)", {"contact": {"type": "string", "minLength": 1, "maxLength": 60}}, a.call,
             confirm_if=a._can_call, risk="sensitive", verifies=True, category="phone",
             summarize=a._call_summary),
        Tool("phone_end_call", "Decline the call ringing on the user's paired Android phone, or end the call "
             "that is on", {}, a.end_call, verifies=True, category="phone"),
        # calls: only by a rule or a button, never picked by the language model
        Tool("phone_answer_call", "Answer the call ringing on the user's paired Android phone (the talking happens "
             "on the phone)", {}, a.answer_call, verifies=True, category="phone", routable=False),
        Tool("phone_who_calling", "Who is calling the user's paired Android phone right now", {}, a.who_calling,
             category="phone", routable=False,
             audit_result=lambda r: f"{r.get('state')} (who called is not written to the log)"),
        Tool("phone_announce_calls", "Say who is calling when the user's phone rings, or stop saying it",
             {"on": {"type": "boolean"}}, a.announce_calls, verifies=True, category="phone", routable=False),
        Tool("phone_media", "Play (carry on), pause, or go to the next or previous song in the music or video app "
             "on the user's paired Android phone",
             {"action": {"type": "string", "enum": ["play", "pause", "next", "previous"]},
              "song": {"type": "string", "maxLength": 200}}, a.media, verifies=True, category="phone"),
        Tool("phone_flashlight", "Turn the flashlight (torch) of the user's paired Android phone on or off",
             {"on": {"type": "boolean"}}, a.flashlight, verifies=True, category="phone"),
        # loud, so never picked by the language model
        Tool("phone_find", "Make the user's paired Android phone ring at full volume, even on silent, so that it is found",
             {}, a.find, verifies=True, category="phone", routable=False),
        Tool("phone_stop_ringing", "Stop the ringing that helps to find the phone", {}, a.stop_ringing, verifies=True,
             category="phone", routable=False),
        Tool("phone_alarm", "Set a one-time alarm (HH:MM, 24-hour, within the next 24 hours) in the clock app of "
             "the user's paired Android phone",
             {"at": {"type": "string", "maxLength": 5},
              "day": {"type": "string", "enum": ["", "today", "tomorrow", "other"]}}, a.alarm, verifies=True,
             category="phone"),
        Tool("phone_timer", "Start a countdown timer in the clock app of the user's paired Android phone",
             {"minutes": {"type": "number", "minimum": 0}}, a.timer, verifies=True,
             category="phone"),
        Tool("phone_clock", "Open the list of alarms or timers in the clock app of the user's paired Android phone",
             {"tab": {"type": "string", "enum": ["alarms", "timers"]}, "change": {"type": "boolean"}}, a.clock,
             verifies=True, category="phone"),
        # what other people wrote: only by a rule or a button, and never in the audit log
        Tool("phone_notifications", "Read the notifications on the user's paired Android phone",
             {"app": {"type": "string", "maxLength": 40}, "only": {"type": "string", "enum": ["", "messages"]},
              "one": {"type": "boolean"}}, a.notifications, category="phone", routable=False,
             audit_result=lambda r: f"read {r.get('count', 0)} notifications (not written to the log)"),
        # the only one that sends something to another person: always asks, and the log keeps the user's words, not for whom
        Tool("phone_reply", "Answer a message on the user's paired Android phone that was read out (always asks first)",
             {"chat": {"type": "string", "minLength": 1, "maxLength": 8}, "message": {"type": "string", "minLength": 1, "maxLength": 1000}},
             a.reply, confirm=True, risk="sensitive", verifies=True, category="phone", routable=False, summarize=a._reply_summary,
             audit_result=lambda r: f"{r.get('state')} (who it was for is not written to the log)"),
        Tool("phone_read_notifications", "Read new notifications of the user's phone out as they come, or stop that",
             {"on": {"type": "boolean"}}, a.read_notifications, verifies=True, category="phone", routable=False),
        Tool("phone_screen", "Read the text on the screen of the user's paired Android phone", {}, a.screen,
             verifies=True, category="phone", routable=False,
             audit_result=lambda r: f"{r.get('state')}: {len(r.get('pieces', []))} pieces of text (not written to the log)"),
        Tool("phone_list_apps", "List the apps installed on the user's paired Android phone", {}, a.list_apps,
             category="phone", routable=False),
    ):
        reg.register(t)
    return a

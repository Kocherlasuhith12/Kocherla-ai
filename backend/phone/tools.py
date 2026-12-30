"""Phone actions in the action engine: validated, audited, and verified by what the phone reports."""
from __future__ import annotations

import re

from ..actions import contacts
from ..tools.registry import Tool, ToolError, ToolRegistry
from .hub import UNLOCK_TIMEOUT_S, PhoneError, PhoneHub


def _run(hub: PhoneHub, cmd: str, args: dict | None = None, timeout: float | None = None) -> dict:
    try:
        return hub.call_sync(cmd, args, **({"timeout": timeout} if timeout else {}))
    except PhoneError as e:
        raise ToolError(str(e), e.code) from None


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
_NUMBER = re.compile(r"\+?[\d\s\-()]{3,25}")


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
        Tool("phone_list_apps", "List the apps installed on the user's paired Android phone", {}, a.list_apps,
             category="phone", routable=False),
    ):
        reg.register(t)
    return a

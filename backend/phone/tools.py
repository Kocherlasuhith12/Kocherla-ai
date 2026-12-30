"""Phone actions in the action engine: validated, audited, and verified by what the phone reports."""
from __future__ import annotations

from ..tools.registry import Tool, ToolError, ToolRegistry
from .hub import UNLOCK_TIMEOUT_S, PhoneError, PhoneHub


def _run(hub: PhoneHub, cmd: str, args: dict | None = None, timeout: float | None = None) -> dict:
    try:
        return hub.call_sync(cmd, args, **({"timeout": timeout} if timeout else {}))
    except PhoneError as e:
        raise ToolError(str(e), e.code) from None


class PhoneActions:
    def __init__(self, hub: PhoneHub) -> None:
        self.hub = hub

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
        # Android does not let one app see which app is in front, so the start is reported, not verified.
        return {"app": found["label"], "package": found["package"], "state": r.get("state", ""), "verified": False,
                "verification": "the phone started the app; Android does not let KOCHERLA see the screen to confirm"}

    def list_apps(self) -> dict:
        r = _run(self.hub, "list_apps")
        return {"apps": [a["label"] for a in self.hub.phone().apps], "count": len(r.get("apps") or [])}


def register_phone_actions(reg: ToolRegistry, hub: PhoneHub) -> PhoneActions:
    a = PhoneActions(hub)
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
        Tool("phone_list_apps", "List the apps installed on the user's paired Android phone", {}, a.list_apps,
             category="phone", routable=False),
    ):
        reg.register(t)
    return a

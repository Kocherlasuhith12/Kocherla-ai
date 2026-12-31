"""The security commands as actions: checked, confirmed and written to the history like every other one.

They work only by the fixed rules in intents.py (``routable=False``): the AI model never chooses them. A paired
device may look, stop automation and disconnect itself; everything that opens something up again needs
this computer.
"""
from __future__ import annotations

from ..tools.registry import Tool, ToolError, ToolRegistry
from .center import SecurityCenter, SecurityError
from .context import current_device

DAY_S = 86400


def _pc_only() -> None:
    if current_device.get() is not None:
        raise ToolError("That can only be done on your computer.", "sec_pc_only")


class SecurityActions:
    def __init__(self, center: SecurityCenter) -> None:
        self.c = center

    def _find(self, device: str) -> dict:
        try:
            return self.c.find_device(device)
        except SecurityError as e:
            raise ToolError(str(e), e.code) from None

    # -- looking --------------------------------------------------------------------------------------
    def devices(self) -> dict:
        devs = self.c.devices()
        keep = ("id", "name", "kind", "connected", "blocked", "last_seen")
        return {"connected": [{k: d[k] for k in keep} for d in devs if d["connected"]],
                "other": [{k: d[k] for k in keep} for d in devs if not d["connected"]]}

    def unknown(self) -> dict:
        kinds = ("unknown_device", "bad_pair_code", "wrong_address")
        found = [e for e in self.c.events(300) if e["kind"] in kinds and not e["data"].get("then_paired")]
        return {"attempts": [{"kind": e["kind"], "device": e["data"].get("device", ""), "count": e["count"],
                              "last_ts": e["last_ts"], "address": e["data"].get("address", "")} for e in found[:20]],
                "total": len(found), "since": self.c.store.get_setting("security_watch_since")}

    def activity(self) -> dict:
        now = self.c.clock()
        events = self.c.events(100, now - 7 * DAY_S)
        return {"events": [{k: e[k] for k in ("kind", "severity", "count", "last_ts", "data")} for e in events[:20]],
                "total": len(events), "level": self.c.level()}

    # -- changing ---------------------------------------------------------------------------------------
    def can_disconnect(self, args: dict) -> bool:
        """Ask first when it is clear which device is meant; otherwise the tool says what is unclear."""
        try:
            d = self.c.find_device(args.get("device", ""))
        except SecurityError:
            return False
        return not d["blocked"] and self._own_or_pc(d)

    @staticmethod
    def _own_or_pc(d: dict) -> bool:
        asking = current_device.get()
        return asking is None or asking["id"] == d["id"]

    def summary(self, args: dict, what: str) -> str:
        try:
            name = self.c.find_device(args.get("device", ""))["name"]
        except SecurityError:
            name = args.get("device") or "the device"
        return f"disconnect {name} and keep it out until you allow it again" if what == "disconnect" else \
            f"let {name} connect again"

    def disconnect(self, device: str = "") -> dict:
        d = self._find(device)
        if not self._own_or_pc(d):  # a device can lock itself out, not another one
            _pc_only()
        if d["blocked"]:
            raise ToolError(f"{d['name']} is already disconnected.", "sec_already_blocked")
        return self.c.disconnect(d["id"])

    def can_allow(self, args: dict) -> bool:
        try:
            return current_device.get() is None and self._blocked(args.get("device", "")) is not None
        except ToolError:
            return False

    def _blocked(self, device: str) -> dict:
        """The disconnected device that is meant; with no name, the only one."""
        if device:
            return self._find(device)
        out = [d for d in self.c.devices() if d["blocked"]]
        if not out:
            raise ToolError("No device is disconnected.", "sec_none_blocked")
        if len(out) > 1:
            raise ToolError("Which one? " + ", ".join(d["name"] for d in out), "sec_which_device")
        return out[0]

    def allow_summary(self, args: dict) -> str:
        try:
            return f"let {self._blocked(args.get('device', ''))['name']} connect again"
        except ToolError:
            return "let the device connect again"

    def allow(self, device: str = "") -> dict:
        _pc_only()
        d = self._blocked(device)
        if not d["blocked"]:
            raise ToolError(f"{d['name']} is not disconnected.", "sec_not_blocked")
        return self.c.allow(d["id"])

    def stop(self) -> dict:
        dev = current_device.get()
        return self.c.stop_all(dev["name"] if dev else "this computer")

    def resume(self) -> dict:
        _pc_only()
        return self.c.resume()


def register_security_actions(reg: ToolRegistry, center: SecurityCenter) -> SecurityActions:
    a = SecurityActions(center)
    device = {"device": {"type": "string", "maxLength": 60}}
    common = {"category": "security", "routable": False}
    for t in (
        Tool("security_devices", "The devices that are paired with KOCHERLA, and which are connected now", {},
             a.devices, audit_result=lambda r: f"{len(r['connected'])} connected, {len(r['other'])} other", **common),
        Tool("security_unknown", "Unknown devices that tried to connect to KOCHERLA", {}, a.unknown,
             audit_result=lambda r: f"{r['total']} found", **common),
        Tool("security_activity", "Recent security activity", {}, a.activity,
             audit_result=lambda r: f"{r['total']} in the last 7 days", **common),
        Tool("security_disconnect", "Disconnect a paired device and refuse it until it is allowed again", device,
             a.disconnect, risk="sensitive", verifies=True, confirm_if=a.can_disconnect,
             summarize=lambda args: a.summary(args, "disconnect"), **common),
        Tool("security_allow", "Let a disconnected device connect again (only on this computer)", device,
             a.allow, risk="sensitive", verifies=True, confirm_if=a.can_allow, summarize=a.allow_summary, **common),
        # never asks: stopping must be quick, and nothing is lost by it
        Tool("security_stop", "Emergency stop: halt all automation at once", {}, a.stop, verifies=True, **common),
        Tool("security_resume", "Turn automation back on (only on this computer)", {}, a.resume, risk="sensitive",
             verifies=True, confirm_if=lambda args: current_device.get() is None and center.stopped is not None,
             summarize=lambda args: "turn automation back on", **common),
    ):
        reg.register(t)
    return a

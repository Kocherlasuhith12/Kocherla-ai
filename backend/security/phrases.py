"""What KOCHERLA says about security, in English for now. Every sentence reports what the security centre has
recorded, and never more: "no unknown device has tried" is said with the time since when it has been watching."""
from __future__ import annotations

import datetime as dt

NAMES_MAX = 4  # devices or events named aloud; the Security page has all of them


def _join(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def when(ts: float, now: float | None = None) -> str:
    """"today at 5:10 PM", "yesterday at 9:05 AM", "on 28 December"."""
    t = dt.datetime.fromtimestamp(ts)
    today = (dt.datetime.fromtimestamp(now) if now else dt.datetime.now()).date()
    clock = t.strftime("%I:%M %p").lstrip("0")
    days = (today - t.date()).days
    if days == 0:
        return f"today at {clock}"
    if days == 1:
        return f"yesterday at {clock}"
    return f"on {t.day} {t.strftime('%B')}"


def _times(n: int) -> str:
    return "once" if n == 1 else "twice" if n == 2 else f"{n} times"


def _cap(s: str) -> str:
    """"an iPhone" -> "An iPhone". Names of devices, programs and sites stay as they are ("iPad", "zoom.exe")."""
    return "A" + s[1:] if s.startswith(("a ", "an ")) else s


def event_text(e: dict) -> str:
    """One event as a sentence, for the page and the voice. ``e``: kind, count, data."""
    d, n = e["data"], e["count"]
    dev = d.get("device") or "a device"
    many = "Several devices" if d.get("many") else ""
    again = f" {_times(n)}" if n > 1 else ""
    where = f" ({d['address']})" if d.get("address") else ""
    if e["kind"] == "unknown_device":
        if d.get("then_paired"):
            return f"{_cap(dev)}{where} tried to connect, and was then paired as {d['then_paired']}"
        return f"{many or _cap(dev)}{where} tried to connect{again} without being paired, and was refused"
    if e["kind"] == "bad_pair_code":
        return f"{many or _cap(dev)}{where} tried to pair with a wrong or old code{again}, and was refused"
    if e["kind"] == "wrong_address":
        return f"{many or _cap(dev)}{where} tried to reach KOCHERLA in a way a normal page does not{again}, and was refused"
    if e["kind"] == "removed_device":
        return f"{_cap(dev)}, which you removed, tried to connect{again}, and was refused"
    if e["kind"] == "blocked_device":
        return f"{_cap(dev)}, which you disconnected, tried to connect{again}, and was refused"
    if e["kind"] == "device_overreach":
        return f"{_cap(dev)} asked for something it is not allowed to do{again}, and was refused"
    if e["kind"] == "web_page":
        return f"{_cap(d.get('site') or 'a web page')} tried to use KOCHERLA from your browser{again}, and was refused"
    if e["kind"] == "local_program":
        app = d.get("app") or "a program on this computer"
        return f"{_cap(app)} tried to use KOCHERLA without its key{again}, and was refused"
    if e["kind"] == "action_burst":
        return f"{d.get('n')} actions ran within a minute, asked for by {_source(d)}"
    if e["kind"] == "many_refused":
        return f"{d.get('n')} actions were refused within a few minutes, asked for by {_source(d)}"
    if e["kind"] == "sensor_use":
        return f"{_cap(d.get('app') or 'a program')} used the {d.get('sensor')} for the first time"
    if e["kind"] == "device_paired":
        return f"{dev} was paired"
    if e["kind"] == "device_disconnected":
        return f"You disconnected {dev}"
    if e["kind"] == "device_expired":
        return f"{dev} was removed, because it was not used for {d.get('days')} days"
    if e["kind"] == "emergency_stop":
        return f"Automation was stopped from {d.get('by') or 'this computer'}"
    if e["kind"] == "resumed":
        return "Automation was turned back on"
    if e["kind"] == "key_renewed":
        return "KOCHERLA's local key was replaced"
    if e["kind"] == "key_removed":
        return f"{d.get('name')} was removed"
    return e["kind"].replace("_", " ").capitalize()


def _source(d: dict) -> str:
    return d.get("device") or {"voice": "voice or typing", "ui": "the app", "openwebui": "Open WebUI",
                               "routine": "a routine", "media_key": "the keyboard"}.get(d.get("origin", ""), "a program")


def security_phrase(tool: str, res: dict) -> str:
    r = res.get("result") or {}
    if res.get("status") == "error":
        return res.get("error") or "Sorry, that didn't work."
    if tool == "security_devices":
        on, other = r["connected"], r["other"]
        blocked = [d["name"] for d in other if d["blocked"]]
        off = [d["name"] for d in other if not d["blocked"]]
        parts = []
        if on:
            n = len(on)
            parts.append(f"{n} device{'s are' if n > 1 else ' is'} connected: {_join([d['name'] for d in on[:NAMES_MAX]])}.")
        else:
            parts.append("No other device is connected right now.")
        if off:
            parts.append(f"Paired but not connected: {_join(off[:NAMES_MAX])}.")
        if blocked:
            parts.append(f"Kept out by you: {_join(blocked[:NAMES_MAX])}.")
        return " ".join(parts)
    if tool == "security_unknown":
        if not r["attempts"]:
            since = f" since I started watching {when(r['since'])}" if r.get("since") else ""
            return f"No. No unknown device has tried to connect to me{since}."
        first = r["attempts"][0]
        what = "tried a wrong pairing code" if first["kind"] == "bad_pair_code" else "tried to connect"
        text = (f"Yes. {_cap(first['device'] or 'a device')} {what} {_times(first['count'])}, last {when(first['last_ts'])}. "
                "I refused it.")
        if r["total"] > 1:
            more = r["total"] - 1
            text += f" There {'was' if more == 1 else 'were'} {more} more. The Security page lists them."
        return text
    if tool == "security_activity":
        if not r["events"]:
            return "Nothing to report from the last seven days." + (
                " Automation is stopped." if r.get("level") == "stopped" else "")
        lines = [f"{event_text(e)}, {when(e['last_ts'])}." for e in r["events"][:3]]
        rest = r["total"] - len(lines)
        return " ".join(lines) + (f" And {rest} more on the Security page." if rest > 0 else "")
    if tool == "security_disconnect":
        if res.get("status") != "ok":
            return "I tried, but I couldn't confirm that it is disconnected. Check the Security page."
        return f"Disconnected {r['device']}. It stays out until you say: allow {r['device']} again."
    if tool == "security_allow":
        return f"{r['device']} may connect again." + (" It comes back within a minute." if r.get("kind") == "android_app" else "")
    if tool == "security_stop":
        if r.get("already"):
            return "Automation is already stopped. Say “resume automations” when you want it back."
        halted = [h for h in r.get("halted", []) if not h.startswith("failed")]
        failed = len(r.get("halted", [])) > len(halted)
        return ("Everything is stopped." + (f" I stopped {_join(halted)}." if halted else "")
                + (" One part did not answer; check the Security page." if failed else "")
                + " Say “resume automations” when you want it back.")
    if tool == "security_resume":
        return "Automation is on again." if r.get("was_stopped") else "Automation was not stopped."
    return "Done."

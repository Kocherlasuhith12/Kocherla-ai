"""The security centre: permissions, the emergency stop, devices, events, and how saved keys are kept."""
from __future__ import annotations

import json
import os
import sqlite3

import pytest

from backend.lan.guard import check, needed_permission
from backend.security import center as sc
from backend.security import secretbox, sensors
from backend.security.center import SecurityCenter, SecurityError, clean_host, device_label
from backend.security.context import current_device
from backend.security.phrases import event_text
from backend.security.tools import register_security_actions
from backend.memory.store import Store
from backend.tools.registry import Tool, ToolError, ToolRegistry

NOW = 1_800_000_000.0
windows = pytest.mark.skipif(os.name != "nt", reason="Windows data protection")
FAKE_KEY = "AIza" + "x" * 35  # the shape of a Google key, not a real one


class Clock:
    def __init__(self):
        self.t = NOW

    def __call__(self):
        return self.t


@pytest.fixture
def kit(tmp_path):
    """A registry with one harmless tool per kind of action, watched by a security centre."""
    from backend.actions import desktop

    store, clock = Store(tmp_path / "t.db"), Clock()
    reg = ToolRegistry(store)
    c = reg.security = SecurityCenter(store, clock)
    store.on_audit = c.on_audit
    register_security_actions(reg, c)
    ran = []
    for name, category, confirm in (("t_app", "apps", False), ("t_file", "files", True), ("t_note", "productivity", False),
                                    ("t_info", "info", False), ("media_control", "media", False), ("lock_pc", "desktop", False)):
        reg.register(Tool(name, name, {"action": {"type": "string"}}, lambda name=name, **a: ran.append((name, a)) or {},
                          category=category, confirm=confirm))
    c.ran, c.reg, c.now = ran, reg, clock
    yield c
    desktop.HALT.clear()


@pytest.fixture
def as_device():
    """Run the rest of the test as if a paired device asked."""
    tokens = []

    def use(dev):
        tokens.append(current_device.set(dev))
        return dev

    yield use
    for t in reversed(tokens):
        current_device.reset(t)


def pair(c, name="iPad", kind="browser"):
    dev, token = c.pairing.redeem(c.pairing.new_code()["code"], name, kind)
    c.paired(dev, "10.0.0.5")
    return dev, token


def kinds(c):
    return [e["kind"] for e in c.events()]


# -- permissions -------------------------------------------------------------------------------------
def test_everything_is_allowed_as_before_until_the_owner_changes_it(kit):
    assert set(kit.modes().values()) == {"allow"} and kit.stopped is None
    assert kit.reg.request("t_app")["status"] == "ok"
    assert kit.reg.request("t_file")["status"] == "needs_confirmation"  # its own rule, whatever the settings say


def test_ask_first_asks_by_voice_but_not_for_a_click_in_the_app(kit):
    kit.set_modes({"apps": "ask"})
    r = kit.reg.request("t_app", origin="voice")
    assert r["status"] == "needs_confirmation" and kit.ran == []
    assert kit.reg.confirm(r["action_id"], True)["status"] == "ok" and len(kit.ran) == 1
    assert kit.reg.request("t_app", origin="ui")["status"] == "ok"
    # "allow" never removes a question that the action itself asks
    kit.set_modes({"files": "allow"})
    assert kit.reg.request("t_file", origin="ui")["status"] == "needs_confirmation"


def test_a_click_on_a_paired_device_does_ask(kit, as_device):
    kit.set_modes({"apps": "ask"})
    as_device(pair(kit)[0])
    assert kit.reg.request("t_app", origin="ui")["status"] == "needs_confirmation"


def test_blocked_kinds_of_action_never_run_and_are_written_down(kit):
    kit.set_modes({"apps": "block"})
    r = kit.reg.request("t_app", origin="voice")
    assert r["status"] == "error" and r["code"] == "permission_blocked" and kit.ran == []
    row = kit.store.audit_entries(1)[0]
    assert (row["tool"], row["status"]) == ("t_app", "blocked")
    assert kit.reg.run_step("t_app", {}, "routine:x", True)["code"] == "permission_blocked"
    assert kit.reg.request("t_info")["status"] == "ok"


def test_a_permission_taken_away_while_the_question_is_open_counts(kit):
    r = kit.reg.request("t_file", origin="voice")
    kit.set_modes({"files": "block"})
    assert kit.reg.confirm(r["action_id"], True)["code"] == "permission_blocked" and kit.ran == []


def test_unknown_permissions_and_policies_are_refused(kit):
    for bad in ({"apps": "maybe"}, {"shell": "allow"}, {"security": "block"}):
        with pytest.raises(ValueError):
            kit.set_modes(bad)
    for bad in ({"x": True}, {"speak_alerts": 1}, {"remove_unused_days": 7}, {"remove_unused_days": True}):
        with pytest.raises(ValueError):
            kit.set_policies(bad)
    assert kit.set_policies({"remove_unused_days": 30, "speak_alerts": True})["remove_unused_days"] == 30


# -- emergency stop -----------------------------------------------------------------------------------
def test_the_stop_halts_everything_and_holds_until_resumed(kit):
    waiting = kit.reg.request("t_file", origin="voice")
    kit.halts += [lambda: f"{kit.reg.cancel_pending()} waiting action", lambda: None]
    r = kit.reg.request("security_stop", origin="voice")
    assert r["status"] == "ok" and r["result"]["halted"] == ["1 waiting action"]
    assert kit.level() == "stopped" and kit.stopped["by"] == "this computer"
    with pytest.raises(ToolError):  # the question is gone
        kit.reg.confirm(waiting["action_id"], True)
    assert any(a["status"] == "cancelled" for a in kit.store.audit_entries(5))
    assert kit.reg.request("t_app")["code"] == "automation_stopped"
    assert kit.reg.request("media_control", {"action": "next"})["code"] == "automation_stopped"
    # what only makes things quieter or safer still works, and so do notes and sums
    for tool, args in (("media_control", {"action": "pause"}), ("lock_pc", {}), ("t_note", {}), ("t_info", {})):
        assert kit.reg.request(tool, args)["status"] == "ok", tool
    # a restart does not lift it
    assert SecurityCenter(kit.store, kit.clock).stopped is not None
    assert kit.reg.request("security_stop")["result"]["already"] is True
    ask = kit.reg.request("security_resume", origin="voice")
    assert ask["status"] == "needs_confirmation" and kit.stopped
    assert kit.reg.confirm(ask["action_id"], True)["status"] == "ok" and kit.stopped is None
    assert kit.reg.request("t_app")["status"] == "ok"
    assert kinds(kit) == ["resumed", "emergency_stop"]


def test_one_part_that_fails_does_not_keep_the_rest_running(kit):
    def broken():
        raise RuntimeError("no")

    kit.halts += [broken, lambda: "the music"]
    r = kit.reg.request("security_stop")
    assert r["result"]["halted"] == ["failed: RuntimeError", "the music"]
    from backend.security.phrases import security_phrase

    said = security_phrase("security_stop", r)
    assert "I stopped the music" in said and "did not answer" in said


def test_the_stop_ends_a_routine_and_typing(kit, monkeypatch):
    from backend.actions import desktop

    assert not desktop.HALT.is_set()
    kit.halts.append(lambda: desktop.HALT.set())
    kit.stop_all()
    assert desktop.HALT.is_set()
    kit.resume()
    assert not desktop.HALT.is_set()


def test_a_paired_device_can_stop_but_not_resume(kit, as_device):
    dev, _ = pair(kit)
    as_device(dev)
    assert kit.reg.request("security_stop")["status"] == "ok" and kit.stopped["by"] == "iPad"
    r = kit.reg.request("security_resume")
    assert r["status"] == "error" and r["code"] == "sec_pc_only" and kit.stopped


# -- devices ---------------------------------------------------------------------------------------------
def test_new_devices_may_not_change_settings_and_earlier_ones_keep_everything(kit):
    dev, _ = pair(kit)
    assert dev["permissions"] == {"voice": True, "actions": True, "data": True, "settings": False}
    old = [{"id": "old1", "name": "Old", "hash": "0" * 64, "paired_at": 1.0, "last_seen": 1.0}]
    kit.store.set_setting("lan_devices", old)
    assert kit.pairing.devices()[0]["permissions"] == dict.fromkeys(("voice", "actions", "data", "settings"), True)
    assert kit.pairing.devices()[0]["blocked"] is False


def test_disconnecting_keeps_the_device_paired_but_out(kit):
    dev, token = pair(kit)
    ask = kit.reg.request("security_disconnect", {"device": "ipad"}, "voice")
    assert ask["status"] == "needs_confirmation" and "iPad" in ask["summary"]
    assert kit.reg.confirm(ask["action_id"], True)["status"] == "ok"
    assert kit.pairing.check(token)["blocked"] is True
    host = {"host": "10.0.0.2:8766", "cookie": f"kocherla_device={token}"}
    assert check(host, "/", {"10.0.0.2"}, 8766, kit.pairing)[0] == "disconnected on the PC"
    ask = kit.reg.request("security_allow", {}, "voice")  # only one is out: no name needed
    assert ask["summary"] == "let iPad connect again"
    assert kit.reg.confirm(ask["action_id"], True)["status"] == "ok"
    assert check(host, "/", {"10.0.0.2"}, 8766, kit.pairing)[0] is None
    assert [h["event"] for h in kit.history()] == ["allowed", "disconnected", "paired"]


def test_a_device_can_only_disconnect_itself(kit, as_device):
    ipad, _ = pair(kit, "iPad")
    pair(kit, "Phone", "android_app")
    as_device(ipad)
    assert kit.find_device("")["name"] == "iPad"  # "disconnect this device", said on the iPad
    r = kit.reg.request("security_disconnect", {"device": "phone"}, "voice")
    assert r["code"] == "sec_pc_only" and not any(d["blocked"] for d in kit.pairing.devices())
    assert kit.reg.request("security_allow", {"device": "phone"}, "voice")["code"] == "sec_pc_only"


def test_which_device_is_meant(kit):
    with pytest.raises(SecurityError) as e:
        kit.find_device("")
    assert e.value.code == "sec_none_connected"
    ipad, _ = pair(kit, "Suhith's iPad")
    phone, _ = pair(kit, "Samsung SM-A515F", "android_app")
    assert kit.find_device("ipad")["id"] == ipad["id"] and kit.find_device("phone")["id"] == phone["id"]
    s = kit.open_session("/ws/voice", ipad, "10.0.0.5")
    assert kit.find_device("")["id"] == ipad["id"]
    kit.open_session("/ws/phone", phone, "10.0.0.6")
    with pytest.raises(SecurityError, match="Which one"):
        kit.find_device("")
    kit.close_session(s)
    kit.now.t += 1000
    assert [d["name"] for d in kit.devices() if d["connected"]] == ["Samsung SM-A515F"]
    with pytest.raises(SecurityError) as e:
        kit.find_device("fridge")
    assert e.value.code == "sec_no_such_device"


def test_devices_without_the_permission_cannot_act_or_see_notes(kit, as_device):
    dev, _ = pair(kit)
    dev = kit.set_device_permissions(dev["id"], {"actions": False, "data": False})
    as_device(dev)
    assert kit.reg.request("t_app")["code"] == "device_not_allowed"
    assert kit.reg.request("t_note")["code"] == "device_not_allowed"
    assert kit.reg.request("t_info")["status"] == "ok"
    row = kit.store.audit_entries(5)[1]
    assert row["status"] == "blocked" and row["device"] == "iPad"  # the history says which device it was


def test_devices_not_used_for_long_are_removed_only_when_that_is_on(kit):
    pair(kit)
    kit.now.t += 100 * 86400
    kit.housekeeping()
    assert len(kit.pairing.devices()) == 1
    kit.set_policies({"remove_unused_days": 90})
    kit.housekeeping()
    assert kit.pairing.devices() == [] and kinds(kit)[0] == "device_expired"
    assert kit.history()[0]["event"] == "expired"


def test_earlier_pairings_come_from_the_action_history(tmp_path):
    store = Store(tmp_path / "t.db")
    store.audit("lan_device_paired", {"device": "Old phone", "kind": "android_app"}, "ok", "paired", True, "network")
    store.audit("lan_device_removed", {"device": "Old phone"}, "ok", "removed", True, "settings")
    c = SecurityCenter(store)
    assert [(h["name"], h["event"]) for h in c.history()] == [("Old phone", "removed"), ("Old phone", "paired")]
    assert len(SecurityCenter(store).history()) == 2  # once, not at every start


# -- what a paired browser may ask for --------------------------------------------------------------------
def test_every_route_that_changes_something_needs_a_permission(app_client):
    """A new endpoint is never open to paired devices by accident."""
    app = app_client.app.app
    free = {"/api/tools/request", "/api/tools/confirm", "/api/language/detect", "/api/routines/{rid}/run"}
    seen = {}

    def walk(routes):
        for r in routes:
            if hasattr(r, "methods") and str(getattr(r, "path", "")).startswith("/api/"):
                for m in r.methods - {"GET", "HEAD", "OPTIONS"}:
                    seen[(m, r.path)] = needed_permission(r.path, m)
            for sub in getattr(r, "routes", None) or getattr(getattr(r, "original_router", None), "routes", None) or []:
                walk([sub])

    walk(app.routes)
    if not seen:
        for path, ops in app.openapi()["paths"].items():
            for m in ops:
                if m not in ("get", "head", "options") and path.startswith("/api/"):
                    seen[(m.upper(), path)] = needed_permission(path, m.upper())
    assert len(seen) > 40
    opened = {p for (_, p), need in seen.items() if need is None}
    assert opened <= free, opened - free
    assert needed_permission("/api/tools/settings", "PUT") == "settings"
    assert needed_permission("/api/something/new", "POST") == "settings"
    assert needed_permission("/api/notes", "GET") == "data" and needed_permission("/api/status", "GET") is None
    assert needed_permission("/ws/voice", "GET") == "voice"


# -- events ------------------------------------------------------------------------------------------------
def refused(c, address="10.0.0.9", ua="Mozilla/5.0 (iPhone)", path="/", token=None, reason="not paired", dev=None, method="GET"):
    c.network_refused(reason, dev, address, ua, path, method, token)


def test_tries_from_one_place_are_one_event_that_counts(kit):
    alerts = []
    kit.on_alert = alerts.append
    for i in range(5):
        kit.now.t += 60
        refused(kit)
    refused(kit, path="/favicon.ico")
    refused(kit, address="10.0.0.10")
    es = kit.events()
    assert [(e["kind"], e["count"]) for e in es] == [("unknown_device", 1), ("unknown_device", 5)] and len(alerts) == 2
    assert kit.level() == "attention" and event_text(es[1]) == (
        "An iPhone (10.0.0.9) tried to connect 5 times without being paired, and was refused")
    assert kit.mark_seen() == 2 and kit.level() == "ok"
    refused(kit)  # still the same visit: counted, and not shown as new again
    assert kit.level() == "ok" and len(alerts) == 2
    kit.now.t += sc.GROUP_S + 1
    refused(kit)
    assert kit.level() == "attention" and len(alerts) == 3


def test_a_flood_of_addresses_cannot_fill_the_list(kit):
    for i in range(300):
        refused(kit, address=f"10.0.{i // 250}.{i % 250}")
    es = kit.events(1000)
    assert len(es) == sc.MAX_GROUPS + 1 and sum(e["count"] for e in es) == 300
    assert "Several devices" in event_text(next(e for e in es if e["data"].get("many")))


def test_the_owner_setting_up_a_new_device_is_no_alarm(kit):
    refused(kit, address="10.0.0.5")  # opened the address before scanning the code
    assert kit.level() == "attention"
    pair(kit)
    assert kit.level() == "ok"
    r = kit.reg.request("security_unknown")["result"]
    assert r["attempts"] == [] and r["total"] == 0


def test_known_devices_are_told_apart_from_unknown_ones(kit):
    dev, token = pair(kit)
    blocked = kit.pairing.set_blocked(dev["id"], True)
    refused(kit, reason="disconnected on the PC", dev=blocked, token=token)
    kit.remove(dev["id"])
    refused(kit, token=token)
    refused(kit, reason="origin not allowed")
    kit.bad_pairing_code("10.0.0.9", "curl/8")
    assert kinds(kit)[:4] == ["bad_pair_code", "wrong_address", "removed_device", "blocked_device"]
    assert event_text(kit.events()[2]) == "iPad, which you removed, tried to connect, and was refused"


def test_the_browser_name_and_web_address_are_never_kept_as_sent(kit):
    refused(kit, ua="<script>alert(1)</script> Android")
    kit.local_refused("origin not allowed", "https://evil.example:444", 0)
    kit.local_refused("origin not allowed", "javascript:<b>", 0)
    text = json.dumps([e["data"] for e in kit.events()])
    assert "script" not in text and "<b>" not in text and "evil.example" in text
    assert device_label("Mozilla/5.0 (Linux; Android 14)") == "an Android device" and device_label("??") == "an unknown device"
    assert clean_host("https://a.example") == "a.example" and clean_host("null") == ""


def test_a_program_without_the_key_is_named(kit, monkeypatch):
    asked = []
    monkeypatch.setattr(sensors, "program_on_port", lambda port: asked.append(port) or "strange.exe")
    for _ in range(4):
        kit.local_refused("missing or invalid token", "", 5555)
    e = kit.events()[0]
    assert (e["kind"], e["count"]) == ("local_program", 4) and asked == [5555]  # looked up once, not for every try
    assert event_text(e).startswith("strange.exe tried to use KOCHERLA without its key 4 times")


def test_bursts_of_actions_and_of_refusals_are_unusual(kit):
    for _ in range(sc.BURST_N - 1):
        kit.reg.request("t_app", origin="openwebui")
    assert kinds(kit) == []
    kit.reg.request("t_app", origin="openwebui")
    assert kinds(kit) == ["action_burst"] and "Open WebUI" in event_text(kit.events()[0])
    kit.set_modes({"apps": "block"})
    for _ in range(sc.REFUSED_N):
        kit.reg.request("t_app", origin="voice")
    assert "many_refused" in kinds(kit)


def test_camera_and_microphone_are_only_watched_when_that_is_on(kit, monkeypatch):
    using = [{"sensor": "camera", "app": "zoom.exe", "now": False, "last": 1.0}]
    monkeypatch.setattr(sensors, "uses", lambda: list(using))
    using.append({"sensor": "microphone", "app": "chrome.exe", "now": True, "last": 1.0})
    kit.housekeeping()
    assert kinds(kit) == []
    kit.set_policies({"watch_sensors": True})  # what used them before is not news
    kit.housekeeping()
    assert kinds(kit) == []
    using.append({"sensor": "camera", "app": "odd.exe", "now": True, "last": 2.0})
    kit.housekeeping()
    kit.housekeeping()
    assert [event_text(e) for e in kit.events()] == ["odd.exe used the camera for the first time"]


def test_program_names_come_from_windows_own_list():
    assert sensors.app_name("C:#Program Files#Zoom#zoom.exe") == "zoom.exe"
    assert sensors.app_name("Microsoft.WindowsCamera_8wekyb3d8bbwe") == "WindowsCamera"


def test_erasing_all_data_erases_the_security_history_too(kit):
    pair(kit)
    refused(kit)
    data = kit.store.export_all()
    assert data["security_events"] and data["device_history"] and "lan_devices" not in json.dumps(data)
    kit.store.erase_all()
    kit.forget_events()
    assert kit.events() == []


# -- saved keys and tokens ------------------------------------------------------------------------------------
@windows
def test_keys_are_encrypted_in_the_database_file(tmp_path):
    db = tmp_path / "t.db"
    s = Store(db)
    s.set_setting("youtube_api_key", FAKE_KEY)
    s.set_setting("spotify_tokens", {"refresh_token": "refresh-me-please"})
    assert s.get_setting("youtube_api_key") == FAKE_KEY and s.secret_state("youtube_api_key") == "encrypted"
    assert s.get_setting("spotify_tokens") == {"refresh_token": "refresh-me-please"}
    assert s.secret_state("brave_api_key") == "none"
    s.set_setting("youtube_api_key", "")
    assert s.secret_state("youtube_api_key") == "none"
    s.set_setting("youtube_api_key", FAKE_KEY)
    raw = b"".join(p.read_bytes() for p in tmp_path.glob("t.db*"))
    assert FAKE_KEY.encode() not in raw and b"refresh-me-please" not in raw


@windows
def test_keys_saved_as_plain_text_by_an_earlier_version_are_encrypted_at_the_start(tmp_path):
    db = tmp_path / "t.db"
    s = Store(db)
    s._write_setting("youtube_api_key", FAKE_KEY)
    s._write_setting("spotify_tokens", {"refresh_token": "refresh-me-please"})
    s.set_setting("wake_word", "kept as it was")
    s.db.close()
    s = Store(db)
    assert s.get_setting("youtube_api_key") == FAKE_KEY and s.get_setting("wake_word") == "kept as it was"
    assert s.get_setting("spotify_tokens") == {"refresh_token": "refresh-me-please"}
    s.db.close()
    raw = b"".join(p.read_bytes() for p in tmp_path.glob("t.db*"))
    assert FAKE_KEY.encode() not in raw and b"refresh-me-please" not in raw


@windows
def test_old_copies_of_a_key_are_cleared_from_the_database_file(tmp_path):
    """Earlier versions did not overwrite what they replaced, so a key could stay behind in free space of the file."""
    db = tmp_path / "t.db"
    Store(db).db.close()
    con = sqlite3.connect(db)
    con.execute("PRAGMA secure_delete=OFF")
    old = "BSAold" + "y" * 9000  # long enough to have pages of its own, which are free after the change
    for value in (old, FAKE_KEY):
        con.execute("INSERT OR REPLACE INTO settings(key,value) VALUES('brave_api_key',?)", (json.dumps(value),))
        con.commit()
    con.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
    con.close()
    assert b"y" * 3000 in db.read_bytes()  # the old copy is there
    s = Store(db)
    assert s.get_setting("brave_api_key") == FAKE_KEY
    s.db.close()
    raw = b"".join(p.read_bytes() for p in tmp_path.glob("t.db*"))
    assert b"y" * 100 not in raw and FAKE_KEY.encode() not in raw


@windows
def test_a_key_from_another_windows_account_reads_as_not_set(tmp_path):
    db = tmp_path / "t.db"
    s = Store(db)
    s.set_setting("brave_api_key", "secret")
    s.db.close()
    con = sqlite3.connect(db)
    con.execute("UPDATE settings SET value=? WHERE key='brave_api_key'", (json.dumps({"dpapi": "AAAA"}),))
    con.commit()
    con.close()
    s = Store(db)
    assert s.get_setting("brave_api_key", "") == "" and s.secret_state("brave_api_key") == "unreadable"


def test_keys_never_reach_the_action_history(tmp_path):
    s = Store(tmp_path / "t.db")
    s.audit("x", {"api_key": "abc", "key": "Enter", "text": f"use {FAKE_KEY} please", "n": [{"password": "p"}]}, "ok",
            f"sent Bearer {'t' * 30}", True, "ui")
    row = s.audit_entries(1)[0]
    args = json.loads(row["args"])
    assert args == {"api_key": "[hidden]", "key": "Enter", "text": "use [hidden] please", "n": [{"password": "[hidden]"}]}
    assert row["result"] == "sent [hidden]" and secretbox.redact("just words") == "just words"

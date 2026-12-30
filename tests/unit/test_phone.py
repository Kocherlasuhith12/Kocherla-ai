"""KOCHERLA Companion (Android phone control): validation, voice commands, replies, and the live
connection over the real HTTPS/WSS listener on 127.0.0.1 with a simulated phone (no real device)."""
from __future__ import annotations

import json
import socket
import ssl
import threading
import time

import pytest

from backend.phone.hub import PhoneError, check_command, clean_apps, clean_info
from backend.phone.intents import phone_intent
from backend.phone.phrases import phone_phrase
from backend.voice.intents import parse_intent
from test_lan import FAKE_IP, lan  # noqa: F401  (the live-listener fixture)

FP = "0" * 64


# -- validation ------------------------------------------------------------------------------

def test_only_listed_commands_and_arguments_are_sent():
    assert check_command("wake", {}) == {}
    assert check_command("open_app", {"package": "com.instagram.android"}) == {"package": "com.instagram.android"}
    for cmd, args in [("shell", {}), ("wake", {"x": 1}), ("open_app", {}), ("open_app", {"package": "rm -rf /"}),
                      ("open_app", {"package": "com.x; reboot"}), ("open_app", {"package": 5})]:
        with pytest.raises(PhoneError):
            check_command(cmd, args)


def test_what_the_phone_reports_is_trimmed_to_known_fields():
    info = clean_info({"battery": 87, "charging": True, "model": "SM-A515F\x00" + "x" * 500, "evil": "run me",
                       "screen_on": "yes", "sdk": True, "can_side_lock": True})
    assert info["battery"] == 87 and info["charging"] is True and info["can_side_lock"] is True
    assert "evil" not in info and "screen_on" not in info and "sdk" not in info
    assert "\x00" not in info["model"] and len(info["model"]) <= 60
    apps = clean_apps([{"label": "Instagram", "package": "com.instagram.android"},
                       {"label": "Bad", "package": "not a package"}, {"label": "", "package": "com.a.b"},
                       {"label": "Insta again", "package": "com.instagram.android"}, "junk"])
    assert apps == [{"label": "Instagram", "package": "com.instagram.android"}]


# -- voice commands --------------------------------------------------------------------------

@pytest.mark.parametrize("text,tool,args", [
    ("unlock my phone", "phone_unlock", {}),
    ("Hey Kocherla, unlock my mobile", "phone_unlock", {}),
    ("phone unlock cheyyi", "phone_unlock", {}),
    ("ఫోన్ అన్‌లాక్ చేయి", "phone_unlock", {}),
    ("फ़ोन अनलॉक करो", "phone_unlock", {}),
    ("lock my phone", "phone_lock", {}),
    ("mobile lock karo", "phone_lock", {}),
    ("wake up my phone", "phone_wake", {}),
    ("turn on my phone screen", "phone_wake", {}),
    ("what's my phone battery", "phone_status", {}),
    ("phone battery entha", "phone_status", {}),
    ("फ़ोन की बैटरी कितनी है", "phone_status", {}),
    ("open instagram on my phone", "phone_open_app", {"app": "instagram"}),
    ("open whats app on my phone", "phone_open_app", {"app": "whatsapp"}),
    ("on my phone, open Google Maps", "phone_open_app", {"app": "Google Maps"}),
    ("phone lo youtube open cheyyi", "phone_open_app", {"app": "youtube"}),
    ("ఫోన్‌లో ఇన్‌స్టాగ్రామ్ ఓపెన్ చేయి", "phone_open_app", {"app": "instagram"}),
    ("फ़ोन पर इंस्टाग्राम खोलो", "phone_open_app", {"app": "instagram"}),
])
def test_phone_commands(text, tool, args):
    it = parse_intent(text)
    assert it is not None and (it.tool, it.args) == (tool, args), it


@pytest.mark.parametrize("text", ["my phone fell yesterday", "how do I unlock my phone", "open my phone",
                                  "I lost my mobile", "phone lo emundi"])
def test_talk_about_phones_stays_conversation(text):
    assert phone_intent(text) is None


def test_pc_commands_are_unchanged():
    assert parse_intent("lock my screen").tool == "lock_pc"
    assert parse_intent("lock the computer").tool == "lock_pc"


# -- replies ---------------------------------------------------------------------------------

def test_replies_never_claim_more_than_the_phone_said():
    ok = {"status": "ok", "result": {"state": "unlocked"}}
    assert phone_phrase("phone_unlock", ok, "en") == "Your phone is unlocked."
    pin = {"status": "unverified", "result": {"state": "needs_you"}}
    assert "PIN" in phone_phrase("phone_unlock", pin, "en")
    assert "PIN" in phone_phrase("phone_unlock", pin, "te") and "PIN" in phone_phrase("phone_unlock", pin, "hi")
    assert "did not say" in phone_phrase("phone_unlock", {"status": "unverified", "result": {"state": "?"}}, "en")
    off = {"status": "error", "code": "phone_offline", "error": "x"}
    assert "not connected" in phone_phrase("phone_wake", off, "en")
    assert phone_phrase("phone_status", {"status": "ok", "result": {"battery": 40, "charging": True}}, "te") \
        .startswith("మీ ఫోన్ బ్యాటరీ నలభై శాతం")
    # the side-key lock keeps Extend Unlock working; the admin lock means the PIN next time, and KOCHERLA says so
    side = {"status": "ok", "result": {"locked": True, "method": "side_key"}}
    assert phone_phrase("phone_lock", side, "en") == "Your phone is locked."
    admin = {"status": "ok", "result": {"locked": True, "method": "admin"}}
    for lang in ("en", "te", "hi"):
        assert "PIN" in phone_phrase("phone_lock", admin, lang)
    assert "did not lock" in phone_phrase("phone_lock", {"status": "unverified", "result": {"locked": False}}, "en")
    nf = {"status": "error", "code": "phone_app_not_found", "args": {"app": "Snapchat"}}
    assert "Snapchat" in phone_phrase("phone_open_app", nf, "en")


def test_actions_report_offline_without_a_phone(app_client):
    r = app_client.post("/api/phone/command", json={"tool": "phone_wake", "args": {}}).json()
    assert r["status"] == "error" and r["code"] == "phone_offline"
    assert app_client.post("/api/phone/command", json={"tool": "media_play", "args": {}}).status_code == 422


# -- the live connection ---------------------------------------------------------------------

class FakePhone:
    """A simulated Companion app: answers commands like the real one (apps/android/.../Commands.kt)."""

    def __init__(self, server, key: str, locked=True, trusted=True) -> None:
        from websockets.sync.client import connect

        sock = socket.create_connection(("127.0.0.1", server.port))
        ctx = ssl.create_default_context(cafile=str(server.cert_dir / "ca.pem"))
        self.ws = connect(f"wss://{FAKE_IP}:{server.port}/ws/phone", sock=sock, ssl=ctx,
                          additional_headers={"Cookie": f"kocherla_device={key}"}, open_timeout=10).__enter__()
        self.locked, self.trusted, self.screen = locked, trusted, False
        self.seen: list[dict] = []
        self.closed_code = None
        self.ws.send(json.dumps({"type": "hello", "app_version": "0.1.0", "info": self.info()}))
        self.ws.send(json.dumps({"type": "apps", "apps": [{"label": "Instagram", "package": "com.instagram.android"},
                                                          {"label": "WhatsApp", "package": "com.whatsapp"}]}))
        self.t = threading.Thread(target=self.loop, daemon=True)
        self.t.start()

    def info(self):
        return {"battery": 64, "charging": False, "network": "wifi", "screen_on": self.screen,
                "locked": self.locked, "model": "SM-A515F", "android": "13", "can_lock": True, "can_side_lock": True, "can_wake": True}

    def loop(self):
        from websockets.exceptions import ConnectionClosed

        try:
            while True:
                m = json.loads(self.ws.recv(30))
                self.seen.append(m)
                cmd = m["cmd"]
                if cmd == "wake":
                    self.screen = True
                    res = {"screen_on": True}
                elif cmd == "unlock":
                    self.screen = True
                    state = "already_unlocked" if not self.locked else ("unlocked" if self.trusted else "needs_you")
                    self.locked = self.locked and not self.trusted
                    res = {"state": state}
                elif cmd == "lock":
                    self.locked, self.screen = True, False
                    res = {"locked": True, "method": "side_key"}
                elif cmd == "open_app":
                    res = {"state": "started"}
                else:
                    res = {}
                self.ws.send(json.dumps({"type": "result", "id": m["id"], "ok": True, "result": {**res, "info": self.info()}}))
        except ConnectionClosed as e:
            self.closed_code = e.rcvd.code if e.rcvd else None


def _pair_app(pc, net):
    url = pc.post("/api/lan/pair?kind=app").json()["url"]
    assert url.startswith(f"kocherla://pair?h={FAKE_IP}&p=") and "&f=" in url
    q = dict(kv.split("=", 1) for kv in url.split("?", 1)[1].split("&"))
    assert len(q["f"]) == 64
    r = net.post("/lan/pair-app", json={"code": q["c"], "name": "Samsung SM-A515F"})
    assert r.status_code == 200, r.text
    return r.json()


def _wait(cond, s=5.0):
    end = time.time() + s
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.05)
    return cond()


def test_live_phone_pairs_connects_and_runs_commands(lan):  # noqa: F811
    pc, server, net = lan
    assert net.post("/lan/pair-app", json={"code": "wrong-code-123"}).status_code == 403
    got = _pair_app(pc, net)
    assert len(got["key"]) > 30 and got["device_id"]
    phone = FakePhone(server, got["key"], locked=True, trusted=True)
    assert _wait(lambda: pc.get("/api/phone/status").json()["phones"])
    st = pc.get("/api/phone/status").json()
    assert st["phones"][0]["connected"] and st["phones"][0]["info"]["battery"] == 64
    assert [a["label"] for a in st["apps"]] == ["Instagram", "WhatsApp"]

    r = pc.post("/api/phone/command", json={"tool": "phone_unlock"}).json()
    assert r["status"] == "ok" and r["result"]["state"] == "unlocked"
    r = pc.post("/api/phone/command", json={"tool": "phone_open_app", "args": {"app": "insta"}}).json()
    assert r["status"] == "unverified" and r["result"]["package"] == "com.instagram.android"
    assert phone.seen[-1]["args"] == {"package": "com.instagram.android"}
    r = pc.post("/api/phone/command", json={"tool": "phone_open_app", "args": {"app": "Snapchat"}}).json()
    assert r["status"] == "error" and r["code"] == "phone_app_not_found"
    r = pc.post("/api/phone/command", json={"tool": "phone_lock"}).json()
    assert r["status"] == "ok" and r["result"]["locked"] is True and r["result"]["method"] == "side_key"
    r = pc.post("/api/phone/command", json={"tool": "phone_status"}).json()
    assert r["status"] == "ok" and r["result"]["battery"] == 64
    audit = [a["tool"] for a in pc.get("/api/tools/audit").json()]
    assert {"phone_unlock", "phone_open_app", "phone_lock", "lan_device_paired"} <= set(audit)
    assert len(pc.get("/api/phone/status").json()["history"]) >= 4

    # the phone settings are PC-only
    assert net.get("/api/phone/status").status_code == 403

    # emergency disconnect: cut off at once, and refused until turned back on
    pc.post("/api/phone/disconnect")
    assert _wait(lambda: phone.closed_code is not None) and phone.closed_code == 4403
    assert pc.post("/api/phone/command", json={"tool": "phone_wake"}).json()["code"] == "phone_off"
    pc.put("/api/phone/enabled", json={"enabled": True})


def test_live_phone_without_trust_asks_for_the_pin(lan):  # noqa: F811
    pc, server, net = lan
    phone = FakePhone(server, _pair_app(pc, net)["key"], locked=True, trusted=False)
    assert _wait(lambda: pc.get("/api/phone/status").json()["phones"])
    r = pc.post("/api/phone/command", json={"tool": "phone_unlock"}).json()
    assert r["status"] == "unverified" and r["result"]["state"] == "needs_you"
    assert phone.locked


def test_live_removed_phone_is_cut_off(lan, monkeypatch):  # noqa: F811
    from backend.lan import guard

    monkeypatch.setattr(guard, "RECHECK_S", -1.0)  # always recheck: Windows' clock ticks every ~15 ms
    pc, server, net = lan
    got = _pair_app(pc, net)
    phone = FakePhone(server, got["key"])
    assert _wait(lambda: pc.get("/api/phone/status").json()["phones"])
    pc.delete(f"/api/lan/devices/{got['device_id']}")
    pc.post("/api/phone/command", json={"tool": "phone_wake"})  # the next message notices the removal
    assert _wait(lambda: phone.closed_code is not None) and phone.closed_code == 4401


def test_live_browser_devices_cannot_pose_as_the_app(lan):  # noqa: F811
    from websockets.exceptions import ConnectionClosed, InvalidStatus
    from websockets.sync.client import connect

    pc, server, net = lan
    code = pc.post("/api/lan/pair").json()["url"].split("code=")[1]
    net.post("/lan/pair", data={"code": code, "name": "iPad"})
    cookie = net.cookies.get("kocherla_device")
    sock = socket.create_connection(("127.0.0.1", server.port))
    ctx = ssl.create_default_context(cafile=str(server.cert_dir / "ca.pem"))
    with pytest.raises((InvalidStatus, ConnectionClosed)):
        with connect(f"wss://{FAKE_IP}:{server.port}/ws/phone", sock=sock, ssl=ctx,
                     additional_headers={"Cookie": f"kocherla_device={cookie}"}, open_timeout=10) as ws:
            ws.recv(5)
    assert pc.get("/api/phone/status").json()["phones"] == []

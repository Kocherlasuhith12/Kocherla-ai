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


def test_levels_and_numbers_are_checked():
    assert check_command("volume", {"level": 50}) == {"level": 50}
    assert check_command("brightness", {"delta": -20}) == {"delta": -20}
    assert check_command("dial", {}) == {} and check_command("dial", {"number": "+919876543210"})
    assert check_command("call", {"number": "+919876543210"}) and check_command("end_call", {}) == {}
    for cmd, args in [("volume", {}), ("volume", {"level": 50, "delta": 10}), ("volume", {"level": 101}),
                      ("volume", {"level": "50"}), ("volume", {"level": True}), ("brightness", {"delta": -101}),
                      ("call", {}), ("call", {"number": "12"}), ("call", {"number": "*#06#"}),
                      ("call", {"number": "98765 43210"}), ("dial", {"number": "tel:123"}), ("end_call", {"x": 1})]:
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
    ("close youtube on my phone", "phone_close_app", {"app": "youtube"}),
    ("on my phone, close WhatsApp", "phone_close_app", {"app": "WhatsApp"}),
    ("close the camera app on my phone", "phone_close_app", {"app": "camera"}),
    ("phone lo youtube close cheyyi", "phone_close_app", {"app": "youtube"}),
    ("mobile lo whatsapp ni moosey", "phone_close_app", {"app": "whatsapp"}),
    ("ఫోన్‌లో యూట్యూబ్ మూసేయి", "phone_close_app", {"app": "youtube"}),
    ("phone par youtube band karo", "phone_close_app", {"app": "youtube"}),
    ("मोबाइल पर व्हाट्सएप को बंद करो", "phone_close_app", {"app": "whatsapp"}),
    ("phone volume up", "phone_volume", {"delta": 10}),
    ("increase the volume on my phone", "phone_volume", {"delta": 10}),
    ("set phone volume to 50", "phone_volume", {"level": 50}),
    ("phone lo sound penchu", "phone_volume", {"delta": 10}),
    ("ఫోన్‌లో వాల్యూమ్ తగ్గించు", "phone_volume", {"delta": -10}),
    ("मोबाइल की आवाज़ कम करो", "phone_volume", {"delta": -10}),
    ("phone volume full", "phone_volume", {"level": 100}),
    ("phone brightness 40", "phone_brightness", {"level": 40}),
    ("reduce the brightness on my phone", "phone_brightness", {"delta": -20}),
    ("increase brightness on my phone", "phone_brightness", {"delta": 20}),
    ("phone screen dim cheyyi", "phone_brightness", {"delta": -20}),
    ("ఫోన్ బ్రైట్‌నెస్ తగ్గించు", "phone_brightness", {"delta": -20}),
    ("फ़ोन की ब्राइटनेस बढ़ाओ", "phone_brightness", {"delta": 20}),
    ("open the dialer", "phone_dialer", {}),
    ("open calls on my phone", "phone_dialer", {}),
    ("open the phone app", "phone_dialer", {}),
    ("phone lo dialer open cheyyi", "phone_dialer", {}),
    ("डायलर खोलो", "phone_dialer", {}),
    ("Open call on my mobile.", "phone_dialer", {}),
    ("Open phone on my mobile.", "phone_dialer", {}),
    ("dial 98765 43210", "phone_dialer", {"number": "98765 43210"}),
    ("call Amma", "phone_call", {"contact": "Amma"}),
    ("call my mom on my phone", "phone_call", {"contact": "mom"}),
    ("call 98765 43210", "phone_call", {"contact": "98765 43210"}),
    ("make a call to Ravi", "phone_call", {"contact": "Ravi"}),
    ("Amma ki call cheyyi", "phone_call", {"contact": "Amma"}),
    ("అమ్మకి కాల్ చేయి", "phone_call", {"contact": "అమ్మ"}),
    ("phone lo Ravi ki call cheyyi", "phone_call", {"contact": "Ravi"}),
    ("papa ko call karo", "phone_call", {"contact": "papa"}),
    ("मम्मी को फ़ोन लगाओ", "phone_call", {"contact": "मम्मी"}),
    ("decline the call", "phone_end_call", {}),
    ("reject the call", "phone_end_call", {}),
    ("hang up", "phone_end_call", {}),
    ("end the call on my phone", "phone_end_call", {}),
    ("call cut cheyyi", "phone_end_call", {}),
    ("కాల్ కట్ చేయి", "phone_end_call", {}),
    ("कॉल काटो", "phone_end_call", {}),
])
def test_phone_commands(text, tool, args):
    it = parse_intent(text)
    assert it is not None and (it.tool, it.args) == (tool, args), it


@pytest.mark.parametrize("text", ["my phone fell yesterday", "how do I unlock my phone", "open my phone",
                                  "I lost my mobile", "phone lo emundi", "call me later", "call it a day",
                                  "how do I call a function in python", "call of duty", "what is a phone call",
                                  "who called me", "I will call you back", "how to increase volume on my phone",
                                  "call center jobs in hyderabad"])
def test_talk_about_phones_stays_conversation(text):
    assert phone_intent(text) is None


def test_pc_commands_are_unchanged():
    from backend.actions.router import RouteContext, route_rules

    assert parse_intent("lock my screen").tool == "lock_pc"
    assert parse_intent("lock the computer").tool == "lock_pc"
    # volume and brightness without the phone named still change the PC
    for text, tool in [("volume up", "volume_change"), ("brightness 40", "brightness_set"),
                       ("dim the screen", "brightness_change"), ("సౌండ్ తగ్గించు", "volume_change")]:
        assert route_rules(text, RouteContext()).tool == tool, text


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
    # closing: "closed" only when the phone saw the app leave the screen; otherwise say what happened
    def close(state):
        return phone_phrase("phone_close_app", {"status": "ok", "result": {"state": state, "app": "YouTube"}}, "en")
    assert close("closed") == "Closed YouTube on your phone."
    assert "home screen" in close("home") and "Usage access" in close("home")
    assert close("not_in_front") == "YouTube is not open on your phone's screen."
    assert "locked" in close("locked")
    assert "couldn't confirm" in close("home_failed") and "couldn't confirm" in close("unknown")
    for lang in ("te", "hi"):
        assert "YouTube" in phone_phrase("phone_close_app", {"status": "ok", "result": {"state": "closed",
                                                                                       "app": "YouTube"}}, lang)
    nf = {"status": "error", "code": "phone_app_not_found", "args": {"app": "Snapchat"}}
    assert "Snapchat" in phone_phrase("phone_open_app", nf, "en")


def test_call_volume_and_brightness_replies():
    def ph(tool, result, lang="en", status="ok"):
        return phone_phrase(tool, {"status": status, "result": result}, lang)

    assert ph("phone_volume", {"level": 40, "verified": True}) == "Your phone's media volume is 40 percent."
    assert "headphones" in ph("phone_volume", {"level": 60, "verified": False}, status="unverified")
    assert ph("phone_brightness", {"level": 30, "verified": True, "auto_off": False}) == \
        "Your phone's brightness is 30 percent."
    assert "adaptive brightness" in ph("phone_brightness", {"level": 30, "verified": True, "auto_off": True})
    assert "did not keep" in ph("phone_brightness", {"level": 30, "verified": False}, status="unverified")
    assert ph("phone_dialer", {"state": "started", "number": ""}) == "Opened the dialer on your phone."
    assert "Tap call" in ph("phone_dialer", {"state": "started", "number": "+919876543210"})
    assert "locked" in ph("phone_dialer", {"state": "locked", "number": ""})
    # a call is "calling" only when the phone reports one; a number is not read out as a huge number
    assert ph("phone_call", {"state": "calling", "name": "Amma", "names": ["Amma", "అమ్మ"], "contact": "Amma"}) == \
        "Calling Amma on your phone."
    assert "అమ్మ" in ph("phone_call", {"state": "calling", "name": "Amma", "names": ["Amma", "అమ్మ"],
                                     "contact": "Amma"}, "te")
    assert ph("phone_call", {"state": "calling", "name": "", "number": "+919876543210"}) == \
        "Calling that number on your phone."
    assert "SIM" in ph("phone_call", {"state": "not_started"}, status="unverified")
    assert "already" in ph("phone_call", {"state": "busy"}, status="unverified")
    assert ph("phone_end_call", {"state": "declined"}) == "Declined the call."
    assert ph("phone_end_call", {"state": "ended"}) == "Ended the call."
    assert "no call" in ph("phone_end_call", {"state": "no_call"}, status="unverified")
    assert "still on" in ph("phone_end_call", {"state": "?"}, status="unverified")
    for code, word in [("phone_needs_call_permission", "Phone calls"),
                       ("phone_needs_write_settings", "Modify system settings")]:
        for lang in ("en", "te", "hi"):
            assert word in phone_phrase("phone_call", {"status": "error", "code": code}, lang)
    nf = {"status": "error", "code": "phone_contact_not_found", "args": {"contact": "Ravi"}}
    assert "Ravi" in phone_phrase("phone_call", nf, "en") and "Contacts" in phone_phrase("phone_call", nf, "en")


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
        self.front: str | None = None  # the app in front; None = no Usage access
        self.levels = {"volume": 40, "brightness": 50}
        self.call: str | None = None  # None, "ringing" or "active"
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
                    res = {"state": "started", **({"in_front": True} if self.front is not None else {})}
                    if self.front is not None:
                        self.front = m["args"]["package"]
                elif cmd in ("volume", "brightness"):
                    a = m["args"]
                    before = self.levels[cmd]
                    self.levels[cmd] = a["level"] if "level" in a else max(0, min(100, before + a["delta"]))
                    res = {"before": before, "level": self.levels[cmd], "set": True,
                           **({"auto_off": False} if cmd == "brightness" else {})}
                elif cmd == "dial":
                    res = {"state": "started"}
                elif cmd == "call":
                    self.call = "active"
                    res = {"state": "calling"}
                elif cmd == "end_call":
                    res = {"state": {"ringing": "declined", "active": "ended", None: "no_call"}[self.call]}
                    self.call = None
                elif cmd == "shop":  # Swiggy is installed and takes the search link; Zomato has none
                    a = m["args"]
                    res = {"state": "started", "where": "app", "searched": a["store"] != "zomato" and "query" in a,
                           **({"in_front": True} if self.front is not None else {})}
                elif cmd == "close_app":
                    if self.front is None:
                        res = {"state": "home"}
                    elif self.front == m["args"]["package"]:
                        self.front, res = "launcher", {"state": "closed"}
                    else:
                        res = {"state": "not_in_front"}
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
    # close: without Usage access the phone goes home and says it could not check
    r = pc.post("/api/phone/command", json={"tool": "phone_close_app", "args": {"app": "instagram"}}).json()
    assert r["status"] == "unverified" and r["result"]["state"] == "home"
    assert phone.seen[-1]["cmd"] == "close_app" and phone.seen[-1]["args"] == {"package": "com.instagram.android"}
    # with Usage access: opening is checked, and only the app in front is closed
    phone.front = "launcher"
    r = pc.post("/api/phone/command", json={"tool": "phone_open_app", "args": {"app": "insta"}}).json()
    assert r["status"] == "ok" and r["result"]["verified"] is True
    r = pc.post("/api/phone/command", json={"tool": "phone_close_app", "args": {"app": "whatsapp"}}).json()
    assert r["status"] == "unverified" and r["result"]["state"] == "not_in_front"
    r = pc.post("/api/phone/command", json={"tool": "phone_close_app", "args": {"app": "instagram"}}).json()
    assert r["status"] == "ok" and r["result"]["state"] == "closed"
    r = pc.post("/api/phone/command", json={"tool": "phone_open_app", "args": {"app": "Snapchat"}}).json()
    assert r["status"] == "error" and r["code"] == "phone_app_not_found"
    # volume and brightness: a level, or a change from what the phone reports
    r = pc.post("/api/phone/command", json={"tool": "phone_volume", "args": {"delta": 10}}).json()
    assert r["status"] == "ok" and r["result"]["level"] == 50 and phone.seen[-1]["args"] == {"delta": 10}
    r = pc.post("/api/phone/command", json={"tool": "phone_brightness", "args": {"level": 20}}).json()
    assert r["status"] == "ok" and r["result"]["level"] == 20
    r = pc.post("/api/phone/command", json={"tool": "phone_volume", "args": {}}).json()
    assert r["status"] == "error" and r["code"] == "bad_args"
    # the dialer gets the number with the country code; nothing is called
    r = pc.post("/api/phone/command", json={"tool": "phone_dialer", "args": {"number": "98765 43210"}}).json()
    assert r["result"]["state"] == "started"
    assert (phone.seen[-1]["cmd"], phone.seen[-1]["args"]) == ("dial", {"number": "+919876543210"})
    # a call to a saved contact asks first, and only "yes" sends the number to the phone
    pc.post("/api/contacts", json={"name": "Amma", "phone": "98765 43210", "aliases": "అమ్మ"})
    sent = len(phone.seen)
    r = pc.post("/api/phone/command", json={"tool": "phone_call", "args": {"contact": "amma"}}).json()
    assert r["status"] == "needs_confirmation" and "+919876543210" in r["summary"] and len(phone.seen) == sent
    assert pc.post("/api/tools/confirm", json={"action_id": r["action_id"], "approve": False}).json()["status"] \
        == "declined"
    assert len(phone.seen) == sent
    r = pc.post("/api/phone/command", json={"tool": "phone_call", "args": {"contact": "అమ్మ"}}).json()
    r = pc.post("/api/tools/confirm", json={"action_id": r["action_id"], "approve": True}).json()
    assert r["status"] == "ok" and r["result"]["state"] == "calling" and r["result"]["name"] == "Amma"
    assert phone.seen[-1]["cmd"] == "call" and phone.seen[-1]["args"] == {"number": "+919876543210"}
    # nobody to call: said at once, nothing sent
    r = pc.post("/api/phone/command", json={"tool": "phone_call", "args": {"contact": "Ravi"}}).json()
    assert r["status"] == "error" and r["code"] == "phone_contact_not_found" and phone.seen[-1]["cmd"] == "call"
    r = pc.post("/api/phone/command", json={"tool": "phone_end_call"}).json()
    assert r["status"] == "ok" and r["result"]["state"] == "ended"
    phone.call = "ringing"
    r = pc.post("/api/phone/command", json={"tool": "phone_end_call"}).json()
    assert r["status"] == "ok" and r["result"]["state"] == "declined"
    r = pc.post("/api/phone/command", json={"tool": "phone_end_call"}).json()
    assert r["status"] == "unverified" and r["result"]["state"] == "no_call"
    # a store search goes to the connected phone as a store name and words only; nothing is ordered
    r = pc.post("/api/tools/request", json={"tool": "shop_search", "args": {"store": "swiggy",
                                                                             "query": "chicken biryani"}}).json()
    assert r["status"] == "ok" and r["result"]["device"] == "phone" and r["result"]["searched"] is True
    assert (phone.seen[-1]["cmd"], phone.seen[-1]["args"]) == ("shop", {"store": "swiggy", "query": "chicken biryani"})
    r = pc.post("/api/tools/request", json={"tool": "shop_search", "args": {"store": "zomato", "query": "pizza"}}).json()
    assert r["status"] == "ok" and r["result"]["searched"] is False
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

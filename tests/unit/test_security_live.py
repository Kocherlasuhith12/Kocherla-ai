"""The security centre in the running app: the page's API, voice commands, and real connections of paired
devices over the HTTPS listener on 127.0.0.1 (simulated devices, a throw-away data folder)."""
from __future__ import annotations

import json
import os

import pytest

from backend.security.intents import security_intent
from test_lan import FAKE_IP, _wss, lan  # noqa: F401  (the live-listener fixture)
from test_phone import FakePhone, _pair_app, _wait

COOKIE = "kocherla_device"


@pytest.fixture(autouse=True)
def not_stopped():
    from backend.actions import desktop

    yield
    desktop.HALT.clear()


def services(pc):
    return pc.app.app.state.services


def pair_ipad(pc, net, name="iPad"):
    code = pc.post("/api/lan/pair").json()["url"].split("code=")[1]
    assert net.post("/lan/pair", data={"code": code, "name": name}).status_code in (200, 303)
    return next(d for d in pc.get("/api/security/overview").json()["devices"] if d["name"] == name)


def until(ws, kind, n=80):
    for _ in range(n):
        m = ws.receive_json() if hasattr(ws, "receive_json") else json.loads(ws.recv(10))
        if m["type"] == kind:
            return m
    raise AssertionError(f"no {kind}")


def ask(ws, text):
    """Type a command on the Assistant page; the reply."""
    data = json.dumps({"type": "text", "text": text})
    ws.send_text(data) if hasattr(ws, "send_text") else ws.send(data)
    return until(ws, "assistant_done")["text"]


# -- the words ----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("text,tool", [
    ("Hey Kocherla, show me all connected devices.", "security_devices"),
    ("Has any unknown device attempted to connect?", "security_unknown"),
    ("Disconnect this device.", "security_disconnect"),
    ("Show my recent security activity.", "security_activity"),
    ("Stop all running automations.", "security_stop"),
    ("which devices are connected", "security_devices"), ("who is connected to you", "security_devices"),
    ("did anyone try to connect", "security_unknown"), ("any unknown devices", "security_unknown"),
    ("show my security status", "security_activity"), ("is there any security alert", "security_activity"),
    ("emergency stop", "security_stop"), ("stop everything", "security_stop"), ("halt all automations now", "security_stop"),
    # as the speech model wrote them
    ("Tap all running automations.", "security_stop"), ("Stuff all running automations.", "security_stop"),
    ("Double running automations.", "security_stop"), ("Emergency stock.", "security_stop"),
    ("resume automations", "security_resume"), ("turn the automations back on", "security_resume"),
    ("disconnect my phone", "security_disconnect"), ("allow my phone again", "security_allow"),
])
def test_security_commands(text, tool):
    it = security_intent(text)
    assert it is not None and it.tool == tool


@pytest.mark.parametrize("text", [
    "stop", "stop the music", "cancel", "stop the timer", "I disconnected this device yesterday", "disconnect the call",
    "disconnect wifi", "disconnect bluetooth", "disconnect", "allow it", "allow me to explain", "block that number",
    "how do I stop automations from replacing jobs", "show my notes", "show my tasks", "what is a security alert system",
    "tell me about device drivers", "show all running automations", "start all running automations",
    "what is an emergency stop", "buy emergency stock of rice", "is anyone calling", "stop calling", "who is calling",
])
def test_everyday_words_are_not_security_commands(text):
    assert security_intent(text) is None


def test_a_paired_device_is_known_by_its_own_name():
    assert security_intent("disconnect Kitchen") is None
    it = security_intent("disconnect Kitchen", ("Kitchen",))
    assert it.tool == "security_disconnect" and it.args == {"device": "Kitchen"}


# -- by voice and typing ----------------------------------------------------------------------------------------
def test_the_five_commands_answer_from_what_was_recorded(app_client):
    with app_client.websocket_connect("/ws/voice", headers={"host": "127.0.0.1:8765"}) as ws:
        until(ws, "ready")
        assert ask(ws, "Hey Kocherla, show me all connected devices.") == "No other device is connected right now, sir."
        assert ask(ws, "Has any unknown device attempted to connect?").startswith(
            "No, sir. No unknown device has tried to connect to me since I started watching today at ")
        assert ask(ws, "Show my recent security activity.") == "Nothing to report from the last seven days, sir."
        assert ask(ws, "Disconnect this device.") == "No paired device is connected right now, sir."
        assert ask(ws, "Stop all running automations.").startswith("Everything is stopped, sir.")
        assert "Automation is stopped" in ask(ws, "open calculator")
        assert ask(ws, "what is 12 * 12") == "12 * 12 equals 144, sir."  # talking to it still works
        assert "turn automation back on" in ask(ws, "resume automations")
        ws.send_text(json.dumps({"type": "text", "text": "yes"}))
        assert until(ws, "tool")["result"]["status"] == "ok"
    assert services(app_client).security.stopped is None


def test_the_stop_drops_a_question_on_every_open_page(app_client):
    s = services(app_client)
    with app_client.websocket_connect("/ws/voice", headers={"host": "127.0.0.1:8765"}) as a, \
            app_client.websocket_connect("/ws/voice", headers={"host": "127.0.0.1:8765"}) as b:
        until(a, "ready"), until(b, "ready")
        s.security.set_modes({"apps": "ask"})
        ask(a, "open calculator")
        assert s.tools.pending
        assert ask(b, "emergency stop").startswith("Everything is stopped, sir. I stopped 1 waiting action.")
        assert not s.tools.pending and all(x.pending_action is None for x in s.sessions)


# -- the page's API ------------------------------------------------------------------------------------------------
def test_overview_and_settings(app_client):
    o = app_client.get("/api/security/overview").json()
    assert o["level"] == "ok" and o["stopped"] is None and o["devices"] == [] and o["events"] == []
    checks = {c["id"]: c for c in o["checks"]}
    assert checks["local_only"]["ok"] and checks["keys"]["ok"] and checks["asks_first"]["values"]["n"] > 5
    assert {c["mode"] for c in o["categories"]} == {"allow"} and {c["state"] for c in o["credentials"]} == {"none"}
    assert app_client.put("/api/security/permissions", json={"messages": "block"}).json()["messages"] == "block"
    assert app_client.put("/api/security/permissions", json={"shell": "allow"}).status_code == 422
    assert app_client.put("/api/security/policies", json={"remove_unused_days": 60}).json()["remove_unused_days"] == 60
    assert app_client.put("/api/security/policies", json={"remove_unused_days": 1}).status_code == 422
    assert app_client.post("/api/security/devices/nope/disconnect").status_code == 404
    assert app_client.delete("/api/security/sessions/nope").status_code == 404
    tools = [a["tool"] for a in app_client.get("/api/tools/audit").json()]
    assert "security_permissions" in tools and "security_policies" in tools


def test_every_kind_of_action_has_a_permission(app_client):
    """A tool in an unknown category could not be limited on the page."""
    from backend.security.center import ALWAYS, CATEGORIES, LOCAL_DATA

    used = {t.category for t in services(app_client).tools.tools.values()}
    assert used <= set(CATEGORIES) | ALWAYS | LOCAL_DATA, used - set(CATEGORIES) - ALWAYS - LOCAL_DATA


def test_stop_and_resume_buttons(app_client):
    assert app_client.post("/api/security/stop").json()["status"] == "ok"
    st = app_client.get("/api/security/status").json()
    assert st["level"] == "stopped" and st["stopped"]["by"] == "this computer" and st["unseen"] == []
    r = app_client.post("/api/tools/request", json={"tool": "open_app", "args": {"app": "calculator"}}).json()
    assert r["code"] == "automation_stopped"
    assert app_client.post("/api/security/resume").json()["stopped"] is False
    assert app_client.get("/api/security/status").json()["level"] == "ok"


def test_the_language_model_never_chooses_security_actions(app_client):
    s = services(app_client)
    sec = {n for n, t in s.tools.tools.items() if t.category == "security"}
    assert len(sec) == 7 and not any(s.tools.tools[n].routable for n in sec)


@pytest.mark.skipif(os.name != "nt", reason="Windows data protection")
def test_saved_keys_are_shown_by_state_only_and_can_be_removed(app_client):
    s = services(app_client)
    s.store.set_setting("brave_api_key", "not-a-real-key-123")
    text = app_client.get("/api/security/overview").text
    assert "not-a-real-key" not in text
    assert {c["id"]: c["state"] for c in json.loads(text)["credentials"]}["brave_api_key"] == "encrypted"
    r = app_client.delete("/api/security/credentials/brave_api_key").json()
    assert {c["id"]: c["state"] for c in r["credentials"]}["brave_api_key"] == "none"
    assert s.store.get_setting("brave_api_key", "") == ""
    assert app_client.delete("/api/security/credentials/wake_word").status_code == 404


def test_a_renewed_local_key_replaces_the_old_one_at_once(app_client):
    old = app_client.headers["Authorization"]
    assert app_client.post("/api/security/local-key/renew").json() == {"renewed": True}
    assert app_client.get("/api/status").status_code == 403
    new = services(app_client).settings.api_token()
    assert new not in old and app_client.get("/api/status", headers={"Authorization": f"Bearer {new}"}).status_code == 200
    # and the refused try is on the page
    app_client.headers["Authorization"] = f"Bearer {new}"
    events = app_client.get("/api/security/overview").json()["events"]
    assert [e["kind"] for e in events] == ["local_program", "key_renewed"]


def test_a_web_page_that_tries_is_reported(app_client):
    assert app_client.post("/api/security/stop", headers={"origin": "https://evil.example"}).status_code == 403
    st = app_client.get("/api/security/status").json()
    assert st["stopped"] is None and st["level"] == "attention"
    assert st["unseen"][0]["text"].startswith("evil.example tried to use KOCHERLA from your browser")
    assert app_client.post("/api/security/events/seen").json() == {"seen": 1}
    assert app_client.get("/api/security/status").json()["level"] == "ok"


def test_alerts_are_said_only_when_that_is_on_and_only_on_this_computer(app_client):
    s = services(app_client)
    said, shown = [], []

    class Page:
        closed, last_audio, main_visible = False, 0.0, True

        def __init__(self, device, overlay=False):
            self.device, self.overlay = device, overlay

        def is_free(self):
            return True

        async def speak_notification(self, text, lang, aloud):
            shown.append(self.device)
            if aloud:
                said.append((self.device, text))

        async def close(self):
            pass

    pages = [Page(None), Page(None, overlay=True), Page({"id": "x", "name": "iPad"})]
    s.sessions.update(pages)
    try:
        s.security.bad_pairing_code("10.0.0.8", "curl")
        assert not said
        app_client.put("/api/security/policies", json={"speak_alerts": True})
        s.security.bad_pairing_code("10.0.0.9", "Mozilla iPad")
        assert _wait(lambda: len(shown) == 2) and shown == [None, None]  # both windows show it, and one of them says it
        assert said == [(None, "Security alert. An iPad (10.0.0.9) tried to pair with a wrong or old code, and was refused.")]
    finally:
        s.sessions.difference_update(pages)


# -- paired devices over the real listener ---------------------------------------------------------------------------
def test_live_unknown_device_is_noticed_and_the_page_is_for_the_pc_only(lan):  # noqa: F811
    pc, _, net = lan
    assert net.get("/api/status").status_code == 401
    e = pc.get("/api/security/status").json()["unseen"]
    assert [x["kind"] for x in e] == ["unknown_device"] and "without being paired" in e[0]["text"]
    pair_ipad(pc, net)
    assert pc.get("/api/security/status").json()["level"] == "ok"  # it was the owner's own new iPad
    for method, path in (("GET", "/api/security/status"), ("POST", "/api/security/resume"), ("PUT", "/api/security/permissions"),
                         ("DELETE", "/api/security/credentials/brave_api_key")):
        assert net.request(method, path).status_code == 403, path


def test_live_permissions_of_a_device(lan):  # noqa: F811
    pc, _, net = lan
    dev = pair_ipad(pc, net)
    assert dev["permissions"]["settings"] is False
    assert net.put("/api/tools/settings", json={}).status_code == 403  # a new device may not change settings
    assert net.get("/api/notes").status_code == 200
    r = net.post("/api/tools/request", json={"tool": "calculate", "args": {"expression": "2+2"}}).json()
    assert r["status"] == "ok"
    assert pc.get("/api/tools/audit").json()[0]["device"] == "iPad"  # who asked
    url = f"/api/security/devices/{dev['id']}/permissions"
    assert pc.put(url, json={"data": False, "actions": False}).json()["permissions"]["data"] is False
    assert net.get("/api/notes").status_code == 403 and net.get("/api/conversations").status_code == 403
    r = net.post("/api/tools/request", json={"tool": "media_status", "args": {}}).json()
    assert r["code"] == "device_not_allowed"
    pc.put(url, json={"settings": True})
    assert net.put("/api/tools/settings", json={}).status_code == 200
    h = pc.get("/api/security/overview").json()["history"]
    assert [x["event"] for x in h] == ["permissions", "permissions", "paired"] and h[1]["detail"] == "actions: off, data: off"


def test_live_disconnecting_closes_the_open_page_at_once(lan):  # noqa: F811
    from websockets.exceptions import ConnectionClosed

    pc, server, net = lan
    dev = pair_ipad(pc, net)
    with _wss(server, net.cookies.get(COOKIE)) as ws:
        until(ws, "ready")
        o = pc.get("/api/security/overview").json()["devices"][0]
        assert o["connected"] and [s["kind"] for s in o["sessions"]] == ["voice"]
        assert ask(ws, "show me all connected devices") == "1 device is connected: iPad."
        assert "can only be done on your computer" in ask(ws, "resume automations")
        r = pc.post(f"/api/security/devices/{dev['id']}/disconnect").json()
        assert r["verified"] and r["verification"].startswith("its connections are closed")
        with pytest.raises(ConnectionClosed) as ex:
            for _ in range(50):
                ws.recv(5)
        assert ex.value.rcvd.code == 4403
    r = net.get("/", headers={"accept": "text/html"})
    assert r.status_code == 403 and "disconnected on the PC" in r.text and "Allow again" in r.text
    assert pc.post(f"/api/security/devices/{dev['id']}/allow").json()["verified"]
    assert net.get("/api/status").status_code == 200


def test_live_disconnect_this_device_said_on_the_device(lan):  # noqa: F811
    pc, server, net = lan
    pair_ipad(pc, net)
    with _wss(server, net.cookies.get(COOKIE)) as ws:
        until(ws, "ready")
        assert ask(ws, "disconnect this device") == ("Shall I disconnect iPad and keep it out until you allow it again, sir? "
                                                     "Say yes or no.")
        ws.send(json.dumps({"type": "text", "text": "yes"}))
        assert _wait(lambda: pc.get("/api/security/overview").json()["devices"][0]["blocked"])
    assert net.get("/api/status").status_code == 403


def test_live_a_blocked_phone_keeps_its_pairing(lan):  # noqa: F811
    """The Companion app forgets its pairing on code 4401; a blocked phone gets 4403 and tries again later."""
    from websockets.exceptions import ConnectionClosed

    pc, server, net = lan
    got = _pair_app(pc, net)
    phone = FakePhone(server, got["key"])
    assert _wait(lambda: pc.get("/api/phone/status").json()["phones"])
    r = pc.post(f"/api/security/devices/{got['device_id']}/disconnect").json()
    assert r["verified"] and _wait(lambda: phone.closed_code is not None) and phone.closed_code == 4403
    with pytest.raises(ConnectionClosed) as ex:  # closed as soon as it is there
        again = FakePhone(server, got["key"])
        _wait(lambda: again.closed_code is not None)
        again.ws.recv(5)
    assert ex.value.rcvd.code == 4403
    assert pc.post("/api/security/devices/" + got["device_id"] + "/allow").json()["kind"] == "android_app"
    back = FakePhone(server, got["key"])
    assert _wait(lambda: pc.get("/api/security/overview").json()["devices"][0]["connected"]) and back.closed_code is None
    assert pc.put(f"/api/security/devices/{got['device_id']}/permissions", json={"voice": True}).status_code == 400


def test_live_the_app_key_opens_nothing_but_the_phone_connection(lan):  # noqa: F811
    pc, _, net = lan
    got = _pair_app(pc, net)
    net.cookies.set(COOKIE, got["key"])
    for path in ("/api/status", "/api/notes", "/"):
        assert net.get(path).status_code == 403, path


def test_live_the_stop_gives_up_on_a_phone_that_does_not_answer(lan):  # noqa: F811
    import threading

    pc, server, net = lan
    got = _pair_app(pc, net)
    phone = FakePhone(server, got["key"])
    assert _wait(lambda: pc.get("/api/phone/status").json()["phones"])
    phone.ws.send = lambda data: None  # it hears the command, but its answer never comes
    out = []
    t = threading.Thread(target=lambda: out.append(services(pc).tools.request("phone_wake", {}, "voice")))
    t.start()
    assert _wait(lambda: any(c.pending for c in services(pc).phone.conns.values()))
    r = pc.post("/api/security/stop").json()
    t.join(3)
    assert "1 phone command" in r["result"]["halted"] and out and out[0]["status"] == "error"

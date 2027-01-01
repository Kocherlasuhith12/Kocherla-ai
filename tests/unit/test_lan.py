"""iPad / phone access over the home network (backend/lan).

The live tests start the real HTTPS listener, but only on 127.0.0.1 with a throw-away data
folder: nothing is opened on the home network and no real device is paired.
"""
from __future__ import annotations

import datetime as dt
import socket
import ssl

import httpx
import pytest
from cryptography import x509

from backend.lan import certs
from backend.lan.guard import COOKIE, check
from backend.lan.pairing import CODE_TTL_S, MAX_BAD_CODES, Pairing, clean_name
from backend.lan.server import LanServer, is_private


class FakeStore:
    def __init__(self):
        self.s = {}

    def get_setting(self, k, d=None):
        return self.s.get(k, d)

    def set_setting(self, k, v):
        self.s[k] = v


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


# -- pairing ---------------------------------------------------------------------------

def test_code_is_single_use_and_device_key_is_stored_hashed():
    st = FakeStore()
    p = Pairing(st)
    code = p.new_code()["code"]
    dev, token = p.redeem(code, "Suhith's iPad")
    assert dev["name"] == "Suhith's iPad"
    assert p.redeem(code, "again") is None  # used up
    stored = st.s["lan_devices"][0]
    assert token not in str(stored) and len(stored["hash"]) == 64
    assert p.check(token)["id"] == dev["id"]
    assert p.check("wrong") is None and p.check(None) is None and p.check("x" * 500) is None
    assert "hash" not in p.devices()[0]


def test_code_expires_and_new_code_replaces_old():
    clock = Clock()
    p = Pairing(FakeStore(), clock)
    old = p.new_code()["code"]
    new = p.new_code()["code"]
    assert not p.code_valid(old) and p.code_valid(new)
    clock.t += CODE_TTL_S + 1
    assert p.redeem(new, "iPad") is None


def test_too_many_wrong_codes_cancel_the_code():
    p = Pairing(FakeStore())
    code = p.new_code()["code"]
    for _ in range(MAX_BAD_CODES):
        assert p.redeem("guess", "x") is None
    assert p.redeem(code, "iPad") is None


def test_remove_device_locks_it_out():
    p = Pairing(FakeStore())
    dev, token = p.redeem(p.new_code()["code"], "iPad")
    assert p.remove(dev["id"])["name"] == "iPad"
    assert p.check(token) is None and p.devices() == []
    assert p.remove(dev["id"]) is None


def test_device_names_are_cleaned():
    assert clean_name("<script>iPad</script>") == "scriptiPadscript"
    assert clean_name("") == "Device"
    assert len(clean_name("a" * 99)) == 40


# -- guard -----------------------------------------------------------------------------

@pytest.fixture
def paired():
    p = Pairing(FakeStore())
    _, token = p.redeem(p.new_code()["code"], "iPad")
    return p, token


HOSTS = {"192.168.1.20", "laptop.local"}


def h(host="192.168.1.20:8766", token=None, origin=None):
    d = {"host": host}
    if token:
        d["cookie"] = f"other=1; {COOKIE}={token}"
    if origin:
        d["origin"] = origin
    return d


def test_guard_needs_a_paired_device(paired):
    p, token = paired
    assert check(h(), "/api/status", HOSTS, 8766, p) == ("not paired", None)
    assert check(h(), "/", HOSTS, 8766, p)[0] == "not paired"
    reason, dev = check(h(token=token), "/api/status", HOSTS, 8766, p)
    assert reason is None and dev["name"] == "iPad"
    assert check(h(token="forged"), "/ws/voice", HOSTS, 8766, p)[0] == "not paired"


def test_guard_open_paths_without_pairing(paired):
    p, _ = paired
    for path in ("/health", "/lan/pair", "/lan/ca.cer", "/lan/welcome"):
        assert check(h(), path, HOSTS, 8766, p) == (None, None)


def test_guard_blocks_wrong_host_port_and_origin(paired):
    p, token = paired
    assert check(h("evil.example:8766", token), "/api/status", HOSTS, 8766, p)[0] == "host not allowed"
    assert check(h("192.168.1.20:8765", token), "/api/status", HOSTS, 8766, p)[0] == "host not allowed"
    assert check(h("[::1]:8766", token), "/api/status", HOSTS, 8766, p)[0] == "host not allowed"
    assert check(h(token=token, origin="https://evil.example"), "/api/status", HOSTS, 8766, p)[0] == "origin not allowed"
    assert check(h(token=token, origin="http://192.168.1.20:8766"), "/api/status", HOSTS, 8766, p)[0] == "origin not allowed"
    assert check(h(token=token, origin="https://192.168.1.20:8766"), "/api/status", HOSTS, 8766, p)[0] is None
    assert check(h("LAPTOP.local:8766", token), "/api/status", HOSTS, 8766, p)[0] is None


def test_guard_keeps_pc_only_endpoints_off_the_network(paired):
    p, token = paired
    for path in ("/api/lan/pair", "/api/lan/enabled", "/docs", "/openapi.json", "/tools-api/x", "/v1/chat/completions"):
        assert check(h(token=token), path, HOSTS, 8766, p)[0] == "only from the PC", path


# -- certificates ------------------------------------------------------------------------

def test_ca_is_limited_to_home_network_names(tmp_path):
    ca, _ = certs.ensure_ca(tmp_path)
    nc = ca.extensions.get_extension_for_class(x509.NameConstraints).value
    permitted = {str(g.value) for g in nc.permitted_subtrees}
    assert {"192.168.0.0/16", "10.0.0.0/8", "172.16.0.0/12", "local"} <= permitted
    assert ca.extensions.get_extension_for_class(x509.BasicConstraints).value.ca
    assert certs.ensure_ca(tmp_path)[0] == ca  # reused, not remade
    assert certs.ca_der(tmp_path)[:1] == b"\x30"


def test_server_cert_names_addresses_and_is_remade_when_they_change(tmp_path):
    cf, _ = certs.ensure_server_cert(tmp_path, ["192.168.1.20"], ["laptop.local"])
    first = cf.read_bytes()
    cert = x509.load_pem_x509_certificate(first)
    assert certs.server_names(cert) == ({"192.168.1.20"}, {"laptop.local"})
    assert (cert.not_valid_after_utc - cert.not_valid_before_utc) <= dt.timedelta(days=825)
    certs.ensure_server_cert(tmp_path, ["192.168.1.20"], ["laptop.local"])
    assert cf.read_bytes() == first
    certs.ensure_server_cert(tmp_path, ["192.168.1.33"], ["laptop.local"])
    assert certs.server_names(x509.load_pem_x509_certificate(cf.read_bytes()))[0] == {"192.168.1.33"}


def test_private_address_check():
    assert is_private("192.168.1.5") and is_private("10.0.0.2") and is_private("172.20.1.1")
    assert not is_private("8.8.8.8") and not is_private("127.0.0.1") and not is_private("169.254.3.3")
    assert not is_private("nonsense")


def test_tests_cannot_open_a_network_port(tmp_path):
    import asyncio

    lan = LanServer(None, FakeStore(), tmp_path, 8766)
    with pytest.raises(RuntimeError):
        asyncio.run(lan.start())


# -- the real listener, on 127.0.0.1 ------------------------------------------------------

def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


FAKE_IP = "192.168.77.7"  # what the listener believes its home-network address is


class _AsIfOnNetwork(httpx.HTTPTransport):
    """Connects to 127.0.0.1 but checks the certificate (and sends Host) for FAKE_IP."""

    def handle_request(self, request):
        request.extensions = {**request.extensions, "sni_hostname": FAKE_IP}
        return super().handle_request(request)


@pytest.fixture
def lan(app_client, monkeypatch):
    monkeypatch.setattr(LanServer, "_ips", lambda self: [FAKE_IP])
    server = app_client.app.app.state.lan
    server.bind_host = "127.0.0.1"
    server.port = _free_port()
    st = app_client.put("/api/lan/enabled", json={"enabled": True}).json()
    assert st["running"] and st["url"] == f"https://{FAKE_IP}:{server.port}", st
    ctx = ssl.create_default_context(cafile=str(server.cert_dir / "ca.pem"))
    with httpx.Client(base_url=f"https://127.0.0.1:{server.port}", transport=_AsIfOnNetwork(verify=ctx),
                      headers={"host": f"{FAKE_IP}:{server.port}"}, timeout=10) as c:
        yield app_client, server, c
    app_client.put("/api/lan/enabled", json={"enabled": False})


def test_ca_refuses_addresses_outside_the_home_network(lan):
    """The name constraints are enforced by real TLS: 127.0.0.1 is not a home-network address."""
    _, server, _ = lan
    ctx = ssl.create_default_context(cafile=str(server.cert_dir / "ca.pem"))
    with pytest.raises(httpx.ConnectError, match="CERTIFICATE_VERIFY_FAILED"):
        httpx.get(f"https://127.0.0.1:{server.port}/health", verify=ctx)


def test_live_pairing_flow_over_https(lan):
    pc, server, ipad = lan
    # a stranger on the network gets nothing
    assert ipad.get("/api/status").status_code == 401
    assert ipad.get("/", headers={"accept": "text/html"}).text.count("not paired") == 1
    assert ipad.get("/health").json()["status"] == "ok"
    # the PC makes a code; the iPad pairs with it
    pair = pc.post("/api/lan/pair").json()
    assert pair["qr"].startswith("data:image/svg+xml") and "/lan/pair?code=" in pair["url"]
    code = pair["url"].split("code=")[1]
    page = ipad.get(f"/lan/pair?code={code}")
    assert "Pair this device" in page.text
    # Browsers send "Origin: null" on a form post from a no-referrer page, which the guard
    # refuses; same-origin lets the Pair button send the page's real origin.
    assert page.headers["referrer-policy"] == "same-origin"
    assert ipad.post("/lan/pair", data={"code": code, "name": "iPad"}, headers={"origin": "null"}).status_code == 403
    origin = f"https://{FAKE_IP}:{server.port}"  # what a browser on the network sends
    r = ipad.post("/lan/pair", data={"code": code, "name": "iPad"}, headers={"origin": origin})
    assert r.status_code == 303 and r.headers["location"] == "/lan/welcome"
    sc = r.headers["set-cookie"].lower()
    assert "secure" in sc and "httponly" in sc and "samesite=strict" in sc
    assert ipad.cookies.get(COOKIE)
    assert ipad.get("/api/status").status_code == 200
    assert "Certificate Trust Settings" in ipad.get("/lan/welcome").text
    assert ipad.get("/lan/ca.cer").content[:1] == b"\x30"
    # PC-only settings are refused from the iPad
    assert ipad.post("/api/lan/pair").status_code == 403
    # the PC removes it: locked out at once
    devs = pc.get("/api/lan/status").json()["devices"]
    assert [d["name"] for d in devs] == ["iPad"]
    pc.delete(f"/api/lan/devices/{devs[0]['id']}")
    assert ipad.get("/api/status").status_code == 401
    audit = [a["tool"] for a in pc.get("/api/tools/audit").json()]
    assert {"lan_sharing", "lan_device_paired", "lan_device_removed"} <= set(audit)


def test_live_listener_rejects_other_host_names(lan):
    _, _, ipad = lan
    assert ipad.get("/health", headers={"host": "evil.example"}).status_code == 403


def test_pairing_pages_are_not_served_on_localhost(app_client):
    assert app_client.get("/lan/pair?code=x").status_code == 404
    assert app_client.get("/lan/ca.cer").status_code == 404


def test_pair_code_needs_sharing_on(app_client):
    assert app_client.get("/api/lan/status").json()["enabled"] is False
    assert app_client.post("/api/lan/pair").status_code == 409


def ws_tls(server) -> ssl.SSLContext:
    """TLS for a simulated device's WebSocket (test_phone.py uses it too).

    websockets' sync client reads in one thread and writes in another. Under TLS 1.3 the server sends more
    messages right after the handshake, and when both threads meet on them the client's request can get lost
    (seen: under 1 in 100 connects hung, also against a plain server). TLS 1.2 has no such messages.
    The HTTPS tests above use the newest TLS, as a real device does."""
    ctx = ssl.create_default_context(cafile=str(server.cert_dir / "ca.pem"))
    ctx.maximum_version = ssl.TLSVersion.TLSv1_2
    return ctx


def _wss(server, cookie: str | None):
    from websockets.sync.client import connect

    sock = socket.create_connection(("127.0.0.1", server.port))
    headers = {"Cookie": f"{COOKIE}={cookie}"} if cookie else None
    return connect(f"wss://{FAKE_IP}:{server.port}/ws/voice", sock=sock, ssl=ws_tls(server), additional_headers=headers,
                   origin=f"https://{FAKE_IP}:{server.port}", open_timeout=10)


def test_live_voice_socket_for_paired_device_only(lan, monkeypatch):
    import json

    from websockets.exceptions import ConnectionClosed, InvalidStatus

    from backend.lan import guard

    pc, server, ipad = lan
    with pytest.raises(InvalidStatus):
        _wss(server, None)
    code = pc.post("/api/lan/pair").json()["url"].split("code=")[1]
    ipad.post("/lan/pair", data={"code": code, "name": "iPad"})
    token = ipad.cookies.get(COOKIE)
    monkeypatch.setattr(guard, "RECHECK_S", -1.0)  # always recheck: Windows' clock ticks every ~15 ms
    with _wss(server, token) as ws:
        assert json.loads(ws.recv(10))["type"] == "ready"
        ws.send(json.dumps({"type": "text", "text": "What is 12 * 12?"}))
        while (e := json.loads(ws.recv(10)))["type"] != "assistant_done":
            pass
        assert e["text"] == "12 * 12 equals 144, sir."
        pc.delete(f"/api/lan/devices/{pc.get('/api/lan/status').json()['devices'][0]['id']}")
        with pytest.raises(ConnectionClosed) as ex:
            ws.send(json.dumps({"type": "text", "text": "What is 2 * 2?"}))
            for _ in range(50):
                ws.recv(10)
        assert ex.value.rcvd is not None and ex.value.rcvd.code == 4401, ex.value


# -- following the PC's address (phone hotspot / router gives it a new one) -----------------

def test_sharing_follows_a_new_address(lan, monkeypatch):
    pc, server, _ = lan
    new_ip = "192.168.77.8"
    monkeypatch.setattr(LanServer, "_ips", lambda self: [new_ip])

    async def follow():
        return await server.follow_network()

    assert pc.portal.call(follow) == "restarted"
    st = pc.get("/api/lan/status").json()
    assert st["running"] and st["url"] == f"https://{new_ip}:{server.port}" and not st["address_changed"]
    assert pc.portal.call(follow) is None  # nothing to do while the address stays the same


def test_sharing_waits_for_a_network_and_never_starts_when_off(app_client, monkeypatch):
    server = app_client.app.app.state.lan
    server.bind_host = "127.0.0.1"
    server.port = _free_port()

    async def follow():
        return await server.follow_network()

    portal = app_client.portal
    assert portal.call(follow) is None  # turned off: nothing happens
    server.store.set_setting("lan_enabled", True)
    monkeypatch.setattr(LanServer, "_ips", lambda self: [])
    assert portal.call(follow) is None and not server.running  # no network yet
    monkeypatch.setattr(LanServer, "_ips", lambda self: [FAKE_IP])
    assert portal.call(follow) == "started" and server.running
    app_client.put("/api/lan/enabled", json={"enabled": False})

"""Spotify (backend/actions/spotify.py) against a fake Spotify server: no network, no real account.

What is checked: the PKCE login and its single-use state, that only the plan (not the name or
e-mail) is stored, playing a track / playlist / Liked Songs on this PC's Spotify app, starting
the app when no player is open, reporting success only when Spotify says it is playing,
Premium-only errors, and the fallback to search when Spotify is not connected.
"""
import json
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from backend.actions.spotify import Spotify, SpotifyError, _pick_device, redirect_uri
from backend.memory.store import Store

CID = "0123456789abcdef0123456789abcdef"


class FakeSpotify:
    def __init__(self):
        self.devices = [{"id": "pc1", "name": "MY-PC", "type": "Computer", "is_active": False}]
        self.player = {}
        self.calls = []
        self.premium = True
        self.play_takes = True

    def __call__(self, req: httpx.Request) -> httpx.Response:
        path, q = req.url.path, dict(req.url.params)
        self.calls.append((req.method, path, q, req.content.decode() if req.content else ""))
        if path == "/api/token":
            form = parse_qs(req.content.decode())
            if form.get("code", [""])[0] == "bad":
                return httpx.Response(400, json={"error": "invalid_grant"})
            return httpx.Response(200, json={"access_token": "AT", "expires_in": 3600, "refresh_token": "RT",
                                             "scope": "x"})
        if path == "/v1/me":  # without user-read-private, Spotify leaves out product / email / country
            return httpx.Response(200, json={"display_name": "Someone", "id": "u1"})
        if path == "/v1/me/player/devices":
            return httpx.Response(200, json={"devices": self.devices})
        if path == "/v1/search":
            kind = q["type"]
            item = {"track": {"uri": "spotify:track:T1", "name": "Believer", "artists": [{"name": "Imagine Dragons"}]},
                    "playlist": {"uri": "spotify:playlist:P1", "name": "Telugu Hits", "owner": {"display_name": "S"}},
                    }.get(kind)
            return httpx.Response(200, json={kind + "s": {"items": [item] if item else []}})
        if path == "/v1/me/tracks" and req.method == "GET":
            return httpx.Response(200, json={"items": [{"track": {"uri": f"spotify:track:L{i}"}} for i in range(3)]})
        if path == "/v1/me/player/play":
            if not self.premium:
                return httpx.Response(403, json={"error": {"status": 403, "reason": "PREMIUM_REQUIRED"}})
            if self.play_takes:
                body = json.loads(req.content or b"{}")
                uri = (body.get("uris") or [""])[0]
                self.player = {"is_playing": True, "item": {"uri": uri or "spotify:track:X", "name": "Believer",
                                                            "artists": [{"name": "Imagine Dragons"}]},
                               "context": {"uri": body.get("context_uri", "")}}
            return httpx.Response(204)
        if path == "/v1/me/player/shuffle":
            self.player["shuffle_state"] = q["state"] == "true"
            return httpx.Response(204)
        if path in ("/v1/me/player", "/v1/me/player/currently-playing"):
            return httpx.Response(200, json=self.player) if self.player else httpx.Response(204)
        return httpx.Response(404, json={"error": {"status": 404}})


@pytest.fixture
def fake():
    return FakeSpotify()


@pytest.fixture
def sp(tmp_path, fake):
    started = []
    s = Spotify(Store(tmp_path / "t.db"), 8765, lambda: httpx.Client(transport=httpx.MockTransport(fake)),
                lambda: started.append(1), sleep=lambda s: None)
    s.started = started
    s.set_client_id(CID)
    return s


def _connect(sp):
    url = sp.login_url()
    state = parse_qs(urlparse(url).query)["state"][0]
    return sp.finish_login("good", state)


def test_login_url_uses_pkce_and_the_loopback_redirect(sp):
    q = parse_qs(urlparse(sp.login_url()).query)
    assert q["client_id"] == [CID] and q["code_challenge_method"] == ["S256"] and q["code_challenge"][0]
    assert q["redirect_uri"] == [redirect_uri(8765)] == ["http://127.0.0.1:8765/spotify/callback"]
    assert "client_secret" not in q


def test_login_state_is_single_use_and_only_the_plan_is_kept(sp):
    url = sp.login_url()
    state = parse_qs(urlparse(url).query)["state"][0]
    with pytest.raises(SpotifyError):
        sp.finish_login("good", "made-up-state")
    assert sp.finish_login("good", state)["premium"] is None  # the plan is not shared: unknown, not "Free"
    assert sp.connected and sp.status()["premium"] is None
    assert sp.store.get_setting("spotify_account", None) == {"product": ""}  # no name, no e-mail
    with pytest.raises(SpotifyError):
        sp.finish_login("good", state)  # already used


def test_client_id_is_checked(sp):
    with pytest.raises(SpotifyError):
        sp.set_client_id("not an id")


def test_play_a_track_is_verified_with_spotify(sp, fake):
    _connect(sp)
    r = sp.play("believer song")
    assert r["kind"] == "track" and r["title"] == "Believer" and r["verified"] is True
    play = next(c for c in fake.calls if c[1] == "/v1/me/player/play")
    assert play[2]["device_id"] == "pc1" and json.loads(play[3]) == {"uris": ["spotify:track:T1"]}
    search = next(c for c in fake.calls if c[1] == "/v1/search")
    assert search[2]["q"] == "believer"  # "song" is not a search word


def test_play_a_playlist_uses_its_context(sp, fake):
    _connect(sp)
    r = sp.play("telugu hits playlist")
    assert r["kind"] == "playlist" and r["verified"] is True
    play = next(c for c in fake.calls if c[1] == "/v1/me/player/play")
    assert json.loads(play[3]) == {"context_uri": "spotify:playlist:P1"}


def test_liked_songs_play_shuffled(sp, fake):
    _connect(sp)
    r = sp.play(liked=True, shuffle=True)
    assert r["kind"] == "liked" and r["verified"] is True
    assert any(c[1] == "/v1/me/player/shuffle" and c[2]["state"] == "true" for c in fake.calls)


def test_starts_the_spotify_app_when_no_player_is_open(sp, fake):
    _connect(sp)
    devices, fake.devices = fake.devices, []
    real = fake.__call__

    def later(req):
        if req.url.path == "/v1/me/player/devices" and sp.started:
            fake.devices = devices  # the app came up
        return real(req)

    sp._client = lambda: httpx.Client(transport=httpx.MockTransport(later))
    assert sp.play("believer")["verified"] is True and sp.started == [1]


def test_not_reported_as_playing_unless_spotify_says_so(sp, fake):
    _connect(sp)
    fake.play_takes = False
    r = sp.play("believer")
    assert r["verified"] is False


def test_free_accounts_get_the_premium_message(sp, fake):
    fake.premium = False
    _connect(sp)
    with pytest.raises(SpotifyError) as e:
        sp.play("believer")
    assert e.value.code == "spotify_premium"


def test_pick_device_prefers_this_pc():
    import socket

    me = {"id": "a", "name": socket.gethostname(), "type": "Computer"}
    other = {"id": "b", "name": "Phone", "type": "Smartphone", "is_active": True}
    assert _pick_device([other, me])["id"] == "a"
    assert _pick_device([other])["id"] == "b"
    assert _pick_device([]) is None


def test_voice_action_plays_when_connected_and_searches_when_not(tmp_path, fake, monkeypatch):
    from backend.actions import phrases, system
    from backend.actions.catalog import register_device_actions
    from backend.actions.media import LocalPlayer, MediaActions, MusicLibrary
    from backend.tools.registry import ToolRegistry

    monkeypatch.setattr(system, "spotify_open", lambda q: {"where": "app", "query": q, "verified": True,
                                                            "verification": "Spotify started"})
    reg = ToolRegistry(Store(tmp_path / "r.db"))
    d = register_device_actions(reg, MediaActions(MusicLibrary(lambda: []), LocalPlayer()))
    d.spotify = Spotify(reg.store, 8765, lambda: httpx.Client(transport=httpx.MockTransport(fake)),
                        lambda: None, sleep=lambda s: None)
    reg.store.set_setting("youtube_enabled", True)
    out = reg.request("spotify_open", {"query": "believer"})
    assert out["status"] == "ok" and out["result"]["mode"] == "search"  # not connected yet
    d.spotify.set_client_id(CID)
    _connect(d.spotify)
    out = reg.request("spotify_open", {"query": "believer"})
    assert out["status"] == "ok" and out["result"]["mode"] == "play"
    assert phrases.phrase("spotify_open", out, "en") == "Playing Believer by Imagine Dragons on Spotify."
    out = reg.request("spotify_open", {"query": "my liked songs"})
    assert phrases.phrase("spotify_open", out, "en") == "Playing your Liked Songs on Spotify, shuffled."
    assert phrases.phrase("spotify_now_playing", reg.request("spotify_now_playing"), "en").startswith("On Spotify")


def test_the_callback_path_needs_no_token_but_the_api_does():
    from backend.security.guard import check_request

    nav = {"host": "127.0.0.1:8765", "sec-fetch-site": "cross-site"}
    assert check_request(nav, "/spotify/callback", [], "tok") is None
    assert check_request(nav, "/api/spotify/connect", [], "tok") is not None


@pytest.mark.parametrize("text,tool,args", [
    ("play believer on spotify", "spotify_open", {"query": "believer"}),
    ("play my liked songs on spotify", "spotify_open", {"query": "my liked songs"}),
    ("spotify lo believer pettu", "spotify_open", {"query": "believer"}),
    ("what is playing on spotify", "spotify_now_playing", {}),
    ("turn off shuffle on spotify", "spotify_shuffle", {"on": False}),
    ("shuffle spotify", "spotify_shuffle", {"on": True}),
    ("like this song on spotify", "spotify_like", {}),
    ("open spotify", "open_app", {"app": "spotify"}),
])
def test_spotify_voice_commands(text, tool, args):
    from backend.actions.router import RouteContext, route_rules

    it = route_rules(text, RouteContext(player_active=True))
    assert (it.tool, it.args) == (tool, args)

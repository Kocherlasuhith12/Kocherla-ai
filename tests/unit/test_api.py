"""API behaviour with the real app wiring (SQLite, router, guard). No LLM calls."""


def test_health_open_and_api_requires_token(app_client):
    assert app_client.get("/health").json()["status"] == "ok"
    r = app_client.get("/api/status", headers={"Authorization": "Bearer wrong"})
    assert r.status_code == 403


def test_status_reports_missing_speech_honestly(app_client):
    s = app_client.get("/api/status").json()
    assert s["speech"]["stt_installed"] is False
    assert {p["provider"] for p in s["providers"]} >= {"ollama", "llamacpp", "lmstudio", "openvino"}


def test_speech_endpoints_fail_clearly_without_models(app_client):
    r = app_client.post("/api/speech/speak", json={"text": "hello"})
    assert r.status_code == 503 and "no installed voice" in r.json()["detail"]


def test_speech_catalog_marks_licences(app_client):
    items = {m["id"]: m for m in app_client.get("/api/speech/models").json()}
    assert items["te_IN-padmavathi-medium"]["redistributable"] is True
    assert items["hi_IN-priyamvada-medium"]["redistributable"] is False
    assert app_client.delete("/api/speech/models/whisper-small").status_code == 400  # needs confirm=true


def test_memory_crud_and_toggle(app_client):
    m = app_client.post("/api/memory", json={"text": "I prefer Telugu", "category": "preference"}).json()
    assert app_client.get("/api/memory").json()["items"][0]["id"] == m["id"]
    app_client.put(f"/api/memory/{m['id']}", json={"text": "I prefer Hindi"})
    assert app_client.get("/api/memory").json()["items"][0]["text"] == "I prefer Hindi"
    app_client.put("/api/memory-settings", json={"enabled": False})
    assert app_client.get("/api/memory").json()["enabled"] is False
    assert app_client.delete(f"/api/memory/{m['id']}").json()["deleted"] is True


def test_tool_confirmation_flow_and_audit(app_client):
    r = app_client.post("/api/tools/request", json={"tool": "calculate", "args": {"expression": "6*7"}}).json()
    assert r["result"]["result"] == 42
    p = app_client.post("/api/tools/request", json={"tool": "move_file", "args": {"src": "a.txt", "dst": "b.txt"}}).json()
    assert p["status"] == "needs_confirmation"
    d = app_client.post("/api/tools/confirm", json={"action_id": p["action_id"], "approve": False}).json()
    assert d["status"] == "declined"
    statuses = [a["status"] for a in app_client.get("/api/tools/audit").json()]
    assert statuses[:3] == ["declined", "pending_confirmation", "ok"]
    assert app_client.post("/api/tools/request", json={"tool": "shell", "args": {}}).status_code == 400


def test_tool_settings_reject_whole_drive(app_client):
    r = app_client.put("/api/tools/settings", json={"approved_folders": ["C:\\"]})
    assert r.status_code == 400


def test_privacy_erase_requires_explicit_confirmation(app_client):
    app_client.post("/api/memory", json={"text": "secret"})
    assert app_client.post("/api/privacy/erase").status_code == 400
    assert app_client.post("/api/privacy/erase?confirm=ERASE").json()["erased"]
    assert app_client.get("/api/memory").json()["items"] == []


def test_language_detect_endpoint(app_client):
    r = app_client.post("/api/language/detect", json={"text": "Mujhe Python ka ek program explain karo."}).json()
    assert r["language"] == "hi" and r["transliterated"] and r["code_switched"]


def test_tool_server_openapi_lists_operations(app_client):
    spec = app_client.get("/tools-api/openapi.json").json()
    ops = {op["operationId"] for path in spec["paths"].values() for op in path.values()}
    assert {"get_time", "calculate", "open_app", "remember", "recall"} <= ops


def test_voice_ws_handshake_and_text_turn_without_models(app_client):
    # The WS test client ignores base_url, so send a loopback Host like a real browser would.
    with app_client.websocket_connect("/ws/voice", headers={"host": "127.0.0.1:8765"}) as ws:
        ready = ws.receive_json()
        assert ready["type"] == "ready" and ready["stt_installed"] is False
        assert ws.receive_json() == {"type": "state", "state": "idle", "wake": True, "awake": False}
        ws.send_json({"type": "text", "text": "What is 12 * 12?"})
        events = []
        while True:
            e = ws.receive_json()
            events.append(e)
            if e["type"] == "assistant_done":
                break
        kinds = [e["type"] for e in events]
        assert "transcript" in kinds and "tool" in kinds
        assert next(e for e in events if e["type"] == "assistant_done")["text"] == "12 * 12 equals 144, sir."
        # no voice installed in the temp dir -> honest text-only notice, no fake audio
        assert any(e["type"] == "notice" for e in events)


def test_the_page_is_never_served_from_a_stale_cache(app_client):
    from backend.main import UI_DIST

    if not (UI_DIST / "index.html").exists():
        return  # no built interface in this checkout
    for path in ("/", "/#overlay", "/tools"):
        r = app_client.get(path)
        assert r.status_code == 200 and r.headers["cache-control"] == "no-cache"


def test_wake_sound_is_the_users_own_file_or_404(app_client):
    from pathlib import Path

    assert app_client.get("/api/sounds/wake").status_code == 404  # none yet: the page plays its chirp
    folder = Path(app_client.get("/api/status").json()["data_dir"]) / "sounds"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "wake.mp3").write_bytes(b"ID3fake")
    r = app_client.get("/api/sounds/wake")
    assert r.status_code == 200 and r.content == b"ID3fake" and r.headers["content-type"] == "audio/mpeg"
    for name in ("off", "Wake", "wake.mp3", "..%5Capi_token"):  # fixed names only
        assert app_client.get(f"/api/sounds/{name}").status_code == 404
    r = app_client.get("/api/sounds/..%2Fkocherla.db")  # no sound: any unknown address shows the page, or nothing
    assert r.status_code == 404 or r.headers["content-type"].startswith("text/html")

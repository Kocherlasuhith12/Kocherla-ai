"""Backend for the Reminders & Alarms, Notes, Routines pages and the music player bar."""
from __future__ import annotations

import sqlite3
import time

import pytest

from backend.actions.catalog import register_device_actions
from backend.actions.media import LocalPlayer, MediaActions, MusicLibrary
from backend.actions.routines import DEFAULT_ROUTINES
from backend.memory.store import Store
from backend.tools.registry import ToolRegistry


@pytest.fixture
def reg(tmp_path):
    r = ToolRegistry(Store(tmp_path / "t.db"))
    register_device_actions(r, MediaActions(MusicLibrary(lambda: []), LocalPlayer()))
    return r


# -- storage ------------------------------------------------------------------------------------------
def test_old_database_gets_the_new_columns_and_keeps_its_rows(tmp_path):
    db = tmp_path / "old.db"
    con = sqlite3.connect(db)
    con.executescript(
        "CREATE TABLE notes (id TEXT PRIMARY KEY, title TEXT, body TEXT, created_at REAL);"
        "CREATE TABLE reminders (id TEXT PRIMARY KEY, text TEXT, due_at REAL, created_at REAL, fired INTEGER DEFAULT 0);"
        "INSERT INTO notes VALUES ('n1', 'old note', 'body', 1.0);"
        "INSERT INTO reminders VALUES ('r1', 'call Amma', 2e9, 1.0, 0);"
    )
    con.commit()
    con.close()
    s = Store(db)
    assert s.get_reminder("r1")["kind"] == "reminder"  # rows from before kinds existed are reminders
    assert s.get_note("n1")["title"] == "old note"
    assert s.update_note("n1", body="new body")["updated_at"] is not None
    Store(db)  # opening it again must not try to add the columns twice


def test_alarms_timers_and_reminders_are_stored_with_their_kind(reg):
    assert reg.request("set_alarm", {"at": "06:30", "label": "gym"})["status"] == "ok"
    assert reg.request("set_timer", {"minutes": 5})["status"] == "ok"
    assert reg.request("set_reminder", {"text": "call Amma", "minutes": 20})["status"] == "ok"
    kinds = {r["text"]: r["kind"] for r in reg.store.list_reminders()}
    assert kinds == {"gym": "alarm", "Timer": "timer", "call Amma": "reminder"}


# -- reminders API -------------------------------------------------------------------------------------
def test_reminders_page_can_cancel_and_clear_history(app_client):
    r = app_client.post("/api/tools/request", json={"tool": "set_alarm", "args": {"at": "07:00", "label": ""}}).json()
    assert r["status"] == "ok"
    rid = r["result"]["id"]
    items = app_client.get("/api/reminders").json()
    assert [(x["id"], x["kind"], x["fired"]) for x in items] == [(rid, "alarm", 0)]

    assert app_client.delete(f"/api/reminders/{rid}").json() == {"deleted": True}
    assert app_client.get("/api/reminders").json() == []
    assert app_client.delete(f"/api/reminders/{rid}").json() == {"deleted": False}
    audit = app_client.get("/api/tools/audit").json()
    assert audit[0]["tool"] == "cancel_reminder" and audit[0]["origin"] == "ui" and "cancelled" in audit[0]["result"]

    # one that has gone off, one still to come: "clear history" removes only the first
    store = app_client.app.app.state.services.store  # app_client.app is the LocalGuard around the FastAPI app
    past = store.add_reminder("tea", time.time() - 5, kind="timer")
    future = store.add_reminder("meeting", time.time() + 3600)
    store.due_reminders()  # the app's own reminder loop may have fired it already
    assert store.get_reminder(past["id"])["fired"] == 1 and store.get_reminder(future["id"])["fired"] == 0
    assert app_client.delete("/api/reminders").status_code == 400  # needs ?past=true
    assert app_client.delete("/api/reminders?past=true").json() == {"deleted": 1}
    assert [x["id"] for x in app_client.get("/api/reminders").json()] == [future["id"]]


def test_reminder_from_the_page_is_validated(app_client):
    bad = app_client.post("/api/tools/request", json={"tool": "set_reminder", "args": {"text": "x", "minutes": 0}}).json()
    assert bad["status"] == "error"
    assert app_client.post("/api/tools/request", json={"tool": "set_alarm", "args": {"at": "25:00"}}).json()["code"] == "bad_args"
    assert app_client.get("/api/reminders").json() == []


# -- notes API -----------------------------------------------------------------------------------------
def test_notes_page_adds_edits_and_deletes(app_client):
    assert app_client.post("/api/notes", json={"title": " ", "body": ""}).status_code == 400
    assert app_client.post("/api/notes", json={"title": "x" * 201}).status_code == 400
    assert app_client.post("/api/notes", json={"body": "y" * 20001}).status_code == 400

    a = app_client.post("/api/notes", json={"title": " Shopping ", "body": " milk\neggs "}).json()
    assert (a["title"], a["body"]) == ("Shopping", "milk\neggs")
    b = app_client.post("/api/notes", json={"body": "call the bank tomorrow\nabout the card"}).json()
    assert b["title"] == "call the bank tomorrow"  # a note without a title is named after its first line

    assert app_client.patch(f"/api/notes/{a['id']}", json={"title": ""}).status_code == 400
    assert app_client.patch("/api/notes/nope", json={"body": "z"}).status_code == 404
    e = app_client.patch(f"/api/notes/{a['id']}", json={"body": "milk, eggs, bread"}).json()
    assert (e["title"], e["body"]) == ("Shopping", "milk, eggs, bread")
    assert [n["id"] for n in app_client.get("/api/notes").json()] == [a["id"], b["id"]]  # last edited first

    assert app_client.delete(f"/api/notes/{a['id']}").json() == {"deleted": True}
    assert [n["id"] for n in app_client.get("/api/notes").json()] == [b["id"]]
    tools = [x["tool"] for x in app_client.get("/api/tools/audit").json()]
    assert tools[:2] == ["delete_note", "create_note"]


# -- routines API --------------------------------------------------------------------------------------
def test_routines_page_edits_runs_and_resets(app_client):
    assert [r["id"] for r in app_client.get("/api/routines").json()] == [r["id"] for r in DEFAULT_ROUTINES]
    mine = {"id": "time_check", "name": "Time Check", "enabled": True, "triggers": ["time check", "టైమ్ చెక్"],
            "steps": [{"say": {"en": "Here is the time.", "te": "సమయం ఇది."}}, {"tool": "get_time", "args": {}}]}
    saved = app_client.put("/api/routines", json=[mine]).json()
    assert [r["id"] for r in saved] == ["time_check"]
    # a step the routine engine refuses is not saved
    bad = {**mine, "steps": [{"tool": "run_routine", "args": {"routine": "time_check"}}]}
    assert app_client.put("/api/routines", json=[bad]).status_code == 400

    run = app_client.post("/api/routines/time_check/run").json()
    assert run["status"] == "ok" and run["result"]["steps"][1]["status"] == "ok"

    assert [r["id"] for r in app_client.post("/api/routines/reset").json()] == [r["id"] for r in DEFAULT_ROUTINES]


def test_player_bar_status_when_nothing_plays(app_client):
    s = app_client.get("/api/media/status").json()
    assert s["state"] == "stopped" and s["track"] is None

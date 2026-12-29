import pytest

from backend.memory.store import Store
from backend.tools.registry import ToolError, ToolRegistry, safe_eval
from backend.voice.intents import parse_intent


@pytest.mark.parametrize("text,kind,tool", [
    ("What time is it?", "tool", "get_time"),
    ("time enta?", "tool", "get_time"),
    ("ఇప్పుడు టైం ఎంత?", "tool", "get_time"),
    ("अभी कितने बजे हैं?", "tool", "get_time"),
    ("Open notepad", "tool", "open_app"),
    ("notepad open cheyyi", "tool", "open_app"),
    ("calculator kholo", "tool", "open_app"),
    ("Remind me in 10 minutes to drink water", "tool", "set_reminder"),
    ("Take a note buy milk and eggs", "tool", "create_note"),
    ("What is 23 * 47?", "tool", "calculate"),
    ("Remember that my favourite colour is blue", "remember", None),
    ("naa birthday March 5, gurtupettuko", "remember", None),
    ("मेरा नाम श्रवण है, याद रखना", "remember", None),
    ("avunu", "confirm", None),
    ("haan", "confirm", None),
    ("vaddu", "deny", None),
    ("stop", "stop", None),
    ("ఆపు", "stop", None),
])
def test_intents(text, kind, tool):
    i = parse_intent(text)
    assert i is not None, text
    assert i.kind == kind and i.tool == tool


@pytest.mark.parametrize("text", [
    "What is artificial intelligence?", "Tell me about the history of Hyderabad",
    "Naaku Python lo oka program explain cheyyi", "Is it okay to open a bank account online?",
])
def test_conversation_is_not_a_command(text):
    assert parse_intent(text) is None


def test_reminder_hours():
    assert parse_intent("remind me in 2 hours to call mom").args["minutes"] == 120


def test_safe_eval():
    assert safe_eval("2 + 3 * 4") == 14
    assert safe_eval("2^10") == 1024
    for bad in ["__import__('os')", "open('x')", "9**999999", "a+1"]:
        with pytest.raises((ToolError, SyntaxError)):
            safe_eval(bad)


@pytest.fixture
def reg(tmp_path):
    return ToolRegistry(Store(tmp_path / "t.db"))


def test_sensitive_tool_requires_confirmation_and_is_audited(reg):
    r = reg.request("move_file", {"src": "a.txt", "dst": "b.txt"})
    assert r["status"] == "needs_confirmation"
    out = reg.confirm(r["action_id"], approve=True)
    assert out["status"] == "error"  # outside the approved folders
    statuses = [e["status"] for e in reg.store.audit_entries()]
    assert statuses == ["error", "pending_confirmation"]


def test_opening_an_app_does_not_ask_but_only_approved_apps_open(reg):
    r = reg.request("open_app", {"app": "not_allowed_app"})
    assert r["status"] == "error" and r["code"] in ("app_missing", "app_disabled")
    assert [e["status"] for e in reg.store.audit_entries()] == ["error"]


def test_decline_and_unknown(reg):
    r = reg.request("move_file", {"src": "a", "dst": "b"})
    assert reg.confirm(r["action_id"], approve=False)["status"] == "declined"
    with pytest.raises(ToolError):
        reg.confirm(r["action_id"])
    with pytest.raises(ToolError):
        reg.request("run_shell", {"cmd": "del *"})


def test_file_tools_confined_to_approved_folders(reg, tmp_path):
    ok = tmp_path / "ok"
    ok.mkdir()
    (ok / "report.txt").write_text("x")
    reg.store.set_setting("approved_folders", [str(ok)])
    assert reg.request("search_files", {"query": "report"})["result"]["results"]
    r = reg.request("move_file", {"src": str(ok / "report.txt"), "dst": str(tmp_path / "escape.txt")})
    out = reg.confirm(r["action_id"])
    assert out["status"] == "error" and "outside" in out["error"]
    assert (ok / "report.txt").exists()


def test_memory_store_and_retrieval(tmp_path):
    s = Store(tmp_path / "m.db")
    s.add_memory("User prefers replies in Telugu", category="preference")
    s.add_memory("User's sister lives in Vijayawada")
    s.add_memory("Favourite programming language is Python")
    rel = s.relevant_memories("where does my sister live")
    assert rel[0] == "User prefers replies in Telugu"
    assert "User's sister lives in Vijayawada" in rel
    mid = s.list_memories()[0]["id"]
    assert s.delete_memory(mid)
    s.erase_all()
    assert s.list_memories() == []

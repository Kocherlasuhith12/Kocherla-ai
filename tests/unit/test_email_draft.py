"""Email drafts: routing, recipient lookup, the model's reply, the compose link and the API.
Nothing here opens a browser or sends anything (conftest forbids it)."""
import asyncio
import types
import urllib.parse

import pytest

from backend.actions import email_draft, system
from backend.actions.router import RouteContext, route_rules


REAL_OPEN_GMAIL, REAL_OPEN_MAILTO = system.open_gmail, system.open_mailto  # conftest guards them per test


def routed(text):
    it = route_rules(text, RouteContext())
    return it and (it.tool if it.kind == "tool" else it.kind, it.args)


@pytest.mark.parametrize("text,to,about", [
    ("send an email to my boss saying that I cannot come to work because I'm sick", "my boss",
     "that I cannot come to work because I'm sick"),
    ("Hey Kocherla, write an email to Ravi about the project update", "Ravi", "the project update"),
    ("email Ravi that the meeting moved to 4 pm", "Ravi", "the meeting moved to 4 pm"),
    ("send an email to my boss saying I am sick and I will be back tomorrow", "my boss",
     "I am sick and I will be back tomorrow"),  # "and" stays in the message, not a second command
    ("బాస్ కి మెయిల్ పంపు నేను ఈరోజు రాలేను", "బాస్", "నేను ఈరోజు రాలేను"),
    ("నేను ఈరోజు రాలేను అని బాస్ కి మెయిల్ పంపు", "బాస్", "నేను ఈరోజు రాలేను"),
    ("boss ko email bhejo ki main aaj nahi aaunga", "boss", "main aaj nahi aaunga"),
    ("बॉस को ईमेल भेजो कि मैं आज नहीं आऊँगा", "बॉस", "मैं आज नहीं आऊँगा"),
])
def test_email_requests_route_to_a_draft(text, to, about):
    assert routed(text) == ("email_draft", {"to": to, "about": about})


@pytest.mark.parametrize("text", ["open gmail", "what is email", "check my email", "send a WhatsApp to Amma: hi"])
def test_other_sentences_are_not_drafts(text):
    r = routed(text)
    assert r is None or r[0] != "email_draft"


def test_recipient_from_contacts_or_spoken_address():
    saved = [{"name": "Boss", "aliases": "Manager", "phone": "", "email": "boss@example.com"},
             {"name": "Ravi", "aliases": "", "phone": "919876543210", "email": ""}]
    assert email_draft.resolve_recipient(saved, "my boss") == {"name": "Boss", "email": "boss@example.com", "known": True}
    assert email_draft.resolve_recipient(saved, "manager")["email"] == "boss@example.com"
    assert email_draft.resolve_recipient(saved, "Ravi") == {"name": "Ravi", "email": "", "known": True}
    assert email_draft.resolve_recipient(saved, "ravi at gmail dot com")["email"] == "ravi@gmail.com"
    assert email_draft.resolve_recipient([], "my teacher") == {"name": "Teacher", "email": "", "known": False}


def test_bad_addresses_are_refused():
    for bad in ("boss", "a@b", "x@@y.com", "a..b@x.com"):
        with pytest.raises(ValueError):
            email_draft.normalise_email(bad)


def test_model_reply_parsing():
    j = '```json\n{"subject": "Out Sick Today", "body": "Hi,\\n\\nI am not feeling well.\\n\\nThanks,"}\n```'
    assert email_draft.parse_draft(j) == {"subject": "Out Sick Today", "body": "Hi,\n\nI am not feeling well.\n\nThanks,"}
    assert email_draft.parse_draft("Subject: Late\nHi,\nI'll be late.") == {"subject": "Late", "body": "Hi,\nI'll be late."}
    assert email_draft.parse_draft("")["body"] == ""


def test_prompt_language_and_name():
    sys_en = email_draft.draft_prompt("Boss", "sick", "send an email to my boss saying I'm sick")[0][1]
    assert "Write in English" in sys_en and "no name" in sys_en
    sys_te = email_draft.draft_prompt("Boss", "sick", "send a telugu email to boss saying sick", "Ryan")[0][1]
    assert "Write in Telugu" in sys_te and "Ryan" in sys_te


def test_compose_links():
    url = email_draft.compose_url("boss@example.com", "Out Sick Today", "Hi,\nI am sick & home.")
    p = urllib.parse.urlparse(url)
    q = urllib.parse.parse_qs(p.query)
    assert url.startswith("https://mail.google.com/mail/?")
    assert q == {"view": ["cm"], "fs": ["1"], "to": ["boss@example.com"], "su": ["Out Sick Today"],
                 "body": ["Hi,\nI am sick & home."]}
    assert email_draft.compose_url("a@b.com", "S", "B", "mail") == "mailto:a@b.com?subject=S&body=B"


def test_openers_take_only_their_own_links():
    for bad in ("https://evil.example/mail/", "file:///C:/x", "mailto:a@b.com"):
        with pytest.raises(system.ActionError):
            REAL_OPEN_GMAIL("default", bad)
    with pytest.raises(system.ActionError):
        REAL_OPEN_MAILTO("https://mail.google.com/mail/")


def test_compose_api_opens_gmail_and_logs_only_the_address(app_client, monkeypatch):
    seen = []

    def fake_open(browser, url):
        seen.append(url)
        return {"verified": True, "verification": "a Gmail window is showing"}

    monkeypatch.setattr(system, "open_gmail", fake_open)
    r = app_client.post("/api/email/compose", json={"to": "Boss@Example.com", "subject": "Out Sick Today",
                                                    "body": "Hi,\nI am sick."})
    assert r.status_code == 200 and r.json()["verified"] is True
    assert seen and "to=boss%40example.com" in seen[0] and "su=Out%20Sick%20Today" in seen[0]
    audit = app_client.get("/api/tools/audit").json()
    rows = audit if isinstance(audit, list) else audit.get("entries", audit.get("items", []))
    row = next(r for r in rows if r["tool"] == "email_compose")
    assert "boss@example.com" in str(row["args"]) and "sick" not in str(row)
    assert app_client.post("/api/email/compose", json={"to": "boss", "body": "x"}).status_code == 400
    assert app_client.post("/api/email/compose", json={"to": "", "body": " "}).status_code == 400
    assert app_client.post("/api/email/compose", json={"body": "x", "app": "outlook"}).status_code == 400


def test_contacts_take_an_email_and_need_a_phone_or_email(app_client):
    c = app_client.post("/api/contacts", json={"name": "Boss", "email": "Boss@Example.com"}).json()
    assert c["email"] == "boss@example.com" and c["phone"] == ""
    assert app_client.post("/api/contacts", json={"name": "Nobody"}).status_code == 400
    assert app_client.post("/api/contacts", json={"name": "X", "email": "not-an-email"}).status_code == 400
    assert app_client.patch(f"/api/contacts/{c['id']}", json={"email": ""}).status_code == 400  # would leave neither
    c2 = app_client.patch(f"/api/contacts/{c['id']}", json={"phone": "98765 43210"}).json()
    assert c2["phone"] == "919876543210" and c2["email"] == "boss@example.com"


def test_whatsapp_refuses_a_contact_without_a_number(tmp_path):
    from backend.actions.catalog import register_device_actions
    from backend.actions.media import LocalPlayer, MediaActions, MusicLibrary
    from backend.memory.store import Store
    from backend.tools.registry import ToolRegistry

    reg = ToolRegistry(Store(tmp_path / "t.db"))
    register_device_actions(reg, MediaActions(MusicLibrary(lambda: []), LocalPlayer()))
    reg.store.add_contact("Boss", "", "", "boss@example.com")
    res = reg.request("whatsapp_send", {"contact": "Boss", "message": "hi"}, "test")
    if res["status"] == "needs_confirmation":
        res = reg.confirm(res["action_id"], True)
    assert res["status"] == "error" and res["code"] == "wa_no_phone"


def _session(model_reply: str, contacts: list[dict]):
    from backend.voice.session import Turn, VoiceSession

    events, replies, audits = [], [], []

    class Router:
        async def stream(self, msgs, opts, provider=None, model=None, request_id=None):
            events.append(("prompt", (msgs[0].content, msgs[1].content)))
            yield types.SimpleNamespace(provider="p", model="m"), types.SimpleNamespace(text=model_reply, done=False, metrics=None)
            yield types.SimpleNamespace(provider="p", model="m"), types.SimpleNamespace(text="", done=True, metrics={})

    store = types.SimpleNamespace(list_contacts=lambda: contacts, relevant_memories=lambda q: ["My name is Ryan"],
                                  audit=lambda *a: audits.append(a))
    vs = VoiceSession.__new__(VoiceSession)
    vs.s = types.SimpleNamespace(store=store, router=Router(), memory_enabled=True,
                                 settings=types.SimpleNamespace(num_ctx=2048, num_threads=4),
                                 monitor=types.SimpleNamespace(record_error=lambda *a: None))
    vs.cfg = types.SimpleNamespace(provider="auto", model=None)

    async def emit(kind, **k):
        events.append((kind, k))

    async def set_state(s):
        pass

    async def reply_fixed(text, lang, turn, user_text):
        replies.append(text)

    vs.emit, vs.set_state, vs._reply_fixed = emit, set_state, reply_fixed
    turn = Turn.__new__(Turn)
    turn.metrics = {}
    return vs, turn, events, replies, audits


def test_session_shows_the_draft_and_never_says_sent():
    vs, turn, events, replies, audits = _session(
        '{"subject": "Out Sick Today", "body": "Hi,\\n\\nI am not feeling well today.\\n\\nThanks,\\nRyan"}',
        [{"name": "Boss", "aliases": "", "phone": "", "email": "boss@example.com"}])
    asyncio.run(vs._email_draft({"to": "my boss", "about": "I'm sick"}, "en", turn,
                                "send an email to my boss saying I'm sick"))
    system_prompt, user_prompt = next(k for kind, k in events if kind == "prompt")
    assert "Ryan" in system_prompt and "I'm sick" in user_prompt
    card = next(k for kind, k in events if kind == "email_draft")
    assert card == {"to": "boss@example.com", "name": "Boss", "subject": "Out Sick Today",
                    "body": "Hi,\n\nI am not feeling well today.\n\nThanks,\nRyan"}
    assert replies == ["Here's a draft to Boss. Check it, then press Send to open it in Gmail."]
    assert "sent" not in replies[0].lower().replace("send", "")
    assert audits and audits[0][0] == "email_draft" and "not sent" in audits[0][3]


def test_the_name_comes_from_the_saved_memories(tmp_path):
    from backend.memory.store import Store

    vs, turn, events, replies, _ = _session('{"subject": "Hi", "body": "Hi,\\nSee you."}', [])
    vs.s.store = Store(tmp_path / "t.db")  # the real one: any saved memory used to stop the draft with an error
    vs.s.store.add_memory("Likes tea")
    vs.s.store.add_memory("My name is Ryan Reddy")
    asyncio.run(vs._email_draft({"to": "my teacher", "about": "see you"}, "en", turn, "x"))
    assert "Ryan Reddy" in next(k for kind, k in events if kind == "prompt")[0]
    assert any(kind == "email_draft" for kind, _ in events) and len(replies) == 1


def test_session_without_an_address_asks_for_one_and_handles_an_empty_reply():
    vs, turn, events, replies, _ = _session('{"subject": "Hi", "body": "Hi,\\nSee you."}', [])
    asyncio.run(vs._email_draft({"to": "my teacher", "about": "see you"}, "te", turn, "x"))
    assert next(k for kind, k in events if kind == "email_draft")["to"] == ""
    assert "To" in replies[0]
    vs, turn, events, replies, _ = _session("", [])
    asyncio.run(vs._email_draft({"to": "Ravi", "about": "x"}, "en", turn, "x"))
    assert not any(kind == "email_draft" for kind, _ in events)
    assert replies == ["I couldn't write the draft just now. Please try again."]

"""WhatsApp messages and contacts: rules, contact matching, the confirm-then-send flow, replies, API.

Nothing here opens WhatsApp or sends anything: system.whatsapp_send is replaced by a fake.
"""
import pytest

from backend.actions import contacts, phrases, system
from backend.actions.catalog import register_device_actions
from backend.actions.media import LocalPlayer, MediaActions, MusicLibrary
from backend.actions.router import RouteContext, route_rules
from backend.memory.store import Store
from backend.tools.registry import ToolRegistry


@pytest.fixture
def reg(tmp_path):
    r = ToolRegistry(Store(tmp_path / "t.db"))
    register_device_actions(r, MediaActions(MusicLibrary(lambda: []), LocalPlayer()))
    return r


@pytest.fixture
def sent(monkeypatch):
    out = []

    def fake(phone, text):
        out.append((phone, text))
        return {"sent_with": "send_button", "verified": True, "verification": "the message left WhatsApp's typing box"}

    monkeypatch.setattr(system, "whatsapp_send", fake)
    return out


# -- command rules ------------------------------------------------------------------------------------
SEND = [
    ("send a whatsapp to Amma: I'll be late", "Amma", "I'll be late"),
    ("send a whatsapp message to Ravi Kumar saying happy birthday!", "Ravi Kumar", "happy birthday!"),
    ("whatsapp Amma that I'll be late", "Amma", "I'll be late"),
    ("send a message to papa on whatsapp saying i reached home", "papa", "i reached home"),
    ("tell Ravi on whatsapp that the shop is open?", "Ravi", "the shop is open?"),
    ("send good morning to amma on whatsapp", "amma", "good morning"),
    # a message may hold words that are commands elsewhere
    ("whatsapp Amma that what time is it at home", "Amma", "what time is it at home"),
    ("send a whatsapp to ravi: open the door and set the table", "ravi", "open the door and set the table"),
    ("amma ki whatsapp lo nenu late avutha ani pampu", "amma", "nenu late avutha"),
    ("whatsapp lo ravi ki happy birthday ani pampu", "ravi", "happy birthday"),
    ("అమ్మకి వాట్సాప్‌లో నేను లేట్ అవుతాను అని పంపు", "అమ్మ", "నేను లేట్ అవుతాను"),
    ("రవి గారికి వాట్సాప్ లో హ్యాపీ బర్త్‌డే అని పంపు", "రవి", "హ్యాపీ బర్త్‌డే"),
    ("papa ko whatsapp karo ki ghar aa raha hoon", "papa", "ghar aa raha hoon"),
    ("ravi ko whatsapp pe happy birthday bhejo", "ravi", "happy birthday"),
    ("मम्मी को व्हाट्सएप पर भेजो कि मैं लेट हो जाऊँगा", "मम्मी", "मैं लेट हो जाऊँगा"),
    ("राजू को व्हाट्सएप पर नमस्ते भेजो", "राजू", "नमस्ते"),
    # "open whatsapp and …": the opening is part of sending, not a separate "open the app"
    ("open whatsapp and send hi to amma", "amma", "hi"),
    ("open whatsapp and send a message to amma saying I'm coming", "amma", "I'm coming"),
    ("open whatsapp and message nanna good morning", "nanna", "good morning"),
    ("వాట్సాప్ ఓపెన్ చేసి అమ్మకి హాయ్ అని పంపు", "అమ్మ", "హాయ్"),
    # more everyday ways of saying it
    ("send hi to amma in whatsapp", "amma", "hi"),
    ("on whatsapp send hello to nanna", "nanna", "hello"),
    ("send whatsapp message to amma hi", "amma", "hi"),
    ("text amma on whatsapp hi", "amma", "hi"),
    ("నాన్నకి వాట్సాప్ మెసేజ్ పంపు హాయ్", "నాన్న", "హాయ్"),
    ("papa ko whatsapp message bhejo ki main aa raha hoon", "papa", "main aa raha hoon"),
]


@pytest.mark.parametrize("text,contact", [
    ("send a message to amma on whatsapp", "amma"), ("send a whatsapp to amma", "amma"),
    ("send whatsapp message to nanna", "nanna"), ("open whatsapp and send a message to amma", "amma"),
    ("నాన్నకి వాట్సాప్ మెసేజ్ పంపు", "నాన్న"),
])
def test_whatsapp_with_no_message_is_still_a_whatsapp(text, contact):
    # "whatsapp" must not end up as the message "p" (once read as "whatsap" + "p")
    it = route_rules(text, RouteContext())
    assert it is not None and it.tool == "whatsapp_send" and it.args == {"contact": contact, "message": ""}, (text, it)


@pytest.mark.parametrize("text", [
    "Send hi to my WhatsApp.", "send a message on whatsapp", "whatsapp lo hi pampu", "व्हाट्सएप पर हाय भेजो",
])
def test_whatsapp_with_no_contact_asks_who(text, reg, sent):
    # Measured 2026-12-22: "Amma" was heard as "my"; the chat model then claimed "I've just sent" it.
    it = route_rules(text, RouteContext())
    assert it is not None and it.tool == "whatsapp_send" and it.args["contact"] == "", (text, it)
    res = reg.request("whatsapp_send", it.args)
    assert res["status"] == "error" and res["code"] == "wa_no_contact" and sent == []
    assert "nothing was sent" in phrases.phrase("whatsapp_send", res, "en")


def test_chat_model_is_told_it_cannot_act():
    from backend.multilingual.policy import build_system_prompt
    for lang in ("en", "te", "hi"):
        p = build_system_prompt(lang, "native", voice=True)
        assert "Never say or suggest that you sent, opened" in p


def test_whatsapp_with_no_message_asks_for_it(reg, sent):
    reg.request("contact_save", {"name": "Amma", "phone": "9876543210"})
    res = reg.request("whatsapp_send", {"contact": "amma", "message": ""})
    assert res["status"] == "error" and res["code"] == "wa_no_message" and sent == []
    assert phrases.phrase("whatsapp_send", res, "en").startswith("What should the message say?")


@pytest.mark.parametrize("text,contact,message", SEND)
def test_whatsapp_send_rules(text, contact, message):
    it = route_rules(text, RouteContext())
    assert it is not None and it.tool == "whatsapp_send", (text, it)
    assert it.args == {"contact": contact, "message": message}


@pytest.mark.parametrize("text,name,phone", [
    ("save Amma's number 98765 43210", "Amma", "9876543210"),
    ("save contact Ravi +44 7700 900123", "Ravi", "+447700900123"),
    ("add 9876543210 as papa", "papa", "9876543210"),
    ("amma number 9876543210 save cheyyi", "amma", "9876543210"),
    ("అమ్మ నంబర్ 9876543210 సేవ్ చేయి", "అమ్మ", "9876543210"),
    ("राजू का नंबर 9876543210 सेव करो", "राजू", "9876543210"),
])
def test_contact_save_rules(text, name, phone):
    it = route_rules(text, RouteContext())
    assert it is not None and it.tool == "contact_save" and it.args == {"name": name, "phone": phone}, (text, it)


@pytest.mark.parametrize("text", [
    "how do I use whatsapp", "my friend sent me a whatsapp yesterday", "is whatsapp free", "whatsapp is down today",
    "what is my number", "which is better, whatsapp or telegram", "వాట్సాప్ ఎలా వాడాలి", "व्हाट्सएप कैसे चलाते हैं",
])
def test_talk_about_whatsapp_is_not_a_message(text):
    it = route_rules(text, RouteContext())
    assert it is None or it.tool not in ("whatsapp_send", "contact_save"), (text, it)


def test_open_whatsapp_is_the_app():
    assert route_rules("open whatsapp", RouteContext()).args == {"app": "whatsapp"}


# -- contacts -------------------------------------------------------------------------------------------
@pytest.mark.parametrize("raw,want", [
    ("9876543210", "919876543210"), ("098765 43210", "919876543210"), ("+91 98765-43210", "919876543210"),
    ("+44 7700 900123", "447700900123"), ("0044 7700 900123", "447700900123"),
])
def test_normalise_phone(raw, want):
    assert contacts.normalise_phone(raw) == want


@pytest.mark.parametrize("raw", ["", "12345", "abc", "+0 123 456 789", "9" * 16])
def test_bad_phone_numbers(raw):
    with pytest.raises(contacts.ContactError):
        contacts.normalise_phone(raw)


def test_find_contact_by_any_name_script_and_suffix():
    cs = [{"id": "1", "name": "Amma", "aliases": "అమ్మ, अम्मा, Mom", "phone": "919876543210"},
          {"id": "2", "name": "Ravi Kumar", "aliases": "", "phone": "919800000001"},
          {"id": "3", "name": "Ravi Teja", "aliases": "", "phone": "919800000002"}]
    for said in ("amma", "Mom", "అమ్మ", "అమ్మకి", "अम्मा", "my amma", "Ammaa"):
        assert contacts.find_contact(cs, said)[0]["id"] == "1", said
    assert contacts.find_contact(cs, "ravi kumar")[0]["id"] == "2"
    c, others = contacts.find_contact(cs, "ravi")  # two Ravis: ask, never guess
    assert c is None and {x["id"] for x in others} == {"2", "3"}
    assert contacts.find_contact(cs[:2], "ravi")[0]["id"] == "2"  # only one Ravi: that one
    assert contacts.find_contact(cs, "bob") == (None, [])


# -- the engine: ask first, send only after yes ------------------------------------------------------------
def test_whatsapp_asks_first_and_sends_only_after_yes(reg, sent):
    reg.request("contact_save", {"name": "Amma", "phone": "98765 43210"})
    reg.store.update_contact(reg.store.list_contacts()[0]["id"], aliases="అమ్మ, अम्मा")
    res = reg.request("whatsapp_send", {"contact": "amma", "message": "I'll be late"})
    assert res["status"] == "needs_confirmation" and sent == []
    assert res["summary"] == "send “I'll be late” to Amma on WhatsApp"
    assert phrases.confirm_summary("whatsapp_send", res["args"], "en") == "send “I'll be late” to amma on WhatsApp"
    # "no" sends nothing
    assert reg.confirm(res["action_id"], approve=False)["status"] == "declined" and sent == []
    res = reg.request("whatsapp_send", {"contact": "అమ్మ", "message": "నేను లేట్ అవుతాను"})
    done = reg.confirm(res["action_id"], approve=True)
    assert done["status"] == "ok" and sent == [("919876543210", "నేను లేట్ అవుతాను")]
    assert phrases.phrase("whatsapp_send", done, "te") == "అమ్మకి వాట్సాప్‌లో పంపాను."
    assert phrases.phrase("whatsapp_send", done, "hi") == "अम्मा को व्हाट्सएप पर भेज दिया।"
    assert phrases.phrase("whatsapp_send", done, "en") == "Sent to Amma on WhatsApp."
    # the phone number is not written to the action history
    assert "9876543210" not in str([a for a in reg.store.audit_entries() if a["tool"] == "whatsapp_send"])


def test_unknown_or_unclear_contact_fails_without_asking(reg, sent):
    res = reg.request("whatsapp_send", {"contact": "bob", "message": "hi"})
    assert res["status"] == "error" and res["code"] == "contact_not_found" and sent == []
    assert "Contacts page" in phrases.phrase("whatsapp_send", res, "en")
    reg.request("contact_save", {"name": "Ravi Kumar", "phone": "9800000001"})
    reg.request("contact_save", {"name": "Ravi Teja", "phone": "9800000002"})
    res = reg.request("whatsapp_send", {"contact": "ravi", "message": "hi"})
    assert res["code"] == "contact_ambiguous" and sent == []


def test_message_still_in_the_box_is_not_reported_as_sent(reg, monkeypatch):
    monkeypatch.setattr(system, "whatsapp_send", lambda phone, text: {"sent_with": "send_button", "verified": False,
                                                                       "verification": "still in the typing box"})
    reg.request("contact_save", {"name": "Amma", "phone": "9876543210"})
    res = reg.confirm(reg.request("whatsapp_send", {"contact": "Amma", "message": "hi"})["action_id"])
    assert res["status"] == "unverified"
    assert "still in WhatsApp's typing box" in phrases.phrase("whatsapp_send", res, "en")


def test_whatsapp_not_ready_is_reported(reg, monkeypatch):
    def fail(phone, text):
        raise system.ActionError("no chat", "whatsapp_not_ready")

    monkeypatch.setattr(system, "whatsapp_send", fail)
    reg.request("contact_save", {"name": "Amma", "phone": "9876543210"})
    res = reg.confirm(reg.request("whatsapp_send", {"contact": "Amma", "message": "hi"})["action_id"])
    assert res["status"] == "error" and res["code"] == "whatsapp_not_ready"
    assert "nothing was sent" in phrases.phrase("whatsapp_send", res, "en")


def test_contact_save_adds_then_asks_before_changing_a_number(reg):
    res = reg.request("contact_save", {"name": "Amma", "phone": "98765 43210"})
    assert res["status"] == "ok" and res["result"]["action"] == "added"
    assert phrases.phrase("contact_save", res, "en") == "Saved Amma's number."
    # same number again: no question
    assert reg.request("contact_save", {"name": "amma", "phone": "+91 9876543210"})["status"] == "ok"
    # a different number for a saved name asks first
    res = reg.request("contact_save", {"name": "Amma", "phone": "9123456789"})
    assert res["status"] == "needs_confirmation"
    done = reg.confirm(res["action_id"])
    assert done["result"]["action"] == "updated" and reg.store.list_contacts()[0]["phone"] == "919123456789"
    assert len(reg.store.list_contacts()) == 1
    assert reg.request("contact_save", {"name": "x", "phone": "123"})["code"] == "bad_phone"


# -- whatsapp_send at the system level (fake WhatsApp window) ---------------------------------------------------
def test_system_whatsapp_send_rejects_bad_input_before_opening_anything(monkeypatch):
    real = _real_whatsapp_send
    monkeypatch.setattr(system, "IS_WINDOWS", True)
    opened = []
    monkeypatch.setattr(system.os, "startfile", lambda u: opened.append(u), raising=False)
    with pytest.raises(system.ActionError) as e:
        real("12", "hi")
    assert e.value.code == "bad_phone"
    with pytest.raises(system.ActionError) as e:
        real("919876543210", "  ")
    assert e.value.code == "bad_args"
    monkeypatch.setattr(system, "_uri_registered", lambda s: False)
    with pytest.raises(system.ActionError) as e:
        real("919876543210", "hi")
    assert e.value.code == "whatsapp_missing" and opened == []


_real_whatsapp_send = system.whatsapp_send  # taken before the conftest guard replaces it


# -- API ----------------------------------------------------------------------------------------------------------
def test_contacts_api(app_client):
    r = app_client.post("/api/contacts", json={"name": " Amma ", "phone": "98765 43210", "aliases": "అమ్మ,  , Mom"})
    assert r.status_code == 200
    c = r.json()
    assert (c["name"], c["phone"], c["aliases"]) == ("Amma", "919876543210", "అమ్మ, Mom")
    assert app_client.post("/api/contacts", json={"name": "x", "phone": "123"}).status_code == 400
    assert app_client.post("/api/contacts", json={"name": " ", "phone": "9876543210"}).status_code == 400
    assert app_client.patch(f"/api/contacts/{c['id']}", json={"phone": "+44 7700 900123"}).json()["phone"] == "447700900123"
    assert app_client.patch("/api/contacts/nope", json={"name": "y"}).status_code == 404
    assert [x["name"] for x in app_client.get("/api/contacts").json()] == ["Amma"]
    assert app_client.delete(f"/api/contacts/{c['id']}").json() == {"deleted": True}
    assert app_client.get("/api/contacts").json() == []

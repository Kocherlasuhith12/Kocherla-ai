"""The phone's notifications and its screen (2027-01-01, the user: "pill and card should read my notifications on my
mobile ... If I ask what are the recent notifications it should tell me the latest notifications and it should read
my mobile screen as well"). No phone and no speech model: the hub gets the messages a phone would send. Private
texts must not be saved, must not be taken for commands and must not reach the language model."""
import asyncio
import json
import time
import types

import pytest

from backend.actions.router import RouteContext, route_rules
from backend.phone import hub as hub_mod
from backend.phone import notes as nt
from backend.phone.hub import HIDDEN, clean_note, clean_screen
from backend.phone.phrases import P, phone_phrase
from backend.security.context import current_device
from backend.voice.echo import is_echo
from test_lan import lan  # noqa: F401
from test_phone import FakePhone, _do, _pair_app, _wait
from test_phone_ringing import Voice, hear, home, kinds, played  # noqa: F401


def note(app="WhatsApp", title="Ravi", *lines, message=True, **more):
    return {"app": app, "package": "com." + app.lower(), "title": title, "lines": list(lines), "message": message, "key": "k" + title, "at": 1, **more}


def spoken(said):
    return " | ".join(x for x, _ in said)


# -- what comes from the phone is trimmed --------------------------------------------------------

def test_a_notification_is_cut_down_to_known_fields():
    n = clean_note({"app": "WhatsApp", "package": "com.whatsapp", "title": " Ravi\u202e\n", "lines": ["Hi\x00 there", 5, "", "x" * 5000],
                    "message": "yes", "at": "now", "extra": {"a": 1}, "key": "k"})
    assert n == {"app": "WhatsApp", "package": "com.whatsapp", "title": "Ravi", "lines": [n["lines"][0], "x" * 600], "message": False, "reply": False, "group": False,
                 "key": "k", "at": 0}
    assert n["lines"][0].split() == ["Hi", "there"]
    assert clean_note({"package": "com.sample.shop", "title": "Order"})["app"] == "shop"
    for bad in (None, "x", [], {}, {"app": "WhatsApp"}, {"app": "WhatsApp", "title": " ", "lines": "abc"}):
        assert clean_note(bad) is None
    assert len(clean_note({"title": "t", "lines": [str(i) for i in range(50)]})["lines"]) == 6


def test_the_screen_is_cut_down_too():
    s = clean_screen({"state": "ok", "app": "News", "pieces": [{"t": "Headline", "c": False}, {"t": ""}, 3, {"t": "Share", "c": True}]})
    assert s == {"state": "ok", "app": "News", "pieces": [{"t": "Headline", "c": False}, {"t": "Share", "c": True}], "cut": False}
    assert clean_screen({"state": "ok", "app": "Game", "pieces": []})["state"] == "empty"
    assert clean_screen({"state": "hacked"})["state"] == "empty"
    assert clean_screen({"state": "locked", "pieces": [{"t": "secret"}]})["pieces"] == []


# -- how they are shown and said --------------------------------------------------------------------

def test_one_new_message():
    shown, said = nt.new_notes([note("WhatsApp", "Ravi", "Are you coming?")], "en")
    assert shown == "New notification.\nRavi on WhatsApp: Are you coming?"
    assert said == [("New notification.", "en"), ("Ravi on WhatsApp: Are you coming?", "en")]


def test_an_app_that_is_no_chat_and_its_heading():
    shown, _ = nt.new_notes([note("Shop", "Your order", "Arriving today", message=False)], "en")
    assert shown.endswith("Shop: Your order. Arriving today.")
    shown, _ = nt.new_notes([note("Shop", "Shop", "Arriving today", message=False)], "en")
    assert shown.endswith("Shop: Arriving today.")  # its name is said once


def test_messages_of_one_chat_come_together():
    shown, said = nt.new_notes([note("WhatsApp", "Ravi (2 messages)", "Hi"), note("WhatsApp", "Amma", "Call me"),
                                note("WhatsApp", "Ravi (2 messages)", "Are you there?")], "en")
    assert shown == "2 new notifications.\nAmma on WhatsApp: Call me.\nRavi on WhatsApp: Hi. Are you there?"
    shown, _ = nt.new_notes([note("WhatsApp", "Ravi", str(i) + " ok") for i in range(5)], "en")
    assert shown == "New notification.\nRavi on WhatsApp: 5 messages. The last one: 4 ok."
    many = [note("WhatsApp", f"Friend {i}", "Hi") for i in range(9)]
    shown, said = nt.new_notes(many, "en")
    assert shown.startswith("9 new notifications.") and len(said) == 1 + nt.READ_AT_ONCE and "Friend 8" in shown


def test_codes_links_and_emoji_are_not_spelled_out():
    _, said = nt.new_notes([note("Messages", "Sample Bank", f"Your OTP is {HIDDEN}. Details: https://sample.example/a?b=1")], "en")
    assert "a hidden code" in spoken(said) and "a link" in spoken(said) and "http" not in spoken(said) and "•" not in spoken(said)
    _, said = nt.new_notes([note("WhatsApp", "Ravi", "😀")], "en")
    assert spoken(said).endswith("Ravi on WhatsApp: an emoji.")
    _, said = nt.new_notes([note("WhatsApp", "Ravi", "word " * 300)], "en")
    assert len(spoken(said).split()) < 75


def test_a_telugu_message_gets_the_telugu_voice():
    _, said = nt.new_notes([note("WhatsApp", "Amma", "ఎప్పుడు వస్తావు?")], "en")
    assert said == [("New notification.", "en"), ("Amma on WhatsApp.", "en"), ("ఎప్పుడు వస్తావు?", "te")]


def test_a_number_is_named_from_kocherlas_own_contacts():
    saved = [{"name": "Amma", "phone": "919876543210", "aliases": ""}]
    shown, _ = nt.new_notes([note("Messages", "+91 98765 43210", "Hi")], "en", saved)
    assert "Amma on Messages: Hi." in shown
    _, said = nt.new_notes([note("Messages", "+91 98765 43210", "Hi")], "en")
    assert "9 8 7 6 5, 4 3 2 1 0 on Messages" in spoken(said)


def test_the_list_that_was_asked_for():
    notes = [{**note("WhatsApp", f"Friend {i}", "Hi"), "age_s": a} for i, a in enumerate((5, 70, 600, 3700, 90000, 200000, 300000))]
    shown, said = nt.notes_answer({"notes": notes, "count": 7}, "en")
    lines = shown.split("\n")
    assert lines[0] == "You have 7 notifications." and lines[-1] == "And 2 older ones." and len(lines) == 7
    assert [x.split(", ")[1].split(":")[0] for x in lines[1:6]] == ["just now", "one minute ago", "10 minutes ago", "one hour ago", "yesterday"]
    shown, _ = nt.notes_answer({"notes": notes, "count": 7, "one": True}, "en")
    assert shown.split("\n") == ["Your latest notification.", "Friend 0 on WhatsApp, just now: Hi."]
    for r, want in (({"notes": []}, "There are no notifications on your phone."), ({"notes": [], "app": "Instagram"}, "from Instagram"),
                    ({"notes": [], "only": "messages"}, "no new messages")):
        assert want in nt.notes_answer(r, "en")[0]


def test_the_screen_is_read_up_to_a_limit():
    r = {"state": "ok", "app": "WhatsApp", "pieces": [{"t": "Ravi", "c": False}, {"t": "Send", "c": True}, {"t": "See you at 5", "c": False},
                                                      {"t": "see you at 5", "c": False}]}
    shown, said = nt.screen_answer(r, "en")
    assert shown == "Your phone shows WhatsApp.\nRavi\nSee you at 5"  # each once, no button
    assert said == [("Your phone shows WhatsApp.", "en"), ("Ravi. See you at 5.", "en")]
    long = {"state": "ok", "app": "News", "pieces": [{"t": f"line {i} " + "word " * 8, "c": False} for i in range(60)]}
    shown, said = nt.screen_answer(long, "en")
    assert len(shown) < nt.SHOWN_CHARS + 5 and said[-1][0] == "There are 480 more words on the screen."
    assert sum(len(x.split()) for x, _ in said[1:-1]) == nt.SCREEN_WORDS
    for state, want in (("home", "home screen"), ("locked", "locked"), ("off", "off"), ("empty", "can't find any text")):
        assert want in nt.screen_answer({"state": state, "app": "", "pieces": []}, "en")[0]
    buttons = {"state": "ok", "app": "Clock", "pieces": [{"t": "Start", "c": True}, {"t": "Reset", "c": True}]}
    assert nt.screen_answer(buttons, "en")[0].endswith("Start\nReset")  # nothing else there


def test_every_text_has_three_languages():
    for k, v in P.items():
        if k.startswith(("note", "screen_", "ago_", "messages_last", "hidden_code", "a_link", "an_emoji", "phone_needs_")):
            assert len(v) == 3 and all(v), k
    for lang, word in (("te", "నోటిఫికేషన్"), ("hi", "सूचना")):
        assert word in nt.new_notes([note("WhatsApp", "Ravi", "Hi")], lang)[0]


# -- what people say -------------------------------------------------------------------------------------

LIST, ONE, MESSAGES = ("phone_notifications", {}), ("phone_notifications", {"one": True}), ("phone_notifications", {"only": "messages"})
ON, OFF, SCREEN = ("phone_read_notifications", {"on": True}), ("phone_read_notifications", {"on": False}), ("phone_screen", {})


@pytest.mark.parametrize("want,texts", [
    (LIST, ["what are the recent notifications", "What are my notifications?", "what are the recent notifications on my mobile",
            "tell me the latest notifications", "read my notifications", "read my phone notifications", "any new notifications",
            "do I have any notifications", "what notifications did I get", "what are the latest notifications on my phone",
            "నా నోటిఫికేషన్లు చదువు", "मेरी नोटिफिकेशन पढ़ो"]),
    (ONE, ["what is my latest notification", "read the last notification", "what was the last notification"]),
    (MESSAGES, ["read my messages", "any new messages", "who messaged me", "has anyone messaged me", "did anybody text me"]),
    (("phone_notifications", {"app": "WhatsApp"}), ["read my WhatsApp notifications", "any notifications from WhatsApp"]),
    (("phone_notifications", {"app": "Amma"}), ["read notifications from Amma"]),
    (ON, ["read my notifications when they come", "start reading my notifications", "turn on notifications", "read out every notification I get"]),
    (OFF, ["stop reading my notifications", "don't read my notifications", "turn off notifications"]),
    (SCREEN, ["what's on my screen on mobile", "what's on my mobile screen", "what is on my phone screen", "read my phone screen",
              "read my mobile screen", "what's on my phone", "what's on the screen of my phone", "నా ఫోన్ స్క్రీన్ మీద ఏముంది",
              "मेरे फ़ोन की स्क्रीन पर क्या है"]),
    (None, ["what is a notification", "how do I turn off notifications on Windows", "I like notifications", "what should I message Ravi",
            "what's on my phone bill", "my phone screen is broken"]),
])
def test_what_people_say(want, texts):
    for t in texts:
        it = route_rules(t, RouteContext())
        got = (it.tool, it.args) if it and it.tool in ("phone_notifications", "phone_read_notifications", "phone_screen") else None
        assert got == want, t


def test_this_computers_screen_is_still_read_here():
    for t in ("what's on my screen", "read my screen", "what is on the screen"):
        it = route_rules(t, RouteContext())
        assert it is not None and it.tool == "screen_read", t


# -- what is heard of KOCHERLA's own voice -----------------------------------------------------------------

def test_its_own_reading_is_recognised():
    text = "Ravi on WhatsApp: open notepad and call me when you reach the station please."
    for heard in ("open notepad", "open note pad and call me", "call me when you reach", "When you reach the nation please"):
        assert is_echo(heard, text), heard
    for heard in ("stop", "take rest", "what time is it", "open chrome", "read my notifications", "call", ""):
        assert not is_echo(heard, text), heard
    assert not is_echo("open notepad", "")


# -- read out as they come --------------------------------------------------------------------------------------

@pytest.fixture
def phone(home, monkeypatch):  # noqa: F811
    """A phone that passes notifications on; phone.got(...) is a new one."""
    monkeypatch.setattr(nt, "GATHER_S", 0.02)
    monkeypatch.setattr(nt, "POLL_S", 0.005)
    from backend.actions import system

    p = types.SimpleNamespace(home=home, pc_locked=False, voice=home.voice, s=home.s)
    monkeypatch.setattr(system, "workstation_locked", lambda: p.pc_locked)
    p.reader = nt.NoteReader(home.s)
    home.hub.on_note, home.conn.notes_on = p.reader.on_note, True

    def got(n, quiet=False):
        home.hub._on_message(home.conn, json.dumps({"type": "notification", "note": n, "quiet": quiet}))

    async def done():
        await asyncio.wait_for(p.reader.task, 5)

    p.got, p.done = got, done
    return p


def cards(page):
    return [m["message"] for m in kinds(page, "notice") if m.get("key") == "phone_note"]


async def overlay(page, main_visible=False):
    await page.on_text(json.dumps({"type": "overlay", "main_visible": main_visible}))
    return page


def test_new_ones_are_shown_and_read_once(phone):
    async def go():
        card = await overlay(phone.home.page())
        phone.got(note("WhatsApp", "Ravi", "Are you coming?"))
        phone.got(note("Shop", "Your order", "Arriving today", message=False))
        phone.got(note("Shop", "Your order", "Arriving today", message=False))  # the same once more
        await phone.done()
        assert cards(card) == ["2 new notifications, sir.\nRavi on WhatsApp: Are you coming?\nShop: Your order. Arriving today."]
        assert phone.voice.said[0] == "2 new notifications, sir." and card.state == "speaking"
        await played(card)
        assert card.state == "idle" and not card.awake  # as it was: it waits for its name
        phone.got(note("Shop", "Your order", "Arriving today", message=False))
        assert phone.reader.task.done() and len(cards(card)) == 1

    asyncio.run(go())


def test_an_awake_card_listens_on_afterwards(phone):
    async def go():
        card = await overlay(phone.home.page())
        await card._stay_awake()
        await card.set_state("listening")
        phone.got(note("WhatsApp", "Ravi", "Hi"))
        await phone.done()
        assert card.state == "speaking"
        await played(card)
        assert card.state == "listening" and card.awake

    asyncio.run(go())


def test_on_a_silent_phone_it_is_only_shown(phone):
    async def go():
        card = await overlay(phone.home.page())
        phone.got(note("WhatsApp", "Ravi", "Hi"), quiet=True)
        await phone.done()
        assert len(cards(card)) == 1 and phone.voice.said == [] and card.state == "idle"

    asyncio.run(go())


def test_the_main_window_shows_them_when_it_is_open(phone):
    async def go():
        card, main = await overlay(phone.home.page(), main_visible=True), phone.home.page()
        phone.got(note("WhatsApp", "Ravi", "one"))
        await phone.done()
        assert (len(cards(card)), len(cards(main))) == (0, 1)
        await played(main)
        await overlay(card, main_visible=False)  # minimised
        phone.got(note("WhatsApp", "Ravi", "two"))
        await phone.done()
        assert (len(cards(card)), len(cards(main))) == (1, 1)

    asyncio.run(go())


@pytest.mark.parametrize("why", ["computer locked", "on a call", "ringing", "listening", "thinking", "asked"])
def test_it_waits_for_a_quiet_moment(phone, why):
    async def go():
        card = await overlay(phone.home.page())
        card.state = {"listening": "listening", "thinking": "thinking"}.get(why, "idle")  # listening: a command is expected
        phone.pc_locked = why == "computer locked"
        if why in ("on a call", "ringing"):
            phone.home.conn.call = {"state": {"on a call": "active"}.get(why, why)}
        if why == "asked":
            card.pending_action, card.asked_at = "a1", time.monotonic()
        phone.got(note("WhatsApp", "Ravi", "Hi"))
        await asyncio.sleep(0.15)
        assert not phone.reader.task.done() and cards(card) == [] and phone.voice.said == []
        card.state, card.pending_action, phone.pc_locked, phone.home.conn.call = "idle", None, False, {"state": "idle"}
        await phone.done()
        assert len(cards(card)) == 1

    asyncio.run(go())


def test_what_waited_too_long_is_not_read(phone, monkeypatch):
    monkeypatch.setattr(nt, "STALE_S", 0.05)

    async def go():
        card = await overlay(phone.home.page())
        card.state = "thinking"
        phone.got(note("WhatsApp", "Ravi", "Hi"))
        await phone.done()
        assert cards(card) == [] and phone.reader.waiting == []

    asyncio.run(go())


def test_the_user_goes_first(phone):
    """They begin to speak while the sentence is being made: a moment later, then."""
    async def go():
        card = await overlay(phone.home.page())
        phone.voice.delay = 0.1
        phone.got(note("WhatsApp", "Ravi", "Hi"))
        await asyncio.sleep(0.08)
        card.ptt, card.state = True, "listening"
        await asyncio.sleep(0.3)
        assert cards(card) == []
        card.ptt, card.state = False, "idle"
        await phone.done()
        assert len(cards(card)) == 1

    asyncio.run(go())


def test_turned_off_or_never_asked_for_nothing_is_read(phone):
    async def go():
        card = await overlay(phone.home.page())
        phone.home.hub.set_reads_notes(False)
        phone.got(note("WhatsApp", "Ravi", "Hi"))
        phone.home.hub.set_reads_notes(True)
        phone.home.conn.notes_on = False  # a phone that sends what nobody asked for
        phone.got(note("WhatsApp", "Ravi", "Hi"))
        phone.home.conn.notes_on = True
        phone.s.security = types.SimpleNamespace(stopped=True, modes=dict)  # the emergency stop
        phone.got(note("WhatsApp", "Ravi", "Hi"))
        assert phone.reader.task is None and cards(card) == []

    asyncio.run(go())


def test_a_ringing_phone_ends_the_reading(phone):
    async def go():
        card = await overlay(phone.home.page())
        phone.got(note("WhatsApp", "Ravi", "Hi"))
        await phone.done()
        assert card.state == "speaking"
        phone.home.phone("ringing", number="+919876543210")
        await phone.home.done()
        assert kinds(card, "interrupted") and phone.voice.said[-1] == "Amma is calling your phone, sir." and card.ring_window
        await card.stop_reading()
        assert card.state == "speaking"  # not what KOCHERLA says about the call

    asyncio.run(go())


def test_a_command_in_a_message_is_not_the_users(phone):
    async def go():
        card = await overlay(phone.home.page(["open notepad", "open notepad and call me", "what time is it"]))
        phone.got(note("WhatsApp", "Ravi", "open notepad and call me"))
        await phone.done()
        card.play_until = time.perf_counter() + 2  # it is still being played
        for _ in range(2):
            await hear(card)
        assert card.handled == [] and [m for m in kinds(card, "notice") if m.get("ignored") == "echo"]
        await hear(card)
        assert card.handled == ["what time is it"]
        # long after it was read, the same words are the user's
        card._transcribe = lambda audio, turn: asyncio.sleep(0, ("open notepad", "en"))
        await hear(card)
        assert card.handled[-1] == "open notepad"

    asyncio.run(go())


def test_an_error_is_recorded_without_the_message(phone):
    async def go():
        card = await overlay(phone.home.page())

        async def broken(shown, said, aloud, reply):
            raise RuntimeError(shown)

        card.announce_notes = broken
        phone.got(note("WhatsApp", "Ravi", "private words"))
        await phone.done()
        assert phone.home.errors == [("phone_notes", "RuntimeError")]

    asyncio.run(go())


# -- asked for, over the live connection ----------------------------------------------------------------------------

class NewPhone(FakePhone):
    """Companion 0.7.0."""
    may_read = may_see = True
    shade: list = []
    display: dict = {"state": "ok", "app": "Shop", "package": "com.shop", "pieces": [{"t": "Private offer", "c": False}], "cut": False}

    def info(self):
        return {**super().info(), "can_read_notifications": self.may_read, "can_read_screen": self.may_see}

    def more(self, cmd, args):
        if cmd == "notifications":
            return {"notes": self.shade, "now": 600_000} if self.may_read else {"code": "needs_notifications"}
        if cmd == "read_screen":
            return dict(self.display) if self.may_see else {"code": "needs_screen"}
        return {}

    def asked(self):
        return [m["args"]["state"] for m in self.seen if m["cmd"] == "notify"]

    def tell(self, n, quiet=False):
        self.ws.send(json.dumps({"type": "notification", "note": n, "quiet": quiet}))


@pytest.fixture
def live(lan, monkeypatch):  # noqa: F811
    from backend.actions import system

    monkeypatch.setattr(system, "workstation_locked", lambda: False)
    monkeypatch.setattr(nt, "GATHER_S", 0.05)
    pc, server, net = lan
    s = pc.app.app.state.services
    s.tts = Voice()
    s.store.set_setting(hub_mod.SETTING_NOTES, True)
    phone = NewPhone(server, _pair_app(pc, net)["key"], locked=False)
    phone.shade = [note("WhatsApp", "Ravi", "private words", at=540_000), note("Shop", "Sale", "Private offer", message=False, at=0),
                   note("WhatsApp", "Family", "Amma: private too", at=0)]
    assert _wait(lambda: pc.get("/api/phone/status").json()["phones"])
    yield types.SimpleNamespace(pc=pc, net=net, s=s, phone=phone, server=server)
    s.store.set_setting(hub_mod.SETTING_NOTES, True)


def test_live_new_ones_and_questions(live):
    pc, s, phone = live.pc, live.s, live.phone
    assert _wait(lambda: phone.asked() == ["on"])  # the phone sends nothing before it is asked to
    with pc.websocket_connect("/ws/voice", headers={"host": "127.0.0.1:8765"}) as page:
        assert _wait(lambda: s.sessions)
        sess = next(iter(s.sessions))
        page.send_json({"type": "overlay", "main_visible": False})
        phone.tell(note("WhatsApp", "Ravi", "private words"))
        assert _wait(lambda: sess.state == "speaking")
        assert s.tts.said == ["New notification, sir.", "Ravi on WhatsApp: private words."]
        page.send_json({"type": "playback_done", "seq": sess.audio_seq})
        assert _wait(lambda: sess.state == "idle")

        def ask(text):
            s.tts.said.clear()
            page.send_json({"type": "text", "text": text})
            assert _wait(lambda: s.tts.said and sess.turn_task and sess.turn_task.done()), text
            page.send_json({"type": "playback_done", "seq": sess.audio_seq})
            return " ".join(s.tts.said)

        said = ask("what are the recent notifications")
        assert said.startswith("You have 3 notifications, sir.") and "Ravi on WhatsApp, one minute ago: private words." in said
        assert "Shop, 10 minutes ago: Sale. Private offer." in said or "Shop, just now: Sale. Private offer." in said
        assert "private too" in ask("read notifications from Amma") and "private words" in ask("read my WhatsApp messages")
        assert ask("what's on my screen on mobile").startswith("Your phone shows Shop, sir. Private offer.")
        assert "private words" in ask("open instagram on my phone and read my notifications")
        assert "won't read" in ask("stop reading my notifications") and _wait(lambda: phone.asked() == ["on", "off"])
        phone.tell(note("WhatsApp", "Ravi", "not any more"))
        time.sleep(0.3)
        assert not any("not any more" in x for x in s.tts.said)
        assert sess.history == [] or "rivate" not in json.dumps(sess.history, default=str)  # the model never sees it
    saved = [s.store.get_messages(c["id"]) for c in s.store.list_conversations()]
    kept = json.dumps([pc.get("/api/tools/audit").json(), pc.get("/api/phone/status").json(), saved], default=str)
    assert "phone_notifications" in kept and "not saved" in kept and "private" not in kept and "Private offer" not in kept


def test_live_what_is_not_allowed_on_the_phone(live):
    pc, phone = live.pc, live.phone
    phone.may_read = phone.may_see = False
    phone.ws.send(json.dumps({"type": "status", "info": phone.info()}))
    assert _wait(lambda: live.s.phone.phone().info["can_read_notifications"] is False and phone.asked()[-1] == "off")
    for tool, args, code in (("phone_notifications", {}, "phone_needs_notifications"), ("phone_read_notifications", {"on": True}, "phone_needs_notifications"),
                             ("phone_screen", {}, "phone_needs_screen")):
        r = _do(pc, tool, **args)
        assert (r["status"], r["code"]) == ("error", code), (tool, r)
        assert phone_phrase(tool, r, "en").startswith("First allow 'Read ")
    phone.may_read = True  # allowed now: it begins by itself
    phone.ws.send(json.dumps({"type": "status", "info": phone.info()}))
    assert _wait(lambda: phone.asked()[-1] == "on")
    for state in ("home", "locked", "off", "empty"):
        phone.may_see, phone.display = True, {"state": state}
        assert _do(pc, "phone_screen")["result"]["state"] == state


def test_live_an_older_app_and_other_devices(live):
    pc = live.pc
    FakePhone(live.server, _pair_app(pc, live.net)["key"])  # 0.6.0, connected last
    assert _wait(lambda: "can_read_screen" not in live.s.phone.phone().info)
    for tool in ("phone_notifications", "phone_screen", "phone_read_notifications"):
        r = _do(pc, tool, **({"on": True} if tool == "phone_read_notifications" else {}))
        assert (r["status"], r["code"]) == ("error", "phone_needs_update")
    # a paired iPad may use the phone's other commands, but private messages are read on this computer only
    token = current_device.set({"id": "ipad", "name": "iPad", "permissions": {}})
    try:
        for tool, args in (("phone_notifications", {}), ("phone_screen", {}), ("phone_read_notifications", {"on": False})):
            assert live.s.tools.request(tool, args, "voice")["status"] == "error", tool
    finally:
        current_device.reset(token)
    offered = json.dumps(live.s.tools.function_specs(routable_only=True))
    assert "phone_screen" not in offered and "phone_notifications" not in offered and "phone_read_notifications" not in offered


def test_no_routine_can_hold_them(live):
    from backend.actions.routines import validate_routine

    for tool in ("phone_notifications", "phone_screen"):
        with pytest.raises(ValueError, match="not allowed"):
            validate_routine({"id": "a", "name": "A", "triggers": ["a"], "steps": [{"tool": tool}]}, live.s.tools.tools)

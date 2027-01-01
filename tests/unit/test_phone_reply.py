"""Answering a message on the phone by voice (2027-01-01, the user: "KOCHERLA reads "Ravi on WhatsApp: Are you coming?", you
say "reply, yes, I'm on my way", and it asks you before sending"). No phone and no speech model. What matters most: nothing
goes out without a "yes" to these words and this person, and nobody else ever gets it."""
import asyncio
import json
import time
import types

import numpy as np
import pytest

from backend.actions.router import RouteContext, route_rules
from backend.phone import chats as chats_mod
from backend.phone import hub as hub_mod
from backend.phone.chats import Chats
from backend.phone.hub import PhoneError, check_command
from backend.phone.phrases import P
from backend.phone.reply import ReplyError, choose, clean_message, name_of, who
from backend.security.context import current_device
from test_lan import lan  # noqa: F401
from test_phone import _do, _pair_app, _wait
from test_phone_notes import NewPhone, note, overlay, phone  # noqa: F401
from test_phone_ringing import Voice, hear, home, kinds, played  # noqa: F401


def chat(key, app, title, group=False, reply=True):
    return {"key": key, "app": app, "package": "com." + app.lower(), "title": title, "group": group, "reply": reply, "message": True, "lines": ["?"]}


RAVI, AMMA, KUMAR, FAMILY = chat("1", "WhatsApp", "Ravi"), chat("2", "WhatsApp", "Amma ❤️"), chat("3", "Instagram", "Ravi Kumar"), chat("4", "WhatsApp", "Family (3 messages)", group=True)
UNKNOWN = chat("5", "Messages", "+91 98765 43210")
SHADE = [RAVI, AMMA, KUMAR, FAMILY, UNKNOWN]
SAVED = [{"name": "Suresh", "phone": "919876543210", "aliases": "Suri"}, {"name": "Mother", "phone": "", "aliases": "Amma ❤️, Mummy"}]


def routed(said, just=True, names=("Ravi", "Amma", "Family"), **more):
    return route_rules(said, RouteContext(phone=True, chats=names if just else (), chat_just_read=just, **more))


# -- what people say --------------------------------------------------------------------------------------------

@pytest.mark.parametrize("said,to,message", [
    ("reply, yes, I'm on my way", RAVI, "Yes, I'm on my way"),
    ("Reply. Yes, I'm on my way.", RAVI, "Yes, I'm on my way"),
    ("Reply yes I'm on my way", RAVI, "Yes I'm on my way"),
    ("hey kocherla, reply yes", RAVI, "Yes"),
    ("no, reply I'm late", RAVI, "I'm late"),
    ("send a reply, okay", RAVI, "Okay"),
    ("text back I'm busy", RAVI, "I'm busy"),
    ("reply back to him I'm coming", RAVI, "I'm coming"),
    ("reply that I am busy", RAVI, "I am busy"),
    ("reply that's fine", RAVI, "That's fine"),
    ("Reply, are you home?", RAVI, "Are you home?"),
    ("reply 👍", RAVI, "👍"),
    ("reply I'm going to Hyderabad", RAVI, "I'm going to Hyderabad"),
    ("reply", RAVI, ""),
    ("Reply to Ravi.", RAVI, ""),
    ("reply to Ravi yes I'm on my way", RAVI, "Yes I'm on my way"),
    ("Reply to Ravi, yes, I'm on my way.", RAVI, "Yes, I'm on my way"),
    ("reply yes to Amma", AMMA, "Yes"),
    ("reply to amma saying I'll call you later", AMMA, "I'll call you later"),
    ("reply to Aama I'm coming", AMMA, "I'm coming"),  # as the speech model writes it at times
    ("reply to mummy okay", AMMA, "Okay"),  # a name from KOCHERLA's Contacts
    ("reply to Ravi on Instagram I'm late", KUMAR, "I'm late"),
    ("reply to Kumar hello", KUMAR, "Hello"),
    ("reply to Suri okay see you", UNKNOWN, "Okay see you"),
    ("reply to the group good morning", FAMILY, "Good morning"),
    ("reply to the last message okay", RAVI, "Okay"),
    ("amma ki vastunna ani reply ivvu", AMMA, "Vastunna"),
    ("వస్తున్నా అని రిప్లై ఇవ్వు", RAVI, "వస్తున్నా"),
    ("reply karo ki main aa raha hoon", RAVI, "Main aa raha hoon"),
    ("रिप्लाई करो कि मैं आ रहा हूँ", RAVI, "मैं आ रहा हूँ"),
])
def test_ways_of_saying_it(said, to, message):
    for just in (True, False):
        it = routed(said, just)
        assert it is not None and it.kind == "reply", said
        assert choose(it.args, [RAVI], SHADE, SAVED) == (to, message), said


@pytest.mark.parametrize("said", ["reply okay and open the door", "Reply, open notepad", "reply set a timer for 5 minutes and play music", "reply stop all automations"])
def test_the_words_of_an_answer_are_no_commands(said):
    it = routed(said)
    assert it.kind == "reply" and choose(it.args, [RAVI], SHADE)[1].lower() == said.lower().split("reply", 1)[1].strip(" ,")


@pytest.mark.parametrize("said,message", [
    ("tell him I'm on my way", "I'm on my way"), ("tell her that I'm late", "I'm late"), ("let them know I'll call", "I'll call"), ("say yes", "Yes"),
    ("answer yes I'm coming", "Yes I'm coming"), ("tell Ravi I'm late", "I'm late"), ("replay yes I'm coming", "Yes I'm coming"), ("Replying, yes I'm coming", "Yes I'm coming"), ("Replying.", ""), ("Ripley, I'm on my way", "I'm on my way"),
])
def test_looser_words_only_right_after_a_message(said, message):
    assert choose(routed(said).args, [RAVI], SHADE)[1] == message
    it = routed(said, just=False)
    assert it is None or it.kind != "reply"


@pytest.mark.parametrize("said", [
    "reply in Telugu", "reply in English please", "reply to me in Hindi", "reply only with yes or no", "reply with a short answer", "reply to my question", "reply to",
    "reply to this email: dear sir", "tell me a joke", "what time is it", "answer the call", "open youtube", "stop", "yes", "no", "play some music", "replay the song", "replay", "take rest",
    "I replied to him yesterday", "write a reply to this message", "tell Suresh I'm late",
])
def test_what_is_no_answer(said):
    for just in (True, False):
        it = routed(said, just)
        assert it is None or it.kind != "reply", said


def test_talk_about_replies_and_no_phone():
    for said in ("reply button is not working", "reply is not working"):
        assert routed(said, just=False) is None
    assert route_rules("reply yes I'm coming", RouteContext()) is None  # no phone was ever connected
    assert routed("answer it", names=("Ravi",), phone_ringing=True).tool == "phone_answer_call"  # the call comes first


# -- whom it goes to -----------------------------------------------------------------------------------------------

def test_never_somebody_else_when_the_message_is_gone():
    with pytest.raises(ReplyError) as e:
        choose({"rest": "yes"}, [RAVI, AMMA], [AMMA, KUMAR])
    assert (e.value.code, e.value.name) == ("reply_gone", "1")
    with pytest.raises(ReplyError) as e:  # the same place in the app, but another person now
        choose({"rest": "yes"}, [RAVI], [{**AMMA, "key": "1"}])
    assert e.value.code == "reply_gone"
    with pytest.raises(ReplyError) as e:
        choose({"named": "Ravi yes"}, [RAVI], [AMMA])
    assert e.value.code == "reply_gone"
    assert choose({"rest": "yes"}, [RAVI], [{**RAVI, "title": "Ravi (2 messages)"}])[0]["title"] == "Ravi (2 messages)"


def test_only_chats_that_take_an_answer():
    for shade, code in (([], "reply_none"), ([chat("1", "WhatsApp", "Ravi", reply=False)], "reply_none"), ([{**RAVI, "message": False}], "reply_none")):
        with pytest.raises(ReplyError) as e:
            choose({"rest": "yes"}, [], shade)
        assert e.value.code == code
    for args, name in (({"named": "Suhith hello there"}, "Suhith"), ({"named": "Suhith Rao, hello"}, "Suhith Rao"), ({"to": "Suhith", "rest": "hi"}, "Suhith"),
                       ({"rest": "on telegram hi"}, "Telegram"), ({"named": "Amma on telegram hi"}, "Amma ❤️")):
        with pytest.raises(ReplyError) as e:
            choose(args, [], SHADE)
        assert (e.value.code, e.value.name) == ("reply_no_chat", name)
    assert choose({"rest": "yes"}, [], SHADE)[0] is RAVI  # nothing was read out lately: the newest, and KOCHERLA says whose it is


def test_of_two_with_one_name_the_one_just_heard():
    other = chat("9", "Telegram", "Ravi")
    assert choose({"named": "Ravi yes"}, [other], [RAVI, other])[0] is other
    assert choose({"named": "Ravi yes"}, [RAVI], [other, RAVI])[0] is RAVI


def test_how_a_person_is_named():
    assert who(FAMILY, "en") == "the group Family on WhatsApp" and who(RAVI, "te") == "WhatsAppలో Ravi"
    assert who(UNKNOWN, "en", SAVED) == "Suresh on Messages" and who(UNKNOWN, "en").startswith("9 8 7 6 5,")
    assert name_of(UNKNOWN, "en", spoken=False) == "+91 98765 43210"
    for k, v in P.items():
        if "reply" in k:
            assert len(v) == 3 and all(v) and len({x.count("{who}") for x in v}) == 1, k


def test_the_message_is_one_clean_line():
    assert clean_message("  “yes,\n I'm coming.” ") == "Yes, I'm coming"
    assert clean_message("wait...") == "Wait..." and clean_message("x" * 5000) == "X" + "x" * 999
    good = {"key": "1a2b", "who": "Ravi", "text": "Yes"}
    assert check_command("reply", good) == good
    for bad in ({"key": "../x"}, {"key": ""}, {"who": ""}, {"who": "a\nb"}, {"text": " "}, {"text": "a\nb"}, {"text": "x" * 1001}, {"text": None}, {"more": "1"}):
        with pytest.raises(PhoneError):
            check_command("reply", {**good, **bad})


def test_what_is_remembered_and_for_how_long(monkeypatch):
    c, now = Chats(), [1000.0]
    monkeypatch.setattr(chats_mod.time, "monotonic", lambda: now[0])
    c.told([AMMA, RAVI, chat("7", "Gmail", "Order", reply=False), {**RAVI, "key": ""}], "p1")
    assert [x["title"] for x in c.recent()] == ["Ravi", "Amma ❤️"] and "lines" not in c.get("1")  # never what was written
    c.keep(c.get("2"))
    assert c.recent()[0]["key"] == "2"
    now[0] += chats_mod.RECENT_S + 1
    assert c.recent() == []
    now[0] += 200
    c.told([KUMAR], "p1")
    assert c.get("1") is None and c.get("3")
    c.told([chat(str(i), "WhatsApp", f"F{i}") for i in range(60)], "p1")
    assert len(c._items) == chats_mod.MOST


# -- a few seconds for "reply ...", without the wake phrase -----------------------------------------------------------

@pytest.fixture
def ears(phone):  # noqa: F811
    """The pill with its microphone on, waiting for its name."""
    phone.s.stt = types.SimpleNamespace(available=lambda m: True)

    async def pill(heard=()):
        card = await overlay(phone.home.page(list(heard), mic=time.monotonic()))
        card.mic = True
        return card

    phone.pill = pill
    return phone


def ignored(card):
    return [m["ignored"] for m in kinds(card, "notice") if m.get("ignored")]


def test_after_a_message_only_an_answer_is_taken(ears):
    async def go():
        card = await ears.pill(["open notepad", "what did they say", "reply yes I'm coming", "open chrome"])
        ears.got(note("WhatsApp", "Ravi", "Are you coming?", reply=True))
        await ears.done()
        assert [m["reply"] for m in kinds(card, "notice")] == [True]
        await played(card)
        assert card.state == "listening" and card.note_window and not card.awake
        until = card.listen_deadline
        for _ in range(2):
            await asyncio.sleep(0.02)
            await hear(card)
        assert card.handled == [] and ignored(card) == ["no_reply"] * 2 and card.listen_deadline == until  # other talk does not keep it open
        await hear(card)
        assert card.handled == ["reply yes I'm coming"] and not card.note_window
        card.state = "listening"
        await hear(card)  # now it is an ordinary conversation again
        assert card.handled[-1] == "open chrome"

    asyncio.run(go())


@pytest.mark.parametrize("end", ["time", "stop", "no"])
def test_then_it_waits_for_its_name_again(ears, end):
    async def go():
        card = await ears.pill([end, "reply yes"])
        ears.got(note("WhatsApp", "Ravi", "Hi", reply=True))
        await ears.done()
        await played(card)
        if end == "time":
            card.listen_deadline = time.monotonic() - 1
            await card.on_audio(np.zeros(512, dtype=np.int16).tobytes())
        else:
            await hear(card)
        assert card.state == "idle" and not card.note_window and card.handled == []

    asyncio.run(go())


@pytest.mark.parametrize("why", ["no reply box", "silent phone", "microphone off", "music", "on a call", "stopped by the user"])
def test_when_there_is_no_such_window(ears, why):
    async def go():
        card = await ears.pill()
        card.mic = why != "microphone off"
        ears.got(note("WhatsApp", "Ravi", "Hi", reply=why != "no reply box"), quiet=why == "silent phone")
        await ears.done()
        if why == "music":
            card.sound_on = True
        if why == "on a call":
            ears.home.conn.call = {"state": "active"}
        if why == "stopped by the user":
            await card.on_text(json.dumps({"type": "interrupt"}))
        await played(card)
        assert card.state == "idle" and not card.note_window

    asyncio.run(go())


def test_reply_yes_to_reply_yes_or_no(ears):
    """The words of the message come back in the answer: not its own voice, once the reading has ended."""
    async def go():
        card = await ears.pill(["reply yes", "reply yes"])
        ears.got(note("WhatsApp", "Ravi", "Please reply yes or no", reply=True))
        await ears.done()
        await hear(card)  # heard while it still reads
        assert card.handled == [] and ignored(card) == ["echo"]
        card.state = "speaking"
        await played(card)
        card.play_until = time.perf_counter()
        await hear(card)
        assert card.handled == ["reply yes"]

    asyncio.run(go())


# -- over the live connection ------------------------------------------------------------------------------------------

class ReplyPhone(NewPhone):
    """Companion 0.8.0."""
    answer: object = "sent"
    can = True

    def info(self):
        return {**super().info(), **({"can_reply": self.may_read} if self.can else {})}

    def more(self, cmd, args):
        if cmd == "reply":
            if callable(self.answer):
                return self.answer(args)
            return {"state": self.answer}
        return super().more(cmd, args)

    def sent(self):
        return [(m["args"]["key"], m["args"]["who"], m["args"]["text"]) for m in self.seen if m["cmd"] == "reply"]


@pytest.fixture
def talk(lan, monkeypatch):  # noqa: F811
    """The overlay's page and a phone with two chats; talk.say(...) is typed, and gives back what KOCHERLA said."""
    from backend.actions import system

    monkeypatch.setattr(system, "workstation_locked", lambda: False)
    monkeypatch.setattr("backend.phone.notes.GATHER_S", 0.05)
    pc, server, net = lan
    s = pc.app.app.state.services
    s.tts = Voice()
    s.store.set_setting(hub_mod.SETTING_NOTES, True)
    p = ReplyPhone(server, _pair_app(pc, net)["key"], locked=False)
    hers, his = note("WhatsApp", "Zarina", "private words", reply=True, key="a1"), note("WhatsApp", "Omkar", "other words", reply=True, key="b2")
    p.shade = [hers, his]
    assert _wait(lambda: pc.get("/api/phone/status").json()["phones"] and "can_reply" in s.phone.phone().info and p.asked() == ["on"])
    with pc.websocket_connect("/ws/voice", headers={"host": "127.0.0.1:8765"}) as page:
        assert _wait(lambda: s.sessions)
        sess = next(iter(s.sessions))
        page.send_json({"type": "overlay", "main_visible": False})
        talked = []  # what went on to the language model as ordinary talk

        async def llm(text, *a, **k):
            talked.append(text)

        sess._llm_reply = llm

        def say(text):
            s.tts.said.clear()
            old = sess.turn_task
            page.send_json({"type": "text", "text": text})
            assert _wait(lambda: sess.turn_task is not old and sess.turn_task is not None and sess.turn_task.done()), text
            page.send_json({"type": "playback_done", "seq": sess.audio_seq})
            return " ".join(s.tts.said)

        def comes(n):
            before = sess.audio_seq
            p.tell(n)
            assert _wait(lambda: sess.audio_seq >= before + 2 and sess.state == "speaking")
            page.send_json({"type": "playback_done", "seq": sess.audio_seq})
            assert _wait(lambda: sess.state != "speaking")

        yield types.SimpleNamespace(pc=pc, s=s, net=net, server=server, phone=p, sess=sess, say=say, comes=comes, talked=talked, hers=hers, his=his)
    s.store.set_setting(hub_mod.SETTING_NOTES, True)


def test_live_asked_then_sent_then_nothing_kept(talk):
    talk.comes(talk.hers)
    assert talk.say("reply, yes, I'm on my way") == "Shall I reply “Yes, I'm on my way” to Zarina on WhatsApp, sir? Say yes or no."
    assert talk.phone.sent() == []
    assert talk.say("yes") == "Replied to Zarina on WhatsApp, sir."
    assert talk.phone.sent() == [("a1", "Zarina", "Yes, I'm on my way")]
    assert talk.say("yes") == "" and talk.talked == ["yes"] and len(talk.phone.sent()) == 1  # once
    s, pc = talk.s, talk.pc
    saved = [s.store.get_messages(c["id"]) for c in s.store.list_conversations()]
    audit = pc.get("/api/tools/audit").json()
    kept = json.dumps([audit, pc.get("/api/phone/status").json(), saved], default=str)
    assert "Zarina" not in kept and "private words" not in kept and "phone_reply" in kept and "not saved" in kept
    assert "on my way" not in json.dumps(pc.get("/api/phone/status").json())  # nor the answer in the list on the Mobile page
    assert talk.sess.history == []  # the language model saw none of it


def test_live_no_means_no(talk):
    talk.comes(talk.hers)
    for no in ("no", "cancel"):
        assert "Shall I reply" in talk.say("reply okay")
        talk.say(no)
        talk.say("yes")
    talk.say("reply okay")
    talk.sess.asked_at -= 1000  # a "yes" long afterwards is about something else
    talk.say("yes")
    assert talk.phone.sent() == [] and talk.talked == ["yes"] * 3


def test_live_other_words_replace_the_first(talk):
    talk.comes(talk.hers)
    talk.say("reply I'm coming")
    first = talk.sess.pending_action
    assert "“I'm late” to Zarina" in talk.say("no, reply I'm late")
    assert first not in talk.s.tools.pending
    assert "to Omkar" in talk.say("reply to Omkar see you at 5 and bring the keys")
    talk.say("yes")
    assert talk.phone.sent() == [("b2", "Omkar", "See you at 5 and bring the keys")]


def test_live_the_words_come_in_a_second_sentence(talk):
    talk.comes(talk.hers)
    assert talk.say("reply") == "What should I say to Zarina on WhatsApp, sir?"
    assert "“Yes” to Zarina" in talk.say("yes")
    assert "Replied" in talk.say("yes") and talk.phone.sent() == [("a1", "Zarina", "Yes")]
    talk.say("reply to Omkar")
    assert "“No” to Omkar" in talk.say("no")
    talk.say("no")
    talk.say("reply")
    assert "“I'll be late” to" in talk.say("say I'll be late")
    talk.say("no")
    talk.say("reply")
    assert "“Thank you” to" in talk.say("thank you")  # the message, not small talk with KOCHERLA
    talk.say("no")
    talk.say("reply")
    talk.say("never mind")
    talk.say("I'll be late")
    assert talk.talked == ["never mind", "I'll be late"] and len(talk.phone.sent()) == 1 and talk.sess.pending_action is None


@pytest.mark.parametrize("answer,said", [
    ("sent", "Replied to Zarina"), ("passed", "couldn't see that it was sent"), ("gone", "didn't send your reply"), ("other", "didn't send your reply"),
    ("locked", "unlocked first"), ("hacked", "didn't send your reply"), (lambda a: {"code": "failed"}, "has not"),
])
def test_live_what_the_phone_reports_is_what_is_said(talk, answer, said):
    talk.comes(talk.hers)
    talk.say("reply okay")
    talk.phone.answer = answer
    got = talk.say("yes")
    if said != "has not":
        assert said in got
    assert ("Replied" in got) == (answer == "sent")


def test_live_a_phone_that_does_not_answer(talk, monkeypatch):
    talk.comes(talk.hers)
    talk.say("reply okay")
    monkeypatch.setattr("backend.phone.tools.REPLY_TIMEOUT_S", 0.3)
    talk.phone.answer = lambda a: time.sleep(1) or {"state": "sent"}
    assert "didn't tell me whether your reply was sent" in talk.say("yes")


def test_live_the_message_was_swiped_away(talk):
    talk.comes(talk.hers)
    talk.phone.shade = [talk.his]
    assert talk.say("reply okay") == "The message of Zarina is no longer in your phone's notifications, so I can't answer it from here."
    assert "can't find a message from Nobody" in talk.say("reply to Nobody, hello")
    talk.phone.shade = []
    talk.s.phone.chats = Chats()
    assert "no message in your phone's notifications" in talk.say("reply okay")
    assert talk.sess.pending_action is None and talk.phone.sent() == []


def test_live_after_what_are_my_messages_it_is_the_newest(talk):
    assert "Zarina on WhatsApp" in talk.say("read my messages")
    assert "to Zarina" in talk.say("reply okay")
    talk.say("no")
    talk.phone.shade = [talk.his, talk.hers]
    talk.say("what is my latest message")
    assert "to Omkar" in talk.say("reply okay")


def test_live_what_may_not_reply(talk):
    pc, s = talk.pc, talk.s
    talk.comes(talk.hers)
    r = _do(pc, "phone_reply", chat="a1", message="Hi")
    assert r["status"] == "needs_confirmation" and talk.phone.sent() == []  # a click in the app is asked about as well
    assert _do(pc, "phone_reply", chat="ffff", message="Hi")["status"] == "needs_confirmation"
    token = current_device.set({"id": "ipad", "name": "iPad", "permissions": {}})
    try:
        assert s.tools.confirm(r["action_id"], True)["status"] == "error"
    finally:
        current_device.reset(token)
    assert "phone_reply" not in json.dumps(s.tools.function_specs(routable_only=True))  # never the language model's choice
    from backend.actions.routines import validate_routine

    with pytest.raises(ValueError, match="not allowed"):
        validate_routine({"id": "a", "name": "A", "triggers": ["a"], "steps": [{"tool": "phone_reply", "args": {"chat": "a1", "message": "Hi"}}]}, s.tools.tools)
    assert talk.phone.sent() == []


def test_live_an_older_app_says_to_update(talk):
    talk.comes(talk.hers)
    talk.phone.can = False
    talk.s.phone.phone().info.pop("can_reply")
    assert talk.say("reply okay").startswith("Update the KOCHERLA Companion app")
    assert talk.phone.sent() == []

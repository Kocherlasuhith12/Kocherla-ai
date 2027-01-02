"""Spoken expenses (backend/expenses): which sentences save one, the totals, and deleting only after a yes."""
import asyncio
import datetime as dt
import json
import re
import time
import types

import numpy as np
import pytest

from backend.actions.phrases import phrase
from backend.actions.router import RouteContext, route_rules
from backend.expenses import expense_intent, expense_question, register_expense_actions, span
from backend.expenses import items as things
from backend.expenses.amounts import find_amounts, money, tokens
from backend.memory.store import Store
from backend.phone.chats import Chats
from backend.security.center import SecurityCenter
from backend.security.context import current_device
from backend.tools.registry import ToolRegistry
from backend.voice import session as vs

FRIDAY = dt.date(2027, 1, 1)


def args(text):
    it = expense_intent(text, FRIDAY)
    return None if it is None else (it.tool, it.args) if it.kind == "tool" else [s["args"] for s in it.args["steps"]]


# -- amounts ----------------------------------------------------------------------------------------

@pytest.mark.parametrize("text, value", [
    ("250", 250), ("1,250", 1250), ("1,20,000", 120000), ("₹80", 80), ("Rs. 99.50", 99.5), ("80/-", 80), ("2k", 2000), ("1.5k", 1500),
    ("two fifty", 250), ("2.50", 250), ("two hundred and fifty", 250), ("one thousand two hundred", 1200), ("two and a half thousand", None),
    ("రెండు వందల యాభై", 250), ("ఐదొందలు", 500), ("వెయ్యి రెండు వందలు", 1200), ("ఐదు వేలు", 5000), ("నూట ఇరవై", 120), ("రెండున్నర వేలు", 2500),
    ("ढाई सौ", 250), ("डेढ़ सौ", 150), ("साढ़े तीन सौ", 350), ("पाँच सौ", 500), ("बीस", 20), ("१२०", 120), ("aidondalu", 500), ("do sau", 200),
])
def test_amounts(text, value):
    found, _ = find_amounts(tokens(text))
    assert value is None or [a.value for a in found] == [value]


@pytest.mark.parametrize("text", ["10 minutes", "5 kg", "10:30 am", "7 pm", "3 days", "80 percent", "పది నిమిషాలు", "दो घंटे", "9876543210"])
def test_measures_are_no_amounts(text):
    assert find_amounts(tokens(text))[0] == []


@pytest.mark.parametrize("value, en, te, hi", [
    (1, "1 rupee", "ఒక రూపాయి", "1 रुपया"), (250, "250 rupees", "రెండు వందల యాభై రూపాయలు", "250 रुपये"),
    (2000, "2,000 rupees", "రెండు వేల రూపాయలు", "2000 रुपये"), (99.5, "99 rupees 50 paise", "తొంభై తొమ్మిది రూపాయలు యాభై పైసలు", "99 रुपये 50 पैसे"),
    (120000, "1 lakh 20,000 rupees", "లక్ష ఇరవై వేల రూపాయలు", "1 लाख 20000 रुपये"), (0.5, "50 paise", "యాభై పైసలు", "50 पैसे"),
])
def test_money_in_words(value, en, te, hi):
    assert (money(value, "en"), money(value, "te"), money(value, "hi")) == (en, te, hi)


# -- things -----------------------------------------------------------------------------------------

def test_every_thing_has_a_category_and_a_name():
    assert len(things.NAMES) > 500
    assert {c for c, _, _ in things.NAMES.values()} == set(things.CATEGORIES) - {"other"}
    assert all(item in things.SPOKEN for _, item, _ in things.NAMES.values())
    for c, (en, te, hi) in things.CATEGORIES.items():
        assert en.isascii() and re.search("[\u0C00-\u0C7F]", te) and re.search("[\u0900-\u097F]", hi), c


@pytest.mark.parametrize("word, name", [("పెట్రోల్కి", "పెట్రోల్"), ("కూరగాయలకు", "కూరగాయలు"), ("అన్నానికి", "అన్నం"), ("పళ్ళకి", "పళ్ళు"), ("హోటల్లో", "హోటల్"),
                                        ("బ్యాంకు", "బ్యాంకు"), ("lunch", "lunch")])
def test_word_endings(word, name):
    assert things.bare(word) == name


# -- what saves an expense ---------------------------------------------------------------------------

@pytest.mark.parametrize("text, amount, what, category, ago", [
    # the three examples of the request
    ("Spent 250 on lunch", 250, "lunch", "food", 0), ("పెట్రోల్‌కి 500", 500, "పెట్రోల్", "travel", 0), ("auto ke 80 diye", 80, "auto", "travel", 0),
    # English
    ("I spent 250 rupees on lunch today.", 250, "lunch", "food", 0), ("Spent ₹1,250 on groceries yesterday", 1250, "groceries", "groceries", 1),
    ("I paid 1200 for electricity", 1200, "electricity", "bills", 0), ("paid rent 8000", 8000, "rent", "home", 0),
    ("bought 2 shirts for 1500", 1500, "2 shirts", "shopping", 0), ("lunch cost 250", 250, "lunch", "food", 0), ("lunch 250", 250, "lunch", "food", 0),
    ("the cab cost me 350", 350, "cab", "travel", 0), ("250 for lunch", 250, "lunch", "food", 0), ("add expense 250 lunch", 250, "lunch", "food", 0),
    ("spent two fifty on lunch", 250, "lunch", "food", 0), ("Spent 2.50 on lunch", 250, "lunch", "food", 0),
    ("spent two hundred and fifty rupees on dinner last night", 250, "dinner", "food", 1), ("3 days ago I spent 700 on shoes", 700, "shoes", "shopping", 3),
    ("spent 500 on petrol on Monday", 500, "petrol", "travel", 4), ("I paid Ravi 500", 500, "Ravi", None, 0), ("spent 300 on Swiggy", 300, "Swiggy", "food", 0),
    ("I went to the market and spent 250 on vegetables", 250, "vegetables", "groceries", 0), ("recharged my phone for 299", 299, "phone recharge", "bills", 0),
    ("I bought a book for 300 on Amazon", 300, "book on Amazon", "education", 0), ("spent 250 on tea and snacks", 250, "tea and snacks", "food", 0),
    # Telugu
    ("లంచ్‌కి 250 ఖర్చు చేశాను", 250, "లంచ్", "food", 0), ("కరెంట్ బిల్లు 1200 కట్టాను", 1200, "కరెంట్ బిల్లు", "bills", 0),
    ("నిన్న కూరగాయలకి 200 ఖర్చయింది", 200, "కూరగాయలు", "groceries", 1), ("పెట్రోల్‌కి ఐదు వందలు", 500, "పెట్రోల్", "travel", 0),
    ("రవికి 500 ఇచ్చాను", 500, "రవి", None, 0), ("auto ki 80 ichanu", 80, "auto", "travel", 0), ("ninna sinima ki 600 kharchu ayyindi", 600, "sinima", "entertainment", 1),
    # Hindi
    ("लंच पर 250 खर्च किए", 250, "लंच", "food", 0), ("500 का पेट्रोल डलवाया", 500, "पेट्रोल", "travel", 0), ("बिजली का बिल 1200 भरा", 1200, "बिजली का बिल", "bills", 0),
    ("kal auto ke 80 diye", 80, "auto", "travel", 1), ("dedh sau ka petrol bharwaya", 150, "petrol", "travel", 0), ("चाय के बीस रुपये", 20, "चाय", "food", 0),
])
def test_saved(text, amount, what, category, ago):
    tool, a = args(text)
    assert tool == "expense_add"
    assert (a["amount"], a.get("what"), a.get("category"), a.get("days_ago", 0)) == (amount, what, category, ago)


@pytest.mark.parametrize("text, want", [
    ("spent 250 on lunch, 80 on auto and 500 on petrol", [(250, "lunch", 0), (80, "auto", 0), (500, "petrol", 0)]),
    ("yesterday I spent 300 on petrol and 50 on tea", [(300, "petrol", 1), (50, "tea", 1)]),
    ("yesterday I spent 300 on petrol and today 50 on tea", [(300, "petrol", 1), (50, "tea", 0)]),
    ("Spent 250 for lunch and paid 1200 for the electricity bill.", [(250, "lunch", 0), (1200, "electricity bill", 0)]),
    ("aaj lunch pe 200 aur auto pe 80 kharch kiye", [(200, "lunch", 0), (80, "auto", 0)]),
])
def test_several_at_once(text, want):
    assert [(a["amount"], a["what"], a.get("days_ago", 0)) for a in args(text)] == want


@pytest.mark.parametrize("text", """I spent 3 hours on homework|I spent 2 days in Goa|remind me to pay 500 rupees to Ravi tomorrow|set the volume to 50|set a timer for 10 minutes|
call 9876543210|order pizza for 300|pay 500 to Ravi|he spent 500 on shoes|my brother spent 500 on shoes|Ravi paid 300 for dinner|mom gave me 500|Ravi ne 500 diye|mujhe 500 diye|
bought 12 eggs|10 టీలు తాగాను|I got 80 marks|the exam was 80 marks|lunch is at 1:30|the movie was 3 hours|is 500 enough for dinner|how much is petrol|what is the price of petrol|
should I spend 500 on shoes|I want to spend 500 on shoes|I will pay 500 for lunch|12 eggs|bus 216|watch 300|lunch one thirty|add 12 eggs to my shopping list|add milk to my list|
search for shoes under 2000|play lunch 250|2 coffees|dinner at 8|lunch at 1|book 2 tickets|open youtube|what is 250 plus 80|how much is 250 times 3|I paid attention for 10 minutes|
note that I paid 500 to Ravi|remember I spent 250 on lunch|send a message to Amma saying I spent 500 on petrol|how much does it cost|రేపు 500 ఖర్చు అవుతుంది|500 కావాలి|
నాకు 500 ఇచ్చాడు|रवि ने 500 दिए|500 चाहिए|मुझे 500 मिले|brightness 80|I didn't spend 500 on lunch|I have 500 rupees for lunch|who spent 500 on lunch|volume 50|100 rupees|500|
tell me a story about a king who spent 500 coins|convert 500 rupees to dollars|type spent 250 on lunch|spent all my money|add a note lunch 250|how do I save money""".replace("\n", "").split("|"))
def test_not_an_expense(text):
    assert expense_intent(text, FRIDAY) is None


# -- questions ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("text, want", [
    ("how much did I spend this week?", {"period": "this_week"}), ("How much money have I spent this month?", {"period": "this_month"}),
    ("what did I spend today", {"period": "today"}), ("how much did I spend on petrol this month", {"period": "this_month", "item": "petrol"}),
    ("how much did I spend on food last week", {"period": "last_week", "category": "food"}), ("where did my money go this month", {"period": "this_month"}),
    ("how much did I spend on haircuts last month", {"period": "last_month", "item": "haircut"}), ("how much did I pay for petrol this week", {"period": "this_week", "item": "petrol"}),
    ("ఈ వారం ఎంత ఖర్చు చేశాను", {"period": "this_week"}), ("నేడు ఎంత ఖర్చు చేశాను", {"period": "today"}), ("నిన్న ఎంత ఖర్చయింది", {"period": "yesterday"}),
    ("పెట్రోల్‌కి ఈ నెల ఎంత ఖర్చు చేశాను", {"period": "this_month", "item": "petrol"}), ("ee vaaram entha kharchu chesanu", {"period": "this_week"}),
    ("इस हफ्ते कितना खर्च किया", {"period": "this_week"}), ("पेट्रोल पर इस महीने कितना खर्च किया", {"period": "this_month", "item": "petrol"}),
    ("is hafte kitna kharch kiya", {"period": "this_week"}), ("aaj ka kharcha", {"period": "today"}),
])
def test_totals_asked(text, want):
    assert args(text) == ("expense_total", want)


@pytest.mark.parametrize("text, tool, want", [
    ("show my expenses", "expense_list", {"period": "this_month"}), ("list my expenses for yesterday", "expense_list", {"period": "yesterday"}),
    ("నా ఖర్చులు చూపించు", "expense_list", {"period": "this_month"}), ("मेरे खर्च दिखाओ", "expense_list", {"period": "this_month"}),
    ("delete the last expense", "expense_delete", {}), ("remove the lunch expense", "expense_delete", {"which": "lunch"}), ("undo that expense", "expense_delete", {}),
    ("చివరి ఖర్చు తీసెయ్", "expense_delete", {}), ("आखिरी खर्चा हटाओ", "expense_delete", {}), ("last kharcha delete karo", "expense_delete", {}),
    ("change the last expense to 300", "expense_change", {"amount": 300}), ("make the lunch expense 300", "expense_change", {"amount": 300, "which": "lunch"}),
    ("change the expense from 250 to 300", "expense_change", {"amount": 300, "was": 250}),
])
def test_lists_and_corrections_asked(text, tool, want):
    assert args(text) == (tool, want)


# -- among all other commands --------------------------------------------------------------------------

@pytest.mark.parametrize("text, tools", [
    ("spent 300 on Swiggy", ["expense_add"]), ("how much did I spend on Amazon this month", ["expense_total"]),
    ("spent 250 on lunch and remind me to call mom at 6 pm", ["expense_add", "set_reminder"]),
    ("how much did I spend this week and what's the time", ["expense_total", "get_time"]),
    ("order biryani on swiggy", ["shop_search"]), ("note down milk 250", ["create_note"]),
])
def test_routing(text, tools):
    it = route_rules(text, RouteContext())
    assert ([s["tool"] for s in it.args["steps"]] if it.kind == "multi" else [it.tool]) == tools


# -- the tools ---------------------------------------------------------------------------------------

@pytest.fixture
def reg(tmp_path):
    r = ToolRegistry(Store(tmp_path / "t.db"))
    register_expense_actions(r, r.store)
    return r


def tell(reg, text, lang="en"):
    it = expense_intent(text)
    steps = it.args["steps"] if it.kind == "multi" else [{"tool": it.tool, "args": it.args}]
    return [phrase(s["tool"], reg.request(s["tool"], s["args"], "voice"), lang) for s in steps]


NOON = dt.datetime(2027, 1, 14, 12).timestamp()  # a Thursday


@pytest.fixture
def noon(monkeypatch):
    clock = types.SimpleNamespace(now=NOON)
    monkeypatch.setattr("backend.expenses.time", types.SimpleNamespace(time=lambda: clock.now))
    return clock


@pytest.mark.parametrize("period, start, end", [
    ("today", "2027-01-14", "2027-01-15"), ("yesterday", "2027-01-13", "2027-01-14"), ("this_week", "2027-01-11", "2027-01-18"),
    ("last_week", "2027-01-04", "2027-01-11"), ("this_month", "2027-01-01", "2027-02-01"), ("last_month", "2026-12-01", "2027-01-01"),
    ("this_year", "2027-01-01", "2028-01-01")])
def test_periods(period, start, end):
    assert [dt.datetime.fromtimestamp(t).isoformat() for t in span(period, NOON)] == [f"{start}T00:00:00", f"{end}T00:00:00"]


def test_a_week_with_its_total_by_category(reg, noon):
    assert tell(reg, "Spent 250 on lunch") == ["Saved 250 rupees for lunch."]
    assert tell(reg, "పెట్రోల్‌కి 500", "te") == ["పెట్రోల్‌కి ఐదు వందల రూపాయలు రాసుకున్నాను."]
    assert tell(reg, "auto ke 80 diye", "hi") == ["ऑटो के 80 रुपये लिख लिए।"]
    assert tell(reg, "yesterday I spent 130 on dinner") == ["Saved 130 rupees for dinner, spent yesterday."]
    assert tell(reg, "3 days ago I paid 450 for groceries") == ["Saved 450 rupees for groceries, spent on 11 January."]
    assert tell(reg, "4 days ago I paid 9000 rent") == ["Saved 9,000 rupees for rent, spent on 10 January."]  # a Sunday: the week before
    assert tell(reg, "how much did I spend this week?") == ["You spent 1,410 rupees this week. That's 580 on travel, 450 on groceries and 380 on food."]
    assert tell(reg, "ఈ వారం ఎంత ఖర్చు చేశాను", "te") == ["ఈ వారం మొత్తం వెయ్యి నాలుగు వందల పది రూపాయలు ఖర్చు చేశారు. ప్రయాణాలకి ఐదు వందల ఎనభై, "
                                                        "సరుకులకి నాలుగు వందల యాభై, తిండికి మూడు వందల ఎనభై."]
    assert tell(reg, "इस हफ्ते कितना खर्च किया", "hi") == ["इस हफ़्ते आपने 1410 रुपये खर्च किए। आने-जाने पर 580, राशन पर 450 और खाने पर 380।"]
    assert tell(reg, "how much did I spend last week") == ["You spent 9,000 rupees last week, all on the house."]
    assert tell(reg, "how much did I spend on petrol this week") == ["You spent 500 rupees on petrol this week."]
    assert tell(reg, "how much did I spend on food this month") == ["You spent 380 rupees on food this month."]
    assert tell(reg, "how much did I spend on the cinema this month") == ["I have no expenses on movie noted for this month."]
    assert tell(reg, "how much did I spend last month") == ["I have no expenses noted for last month."]
    assert tell(reg, "list my expenses for yesterday") == ["Your expenses for yesterday: 130 on dinner. That's 130 rupees in all."]
    noon.now += 7 * 86400  # a week later
    assert tell(reg, "how much did I spend this week") == ["I have no expenses noted for this week."]


def test_many_categories_and_a_long_list(reg):
    for text in ("paid 9000 rent", "spent 800 on petrol", "bought a shirt for 700", "paid 600 for medicines", "spent 500 on groceries", "lunch 250", "spent 100 on an umbrella"):
        tell(reg, text)
    assert tell(reg, "how much did I spend today") == ["You spent 11,950 rupees today. That's 9,000 on the house, 800 on travel, 700 on shopping, 600 on health "
                                                       "and 850 on everything else."]
    assert tell(reg, "show my expenses for today")[0].startswith("The latest 5 of your 7 expenses for today: 100 on umbrella, 250 on lunch, ")


def test_something_unknown_goes_under_other_things(reg):
    assert tell(reg, "spent 300 on an umbrella") == ["Saved 300 rupees for umbrella. I put it under other things."]
    assert tell(reg, "గొడుగుకి 300 ఖర్చు చేశాను", "te") == ["గొడుగుకి మూడు వందల రూపాయలు రాసుకున్నాను."]
    assert reg.store.list_expenses()[0]["category"] == "other"


def test_other_money_is_not_saved_as_rupees(reg):
    assert tell(reg, "Spent $20 on a book") == ["I keep expenses in rupees only. Tell me the amount in rupees."]
    assert reg.store.list_expenses() == []


def test_deleting_asks_first(reg):
    tell(reg, "Spent 250 on lunch and 80 on auto")
    res = reg.request("expense_delete", {}, "voice")
    assert res["status"] == "needs_confirmation" and res["tool"] == "expense_remove" and res["offered_by"] == "expense_delete"
    assert expense_question(res["args"], "en") == "delete the 80 rupees for auto" and res["summary"] == "delete the 80 rupees for auto"
    assert reg.confirm(res["action_id"], False)["status"] != "ok" and len(reg.store.list_expenses()) == 2
    res = reg.request("expense_delete", {"which": "lunch"}, "voice")
    assert expense_question(res["args"], "te") == "లంచ్‌కి రాసిన రెండు వందల యాభై రూపాయలు డిలీట్" and expense_question(res["args"], "hi") == "लंच के 250 रुपये का खर्च डिलीट"
    assert phrase("expense_remove", reg.confirm(res["action_id"], True), "en") == "Deleted the 250 rupees for lunch."
    assert [e["what"] for e in reg.store.list_expenses()] == ["auto"]
    assert phrase("expense_delete", reg.request("expense_delete", {"which": "lunch"}, "voice"), "en") == "I can't find an expense like that."
    # in a command of several steps nobody can be asked
    res = reg.run_step("expense_delete", {}, "voice", confirmed=False)
    assert res["status"] == "error" and "on its own" in phrase("expense_delete", res, "en") and len(reg.store.list_expenses()) == 1


def test_the_last_expense_is_the_one_told_last(reg):
    tell(reg, "Spent 250 on lunch")
    tell(reg, "yesterday I spent 300 on petrol")
    assert reg.request("expense_delete", {}, "voice")["args"]["what"] == "petrol"


def test_correcting_an_amount(reg):
    tell(reg, "Spent 250 on lunch")
    assert tell(reg, "change the lunch expense to 300") == ["Changed lunch from 250 to 300 rupees."]
    assert tell(reg, "మార్చు ఖర్చు 350", "te") == ["లంచ్‌కి మూడు వందలు బదులు మూడు వందల యాభై రూపాయలు అని మార్చాను."]
    assert [e["amount"] for e in reg.store.list_expenses()] == [350]


def test_kept_exported_and_erased(tmp_path):
    store = Store(tmp_path / "t.db")
    store.add_expense(250, "food", "lunch", "lunch", time.time())
    again = Store(tmp_path / "t.db")
    assert [(e["amount"], e["what"]) for e in again.export_all()["expenses"]] == [(250, "lunch")]
    again.erase_all()
    assert again.list_expenses() == []


def test_rules_of_the_security_centre(reg):
    """Also possible while automation is stopped; another device needs the permission to use what is saved here."""
    centre = reg.security = SecurityCenter(reg.store)
    centre.stop_all()
    assert tell(reg, "Spent 250 on lunch") == ["Saved 250 rupees for lunch."]
    for allowed in (False, True):
        token = current_device.set({"id": "d", "name": "Sample tablet", "permissions": {"actions": True, "data": allowed}})
        try:
            assert reg.request("expense_total", {}, "voice")["status"] == ("ok" if allowed else "error")
        finally:
            current_device.reset(token)


def test_never_a_wrong_success(reg, monkeypatch):
    monkeypatch.setattr(reg.store, "get_expense", lambda eid: None)
    res = reg.request("expense_add", {"amount": 250, "what": "lunch"}, "voice")
    assert res["status"] == "unverified" and "Saved" not in phrase("expense_add", res, "en")


# -- spoken --------------------------------------------------------------------------------------------

@pytest.fixture
def talk(tmp_path, monkeypatch):
    """One window of KOCHERLA with everything around it made up: ``talk(text)`` gives the reply that is spoken."""
    from backend.config import Settings

    store = Store(tmp_path / "s.db")
    tools = ToolRegistry(store)
    tools.security = SecurityCenter(store)
    register_expense_actions(tools, store)
    heard = []

    async def transcribe(audio, model, language=None, initial_prompt=None, hint=None):
        text = heard.pop(0)
        lang = "te" if re.search("[\u0C00-\u0C7F]", text) else "hi" if re.search("[\u0900-\u097F]", text) else "en"
        return types.SimpleNamespace(text=text, language=lang, processing_s=0.1, rtf=0.1, audio_s=1.0, language_probability=1.0, language_model="base",
                                     to_dict=lambda: {"text": text})

    monkeypatch.setattr(vs.system, "output_peak", lambda: 0.0)
    s = vs.VoiceSession(types.SimpleNamespace(
        store=store, settings=Settings(warm_llm=False), tools=tools, llm_router=None, llm_router_enabled=False, devices=None, security=None, sessions=set(),
        media=types.SimpleNamespace(player=types.SimpleNamespace(duck=lambda on: None, active=False, state="stopped")), memory_enabled=False, quit_at=None,
        learning=None, phone=types.SimpleNamespace(call_state=lambda: "idle", conns={}, last_seen={}, rung=lambda: [], chats=Chats()),
        monitor=types.SimpleNamespace(record_error=lambda *a: None),
        stt=types.SimpleNamespace(available=lambda m: True, transcribe=transcribe, vocab=[])), None, None)
    spoken = []

    async def emit(kind, **data):
        pass

    async def sound(text, lang, speed=1.0):
        spoken.append(text)
        return types.SimpleNamespace(text=text, speed=speed, processing_s=0.1, audio_s=1.0, sample_rate=16000, voice="v", pcm16=b"\0\0" * 1600)

    async def piece(sp, text, first, after_break=False):
        s.audio_seq += 1

    async def llm(text, *a, **k):
        raise AssertionError("the model must not be asked for " + text)

    s.emit, s._make_speech, s._send_piece, s._llm_reply = emit, sound, piece, llm

    async def say(text):
        spoken.clear()
        heard.append(text)
        s._start_turn(np.zeros(16000, dtype=np.float32), speech_s=1.0)
        await s.turn_task
        await s.on_text(json.dumps({"type": "playback_done", "seq": s.audio_seq}))
        return " ".join(spoken)

    say.store = store
    return say


def test_in_a_conversation(talk):
    async def go():
        assert await talk("Spent 250 on lunch and 80 on auto.") == "Saved 250 rupees for lunch, sir. Saved 80 rupees for auto."
        assert await talk("How much did I spend today?") == "You spent 330 rupees today, sir. That's 250 on food and 80 on travel."
        assert await talk("Delete the last expense.") == "Shall I delete the 80 rupees for auto, sir? Say yes or no."
        assert "80" not in await talk("No.") and len(talk.store.list_expenses()) == 2
        assert await talk("Delete the lunch expense.") == "Shall I delete the 250 rupees for lunch, sir? Say yes or no."
        assert await talk("Yes.") == "Deleted the 250 rupees for lunch, sir."
        assert [e["what"] for e in talk.store.list_expenses()] == ["auto"]
        assert await talk("పెట్రోల్‌కి 500") == "పెట్రోల్‌కి ఐదు వందల రూపాయలు రాసుకున్నాను."
    asyncio.run(go())


# -- the Expenses page --------------------------------------------------------------------------------

def test_the_page_adds_lists_and_deletes(app_client):
    add = lambda **x: app_client.post("/api/expenses", json=x)  # noqa: E731
    petrol = add(amount=500, what=" petrol\n").json()
    assert (petrol["what"], petrol["category"], petrol["item"]) == ("petrol", "travel", "petrol")  # as if it had been spoken
    assert add(amount=99.5, what="petrol", category="gifts").json()["category"] == "gifts"
    assert add(amount=20).json()["category"] == "other"
    r = app_client.get("/api/expenses").json()
    assert (r["period"], r["total"], r["count"], len(r["expenses"])) == ("this_month", 619.5, 3, 3)
    assert r["by"][0] == {"category": "travel", "amount": 500.0}
    assert app_client.delete(f"/api/expenses/{petrol['id']}").json() == {"deleted": True}
    assert app_client.delete(f"/api/expenses/{petrol['id']}").json() == {"deleted": False}
    assert app_client.get("/api/expenses?period=today").json()["total"] == 119.5
    assert app_client.get("/api/expenses?period=last_month").json()["count"] == 0
    assert app_client.get("/api/expenses/category", params={"what": "చాయ్ లంచ్"}).json() == {"category": "food"}


@pytest.mark.parametrize("body", [{"amount": 0}, {"amount": -5}, {"amount": 10_000_000}, {"amount": "many"}, {"what": "tea"},
                                  {"amount": 5, "category": "nonsense"}, {"amount": 5, "what": "x" * 81}])
def test_the_page_refuses_nonsense(app_client, body):
    assert app_client.post("/api/expenses", json=body).status_code in (400, 422)
    assert app_client.get("/api/expenses?period=this_year").json()["count"] == 0


def test_the_page_shows_more_than_fifty(app_client):
    for i in range(60):
        app_client.post("/api/expenses", json={"amount": 1, "what": "tea"})
    assert len(app_client.get("/api/expenses").json()["expenses"]) == 60
    assert app_client.get("/api/expenses?period=forever").status_code == 400


def test_expenses_need_the_permission_for_personal_data():
    from backend.lan.guard import DATA_PREFIXES

    assert "/api/expenses/abc".startswith(DATA_PREFIXES)

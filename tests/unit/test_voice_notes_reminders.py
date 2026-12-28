"""Voice commands for reminders and notes in English, Telugu and Hindi (script and romanised)."""
from __future__ import annotations

import datetime as dt

import pytest

from backend.actions.catalog import register_device_actions
from backend.actions.commands import parse_command
from backend.actions.media import LocalPlayer, MediaActions, MusicLibrary
from backend.actions.phrases import phrase
from backend.memory.store import Store
from backend.tools.registry import ToolRegistry
from backend.voice.intents import parse_intent


def intent(text):
    return parse_intent(text) or parse_command(text)


@pytest.mark.parametrize("text, minutes, body", [
    ("remind me in 5 minutes to drink water", 5, "drink water"),
    ("remind me to call amma in 10 minutes", 10, "call amma"),
    ("set a reminder for half an hour", 30, "Reminder"),
    ("naaku 5 nimishalalo gurthu cheyyi", 5, "మీరు అడిగిన రిమైండర్"),
    ("10 nimishala tarvata amma ki phone cheyyali ani gurthu cheyyi", 10, "amma ki phone cheyyali"),
    ("oka ganta tarvata meeting undi ani gurthu cheyyi", 60, "meeting undi"),
    ("నాకు 5 నిమిషాల్లో గుర్తు చేయి", 5, "మీరు అడిగిన రిమైండర్"),
    ("అమ్మకి ఫోన్ చేయాలని 10 నిమిషాల్లో గుర్తు చేయి", 10, "అమ్మకి ఫోన్ చేయాలని"),
    ("ఇరవై ఐదు నిమిషాల తర్వాత గుర్తు చేయి", 25, "మీరు అడిగిన రిమైండర్"),
    ("10 minute baad mujhe yaad dilana", 10, "आपका रिमाइंडर"),
    ("mujhe paanch minute mein paani peene ki yaad dila do", 5, "paani peene"),
    ("मुझे 10 मिनट बाद याद दिलाना कि दूध लाना है", 10, "दूध लाना है"),
    ("aadha ghanta baad yaad dilana", 30, "आपका रिमाइंडर"),
])
def test_reminder_after_a_duration(text, minutes, body):
    it = intent(text)
    assert it is not None and it.tool == "set_reminder", text
    assert it.args == {"text": body, "minutes": minutes}


@pytest.mark.parametrize("text, hour, body", [
    ("remind me to take medicine at 9 pm", 21, "take medicine"),
    ("సాయంత్రం 6 గంటలకి మందులు వేసుకోవాలని గుర్తు చేయి", 18, "మందులు వేసుకోవాలని"),
    ("शाम छह बजे दवाई याद दिलाना", 18, "दवाई"),
])
def test_reminder_at_a_clock_time(text, hour, body):
    it = intent(text)
    assert it is not None and it.tool == "set_reminder", text
    assert it.args["text"] == body
    due = dt.datetime.now() + dt.timedelta(minutes=it.args["minutes"])
    assert (due.hour, due.minute) in ((hour, 0), (hour - 1, 59))  # rounded to the minute
    assert 1 <= it.args["minutes"] <= 24 * 60


@pytest.mark.parametrize("text, body", [
    ("ek note likho: doodh lana hai", "doodh lana hai"),
    ("note karo kal meeting hai", "kal meeting hai"),
    ("kal bank jana hai note kar lo", "kal bank jana hai"),
    ("rendu packets milk konali ani note cheyyi", "rendu packets milk konali"),
    ("నోట్ రాసుకో రేపు మీటింగ్ ఉంది", "రేపు మీటింగ్ ఉంది"),
    ("రేపు మీటింగ్ ఉంది అని నోట్ రాసుకో", "రేపు మీటింగ్ ఉంది"),
    ("एक नोट लिखो कल बैंक जाना है", "कल बैंक जाना है"),
    ("take a note buy bread", "buy bread"),
])
def test_notes(text, body):
    it = intent(text)
    assert it is not None and it.tool == "create_note", text
    assert it.args["body"] == body


@pytest.mark.parametrize("text, tool", [
    ("what are my reminders", "list_reminders"),
    ("naa reminders enti", "list_reminders"),
    ("నా అలారాలు ఏమున్నాయి", "list_reminders"),
    ("मेरे रिमाइंडर दिखाओ", "list_reminders"),
    ("read my notes", "list_notes"),
    ("naa notes chupinchu", "list_notes"),
    ("मेरे नोट्स दिखाओ", "list_notes"),
])
def test_reading_back(text, tool):
    it = intent(text)
    assert it is not None and it.tool == tool, text


@pytest.mark.parametrize("text, tool", [
    ("set an alarm for 6 am", "set_alarm"),
    ("timer 5 minutes", "set_timer"),
    ("open notepad", "open_app"),
    ("doodh task list mein likho", "task_add"),
    ("remind me to call amma", None),  # no time: the conversation asks, nothing is guessed
    ("ek note likho", None),  # nothing to write yet
    ("how do reminders work in android", None),
])
def test_other_commands_are_not_taken(text, tool):
    it = intent(text)
    assert (it.tool if it else None) == tool, text


@pytest.fixture
def reg(tmp_path):
    r = ToolRegistry(Store(tmp_path / "t.db"))
    register_device_actions(r, MediaActions(MusicLibrary(lambda: []), LocalPlayer()))
    return r


def test_spoken_replies_for_set_and_list(reg):
    res = reg.request("set_reminder", {"text": "call Amma", "minutes": 10})
    assert phrase("set_reminder", res, "en") == "Okay, I'll remind you in 10 minutes."
    assert phrase("set_reminder", res, "te") == "సరే, పది నిమిషాలలో గుర్తు చేస్తాను."
    assert phrase("set_reminder", res, "hi") == "ठीक है, 10 मिनट बाद याद दिला दूँगा।"
    later = reg.request("set_reminder", {"text": "pay rent", "minutes": 60 * 24 * 2})
    assert "remind you on " in phrase("set_reminder", later, "en")
    assert not any(c.isdigit() for c in phrase("set_reminder", later, "te"))  # the Telugu voice cannot read digits

    listed = reg.request("list_reminders", {})
    assert [x["text"] for x in listed["result"]["reminders"]] == ["call Amma", "pay rent"]
    assert phrase("list_reminders", listed, "en").startswith("Coming up (2): call Amma at ")
    assert phrase("list_reminders", {"status": "ok", "result": {"reminders": []}}, "te") == \
        "రాబోయే రిమైండర్లు, అలారాలు ఏమీ లేవు."

    assert phrase("list_notes", reg.request("list_notes", {}), "hi") == "अभी कोई नोट नहीं है।"
    reg.request("create_note", {"title": "milk", "body": "milk"})
    assert phrase("list_notes", reg.request("list_notes", {}), "en") == "Notes saved: 1. The latest: milk."

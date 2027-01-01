"""Reminders and alarms for a day and a time (backend/actions/times.py: moment): "tomorrow at 9 am", "on Monday at half past six".
It is Saturday, 2 January 2027, 10:20."""
import datetime as dt

import pytest

from backend.actions import notes_reminders as nr
from backend.actions.catalog import DeviceActions
from backend.actions.commands import parse_command
from backend.actions.phrases import phrase
from backend.actions.times import moment
from backend.memory.store import Store
from backend.tools.registry import ToolError, ToolRegistry

NOW = dt.datetime(2027, 1, 2, 10, 20)


class Clock(dt.datetime):
    @classmethod
    def now(cls, tz=None):
        return NOW


@pytest.fixture
def remind(monkeypatch):
    monkeypatch.setattr(nr, "dt", type("dt", (), {"datetime": Clock, "timedelta": dt.timedelta, "date": dt.date}))

    def ask(said):
        it = nr.reminder_intent(said)
        if it is None:
            return None
        due = NOW + dt.timedelta(minutes=it.args["minutes"])
        return f"{due.month}/{due.day} {due:%H:%M}", it.args["text"]
    return ask


@pytest.mark.parametrize("said, when, text", [
    ("remind me to call home tomorrow at 9 am", "1/3 09:00", "call home"),
    ("remind me tomorrow at 9 am to call home", "1/3 09:00", "call home"),
    ("remind me at half past seven to eat", "1/2 19:30", "eat"),
    ("remind me at quarter to eight to leave", "1/2 19:45", "leave"),
    ("remind me to pay the bill on Monday at 10 am", "1/4 10:00", "pay the bill"),
    ("remind me to drink water at six thirty pm", "1/2 18:30", "drink water"),
    ("remind me to study at seven forty five", "1/2 19:45", "study"),
    ("remind me tonight at nine to lock the door", "1/2 21:00", "lock the door"),
    ("remind me on 5 January at 4 pm to renew it", "1/5 16:00", "renew it"),
    ("remind me to renew it on January 5th at 4 pm", "1/5 16:00", "renew it"),
    ("remind me at 6 pm to take 2 tablets", "1/2 18:00", "take 2 tablets"),
    ("remind me to buy 3 apples at 6", "1/2 18:00", "buy 3 apples"),
    ("remind me to watch the nine o'clock news at 8:45 pm", '1/2 20:45', "watch the nine o'clock news"),
    ("remind me to prepare for tomorrow's meeting at 6 pm", '1/2 18:00', "prepare for tomorrow's meeting"),
    ("remind me to call Ravi day after tomorrow at 11 am", "1/4 11:00", "call Ravi"),
    ("remind me next Friday at 5 pm to submit the form", "1/8 17:00", "submit the form"),
    ("remind me on Saturday at 9 am to clean", "1/9 09:00", "clean"),
    ("remind me on Saturday at 9 pm to clean", "1/2 21:00", "clean"),
    ("remind me to wake up at 5 in the morning", "1/3 05:00", "wake up"),
    ("remind me in the evening at 6 to water the plants", "1/2 18:00", "water the plants"),
    ("remind me to take medicine at 8 o'clock at night", '1/2 20:00', 'take medicine'),
    ("remind me to call Amma at 7 tomorrow evening", "1/3 19:00", "call Amma"),
    ("remind me today at 4:15 pm to join the call", "1/2 16:15", "join the call"),
    ("set a reminder for tomorrow at 9 am to go to the bank", "1/3 09:00", "go to the bank"),
    ("remind me to go to the May fair at 5 pm", "1/2 17:00", "go to the May fair"),
    ("remind me at 5 to 6 to leave", "1/2 17:55", "leave"),
    ("remind me to read page 12 at 9 pm", "1/2 21:00", "read page 12"),
    ("repu udayam 9 gantalaki amma ki call cheyali ani gurthu cheyyi", "1/3 09:00", "amma ki call cheyali"),
    ("రేపు ఉదయం తొమ్మిది గంటలకి అమ్మకి ఫోన్ చేయాలని గుర్తు చేయి", "1/3 09:00", "అమ్మకి ఫోన్ చేయాలని"),
    ("సోమవారం ఉదయం 10 గంటలకి బ్యాంక్\u200cకి వెళ్ళాలని గుర్తు చేయి", "1/4 10:00", "బ్యాంక్\u200cకి వెళ్ళాలని"),
    ("సాయంత్రం 6 గంటలకి మందులు అని గుర్తు చేయి", "1/2 18:00", "మందులు"),
    ("kal subah 9 baje mummy ko phone karna yaad dilana", "1/3 09:00", "mummy ko phone karna"),
    ("कल सुबह नौ बजे बैंक जाना याद दिलाना", "1/3 09:00", "बैंक जाना"),
    ("शाम छह बजे दवाई याद दिलाना", "1/2 18:00", "दवाई"),
    ("सोमवार को शाम पाँच बजे बिल भरना याद दिलाना", "1/4 17:00", "बिल भरना"),
])
def test_the_day_and_the_time_are_understood(remind, said, when, text):
    assert remind(said) == (when, text)


@pytest.mark.parametrize("said", ["remind me to call home", "remind me tomorrow to call home", "remind me on Monday to pay"])
def test_without_a_time_nothing_is_guessed(remind, said):
    assert remind(said) is None


@pytest.mark.parametrize("now, said, when", [
    ((3, 1, 50), "tomorrow at 9 am", (2027, 1, 3, 9, 0)),  # soon after midnight, tomorrow morning is this morning
    ((2, 6, 0), "tomorrow at 7", (2027, 1, 3, 7, 0)), ((2, 20, 0), "on 1 January at 8 am", (2028, 1, 1, 8, 0)), ((2, 20, 0), "on 31 April at 8 am", (2027, 1, 3, 8, 0))])
def test_days_from_other_moments(now, said, when):
    assert moment(said, dt.datetime(2027, 1, *now))[0] == dt.datetime(*when)


def test_alarms_for_another_day(tmp_path):
    tomorrow = dt.datetime.now() + dt.timedelta(days=1, hours=-4)  # "tomorrow" before 4 in the morning: see above
    it = parse_command("set an alarm for tomorrow at 7 am")
    assert it.args == {"at": "07:00", "date": tomorrow.date().isoformat()} and parse_command("set an alarm for 6:30 am").args == {"at": "06:30"}
    d = DeviceActions(ToolRegistry(Store(tmp_path / "t.db")), None)
    far = dt.date.today() + dt.timedelta(days=1)
    r = d.set_alarm("07:00", date=far.isoformat())
    assert r["verified"] and dt.datetime.fromtimestamp(r["due_at"]) == dt.datetime.combine(far, dt.time(7))
    assert "tomorrow at 7:00 AM" in phrase("set_alarm", {"status": "ok", "result": r}, "en") and "రేపు ఉదయం" in phrase("set_alarm", {"status": "ok", "result": r}, "te")
    for wrong in ("2020-01-01", "soon", "2099-01-01"):
        with pytest.raises(ToolError):
            d.set_alarm("07:00", date=wrong)

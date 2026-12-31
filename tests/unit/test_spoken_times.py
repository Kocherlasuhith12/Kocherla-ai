"""Clock times and lengths of time as people say them, in English, Telugu and Hindi (backend/actions/times.py):
the PC's alarms and timers, and those on the phone. Before 2026-12-31, "six thirty" set a 6:00 alarm."""
from __future__ import annotations

import datetime as dt

import pytest

from backend.actions.times import clock_time, length_minutes, time_left_over

NOW = dt.datetime(2026, 12, 31, 15, 0, 20)  # 3 pm


@pytest.mark.parametrize("said,at", [
    # English
    ("6 am", "06:00"), ("6:30 am", "06:30"), ("6.30 a.m.", "06:30"), ("6 30 am", "06:30"), ("630 am", "06:30"),
    ("six thirty am", "06:30"), ("six forty five am", "06:45"), ("half past six am", "06:30"),
    ("quarter past six am", "06:15"), ("quarter to six am", "05:45"), ("6 and a half am", "06:30"),
    ("ten past six am", "06:10"), ("20 minutes to seven am", "06:40"), ("six oh five am", "06:05"),
    ("6 o'clock in the morning", "06:00"), ("one thirty pm", "13:30"), ("quarter to one pm", "12:45"),
    ("tomorrow at 6", "06:00"), ("tomorrow at 6 pm", "18:00"), ("tonight at 9", "21:00"), ("18:45", "18:45"),
    ("12 am", "00:00"), ("12 pm", "12:00"), ("12:30 am", "00:30"), ("12 at night", "00:00"), ("noon", "12:00"),
    ("midnight", "00:00"), ("1 at night", "01:00"),
    ("at 6", "18:00"), ("at 2", "02:00"),  # no part of the day said: the next one that comes
    ("good night wake me up at 6", "18:00"),  # "good night" is not about the time
    # Telugu
    ("ఉదయం ఆరున్నరకి", "06:30"), ("ఉదయం ఆరు ముప్పైకి", "06:30"), ("ఉదయం ఆరింటికి", "06:00"), ("ఉదయం ఆరుకి", "06:00"),
    ("ఉదయం ఏడున్నర గంటలకి", "07:30"), ("ఉదయం 6 గంటల 30 నిమిషాలకి", "06:30"), ("ఉదయం 6:30కి", "06:30"),
    ("ఉదయం ఆరు గంటల నలభై ఐదు నిమిషాలకు", "06:45"), ("ఉదయం పావు తక్కువ ఏడుకి", "06:45"), ("ఉదయం పదిగంటలకి", "10:00"),
    ("రాత్రి తొమ్మిదిన్నరకి", "21:30"), ("రాత్రి 12 గంటలకి", "00:00"), ("మధ్యాహ్నం ఒంటి గంటకి", "13:00"),
    ("తెల్లవారుజామున నాలుగు గంటలకి", "04:00"), ("సాయంత్రం ౬ గంటలకి", "18:00"), ("udayam aarunnaraki", "06:30"),
    ("udayam aarintiki", "06:00"), ("ratri tommidinnaraki", "21:30"),
    # Hindi
    ("सुबह साढ़े छह बजे", "06:30"), ("सुबह सवा छह बजे", "06:15"), ("सुबह पौने सात बजे", "06:45"), ("रात डेढ़ बजे", "01:30"),
    ("सुबह छह बजकर तीस मिनट", "06:30"), ("दोपहर ढाई बजे", "14:30"), ("रात को दो बजे का अलार्म लगा दो", "02:00"),
    ("आधी रात को", "00:00"), ("सुबह ६ बजे", "06:00"), ("subah sadhe chhe baje", "06:30"), ("shaam paanch baje", "17:00"),
    # counted from now (15:00:20), rounded up to the next whole minute
    ("in 20 minutes", "15:21"), ("in half an hour", "15:31"), ("in an hour and a half", "16:31"),
    ("in 1 hour 30 minutes", "16:31"), ("20 నిమిషాల తర్వాత", "15:21"), ("గంట తర్వాత", "16:01"), ("రెండున్నర గంటల తర్వాత", "17:31"),
    ("दो घंटे बाद", "17:01"), ("10 minute ke baad", "15:11"),
])
def test_clock_times(said, at):
    got = clock_time(said, NOW)
    assert got is not None and got.at == at, got


@pytest.mark.parametrize("said", ["set an alarm", "अलार्म लगा दो", "ek alarm laga do", "ఒక అలారం పెట్టు", "set one for me", "25:70",
                                  "in 3 days", "alarm in 10"])
def test_no_time_is_made_up(said):
    assert clock_time(said, NOW) is None


@pytest.mark.parametrize("said,minutes", [
    ("set a 10 minute timer", 10), ("10-minute timer", 10), ("1 hour and 30 minutes", 90), ("1 hour 30", 90),
    ("an hour and a half", 90), ("one and a half hours", 90), ("half an hour", 30), ("90 seconds", 1.5),
    ("2 minutes 30 seconds", 2.5), ("twenty five minutes", 25), ("an hour timer", 60),
    ("పది నిమిషాల టైమర్", 10), ("రెండున్నర గంటల టైమర్", 150), ("గంటన్నర టైమర్", 90), ("అరగంట టైమర్", 30), ("30 సెకన్ల టైమర్", 0.5),
    ("దస", None), ("दस मिनट का टाइमर", 10), ("डेढ़ घंटे का टाइमर", 90), ("ढाई मिनट", 2.5), ("do minute ka timer", 2),
    ("timer", None), ("start the timer for 5", None),
])
def test_lengths_of_time(said, minutes):
    got = length_minutes(said)
    assert (round(got[0], 3) if got else None) == minutes, got


def test_what_was_not_understood_is_reported():
    """A caller that must not guess asks again when a number or a time word is left over."""
    for said, left in [("set an alarm for 6 am", False), ("at 6 and 7 am", True), ("set 2 alarms for 6 am", True),
                       ("ek alarm laga do subah 6 baje", False), ("6 am for gym", False)]:
        assert time_left_over(clock_time(said, NOW).rest) is left, said


def test_the_pcs_own_alarms_and_timers_use_them():
    from backend.actions.router import RouteContext, route_rules

    for said, tool, args in [("set an alarm for six thirty am", "set_alarm", {"at": "06:30"}),
                             ("ఉదయం ఆరున్నరకి అలారం పెట్టు", "set_alarm", {"at": "06:30"}),
                             ("सुबह साढ़े छह बजे का अलार्म लगाओ", "set_alarm", {"at": "06:30"}),
                             ("set a timer for 1 hour 30 minutes", "set_timer", {"minutes": 90.0})]:
        it = route_rules(said, RouteContext())
        assert it is not None and (it.tool, it.args) == (tool, args), (said, it)


def test_the_am_in_amma_is_not_the_morning():
    from backend.actions.commands import AM_W, PM_W
    import re

    assert not re.search(AM_W, "remind me to call Amma at 6", re.I) and re.search(AM_W, "at 6 am", re.I)
    assert not re.search(PM_W, "ask the pmo at 6", re.I) and re.search(PM_W, "6pm", re.I)
    assert re.search(PM_W, "at 6 pm", re.I) and re.search(AM_W, "ఉదయం 6 కి")

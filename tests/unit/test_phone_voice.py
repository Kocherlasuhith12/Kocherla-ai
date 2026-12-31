"""What people say for calls, music, the flashlight, alarms and timers on the phone, in English, Telugu and
Hindi, and what KOCHERLA makes of it (backend/phone/intents.py). Rules only: nothing is sent to a phone.
The expected answers were written before the rules were tried on the sentences."""
from __future__ import annotations

import pytest

from backend.actions.router import RouteContext, route_rules
from backend.phone.intents import call_command


def T(tool, **args):
    return "tool", tool, args


TALK = (None, None, {})  # ordinary conversation, or left to it
STOP, DENY, CONFIRM = ("stop", None, {}), ("deny", None, {}), ("confirm", None, {})
ANSWER, END, WHO = T("phone_answer_call"), T("phone_end_call"), T("phone_who_calling")
PLAY, PAUSE, NEXT, PREVIOUS = (T("phone_media", action=a) for a in ("play", "pause", "next", "previous"))
LIGHT_ON, LIGHT_OFF = T("phone_flashlight", on=True), T("phone_flashlight", on=False)
SAY_CALLS, HUSH_CALLS = T("phone_announce_calls", on=True), T("phone_announce_calls", on=False)
ALARMS, TIMERS = T("phone_clock", tab="alarms", change=False), T("phone_clock", tab="timers", change=False)
CHANGE_ALARMS, CHANGE_TIMERS = T("phone_clock", tab="alarms", change=True), T("phone_clock", tab="timers", change=True)
WHEN, OTHER_DAY = T("phone_alarm", at=""), T("phone_alarm", at="", day="other")


def song(name):
    return T("phone_media", action="play", song=name)


def alarm(at, day=None):
    return T("phone_alarm", at=at, **({"day": day} if day else {}))


def timer(minutes):
    return T("phone_timer", minutes=minutes)


def steps(*s):
    return "multi", None, {"steps": [{"tool": t, "args": a} for _, t, a in s]}


def got(text, **ctx):
    it = route_rules(text, RouteContext(**ctx))
    return (it.kind, it.tool, it.args) if it else TALK


SAID = [
    # -- calls --
    (ANSWER, ["Kocherla, answer the call", "Hey Kocherla, pick up my phone.", "can you answer the phone",
              "answer the call for me", "take the call", "accept the incoming call", "receive the call", "pick the call up",
              "call receive karo", "phone utha lo", "call ettu", "phone ettandi", "call attend chey", "కాల్ లిఫ్ట్ చెయ్యి",
              "ఫోన్ ఎత్తండి", "కాల్ అటెండ్ చేయి", "कॉल रिसीव करो", "फ़ोन उठा लो", "कॉल अटेंड कर लो"]),
    (END, ["decline the call", "cut the call", "call cut cheyyi", "call cut", "कॉल काट दो"]),
    (T("phone_call", contact="Amma"), ["call Amma"]), (T("phone_call", contact="Ravi"), ["Ravi ki call cheyyi"]),
    (WHO, ["tell me who's calling", "who is ringing", "whose call is it", "who is the caller", "evari call idi",
           "evari nundi call vastondi", "నాకు ఎవరు కాల్ చేస్తున్నారు", "ఎవరి కాల్", "ఫోన్ ఎవరు చేస్తున్నారు", "kiska call hai",
           "kiska phone aa raha hai", "किसकी कॉल आ रही है", "कौन फ़ोन कर रहा है"]),
    (SAY_CALLS, ["announce calls", "tell me who is calling when my phone rings", "when my phone rings, tell me who is calling",
                 "call vachinappudu evaro cheppu", "कॉल आने पर बताओ कौन है"]),
    (HUSH_CALLS, ["stop announcing calls", "don't announce my calls", "turn off call announcements",
                  "don't tell me who is calling", "కాల్ వచ్చినప్పుడు చెప్పొద్దు", "कॉल आने पर मत बताना"]),
    # -- music and videos on the phone --
    (PAUSE, ["Kocherla, please pause the song on my phone.", "pause my phone's music", "my phone music stop",
             "stop playing on my phone", "turn off the music on my phone", "stop spotify on my phone",
             "మొబైల్‌లో మ్యూజిక్ ఆపేయి", "phone me gaana band kar do", "मोबाइल पर गाना बंद करो"]),
    (PLAY, ["play on my phone", "continue the song on my phone", "play my phone music", "resume playing on my phone",
            "play the video on my phone", "unpause my phone's music", "put on some music on my phone", "turn on my phone music",
            "phone lo music on cheyyi", "ఫోన్ లో మ్యూజిక్ ప్లే చేయి", "फ़ोन में गाने बजाओ", "फ़ोन पर गाना चालू करो"]),
    (NEXT, ["skip this song on my phone", "play the next song on my phone", "change the song on my phone",
            "go to the next track on my phone", "on my phone, next song", "next video on my phone", "mobile lo next paata pettu",
            "phone lo tarvata paata", "phone lo paata marchu", "ఫోన్‌లో తర్వాతి పాట పెట్టు", "ఫోన్‌లో పాట మార్చు",
            "phone par agla gaana chalao", "फ़ोन पर गाना बदलो"]),
    (PREVIOUS, ["play the previous song on my phone", "ఫోన్‌లో ముందటి పాట", "फ़ोन पर पिछला गाना"]),
    (song("tom and jerry"), ["play tom and jerry on my phone"]),  # answered with "I can't choose a song there yet"
    (song("believer"), ["play believer on spotify on my phone", "open youtube and play believer on my phone"]),
    (song("arijit"), ["phone lo arijit songs pettu", "phone lo youtube lo arijit songs pettu"]),
    (song("ఎస్పీబీ"), ["ఫోన్‌లో ఎస్పీబీ పాటలు పెట్టు"]),
    # -- the flashlight --
    (LIGHT_ON, ["Hey Kocherla, turn on the flashlight.", "turn the torch on", "on the torch", "open the flashlight",
                "turn on my phone's light", "turn on my phone's flashlight", "switch on my mobile torch", "torch veyyi",
                "phone lo light veyyi", "flash light on chey", "టార్చ్ వెయ్యి", "फ़्लैशलाइट ऑन करो", "टॉर्च जला दो",
                "mobile ki torch jalao"]),
    (LIGHT_OFF, ["switch off the torch", "torch aapu", "phone flash off", "ఫ్లాష్‌లైట్ ఆఫ్ చేయి", "ఫోన్ లైట్ ఆపు",
                 "टॉर्च बुझा दो", "torch bujha do"]),
    # -- alarms on the phone --
    (alarm("07:30"), ["Set an alarm on my phone for 7.30 a.m."]),
    (alarm("06:00"), ["alarm for 6 am on my phone", "6 am alarm on my phone", "phone alarm 6 am",
                      "set an alarm on my phone for 6 am to take medicine"]),
    (alarm("06:45"), ["set my phone alarm for quarter to seven in the morning"]),
    (alarm("21:15"), ["on my phone, set an alarm at 21:15"]),
    (alarm("21:00"), ["set an alarm in my phone at 9 pm tonight", "ఫోన్‌లో రాత్రి తొమ్మిది గంటలకి అలారం సెట్ చేయి"]),
    (alarm("05:00"), ["ఫోన్‌లో ఉదయం ఐదింటికి నన్ను లేపు", "phone me subah 5 baje ka alarm laga do"]),
    (alarm("04:00"), ["ఫోన్‌లో తెల్లవారుజామున నాలుగు గంటలకి అలారం పెట్టు"]),
    (alarm("17:00"), ["फ़ोन पर शाम पाँच बजे का अलार्म सेट करो"]), (alarm("14:00"), ["फ़ोन पर दोपहर 2 बजे का अलार्म लगाओ"]),
    (alarm("05:30", "tomorrow"), ["wake me up tomorrow at 5 30 am on my phone"]),
    (alarm("05:00", "tomorrow"), ["repu udayam 5 ki phone lo alarm pettu"]),
    (alarm("06:30", "tomorrow"), ["రేపు ఉదయం ఆరున్నరకి ఫోన్‌లో అలారం పెట్టు", "कल सुबह साढ़े छह बजे का अलार्म फ़ोन पर लगाओ"]),
    (alarm("23:00", "today"), ["set an alarm today at 11 pm on my phone"]),
    (alarm("18:00", "today"), ["ఈ రోజు సాయంత్రం ఆరు గంటలకి ఫోన్‌లో అలారం పెట్టు"]),
    # no time, or two: KOCHERLA asks
    (WHEN, ["create an alarm on my phone", "phone lo alarm pettu", "set an alarm on my phone for 6 and 7 am"]),
    # the phone's clock takes only a time from other apps: other days are refused, never set for today
    (OTHER_DAY, ["set an alarm on my phone for 6 am every day", "set an alarm for monday 7 am on my phone",
                 "set a daily alarm at 6 on my phone", "set an alarm on my phone day after tomorrow at 6 am",
                 "set an alarm on my phone in 3 days", "phone lo roju 6 ki alarm pettu",
                 "ఫోన్‌లో ప్రతిరోజూ ఉదయం ఆరు గంటలకి అలారం పెట్టు", "ఫోన్‌లో సోమవారం ఉదయం ఆరు గంటలకి అలారం పెట్టు",
                 "फ़ोन पर हर रोज़ सुबह 6 बजे का अलार्म लगाओ", "फ़ोन पर सोमवार सुबह 6 बजे का अलार्म लगाओ"]),
    (ALARMS, ["open the alarms on my phone", "what alarms do I have on my phone", "when is my next alarm on my phone",
              "ఫోన్‌లో అలారాలు చూపించు", "फ़ोन के अलार्म दिखाओ"]),
    (CHANGE_ALARMS, ["delete the 6 am alarm on my phone", "cancel all alarms on my phone", "turn off my phone alarm",
                     "turn my phone alarm off", "change the alarm on my phone to 7 am", "phone lo alarm aapu",
                     "phone lo 6 gantala alarm cancel cheyyi", "ఫోన్ అలారం ఆపు", "फ़ोन का अलार्म बंद करो"]),
    # -- timers on the phone --
    (timer(90), ["start a timer for 1 hour and 30 minutes on my phone", "ఫోన్‌లో గంటన్నర టైమర్ పెట్టు",
                 "फ़ोन पर डेढ़ घंटे का टाइमर लगाओ"]),
    (timer(30), ["half an hour timer on my phone", "mobile lo ara ganta timer start cheyyi"]),
    (timer(10), ["ఫోన్‌లో పది నిమిషాల టైమర్ పెట్టు"]), (timer(5), ["phone timer 5 minutes"]),
    (timer(0.5), ["set a 30 second timer on my phone"]),
    (timer(0), ["start the timer on my phone", "set a timer on my phone"]),  # KOCHERLA asks how long
    (TIMERS, ["show the timers on my phone"]), (CHANGE_TIMERS, ["stop the timer on my phone"]),
    # -- several at once --
    (steps(LIGHT_ON, T("phone_lock")), ["turn on the flashlight and lock my phone"]),
    (steps(T("phone_open_app", app="youtube"), PLAY), ["open youtube on my phone and play music"]),
    (steps(T("phone_open_app", app="spotify"), song("arijit")), ["open spotify on my phone and play arijit songs"]),
    (steps(T("phone_open_app", app="clock"), alarm("06:00")), ["open the clock on my phone and set an alarm for 6 am"]),
    # -- the phone's other commands are as they were --
    (T("phone_open_app", app="youtube"), ["open youtube on my phone"]), (T("phone_open_app", app="gaana"), ["open gaana on my phone"]),
    (T("phone_open_app", app="music"), ["open the music app on my phone"]),
    (T("phone_open_app", app="camera"), ["phone lo camera open cheyyi"]), (T("phone_open_app", app="clock"), ["open the clock on my phone"]),
    (T("phone_close_app", app="spotify"), ["close spotify on my phone"]),
    (T("phone_close_app", app="youtube"), ["phone par youtube band karo"]),
    (T("phone_volume", delta=10), ["increase the volume on my phone", "phone par volume badhao"]),
    (T("phone_volume", level=50), ["phone volume 50"]), (T("phone_brightness", delta=-20), ["dim my phone screen"]),
    (T("phone_lock"), ["lock my phone"]), (T("phone_wake"), ["wake up my phone", "phone on cheyyi", "turn on my phone"]),
    (T("phone_status"), ["is my phone charging"]),
    # -- and so are this PC's --
    (T("media_play", query="arijit", shuffle=False), ["play arijit songs"]),
    (T("media_play", query="phone by lil baby", shuffle=False), ["play phone by lil baby"]),
    (T("media_control", action="stop"), ["stop the music"]), (T("media_control", action="pause"), ["pause"]),
    (T("youtube_play", query="believer"), ["open youtube and play believer"]),
    (T("volume_change", delta=10), ["increase the headphone volume"]),  # headphones are not the phone
    (T("set_alarm", at="06:00"), ["wake me up at 6 am"]), (T("set_alarm", at="18:00"), ["set an alarm to charge my phone at 6 pm"]),
    (T("set_timer", minutes=10.0), ["set a timer for 10 minutes to check my phone"]), (T("list_reminders"), ["what are my reminders"]),
    # -- talk, not commands --
    (TALK, ["answer the question", "take the phone", "pick up the kids", "I didn't answer the call", "why did you answer the call",
            "don't answer the call", "phone uthao na", "call me later", "call it a day", "who called me", "who called me yesterday",
            "who is Virat Kohli", "evari phone idi", "who invented the phone", "who is calling the shots here",
            "how to play music on my phone", "my phone is playing music", "my phone's music didn't stop",
            "I want to play games on my phone", "the music on my phone is too loud", "I love the songs on my phone",
            "turn on the light", "light on cheyyi", "the torch is on", "where is my torch", "import torch and check cuda",
            "my phone alarm didn't ring at 6 am", "the alarm on my phone rang at 6 am", "my phone alarm is too loud",
            "did you set the alarm on my phone for 6 am", "don't set an alarm on my phone for 6 am",
            "how do I set an alarm on my phone", "I set an alarm on my phone for 6 am", "my phone timer is 10 minutes late",
            "my phone fell yesterday", "I bought a new phone", "which phone is better, samsung or iphone?"]),
]


@pytest.mark.parametrize("want,text", [(w, t) for w, texts in SAID for t in texts])
def test_said_any_time(want, text):
    assert got(text) == want


# While a call rings, the short forms are enough, with or without "yes" or the wake phrase.
RINGING = [
    (ANSWER, ["answer", "answer it", "yes, answer it", "pick it up", "pick up", "take it", "Accept.", "okay pick up the call",
              "lift it", "get it", "yes answer the phone", "kocherla answer it", "Hey Kocherla, answer it.", "answer the call",
              "lift cheyyi", "ettu", "uthao", "ఎత్తు", "అవును ఎత్తు", "సరే ఎత్తు", "उठाओ", "हाँ उठा लो"]),
    (END, ["decline", "cut it", "reject it", "no, cut it", "no, hang up", "hang up", "end it", "cut the call", "cut cheyyi", "kaat do",
           "కట్ చేయి", "काट दो", "नहीं, काट दो"]),
    (WHO, ["who is it", "who's that", "who", "who is calling", "evaru", "ఎవరు", "kaun hai", "कौन है"]),
    # let it ring
    (DENY, ["don't answer it", "leave it", "ignore it", "no", "no don't pick up", "don't pick up the phone", "mat uthao", "ఎత్తొద్దు",
            "వద్దు"]),
    (STOP, ["stop"]), (CONFIRM, ["yes"]),
    # a ringtone's words, or talk in the room, never answer or end a call
    (TALK, ["get up", "get", "take", "drop", "drop it", "end", "pick it up for me", "cut the volume", "I will answer it later",
            "take it easy"]),
    (T("media_play", query="", shuffle=True), ["play music"]),
]


@pytest.mark.parametrize("want,text", [(w, t) for w, texts in RINGING for t in texts])
def test_said_while_a_call_rings(want, text):
    assert got(text, phone_ringing=True) == want


@pytest.mark.parametrize("text", ["answer", "answer it", "pick it up", "take it", "cut it", "who is it", "ettu", "uthao", "decline",
                                  "ఎత్తు", "उठाओ"])
def test_the_short_forms_mean_nothing_to_the_phone_when_no_call_rings(text):
    assert not (got(text)[1] or "").startswith("phone_")


def test_a_command_that_names_the_phone_never_reaches_this_pcs_music_or_clock():
    """Even one no phone rule understands: this PC must not start music or an alarm meant for the phone."""
    for text in ["repeat this song on my phone", "phone lo playlist pettu", "play my gym playlist on my phone",
                 "set an alarm at 6 and 7 on my phone", "play something nice from the nineties on my phone"]:
        assert (got(text)[1] or "phone_").startswith("phone_"), text


# While a call is on (or rings), the words are taken as the speech models write them (measured, see
# intents._MISHEARD_END). "asked" = said to KOCHERLA, after the wake phrase or typed.
@pytest.mark.parametrize("text", [
    "End the call.", "And the call.", "In the call.", "Bend the call Bend the call Bend the call", "Bend the core.", "And this call.",
    "In this call,", "And call.", "and Cole.", "Cut the coal.", "Head the call.", "Cut the call. Cut the call.", "Recheck the call.",
    "Decline the call.", "Hang up.", "Please end the call.", "Okay, bye. End the call.", "Thank you, bye bye. In the call.",
    "కాల్ కట్ చేయి", "कॉल काटो"])
def test_the_call_is_ended_however_it_is_heard(text):
    for ringing in (False, True):
        assert call_command(text, ringing).tool == "phone_end_call"
        assert got(text, phone_active=not ringing, phone_ringing=ringing) == END


@pytest.mark.parametrize("text", ["And the call.", "In the call.", "Head the call.", "and Cole.", "Enter the call."])
def test_misheard_words_mean_nothing_without_a_call(text):
    assert got(text) == TALK


@pytest.mark.parametrize("text", [
    "Okay, I will call you later.", "I am in the call.", "And the call was good.", "In the hall.", "Call me.", "and call him tomorrow",
    "the call", "Okay.", "Bye.", "In the coal mine", "I'll end the call now", "Did you cut the call?", "cut it", "end it", "no", "stop",
    "on the call", "Enter the call.", "Answer the call.", "who is calling"])
def test_talk_on_the_phone_never_ends_the_call(text):
    assert call_command(text, ringing=False) is None


def test_while_a_call_is_on_it_is_the_call():
    assert got("cut it", phone_active=True) == got("yes, end it", phone_active=True) == END
    assert got("open youtube", phone_active=True) == got("open youtube")
    assert call_command("Enter the call.", True).tool == call_command("answer the call", True).tool == "phone_answer_call"
    assert call_command("who is calling", True).tool == "phone_who_calling" and call_command("answer it", True) is None

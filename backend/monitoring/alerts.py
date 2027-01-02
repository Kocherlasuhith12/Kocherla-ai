"""What KOCHERLA says without being asked: "Battery at 15 percent, please plug in.", "Your reminder is in 5 minutes.",
"The internet is gone. I keep working without it."

The battery level and the connection come from Windows, the reminders from the database. One window of this computer says it, at a quiet
moment: not while the user talks, during a call on the phone, or in the middle of a quiz. "Turn off alerts", or the
switch on the Reminders page, ends it."""
from __future__ import annotations

import asyncio
import re
import time

from ..multilingual.detect import detect_language
from ..network import NET
from ..phone.notes import quiet_window
from ..voice.templates import say

LOW, VERY_LOW = 15, 7  # percent; each is told once, until the charger was in
SOON_S = 300  # this long before a reminder ...
AHEAD_S = 600  # ... if it was set at least this long before its time
TOO_LATE_S = 45  # with less than this left, the reminder itself is enough
NET_AGAIN_S = 900  # a connection that comes and goes is told once in this time
SAY_WITHIN_S = 120  # a reminder that could not be said for so long rings once, and stays on the screen
LOOK_S, RETRY_S = 20.0, 2.0
SETTING = "proactive_alerts"
FULL = 101


def _level(percent: float) -> int:
    return VERY_LOW if percent <= VERY_LOW else LOW if percent <= LOW else FULL


class DueReminders:
    """An alarm, timer or reminder goes off: shown in every window at once, and said once on this computer, after
    KOCHERLA's answer if it is in the middle of one. Each paired tablet or phone says it too."""

    def __init__(self, services) -> None:
        self.s = services
        self.to_say: list[tuple[str, str, float, str]] = []

    async def check(self) -> None:
        for r in self.s.store.due_reminders():
            lang = detect_language(r["text"]).language
            text = say("reminder_due", lang, text=r["text"])
            sound = "reminder" if r["kind"] == "reminder" else "alarm"
            self.to_say.append((text, lang, time.monotonic() + SAY_WITHIN_S, sound))
            for x in list(self.s.sessions):
                await x.speak_notification(text, lang, aloud=x.device is not None, sound=sound)
        late = [x for x in self.to_say if time.monotonic() >= x[2]]
        self.to_say = [x for x in self.to_say if x not in late]
        here = [x for x in self.s.sessions if x.device is None and not x.closed]
        if late and here:  # it was never quiet enough to say it: it rings at least
            await here[0].effect("alarm" if any(x[3] == "alarm" for x in late) else "reminder")
        elif self.to_say and (sess := quiet_window(self.s.sessions, urgent=True)) is not None:
            text, lang, _, sound = self.to_say.pop(0)  # another one is said at the next look
            await sess.speak_notification(text, lang, shown=True, sound=sound)


class Alerts:
    def __init__(self, services) -> None:
        self.s = services
        self.told = FULL  # the battery level told since it was last plugged in
        self.before = FULL  # what the last look said: one wrong reading, as after sleep, is not told
        self.net_gone = self.net_before = False  # told that the internet is gone; what the last look said
        self.net_at = -NET_AGAIN_S  # when that was told

    def _battery(self) -> float | None:
        """The percentage to tell now, if any."""
        now = self.s.monitor.battery()
        level = FULL if now is None or now[1] else _level(now[0])
        if level == FULL:
            self.told = FULL
        sure, self.before = level == self.before, level
        return now[0] if sure and level < self.told else None

    def _internet(self) -> str | None:
        """What to tell about the connection now, if anything. Nothing while KOCHERLA may use the internet for nothing."""
        gone = NET.gone
        sure, self.net_before = gone == self.net_before, gone
        if not sure or gone == self.net_gone or gone and (time.monotonic() - self.net_at < NET_AGAIN_S or not self._goes_online()):
            return None
        return "net_gone" if gone else "net_back"

    def _goes_online(self) -> bool:
        t, music = self.s.tools, self.s.music
        return bool(t.web_search_enabled or t.weather_enabled or t.news_enabled or music is not None and music.online_enabled)

    def _reminder(self) -> dict | None:
        now = time.time()
        return next((r for r in self.s.store.list_reminders() if r["kind"] == "reminder" and not r["warned"]
                     and TOO_LATE_S < r["due_at"] - now <= SOON_S and r["due_at"] - r["created_at"] >= AHEAD_S), None)

    async def check(self) -> bool:
        """Say what is due. True: something may be waiting for a quiet moment, so look again soon."""
        percent, net, r = self._battery(), self._internet(), self._reminder()
        if percent is None and net is None and r is None or not self.s.store.get_setting(SETTING, True):
            return False
        phone = self.s.phone
        if phone is not None and phone.call_state() != "idle":
            return True
        sess = quiet_window(self.s.sessions)
        if sess is None:
            return bool(self.s.sessions)
        if percent is not None:
            lang = sess.notice_language()
            text = say("battery_very_low" if _level(percent) == VERY_LOW else "battery_low", lang, n=number(round(percent), lang))
        elif net is not None:
            lang = sess.notice_language()
            text = say(net, lang)
        else:
            lang = detect_language(r["text"]).language
            minutes = max(1, round((r["due_at"] - time.time()) / 60))
            text = say("reminder_soon" if minutes > 1 else "reminder_soon_1", lang, n=number(minutes, lang), text=r["text"][:1].upper() + r["text"][1:])
        if await sess.announce_notes(text, [(text, lang)], aloud=True, key="alert"):
            if percent is not None:
                self.told = _level(percent)
            elif net is not None:
                self.net_gone = net == "net_gone"
                if self.net_gone:
                    self.net_at = time.monotonic()
            else:
                self.s.store.reminder_warned(r["id"])
        return True

    async def run(self) -> None:
        while True:
            waiting = False
            try:
                waiting = await self.check()
            except Exception as e:  # noqa: BLE001
                self.s.monitor.record_error("alerts", str(e))
            await asyncio.sleep(RETRY_S if waiting else LOOK_S)


def number(n: int, lang: str) -> str:
    from ..tools.weather import te_number

    return te_number(n) if lang == "te" else str(n)  # the Telugu voice cannot read digits


# -- "turn off alerts" ------------------------------------------------------------------------------------------------

_KIND = r"(?:the\s+|my\s+|your\s+|all\s+|these\s+)?(?:proactive\s+|(?:low[\s-]+)?battery\s+|reminder\s+)?(?:alerts?|warnings?)"
_TE = r"(?:(?:battery|బ్యాటరీ)\s+)?(?:alerts?|అలర్ట్(?:స్|లు)?|అలెర్ట్(?:స్|లు)?)\s*(?:ni\s+|ని\s+)?"
_HI = r"(?:(?:battery|बैटरी)\s+(?:(?:ke|का|के|की)\s+)?)?(?:alerts?|अलर्ट(?:्स)?)\s*(?:ko\s+|को\s+)?"
_OFF = [rf"(?:turn|switch)\s+off\s+{_KIND}|turn\s+{_KIND}\s+off", rf"(?:stop|disable|mute|no\s+more)\s+{_KIND}",
        r"(?:don'?t|do\s+not|stop)\s+(?:tell(?:ing)?|warn(?:ing)?|alert(?:ing)?|remind(?:ing)?)\s+me\s+(?:about|when)\s+(?:the\s+|my\s+)?(?:laptop\s+)?battery(?:\s+is\s+low)?",
        rf"{_TE}(?:off|aapu|aapey|aapeyi|aapandi|vaddu|ఆఫ్|ఆపు|ఆపెయ్|ఆపేయ్|ఆపేయి|ఆపండి|వద్దు)(?:\s*(?:chey|cheyi|cheyyi|చెయ్|చేయి|చెయ్యి|చేయండి))?",
        rf"{_HI}(?:band|off|बंद|ऑफ)\s*(?:karo|kar\s+do|kijiye|करो|कर\s+दो|कीजिए)"]
_ON = [rf"(?:turn|switch)\s+on\s+{_KIND}|turn\s+{_KIND}\s+on", rf"(?:start|enable|unmute|resume)\s+{_KIND}",
       r"(?:tell|warn|alert)\s+me\s+(?:when|if)\s+(?:the\s+|my\s+)?(?:laptop\s+|laptop's\s+)?battery\s+(?:is|gets|goes)\s+low",
       rf"{_TE}(?:on|start|pettu|ఆన్|స్టార్ట్|పెట్టు)(?:\s*(?:chey|cheyi|cheyyi|చెయ్|చేయి|చెయ్యి|చేయండి))?",
       rf"{_HI}(?:chalu|shuru|on|चालू|शुरू|ऑन)\s*(?:karo|kar\s+do|kijiye|करो|कर\s+दो|कीजिए)"]
_RULES = [(re.compile(rf"(?:please\s+|ok(?:ay)?,?\s+)?(?:{'|'.join(rx)})(?:\s+please)?\s*[.!?।]*", re.I), on) for rx, on in ((_OFF, False), (_ON, True))]


def alert_intent(text: str):
    from ..voice.intents import Intent

    t = text.strip().replace("\u200c", "").replace("’", "'")
    on = next((on for rx, on in _RULES if rx.fullmatch(t)), None)
    return None if on is None else Intent("tool", "alerts_set", {"on": on})


def register_alert_actions(reg, store) -> None:
    from ..tools.registry import Tool

    def switch(on: bool) -> dict:
        store.set_setting(SETTING, on)
        ok = store.get_setting(SETTING, True) is on
        return {"on": on, "verified": ok, "verification": f"saved: alerts are {'on' if on else 'off'}" if ok else "the setting was not saved"}

    reg.register(Tool("alerts_set", "KOCHERLA speaks up by itself when the battery is low and shortly before a reminder, or stops that",
                      {"on": {"type": "boolean"}}, switch, verifies=True, category="productivity", routable=False))

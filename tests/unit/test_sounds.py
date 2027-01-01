"""Sound Sense (backend/sounds): the doorbell, the cooker's whistles, the laptop's fan and its heat.

The sounds here are made by the test itself, and a stand-in takes the place of the sound model. How well the real model
does on real recordings: docs/sound-sense.md."""
import asyncio
import json
import re
import types

import numpy as np
import pytest

from backend.actions.phrases import phrase
from backend.actions.router import RouteContext, route_rules
from backend.lan import guard as lan_guard
from backend.memory.store import Store
from backend.sounds import fan as fans
from backend.sounds import prints as fp
from backend.sounds import service as sv
from backend.sounds.ear import PIECE, SR, Ear, Lesson
from backend.sounds.fan import FanWatch, look
from backend.sounds.phrases import P, text
from backend.sounds.service import SoundSense
from backend.sounds.tools import register_sound_actions, sound_intent
from backend.speech import catalog as cat
from backend.tools.registry import ToolRegistry
from backend.voice import session as vs
from test_alerts import Window

RNG = np.random.default_rng(7)


# -- sounds ---------------------------------------------------------------------------------------------------------------
def room(seconds, db=-62.0):
    return (RNG.standard_normal(int(seconds * SR)) * 10 ** (db / 20)).astype(np.float32)


def tone(hz, seconds=0.8, loud=0.1):
    t = np.arange(int(seconds * SR)) / SR
    return (loud * np.exp(-3 * t) * sum(np.sin(2 * np.pi * hz * k * t) / k for k in (1, 2, 3))).astype(np.float32)


def ring(*notes):
    return np.concatenate([tone(n) for n in notes or (660, 523)])


def jet(seconds, loud=0.08):
    """Steam: noise, nearly all of it above 1.5 kHz."""
    f = np.fft.rfft(RNG.standard_normal(int(seconds * SR)))
    f[:int(1500 * seconds)] = 0
    x = np.fft.irfft(f)
    return (loud * x / x.std()).astype(np.float32)


def put(x, *parts):
    """``parts``: (second, sound) added to ``x``."""
    for at, y in parts:
        i = int(at * SR)
        x[i:i + len(y)] += y[:len(x) - i]
    return x


class Model:
    """Instead of the sound model: says what the test tells it to."""
    def __init__(self, **says):
        self.says, self.asked = says, 0

    def __call__(self, x):
        assert len(x) == 2 * SR
        self.asked += 1
        return self.says

    def most(self, p, *names):
        return max(p.get(n.replace(" ", "_").replace("-", "_"), 0.0) for n in names)


def hear(ear, x, **kw):
    """[(second, what)]"""
    return [(round((i + PIECE) / SR, 1), k) for i in range(0, len(x) - PIECE + 1, PIECE) for k, _ in ear.hear(x[i:i + PIECE], **kw)]


# -- the learned doorbell -----------------------------------------------------------------------------------------------------
def taught(*notes):
    ear = Ear(Model())
    ear.lesson = Lesson()
    got = hear(ear, put(room(14), (4, ring(*notes)), (9, ring(*notes) * 0.6)))
    return ear.lesson, got


def test_two_rings_that_agree_are_learned():
    lesson, got = taught()
    assert [k for _, k in got] == ["ring", "ring"] and len(lesson.same) == 2


def test_rings_that_differ_do_not_agree_and_talking_is_no_ring():
    ear = Ear(Model())
    ear.lesson = Lesson()
    hear(ear, put(room(14), (4, ring(660, 523)), (9, ring(880, 1175))))
    assert len(ear.lesson.rings) == 2 and not ear.lesson.same
    ear = Ear(Model(Speech=0.9))
    ear.lesson = Lesson()
    assert hear(ear, put(room(14), (4, ring()), (9, ring()))) == [] and not ear.lesson.rings


def test_a_learned_doorbell_is_recognised_without_the_model_and_others_are_not():
    prints = [fp.unpack(json.loads(json.dumps(fp.pack(r)))) for r in taught()[0].same]  # as it is stored
    told = hear(Ear(Model(), prints), put(room(20, -50), (6, ring() * 0.3)))
    assert [k for _, k in told] == ["my bell"] and 6 < told[0][0] <= 8.5
    for other in (ring(880, 1175), ring(440, 349, 294), jet(1.5), np.concatenate([tone(700, 0.2)] * 6)):
        assert hear(Ear(Model(), prints), put(room(14, -50), (6, other))) == []


# -- a doorbell the model knows -------------------------------------------------------------------------------------------------
def test_a_doorbell_is_told_once_while_somebody_keeps_ringing():
    x = put(room(60), (5, ring()), (9, ring()), (13, ring()), (45, ring()))
    told = hear(Ear(Model(Doorbell=0.3)), x)
    assert [k for _, k in told] == ["bell", "bell"] and told[0][0] < 8 and told[1][0] > 45


def test_the_model_is_asked_only_when_something_stands_out():
    m = Model(Doorbell=0.9)
    assert hear(Ear(m), room(30)) == [] and m.asked == 0


def test_how_sure_it_must_be():
    x = put(room(12), (5, ring()))
    assert hear(Ear(Model(Doorbell=0.1)), x) == []  # too unsure
    assert hear(Ear(Model(Doorbell=0.9)), x, need=lambda: 2.0) == []  # KOCHERLA itself makes the sound
    other = [fp.standing_out(s, fp.room_floor(s)) for s in [fp.spectrum(put(room(3), (1, ring(1500, 1900))))]]
    assert hear(Ear(Model(Doorbell=0.3), other), x) == []  # it knows the house's own doorbell: others must be clear
    assert [k for _, k in hear(Ear(Model(Ding_dong=0.5), other), x)] == ["bell"]


# -- the cooker -----------------------------------------------------------------------------------------------------------------------
def test_every_whistle_is_counted_once():
    x = put(room(80), *((at, jet(3)) for at in (10, 30, 50)), (66, jet(2)), (68.5, jet(2)))  # the last one takes a breath
    told = hear(Ear(Model(Steam=0.5)), x)
    assert [k for _, k in told] == ["whistle"] * 4 and all(a < t < a + 2.5 for (t, _), a in zip(told, (10, 30, 50, 66)))


def test_what_is_not_a_whistle():
    assert hear(Ear(Model(Water=0.9)), put(room(40), (10, jet(3)))) == []  # the model says it is a tap
    assert hear(Ear(Model(Steam=0.9)), put(room(40), (10, jet(0.4)))) == []  # too short
    assert hear(Ear(Model(Steam=0.9)), put(room(40), (10, ring(300, 200)))) == []  # low tones are no jet
    assert hear(Ear(Model(Steam=0.9)), jet(40)) == []  # it was always there
    assert len(hear(Ear(Model(Steam=0.9)), put(room(200), (10, jet(180))))) == 1  # it does not count on and on


# -- the fan ---------------------------------------------------------------------------------------------------------------------------
def hum(seconds=10, whine=0.0, rattle=0.0):
    t = np.arange(int(seconds * SR)) / SR
    x = RNG.standard_normal(len(t)) * 0.01 + 0.01 * np.sin(2 * np.pi * 240 * t) + whine * np.sin(2 * np.pi * 3100 * t)
    knock = np.zeros(len(t))
    knock[(np.arange(0, seconds, 1 / 37) * SR).astype(int)] = 1
    return (x + rattle * np.convolve(knock, np.exp(-np.arange(200) / 40) * np.sin(np.arange(200) * 1.2), "same")).astype(np.float32)


def test_a_new_rattle_or_whine_is_noticed_and_the_usual_sound_is_not():
    fan = FanWatch()
    usual = [look(hum()) for _ in range(12)]
    assert all(usual)
    for i in range(60):
        assert not fan.ready and fan.add(usual[i % 12]) is None
    assert fan.ready and not any(fan.add(usual[i % 12]) for i in range(100))
    for kind, sound in (("rattle", hum(rattle=0.3)), ("whine", hum(whine=0.02))):
        seen = look(sound)
        assert fan.judge(seen) == kind
        told = [fan.add(seen) for _ in range(30)]
        assert told.count(kind) == 1 and told.index(kind) >= 23  # four minutes of it
        for _ in range(30):
            fan.add(usual[0])
    assert FanWatch([list(x) for x in fan.learned]).ready  # as it is stored


def test_a_fan_that_is_switched_on_later_is_learned_and_a_fault_of_it_is_told():
    fan, quiet = FanWatch(), look(room(10))
    for _ in range(80):
        fan.add(quiet)
    on, worse = look(hum(whine=0.01)), look(hum(whine=0.01, rattle=0.3))
    assert on["whine"] > quiet["whine"] + fans.WHINE_DB and not any(fan.add(on) for _ in range(40))
    assert len(fan.learned) == fans.LEARN + fans.ENOUGH  # no more than it needs
    assert [fan.add(worse) for _ in range(30)].count("rattle") == 1
    full = FanWatch([[3.0, 5.0, -90.0]] * fans.KEEP)
    assert not any(full.add(on) for _ in range(40)) and len(full.learned) == fans.KEEP


def test_ten_seconds_with_something_going_on_say_nothing_about_the_fan():
    assert look(put(hum(), (4, jet(2, 0.3)))) is None


# -- the service ------------------------------------------------------------------------------------------------------------------------
class Win(Window):
    def __init__(self, **kw):
        super().__init__(**kw)
        self.state, self.events = "idle", []

    async def emit(self, kind, **kw):
        self.events.append((kind, kw))

    async def announce_notes(self, shown, said, aloud, reply=False, key="phone_note"):
        assert key == "alert" and said[0][0] == shown
        self.said.append(shown if aloud else f"(shown) {shown}")
        return True


@pytest.fixture
def w(tmp_path, monkeypatch):
    m = cat.CATALOG["ced-tiny"]
    folder = cat.model_dir(tmp_path, m)
    folder.mkdir(parents=True)
    for name in [p for p, _, _ in m.files] + [".verified"]:
        (folder / name).write_text("x")
    clock = types.SimpleNamespace(now=1_800_000_000.0, mono=5000.0, peak=0.0, degrees=60.0, call="idle", rung=[])
    monkeypatch.setattr(sv, "time", types.SimpleNamespace(time=lambda: clock.now, monotonic=lambda: clock.mono))
    monkeypatch.setattr(sv, "temperature", lambda: clock.degrees)
    monkeypatch.setattr("backend.actions.system.output_peak", lambda: clock.peak)
    store, model = Store(tmp_path / "t.db"), Model()
    s = SoundSense(store, folder, load=lambda: model)
    clock.win = Win()
    clock.s, clock.store, clock.model, clock.folder = s, store, model, folder
    clock.reg = ToolRegistry(store)
    clock.downloads = types.SimpleNamespace(start=lambda name: types.SimpleNamespace(status="error", error="no internet", model=name))
    register_sound_actions(clock.reg, s, clock.downloads)

    async def play(x, source="page"):
        for i in range(0, len(x), PIECE):
            clock.mono += 0.5
            clock.now += 0.5
            await s.feed(source, (np.clip(x[i:i + PIECE], -1, 1) * 32767).astype(np.int16).tobytes())
            if s.task:
                await asyncio.wait_for(s.task, 5)
            await s.tick()
        said, clock.win.said = clock.win.said, []
        return said
    clock.play = play

    def run(fn):
        async def go():
            s.bind(types.SimpleNamespace(sessions={clock.win}, store=store,
                                         phone=types.SimpleNamespace(call_state=lambda: clock.call, rung=lambda: clock.rung),
                                         settings=types.SimpleNamespace(address_user="sir"),
                                         monitor=types.SimpleNamespace(record_error=lambda *a: pytest.fail(str(a)))), asyncio.get_running_loop())
            out = await fn()
            if s.task:
                await asyncio.wait_for(s.task, 5)
            return out
        return asyncio.run(go())
    clock.run = run
    clock.ask = lambda tool, **args: clock.reg.request(tool, args, "voice")
    return clock


def test_off_until_it_is_turned_on(w):
    w.model.says = {"Doorbell": 0.9}

    async def go():
        assert await w.play(put(room(8), (3, ring()))) == [] and not w.s.hearing and w.s.ear is None
        res = await asyncio.to_thread(w.ask, "sound_sense", on=True)
        assert res["status"] == "ok" and phrase("sound_sense", res, "en") == text("on", "en")
        await asyncio.sleep(0.01)
        assert w.win.events == [("sounds", {"on": True})]
        assert await w.play(put(room(8), (3, ring()))) == ["I heard the doorbell, sir."] and w.s.hearing
        assert [x["kind"] for x in w.store.list_sounds()] == ["doorbell"]
        await asyncio.to_thread(w.ask, "sound_sense", on=False)
        await asyncio.sleep(0.01)
        assert w.win.events[-1] == ("sounds", {"on": False}) and w.s.ear is None and not w.s.hearing
    w.run(go)


def test_only_one_window_is_heard_at_a_time(w):
    w.s.switch(True)
    w.model.says = {"Doorbell": 0.9}

    async def go():
        x = put(room(8), (3, ring()))
        for i in range(0, len(x), PIECE):
            w.mono += 0.5
            for page in ("main", "overlay"):
                await w.s.feed(page, (x[i:i + PIECE] * 32767).astype(np.int16).tobytes())
        assert w.s.source == "main" and w.s.ear.clock == 8.0
        w.mono += 4  # the main window's microphone is off
        await w.s.feed("overlay", bytes(3200))
        assert w.s.source == "overlay"
    w.run(go)


def test_its_own_chime_and_voice_and_the_computers_sound(w):
    w.s.switch(True)
    x = put(room(8), (3, ring()))

    async def go():
        w.model.says = {"Doorbell": 0.9}
        w.s.own_sound(9)
        assert await w.play(x) == []
        w.s.own_until = 0
        w.win.state = "speaking"
        assert await w.play(x) == []
        w.win.state, w.call = "idle", "ringing"  # the phone beside the laptop
        assert await w.play(x) == []
        w.call, w.rung = "idle", ["where's my phone?"]
        assert await w.play(x) == []
        w.rung, w.peak, w.model.says = [], 0.4, {"Doorbell": 0.3}
        assert await w.play(x) == []  # a film may have a doorbell in it ...
        w.model.says = {"Doorbell": 0.6}
        assert await w.play(x) == ["I heard the doorbell, sir."]  # ... but this one is clear
    w.run(go)


def test_whistles_are_counted_and_it_tells_you_at_the_number_you_asked_for(w):
    w.s.switch(True)
    w.model.says = {"Steam": 0.6}

    async def go():
        assert await w.play(put(room(40), (8, jet(3)), (25, jet(3)))) == ["That's cooker whistle number 1, sir.", "That's cooker whistle number 2, sir."]
        res = w.ask("sound_whistles", action="count")
        assert re.fullmatch(r"2 whistles so far, the last one at \d+:\d\d [AP]M\.", phrase("sound_whistles", res, "en"))
        res = w.ask("sound_whistles", action="tell", after=3)
        assert phrase("sound_whistles", res, "en") == "Okay, I'll tell you after 3 whistles." and w.s.status()["whistles"]["count"] == 0
        assert await w.play(put(room(60), (8, jet(3)), (25, jet(3)), (45, jet(3)))) == [
            "(shown) That's cooker whistle number 1, sir.", "(shown) That's cooker whistle number 2, sir.",
            "That's 3 whistles, sir. You can turn off the cooker."]
        assert w.s.target == 0
        w.now += 31 * 60  # the next meal
        assert w.s.status()["whistles"]["count"] == 0
        assert await w.play(put(room(20), (8, jet(3)))) == ["That's cooker whistle number 1, sir."]
        assert phrase("sound_heard", w.ask("sound_heard", kind="whistle"), "en").startswith("The cooker whistled 6 times, the last time at")
    w.run(go)


def test_teaching_it_the_doorbell(w):
    w.s.switch(True)

    async def go():
        assert phrase("sound_doorbell", w.ask("sound_doorbell", action="learn"), "en") == text("no_mic", "en")
        await w.play(room(3))
        w.win.state = "speaking"  # "Please ring your doorbell twice ..."
        res = w.ask("sound_doorbell", action="learn")
        assert phrase("sound_doorbell", res, "en") == text("learn", "en")
        assert await w.play(put(room(8), (4, ring()))) == [] and w.s.ear.lesson is None
        w.win.state = "idle"
        assert await w.play(put(room(9), (4, ring()))) == [] and w.s.status()["doorbell"]["lesson"]["rings"] == 1
        long = np.concatenate([ring() * 0.7, tone(523, 1.5, 0.004)])  # it dies away while the lesson ends
        assert await w.play(put(room(6), (2, long))) == ["Thank you, sir. I know your doorbell now."]
        assert w.s.status()["doorbell"] == {"learned": 2, "lesson": None}
        assert await w.play(put(room(26), (20, ring() * 0.4))) == ["I heard the doorbell, sir."]  # the model said nothing
        assert SoundSense(w.store, w.folder, load=lambda: w.model)._prints()[0].shape[1] == fp.BANDS  # kept after a restart
        assert phrase("sound_doorbell", w.ask("sound_doorbell", action="forget"), "en") == text("forgot", "en")
        assert phrase("sound_doorbell", w.ask("sound_doorbell", action="forget"), "en") == text("none_known", "en")
        w.mono += 30
        assert await w.play(put(room(8), (3, ring()))) == []
    w.run(go)


@pytest.mark.parametrize("sounds, says, learned", [
    ([], "I didn't hear a doorbell, sir.", 0), ([ring()], "I heard it only once, and learned that, sir.", 1),
    ([ring(), ring(880, 1175)], "The rings sounded different, so I learned each of them, sir.", 2)])
def test_a_lesson_that_runs_out(w, sounds, says, learned):
    w.s.switch(True)

    async def go():
        await w.play(room(3))
        w.ask("sound_doorbell", action="learn")
        said = await w.play(put(room(72), *((8 + 20 * i, x) for i, x in enumerate(sounds))))
        assert len(said) == 1 and said[0].startswith(says) and w.s.status()["doorbell"] == {"learned": learned, "lesson": None}
    w.run(go)


def test_a_lesson_can_be_cancelled(w):
    w.s.switch(True)

    async def go():
        await w.play(room(3))
        w.ask("sound_doorbell", action="learn")
        await w.play(room(1))
        assert w.s.ear.lesson is not None
        assert phrase("sound_doorbell", w.ask("sound_doorbell", action="cancel"), "en") == text("cancelled", "en")
        assert w.s.ear.lesson is None and await w.play(put(room(80), (5, ring()))) == [] and w.s.status()["doorbell"]["learned"] == 0
    w.run(go)


def test_it_waits_for_a_quiet_moment_and_then_only_shows_it(w, monkeypatch):
    w.s.switch(True)
    w.model.says = {"Doorbell": 0.9}
    naps = []

    async def go():
        real = asyncio.sleep

        async def nap(s):
            naps.append(s)
            w.mono += s
            await real(0)
        monkeypatch.setattr(sv.asyncio, "sleep", nap)
        w.win.free = False  # the user is talking
        assert await w.play(put(room(8), (3, ring()))) == []
        assert sum(naps) >= sv.STALE_S and ("notice", {"key": "alert", "message": "I heard the doorbell, sir."}) in w.win.events
        w.win.free, w.call = True, "offhook"  # on the phone: shown, not said
        assert await w.play(put(room(26), (23, ring()))) == ["(shown) I heard the doorbell, sir."]
    w.run(go)


def test_a_hot_laptop_is_told_after_three_minutes_and_not_again_for_hours(w):
    w.s.switch(True)

    async def go(minutes):
        for _ in range(minutes * 2):
            w.mono += 30
            await w.s.tick(warm=True)
        if w.s.task:
            await w.s.task
        said, w.win.said = w.win.said, []
        return said

    async def all_of_it():
        assert await go(10) == []
        w.degrees = 97.0
        assert await go(2) == []
        w.degrees = 80.0  # it was only busy
        await go(1)
        w.degrees = 97.4
        assert await go(4) == ["The laptop is very hot, 97 degrees, sir. Please check that its fan is running and its vents are free."]
        assert await go(60) == [] and len(await go(6 * 60)) == 1
        assert w.s.status()["fan"]["degrees"] == 97.4
        w.degrees = None  # Windows does not know it
        assert await go(5) == []
    w.run(all_of_it)


def test_asking_about_the_fan(w, monkeypatch):
    w.s.switch(True)

    async def go():
        assert phrase("sound_fan", w.ask("sound_fan", action="check"), "en") == text("no_mic", "en")
        await w.play(hum(3))
        assert phrase("sound_fan", w.ask("sound_fan", action="check"), "en") == text("fan_listening", "en")
        w.s.degrees = 61.0
        assert await w.play(hum(10)) == ["I'm still learning how the laptop usually sounds: 2 percent so far. It is at 61 degrees."]
        w.s.fan = FanWatch([[look(hum())[k] for k in ("whine", "rattle", "level")]] * 60)
        for sound, says in ((hum(10), "The laptop sounds as usual, sir. It is at 61 degrees."),
                            (hum(10, rattle=0.3), "I hear a rattle that wasn't there before, sir. It may be the fan. It is at 61 degrees.")):
            w.ask("sound_fan", action="check")
            assert await w.play(sound) == [says]
        w.ask("sound_fan", action="check")
        w.model.says = {"Music": 0.9}
        assert await w.play(hum(47)) == ["There's too much other sound, so I can't judge the fan now, sir."]
        assert phrase("sound_fan", w.ask("sound_fan", action="relearn"), "en") == text("fan_again", "en") and not w.s.fan.ready
    w.run(go)
    monkeypatch.setattr(fans, "temperature", lambda: 58.6)
    assert phrase("sound_fan", w.ask("sound_fan", action="temperature"), "te") == "ల్యాప్‌టాప్ వేడి యాభై తొమ్మిది డిగ్రీలు."
    monkeypatch.setattr(fans, "temperature", lambda: None)
    assert phrase("sound_fan", w.ask("sound_fan", action="temperature"), "en") == text("no_degrees", "en")


def test_the_memory_is_freed_when_the_microphone_is_off(w):
    w.s.switch(True)

    async def go():
        await w.play(room(2))
        assert w.s.ear is not None
        w.mono += 301
        await w.s.tick()
        assert w.s.ear is None and w.s.on
    w.run(go)


# -- actions ---------------------------------------------------------------------------------------------------------------------------
def test_it_offers_what_is_missing(w, monkeypatch):
    res = w.ask("sound_heard", kind="doorbell")
    assert res["status"] == "needs_confirmation" and res["tool"] == "sound_sense" and res["code"] == "sound_offer_on"
    assert w.reg.confirm(res["action_id"], True)["status"] == "ok" and w.s.on
    w.s.switch(False)
    (w.folder / ".verified").unlink()
    res = w.ask("sound_sense", on=True)
    assert res["tool"] == "sound_model_download" and "6 megabytes" in res["summary"] and not w.s.on
    res = w.reg.confirm(res["action_id"], True)  # the download fails
    assert res["status"] == "error" and phrase("sound_model_download", res, "en") == text("download_failed", "en") and not w.s.on

    def start(name):
        assert name == "ced-tiny"
        (w.folder / ".verified").write_text("x")
        return types.SimpleNamespace(status="done", error=None)
    w.downloads.start = start
    res = w.reg.confirm(w.ask("sound_sense", on=True)["action_id"], True)
    assert res["status"] == "ok" and w.s.on and phrase("sound_model_download", res, "en") == text("on", "en")


def test_what_was_heard_today(w):
    w.s.switch(True)
    assert phrase("sound_heard", w.ask("sound_heard", kind="all"), "en") == text("heard_none", "en")
    assert phrase("sound_heard", w.ask("sound_heard", kind="doorbell"), "hi") == text("heard_no_bell", "hi")
    import datetime as dt
    noon = dt.datetime.combine(dt.date.today(), dt.time(12, 5)).timestamp()
    w.store.add_sound("doorbell", noon - 86400)  # yesterday
    w.store.add_sound("doorbell", noon)
    w.store.add_sound("whistle", noon)
    res = w.ask("sound_heard", kind="all")
    assert phrase("sound_heard", res, "en") == "The doorbell rang at 12:05 PM. The cooker whistled once, at 12:05 PM."
    assert not re.search(r"[0-9]", phrase("sound_heard", res, "te"))


def test_every_sentence_is_there_in_three_languages():
    for key, said in P.items():
        holes = [sorted(re.findall(r"\{(\w+)\}", x)) for x in said]
        assert len(said) == 3 and holes[0] == holes[1] == holes[2], key
        assert not re.search(r"[0-9]", said[1]), key  # the Telugu voice cannot read digits
        spoken = text(key, "te", n=3, t=95, at=1_800_000_000.0)
        assert "{" not in spoken and not re.search(r"[0-9]", spoken), key


YES = {
    ("sound_sense", "on", True): "turn on sound sense|listen for the doorbell|tell me when the doorbell rings|tell me if someone rings the bell|"
                                 "tell me when the cooker whistles|సౌండ్ సెన్స్ ఆన్ చేయి|డోర్ బెల్ మోగితే చెప్పు|साउंड सेंस चालू करो",
    ("sound_sense", "on", False): "Turn off Sound Sense.|stop listening for the doorbell|సౌండ్ సెన్స్ ఆఫ్ చెయ్యి|साउंड सेंस बंद करो",
    ("sound_doorbell", "action", "learn"): "learn my doorbell|Remember the sound of my doorbell.|నా డోర్‌బెల్ నేర్చుకో|मेरी घंटी सीखो",
    ("sound_doorbell", "action", "forget"): "forget my doorbell|నా డోర్ బెల్ మర్చిపో|मेरी घंटी भूल जाओ",
    ("sound_whistles", "after", 3): "tell me after 3 whistles|Tell me after three whistles.|after three whistles tell me to turn off the stove|"
                                    "remind me when the cooker has whistled 3 times|మూడు విజిల్స్ అయ్యాక చెప్పు|तीन सीटी के बाद बताना",
    ("sound_whistles", "after", 1): "tell me at the first whistle|let me know after one whistle",
    ("sound_whistles", "action", "count"): "how many whistles|How many times did the cooker whistle?|ఎన్ని విజిల్స్ అయ్యాయి|कितनी सीटी हुई",
    ("sound_whistles", "action", "reset"): "count the whistles|reset the whistle count",
    ("sound_fan", "action", "check"): "check the laptop's fan|is my laptop fan okay|ల్యాప్‌టాప్ ఫ్యాన్ ఎలా ఉంది|लैपटॉप का पंखा ठीक है",
    ("sound_fan", "action", "temperature"): "how hot is the laptop|What's the laptop's temperature?",
    ("sound_fan", "action", "relearn"): "learn the fan's usual sound again",
    ("sound_heard", "kind", "doorbell"): "did the doorbell ring|Did anyone ring the doorbell while I was away?|డోర్‌బెల్ మోగిందా|दरवाज़े की घंटी बजी क्या",
    ("sound_heard", "kind", "whistle"): "did the cooker whistle yet",
    ("sound_heard", "kind", "all"): "what sounds did you hear today",
}


@pytest.mark.parametrize("want, said", [(k, x) for k, v in YES.items() for x in v.split("|")])
def test_sentences(want, said):
    it = route_rules(said, RouteContext())
    assert it is not None and it.tool == want[0] and it.args[want[1]] == want[2]


@pytest.mark.parametrize("said", [
    "what is a doorbell", "how does a pressure cooker work", "turn off the fan", "turn on the fan", "the doorbell is broken, what should I do",
    "remember my birthday is in May", "remind me after 30 minutes", "what sounds do dogs make", "call me after 3 hours", "tell me after 300 whistles",
    "play the sound of silence", "how hot is it today", "learn python"])
def test_other_sentences_stay_what_they_were(said):
    assert sound_intent(said) is None


def test_a_tablet_cannot_turn_on_the_computers_microphone(w):
    from backend.security.context import current_device

    token = current_device.set({"id": "t", "name": "Sample tablet", "kind": "browser", "permissions": {}})
    try:
        res = w.ask("sound_sense", on=True)
        assert res["status"] == "error" and phrase("sound_sense", res, "en") == text("only_here", "en") and not w.s.on
        w.s.switch(True)
        assert w.ask("sound_sense", on=False)["status"] == "ok" and not w.s.on
    finally:
        current_device.reset(token)


# -- storage, download, doors --------------------------------------------------------------------------------------------------------------
def test_only_times_are_kept_and_erasing_takes_everything(w, monkeypatch):
    monkeypatch.setattr("backend.memory.store.MAX_SOUNDS", 20)
    for i in range(30):
        w.store.add_sound("whistle", 1000.0 + i)
    assert [x["at"] for x in w.store.list_sounds(limit=2)] == [1029.0, 1028.0] and len(w.store.list_sounds()) == 20
    assert w.store.export_all()["sounds_heard"][0] == {"kind": "whistle", "at": 1029.0}
    w.store.set_setting(sv.S_BELL, [fp.pack(np.ones((10, fp.BANDS), np.float32))])
    w.store.set_setting(sv.S_FAN, [[1, 2, 3]])
    w.s.fan, w.s.whistles = FanWatch([[1, 2, 3]] * 60), 4
    w.store.erase_all()
    w.s.erased()
    assert w.store.list_sounds() == [] and w.s._prints() == [] and w.store.get_setting(sv.S_FAN, None) is None
    assert not w.s.fan.ready and w.s.status()["whistles"]["count"] == 0


def test_the_model_comes_from_one_pinned_revision_and_is_checked(tmp_path):
    m = cat.CATALOG["ced-tiny"]
    plan = cat.DownloadManager(tmp_path)._plan(m, None)
    assert [(name, algo) for _, name, _, algo, _ in plan] == [("model.int8.onnx", "sha256"), ("class_labels_indices.csv", "sha256")]
    assert all(url.startswith(f"https://huggingface.co/{m.repo}/resolve/{m.revision}/") and len(digest) == 64 for url, _, _, _, digest in plan)
    assert re.fullmatch(r"[0-9a-f]{40}", m.revision) and not m.redistributable
    assert not cat.is_installed(tmp_path, m) and cat.model_dir(tmp_path, m) == tmp_path / "sound" / "ced-tiny"
    voice = cat.CATALOG["en_US-joe-medium"]  # the others are fetched as before
    assert [(u.split("/resolve/")[1][:5], a) for u, _, _, a, _ in cat.DownloadManager(tmp_path)._plan(voice, None)] == [("main/", "md5")] * 2


def test_other_devices_cannot_listen_or_look(monkeypatch):
    dev = {"blocked": False, "kind": "browser", "permissions": dict.fromkeys(("voice", "data", "actions", "settings"), True)}
    pairing = types.SimpleNamespace(check=lambda cookie: dev)
    for path in ("/ws/sounds", "/api/sound-sense"):
        assert lan_guard.check({"host": "192.0.2.1:8766"}, path, {"192.0.2.1"}, 8766, pairing)[0] == "only from the PC"
    assert lan_guard.check({"host": "192.0.2.1:8766"}, "/api/sounds/wake", {"192.0.2.1"}, 8766, pairing)[0] is None  # the wake sound


def test_the_endpoints(w, monkeypatch, tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from starlette.websockets import WebSocketDisconnect

    from backend.api import rest, voice_ws

    app = FastAPI()
    app.include_router(rest.router)
    app.include_router(voice_ws.router)
    app.state.services = types.SimpleNamespace(sounds=w.s, store=w.store)
    fed = []

    async def feed(source, data):
        fed.append(len(data))
        if len(fed) == 2:
            w.store.set_setting(sv.SETTING, False)
    with TestClient(app) as c:
        assert c.get("/api/sound-sense").json()["on"] is False
        with c.websocket_connect("/ws/sounds") as ws, pytest.raises(WebSocketDisconnect):
            ws.receive_text()  # off: closed at once
        w.s.switch(True)
        monkeypatch.setattr(w.s, "feed", feed)
        assert c.get("/api/sound-sense").json()["on"] is True
        with c.websocket_connect("/ws/sounds") as ws:
            ws.send_text("hello")  # not sound
            ws.send_bytes(bytes(16000))
            ws.send_bytes(bytes(16000))
            with pytest.raises(WebSocketDisconnect):
                ws.receive_text()
    assert fed == [16000, 16000]


# -- the voice session ------------------------------------------------------------------------------------------------------------------------
def test_the_pages_of_this_computer_are_told_whether_to_send_the_room(w):
    def start(device):
        sent = []

        async def send(m):
            sent.append(m)
        s = vs.VoiceSession.__new__(vs.VoiceSession)
        s.s = types.SimpleNamespace(sounds=w.s, stt=types.SimpleNamespace(available=lambda m: True), memory_enabled=False,
                                    tts=types.SimpleNamespace(installed_voices=lambda: []))
        s.cfg, s.state, s.awake, s.closed, s.device, s._send_json = vs.VoiceConfig(), "idle", False, False, device, send
        asyncio.run(s.start())
        return [m["on"] for m in sent if m["type"] == "sounds"]
    w.s.switch(True)
    assert start(None) == [True] and start({"id": "tablet"}) == []
    w.s.switch(False)
    assert start(None) == [False]


def test_a_reminders_chime_is_not_the_doorbell(w):
    s = vs.VoiceSession.__new__(vs.VoiceSession)
    s.s, s.device, s.state = types.SimpleNamespace(sounds=w.s), None, "thinking"

    async def emit(*a, **kw):
        pass
    s.emit = emit
    asyncio.run(s.speak_notification("Alarm", "en"))
    assert w.s.own_until == w.mono + 8
    s.device = {"id": "tablet"}  # its chime sounds over there
    w.s.own_until = 0
    asyncio.run(s.speak_notification("Alarm", "en"))
    assert w.s.own_until == 0

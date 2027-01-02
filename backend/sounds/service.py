"""Sound Sense: KOCHERLA tells you about the doorbell, the whistles of the pressure cooker, a new rattle or whine of the
laptop's fan, and a laptop that gets too hot.

Off until you turn it on, and only on this computer. Then it hears as long as KOCHERLA is open: the overlay's window sends
the room's sound as it is (/ws/sounds; the voice's own stream has the background taken out). The last seconds stay in
memory and nothing is recorded. Kept are: when something was heard, the fingerprint of your doorbell, and three numbers
for each look at the fan."""
from __future__ import annotations

import asyncio
import logging
import threading
import time
from pathlib import Path

import numpy as np

from ..phone.notes import quiet_window
from . import prints as fp
from .ear import BELL_SURE, BELL_SURE_STRICT, PIECE, SR, Ear, Lesson
from .fan import HOT_C, HOT_S, LEARN, LOOK_S, FanWatch, look, temperature
from .phrases import text

log = logging.getLogger("kocherla.sounds")
MODEL = "ced-tiny"  # speech/catalog.py
SETTING, S_BELL, S_FAN = "sound_sense", "sound_doorbell", "sound_fan"
LESSON_S = 60.0
ALIVE_S = 3.0  # without sound for this long, no window is listening
COOKED_S = 30 * 60  # after half an hour without a whistle, the next one is number 1
STALE_S = 90.0  # said at a quiet moment, but not later than this
FAN_WAIT_S = 45.0  # "check the fan" waits this long for ten quiet seconds
HOT_AGAIN_S, FAN_AGAIN_S = 6 * 3600.0, 24 * 3600.0
OTHERS = 0.2  # speech, music, typing: then the sound is not the fan's


class SoundSense:
    def __init__(self, store, folder: Path, load=None) -> None:
        self.store, self.folder = store, folder
        self._load = load or self._tagger  # the sound model, replaced in tests
        self.services = None  # once KOCHERLA runs (bind)
        self.loop: asyncio.AbstractEventLoop | None = None
        self.lock = threading.RLock()
        self.ear: Ear | None = None
        self.source, self.pcm = None, np.zeros(0, np.float32)
        self.heard_at = self.own_until = -1e9  # time.monotonic()
        self.waiting: list[dict] = []
        self.task: asyncio.Task | None = None
        self.lesson_until = 0.0
        self.whistles, self.whistle_at, self.target = 0, 0.0, 0
        self.fan = FanWatch(store.get_setting(S_FAN, None))
        self.ten: list[np.ndarray] = []  # the last ten seconds, for the fan
        self.fan_asked: float | None = None  # "check the fan"
        self.fan_told = -1e9
        self.hot_from: float | None = None
        self.hot_told = -1e9
        self.degrees: float | None = None

    # -- settings ---------------------------------------------------------------------------------------------------
    @property
    def on(self) -> bool:
        return bool(self.store.get_setting(SETTING, False)) and self.installed

    @property
    def installed(self) -> bool:
        from ..speech.catalog import CATALOG, is_installed

        return is_installed(self.folder.parent.parent, CATALOG[MODEL])

    @property
    def hearing(self) -> bool:
        """Is the room's sound coming in? Only then can anything be heard."""
        return self.on and time.monotonic() - self.heard_at < ALIVE_S

    def switch(self, on: bool) -> None:
        self.store.set_setting(SETTING, on)
        if not on:
            self.rest()
        self._to_loop(self._tell_pages())

    def rest(self) -> None:
        """Forget what was heard and free the sound model's memory."""
        with self.lock:
            self.ear, self.source = None, None
            self.pcm, self.ten, self.lesson_until = np.zeros(0, np.float32), [], 0.0
            self.heard_at = -1e9

    def erased(self) -> None:
        """All local data was deleted (Privacy page): what was learned and counted goes as well."""
        self.rest()
        self.fan, self.whistles, self.whistle_at, self.target = FanWatch(), 0, 0.0, 0

    def bind(self, services, loop: asyncio.AbstractEventLoop) -> None:
        self.services, self.loop = services, loop

    def _to_loop(self, coro) -> None:
        if self.loop is not None and not self.loop.is_closed():
            asyncio.run_coroutine_threadsafe(coro, self.loop)
        else:
            coro.close()

    async def _tell_pages(self) -> None:
        """The open windows of this computer are told; one of them sends the room's sound (lib/voice.ts)."""
        for sess in self._windows():
            await sess.emit("sounds", on=self.on)

    def _windows(self) -> list:
        return [x for x in list(self.services.sessions) if x.device is None] if self.services else []

    def _tagger(self):
        from .tagger import Tagger

        return Tagger(self.folder)

    def _prints(self) -> list[np.ndarray]:
        return [fp.unpack(d) for d in self.store.get_setting(S_BELL, None) or []]

    # -- the room's sound ---------------------------------------------------------------------------------------------
    async def feed(self, source, data: bytes) -> None:
        """Sound from a page: 16 kHz, 16 bit. One page at a time: two would hear everything twice."""
        now = time.monotonic()
        if not self.on or (self.source not in (None, source) and now - self.heard_at < ALIVE_S):
            return
        if self.source is not source:
            self.source, self.pcm = source, np.zeros(0, np.float32)
        self.heard_at = now
        self.pcm = np.concatenate([self.pcm, np.frombuffer(data[:len(data) // 2 * 2], np.int16).astype(np.float32) / 32768])
        while len(self.pcm) >= PIECE and self.source is source:
            piece, self.pcm = self.pcm[:PIECE], self.pcm[PIECE:]
            for kind in await asyncio.to_thread(self._hear, piece):
                self._noticed(kind)

    def own_sound(self, seconds: float) -> None:
        """KOCHERLA itself plays a chime now: that is not the doorbell."""
        self.own_until = max(self.own_until, time.monotonic() + seconds)

    def _need(self) -> float:
        """How sure the model must be of a doorbell (ear.py)."""
        from ..actions import system

        phone = self.services.phone if self.services else None
        if (time.monotonic() < self.own_until or any(w.state == "speaking" for w in self._windows())
                or (phone is not None and (phone.call_state() == "ringing" or phone.rung()))):
            return 2.0  # never: what it hears is KOCHERLA, or the phone
        try:
            return BELL_SURE_STRICT if system.output_peak() > 0.01 else BELL_SURE
        except Exception:  # noqa: BLE001 - no sound device
            return BELL_SURE

    def _hear(self, piece: np.ndarray) -> list[str]:
        """Runs in a worker thread: about 15 ms of work for half a second of sound, and only when something stands out."""
        with self.lock:
            if self.ear is None:
                self.ear = Ear(self._load(), self._prints())
            ear = self.ear
            states = {w.state for w in self._windows()}
            speaking = "speaking" in states
            if self.lesson_until and ear.lesson is None and not states & {"thinking", "speaking"}:
                ear.lesson = Lesson()  # only once "Please ring your doorbell twice ..." has been said
            out = [k for k, _ in ear.hear(piece, self._need)]
            out += self._fan(piece, speaking)
            return out

    def _fan(self, piece: np.ndarray, speaking: bool) -> list[str]:
        self.ten.append(piece)
        if speaking or time.monotonic() < self.own_until or self.lesson_until:
            self.ten.clear()
        if len(self.ten) * PIECE < LOOK_S * SR:
            return []
        ten, self.ten = np.concatenate(self.ten), []
        seen = look(ten)
        if seen is None or self.ear.others() > OTHERS or self._need() != BELL_SURE:
            return []
        known = len(self.fan.learned)
        change = self.fan.add(seen)
        if len(self.fan.learned) != known and len(self.fan.learned) % 6 == 0:  # about once a minute
            self.store.set_setting(S_FAN, self.fan.learned)
        if self.fan_asked is not None:
            return ["fan"]
        if change and time.monotonic() - self.fan_told > FAN_AGAIN_S:
            self.fan_told = time.monotonic()
            return [change]
        return []

    # -- telling it -----------------------------------------------------------------------------------------------------
    def _noticed(self, kind: str) -> None:
        now = time.time()
        if kind in ("bell", "my bell"):
            self.store.add_sound("doorbell", now)
            self.say("bell", urgent=True)
        elif kind == "whistle":
            self.whistles = self.whistles + 1 if now - self.whistle_at < COOKED_S else 1
            self.whistle_at = now
            self.store.add_sound("whistle", now)
            if not self.target:
                self.say("whistle", n=self.whistles)
            elif self.whistles >= self.target:
                self.say("whistles_done_1" if self.whistles == 1 else "whistles_done", n=self.whistles)
                self.target = 0
            else:
                self.say("whistle", aloud=False, n=self.whistles)
        elif kind == "ring":
            if self.ear and self.ear.lesson and self.ear.lesson.same:
                self._end_lesson()
        elif kind == "fan":
            self.fan_asked = None
            self.say(*self.fan_answer(self.degrees))
        elif kind in ("rattle", "whine"):
            self.store.add_sound(kind, now)
            self.say(kind)

    def say(self, *parts, aloud: bool = True, urgent: bool = False, **kw) -> None:
        """Shown and said at the next quiet moment. ``parts``: sentences, as keys or (key, values). Runs in the event loop."""
        said = [(x, kw) if isinstance(x, str) else x for x in parts]
        self.waiting = [w for w in self.waiting if w["said"][0][0] != said[0][0]]  # a newer count replaces the older one
        self.waiting.append({"said": said, "aloud": aloud, "until": time.monotonic() + STALE_S})
        if urgent:
            self.waiting.sort(key=lambda w: w["said"][0][0] != "bell")
        if self.task is None or self.task.done():
            self.task = asyncio.create_task(self._speak())

    async def _speak(self) -> None:
        while self.waiting:
            w = self.waiting[0]
            sess = quiet_window(self.services.sessions)
            if sess is None and time.monotonic() > w["until"]:  # no quiet moment came: shown only
                self.waiting.remove(w)
                for win in self._windows():
                    await win.emit("notice", key="alert", message=self._sentence(w, win.notice_language()))
                continue
            if sess is not None:
                phone, lang = self.services.phone, sess.notice_language()
                said = self._sentence(w, lang)
                aloud = w["aloud"] and not (phone is not None and phone.call_state() != "idle")
                if await sess.announce_notes(said, [(said, lang)], aloud=aloud, key="alert"):
                    if w in self.waiting:
                        self.waiting.remove(w)
                    continue
            await asyncio.sleep(0.5)

    def _sentence(self, w: dict, lang: str) -> str:
        from ..multilingual.policy import with_address

        return with_address(" ".join(text(k, lang, **kw) for k, kw in w["said"]), lang, self.services.settings.address_user)

    # -- the doorbell ---------------------------------------------------------------------------------------------------
    def learn(self) -> None:
        with self.lock:
            self.lesson_until = time.monotonic() + LESSON_S + 8  # the sentence that asks for it takes a few seconds
            if self.ear:
                self.ear.lesson = None

    def _end_lesson(self) -> None:
        """Two rings agreed, or the minute is over."""
        with self.lock:
            lesson = self.ear.lesson if self.ear else None
            self.lesson_until = 0.0
            if self.ear:
                self.ear.lesson = None
            rings = (lesson.same or lesson.rings[:3]) if lesson else []
            if rings:
                self.store.set_setting(S_BELL, [fp.pack(r) for r in rings])
                self.ear.prints, self.ear.bell_at = self._prints(), self.ear.clock  # that last ring was not a visitor
        self.say("not_learned" if not rings else "learned" if lesson.same else "learned_once" if len(rings) == 1 else "learned_some")

    def forget(self) -> bool:
        """True when there was a doorbell to forget."""
        with self.lock:
            had = bool(self.store.get_setting(S_BELL, None))
            self.store.set_setting(S_BELL, None)
            self.lesson_until = 0.0
            if self.ear:
                self.ear.prints, self.ear.lesson = [], None
            return had

    # -- the fan ----------------------------------------------------------------------------------------------------------
    def fan_answer(self, t: float | None) -> list[tuple[str, dict]]:
        seen, n = self.fan.now, round(100 * len(self.fan.learned) / LEARN)
        kind = self.fan.judge(seen) if seen else ""
        out = [("fan_" + kind, {}) if kind else ("fan_usual", {}) if self.fan.ready else ("fan_learning", {"n": min(n, 99)})]
        return out + ([("degrees", {"t": t})] if t is not None else [])

    def ask_fan(self) -> None:
        self.fan_asked = time.monotonic()
        with self.lock:
            self.ten = []

    def relearn_fan(self) -> None:
        with self.lock:
            self.fan = FanWatch()
            self.store.set_setting(S_FAN, None)

    # -- in the background --------------------------------------------------------------------------------------------------
    async def run(self) -> None:
        n = 0
        while True:
            await asyncio.sleep(1.0)
            n += 1
            try:
                await self.tick(warm=n % 30 == 0)
            except Exception as e:  # noqa: BLE001
                self.services.monitor.record_error("sounds", f"{type(e).__name__}: {e}")

    async def tick(self, warm: bool = False) -> None:
        now = time.monotonic()
        if self.lesson_until and now > self.lesson_until:
            self._end_lesson()
        if self.fan_asked is not None and now - self.fan_asked >= FAN_WAIT_S:
            self.fan_asked = None
            self.say("fan_noisy")
        if self.ear is not None and now - self.heard_at > 300:
            self.rest()  # no window has been listening for a while
        if warm and self.on:
            self.degrees = await asyncio.to_thread(temperature)
            if self.degrees is None or self.degrees < HOT_C:
                self.hot_from = None
                return
            self.hot_from = self.hot_from or now
            if now - self.hot_from >= HOT_S and now - self.hot_told > HOT_AGAIN_S:
                self.hot_told = now
                self.store.add_sound("hot", time.time())
                self.say("hot", t=self.degrees)

    # -- for the page ---------------------------------------------------------------------------------------------------------
    def status(self) -> dict:
        now = time.monotonic()
        lesson = self.ear.lesson if self.ear else None
        seen = self.fan.now
        return {
            "on": self.on, "installed": self.installed, "hearing": self.hearing,
            "doorbell": {"learned": len(self.store.get_setting(S_BELL, None) or []),
                         "lesson": {"left_s": max(0, round(self.lesson_until - now)), "rings": len(lesson.rings) if lesson else 0}
                         if self.lesson_until else None},
            "whistles": {"count": self.whistles if time.time() - self.whistle_at < COOKED_S else 0,
                         "at": self.whistle_at or None, "target": self.target},
            "fan": {"learned": min(100, round(100 * len(self.fan.learned) / LEARN)),
                    "state": self.fan.judge(seen) or "usual" if self.fan.ready and seen else "",
                    "degrees": self.degrees},
            "heard": self.store.list_sounds(limit=5),
        }

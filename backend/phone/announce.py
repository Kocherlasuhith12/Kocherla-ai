"""Says who is calling when the paired phone rings (docs/android-companion.md).

The phone tells the PC that it rings, and the caller's number if the user allowed that on the phone.
KOCHERLA then says it once, in one open page or the overlay, when it is not in the middle of
listening or replying, and for as long as the phone rings that page takes "answer it", "decline" or
"who is it" without the wake phrase (VoiceSession.announce_call).

It stays silent when the phone itself does (vibrate, silent, Do Not Disturb), when the user turned it
off ("stop announcing calls"), and for a second call during a call. The name comes only from
KOCHERLA's own Contacts page. Nothing about the caller is logged here.
"""
from __future__ import annotations

import asyncio
import time

from .hub import PhoneConn
from .phrases import ring_phrase
from .tools import SETTING_ANNOUNCE, caller_of

WAIT_S = 20.0  # longest wait for a quiet moment; by then the phone has nearly stopped ringing
ALL_QUIET_S = 6.0  # until then every open page must be quiet; after that only the one that will speak
POLL_S = 0.2


class CallAnnouncer:
    def __init__(self, services) -> None:
        self.s = services
        self.task: asyncio.Task | None = None
        self.hush: asyncio.Task | None = None

    def on_call(self, conn: PhoneConn) -> None:
        """PhoneHub.on_call: the phone rings, a call starts, or it is over. Runs in the event loop."""
        call = conn.call
        if call["state"] != "idle":  # no message is read out into a call
            self.hush = asyncio.create_task(self._hush())
        if call["state"] == "ringing":
            if not (call.get("quiet") or call.get("waiting")) and self.s.store.get_setting(SETTING_ANNOUNCE, True):
                self._start(self._announce(conn))
        elif (now := self.s.phone.call_state()) != "ringing":
            self._start(self._over(now == "active"))

    def _start(self, work) -> None:
        if self.task is not None and not self.task.done():
            self.task.cancel()
        self.task = asyncio.create_task(work)

    def _session(self, waited: float):
        """The page or overlay that speaks: the one whose microphone was heard last, once it is free."""
        sessions = [x for x in self.s.sessions if not x.closed]
        best = max(sessions, key=lambda x: x.last_audio, default=None)
        if best is None or not best.is_free():
            return None
        return best if waited > ALL_QUIET_S or all(x.is_free() for x in sessions) else None

    async def _announce(self, conn: PhoneConn) -> None:
        t0 = time.monotonic()
        try:
            while (waited := time.monotonic() - t0) < WAIT_S and conn.call["state"] == "ringing":
                if (sess := self._session(waited)) is not None:
                    lang = sess.notice_language()
                    # read now, not when the ringing began: the number can come a moment later
                    who = caller_of(conn.call, self.s.store.list_contacts())
                    if await sess.announce_call(ring_phrase(who, lang), lang):
                        return
                await asyncio.sleep(POLL_S)
        except Exception as e:  # noqa: BLE001 - the phone rings all the same
            self.s.monitor.record_error("phone_call", type(e).__name__)  # the message could name the caller

    async def _hush(self) -> None:
        await asyncio.gather(*(x.stop_reading() for x in list(self.s.sessions)), return_exceptions=True)

    async def _over(self, active: bool) -> None:
        await asyncio.gather(*(x.call_over(active) for x in list(self.s.sessions)), return_exceptions=True)

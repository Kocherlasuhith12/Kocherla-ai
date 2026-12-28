"""Keyboard media keys (Play/Pause, Next, Previous, Stop) for KOCHERLA's own player (Windows).

The keys are registered with ``RegisterHotKey`` only while KOCHERLA's player is playing or
paused, and released as soon as it stops, so Spotify, the browser and other players get the
keys back. If another program already holds a key, registration fails and that key is left
alone (reported in ``status()``). Nothing is recorded; only these four keys are watched.
"""
from __future__ import annotations

import sys
import threading
import time
from typing import Callable

VK = {"play_pause": 0xB3, "next": 0xB0, "previous": 0xB1, "stop": 0xB2}
WM_HOTKEY = 0x0312
MOD_NOREPEAT = 0x4000
PM_REMOVE = 0x0001


class MediaKeys:
    def __init__(self, player, control: Callable[[str], None], enabled: Callable[[], bool]) -> None:
        self.player = player
        self._control = control
        self._enabled = enabled
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self.registered: list[str] = []
        self.refused: list[str] = []

    def status(self) -> dict:
        return {"supported": sys.platform == "win32", "running": bool(self._thread and self._thread.is_alive()),
                "registered": self.registered, "held_by_another_app": self.refused}

    def start(self) -> None:
        if sys.platform != "win32" or (self._thread and self._thread.is_alive()):
            return
        self._thread = threading.Thread(target=self._loop, daemon=True, name="music-media-keys")
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _loop(self) -> None:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        ids = {i + 1: name for i, name in enumerate(VK)}
        msg = wintypes.MSG()
        held = False
        try:
            while not self._stop.is_set():
                want = self._enabled() and self.player.active
                if want and not held:
                    self.registered, self.refused = [], []
                    for hid, name in ids.items():
                        if user32.RegisterHotKey(None, hid, MOD_NOREPEAT, VK[name]):
                            self.registered.append(name)
                        else:
                            self.refused.append(name)
                    held = True
                elif not want and held:
                    for hid in ids:
                        user32.UnregisterHotKey(None, hid)
                    self.registered, held = [], False
                while user32.PeekMessageW(ctypes.byref(msg), None, WM_HOTKEY, WM_HOTKEY, PM_REMOVE):
                    name = ids.get(msg.wParam)
                    if name:
                        try:
                            self._control(name)
                        except Exception:  # noqa: BLE001 - a key press must never stop the loop
                            pass
                time.sleep(0.1)
        finally:
            for hid in ids:
                user32.UnregisterHotKey(None, hid)

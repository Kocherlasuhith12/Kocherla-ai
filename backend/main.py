"""KOCHERLA AI core service.

Run:  python -m backend            (or scripts/dev.ps1)
Binds to 127.0.0.1 only. The optional iPad / phone listener (off by default) is in backend/lan.
See docs/architecture.md and docs/ipad.md.
"""
from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import threading
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .actions import desktop
from .api import music as music_api
from .api import lan_api, openai_api, phone_api, rest, security_api, spotify_api, tool_server, voice_ws
from .checkup import LOOK_S
from .config import get_settings
from .lan.server import LanServer
from .monitoring.alerts import Alerts, DueReminders
from .phone.announce import CallAnnouncer
from .phone.notes import NoteReader, quiet_window
from .security.guard import LocalGuard
from .security.phrases import event_text
from .services import build_services
from .voice.session import voice_instructions

log = logging.getLogger("kocherla")
if not log.handlers:
    # KOCHERLA's own notes ("wake phrase matched", "music library: ...") go to the same console /
    # backend.log as the server's lines; without a handler Python drops INFO messages.
    _h = logging.StreamHandler()
    _h.setFormatter(logging.Formatter("%(levelname)s:     kocherla: %(message)s"))
    log.addHandler(_h)
    log.setLevel(logging.INFO)
    log.propagate = False


def _ui_dist() -> Path:
    """The built interface: KOCHERLA_UI_DIST, else the copy inside a frozen (installed) build,
    else apps/desktop/dist in the project folder."""
    if os.environ.get("KOCHERLA_UI_DIST"):
        return Path(os.environ["KOCHERLA_UI_DIST"]).resolve()
    bundle = getattr(sys, "_MEIPASS", None)
    if bundle:
        return Path(bundle).resolve() / "ui"
    return Path(__file__).resolve().parent.parent / "apps" / "desktop" / "dist"


UI_DIST = _ui_dist()
NO_CACHE = {"Cache-Control": "no-cache"}


async def _watch_apps(app: FastAPI) -> None:
    """Remembers which app is in front, for the unused apps of the system check (backend/checkup/programs.py)."""
    s = app.state.services
    while True:
        await asyncio.sleep(LOOK_S)
        try:
            await asyncio.to_thread(s.checkup.watch.look)
        except Exception as e:  # noqa: BLE001
            s.monitor.record_error("app_watch", str(e))


async def _reminder_loop(app: FastAPI) -> None:
    s = app.state.services
    due = DueReminders(s)
    while True:
        await asyncio.sleep(2)  # timers need to fire close to on time
        try:
            await due.check()
        except Exception as e:  # noqa: BLE001
            s.monitor.record_error("reminders", str(e))


SPEECH_IDLE_S = 300.0  # Telugu / Hindi whisper.cpp servers stop after 5 unused minutes


def free_idle_memory(app: FastAPI) -> None:
    """One pass of the idle loop: stop what has not been used for a while, to free RAM."""
    s = app.state.services
    if not s.sessions:
        gone = s.stt.unload_idle()
        if gone:
            log.info("unloaded idle speech models: %s", gone)
    cpp = getattr(s.stt, "cpp", None)
    if cpp is not None:
        # The everyday models stay loaded; the Telugu / Hindi ones load on first use (about 1-2 s).
        keep = {s.settings.stt_model, s.settings.wake_stt_model, s.settings.stt_lid_model}
        gone = cpp.stop_idle(SPEECH_IDLE_S, keep)
        if gone:
            log.info("stopped idle whisper.cpp servers: %s", gone)
    llama = getattr(app.state, "llama", None)
    minutes = int(s.store.get_setting("llm_idle_sleep_min", 0) or 0)
    if (llama is not None and minutes > 0 and llama.idle_s() > minutes * 60
            and "llamacpp" not in s.router._active.values()):
        llama.sleep()


async def _idle_unload_loop(app: FastAPI) -> None:
    while True:
        await asyncio.sleep(60)
        try:
            await asyncio.to_thread(free_idle_memory, app)
        except Exception as e:  # noqa: BLE001
            app.state.services.monitor.record_error("idle_unload", str(e))


async def _prime_voice(services, llama) -> None:
    """Once the AI model is loaded, have it read KOCHERLA's voice instructions (about 2 s for each language),
    so the first question is as quick as the later ones. The language conversations start in goes first."""
    try:
        if not await llama.wait_ready():
            return
        get = services.store.get_setting
        first = get("language_lock") or get("default_language", "en")
        for lang in sorted(("en", "te", "hi"), key=lambda x: x != first):
            while services.router._active:  # someone is already asking: after that reply
                await asyncio.sleep(0.5)
            await services.router.prime([voice_instructions(services, lang)])
    except Exception as e:  # noqa: BLE001 - only the first question is slower
        log.info("the voice instructions were not read ahead: %s", e)


async def _lan_follow_loop(app: FastAPI) -> None:
    """iPad & phone sharing follows the PC's address (phone hotspot or router gave it a new one)."""
    while True:
        await asyncio.sleep(10)
        try:
            await app.state.lan.follow_network()
        except Exception as e:  # noqa: BLE001
            app.state.services.monitor.record_error("lan", str(e))


async def _security_loop(app: FastAPI) -> None:
    """Every 15 seconds: write down counted refusals, look at what uses the camera or microphone (when that
    is on), remove devices unused for too long (when that is on)."""
    s = app.state.services
    while True:
        await asyncio.sleep(15)
        try:
            await asyncio.to_thread(s.security.housekeeping)
        except Exception as e:  # noqa: BLE001
            s.monitor.record_error("security", str(e))


def _speak_alerts(services, loop: asyncio.AbstractEventLoop) -> None:
    """Security alerts are said aloud too, on this computer, once the owner turns that on."""
    async def tell(text: str) -> None:
        one = quiet_window(services.sessions, urgent=True)  # shown in every window, said in one
        for sess in list(services.sessions):
            if sess.device is None:
                await sess.speak_notification(text, "en", aloud=sess is one)

    def on_alert(event: dict) -> None:  # called from any thread
        if services.security.policies()["speak_alerts"]:
            asyncio.run_coroutine_threadsafe(tell(f"Security alert. {event_text(event)}."), loop)

    services.security.on_alert = on_alert


async def _first_music_scan(s) -> None:
    try:
        n = await asyncio.to_thread(s.music.index.scan)
        log.info("music library: %d tracks (%s)", n, s.music.index.last_scan)
        s.music.restore_queue()
    except Exception as e:  # noqa: BLE001
        s.monitor.record_error("music_scan", str(e))


def _media_key(s, key: str) -> None:
    """A keyboard media key while KOCHERLA's own player is active."""
    p = s.media.player
    if key == "play_pause":
        action = "pause" if p.state == "playing" else "resume"
    else:
        action = key
    s.tools.request("media_control", {"action": action}, "media_key")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    services = build_services(settings)
    app.state.services = services
    tool_server.app.state.services = services
    services.security.loop = asyncio.get_running_loop()
    _speak_alerts(services, services.security.loop)
    if services.security.stopped:
        desktop.HALT.set()  # stopped before the restart: stays stopped until the owner resumes it
    if services.phone is not None:  # "Amma is calling your phone"
        services.phone.on_call = CallAnnouncer(services).on_call
        services.phone.on_note = NoteReader(services).on_note  # "New notification. Ravi on WhatsApp: ..."
    services.sounds.bind(services, services.security.loop)
    tasks = [asyncio.create_task(_reminder_loop(app)), asyncio.create_task(_idle_unload_loop(app)),
             asyncio.create_task(_security_loop(app))]
    app.state.llama = None
    if settings.llamacpp_managed and not os.environ.get("PYTEST_CURRENT_TEST"):
        from .inference.llamacpp_server import ManagedLlamaServer

        app.state.llama = ManagedLlamaServer(settings)
        started = app.state.llama.start()
        if not started:
            services.monitor.record_error("llamacpp", app.state.llama.error or "not started")
        llamacpp = services.router.providers.get("llamacpp")
        if llamacpp is not None:
            llamacpp.sleeper = app.state.llama  # can be stopped while idle (Settings > RAM saver)
        if started and settings.warm_llm:
            tasks.append(asyncio.create_task(_prime_voice(services, app.state.llama)))
    cpp = getattr(services.stt, "cpp", None)
    if cpp is not None and not os.environ.get("PYTEST_CURRENT_TEST"):
        # Load the everyday whisper.cpp model once, in the background, so the first command is fast.
        # The Telugu / Hindi models (about 0.9 GB each) load on first use instead, and stop again
        # after SPEECH_IDLE_S unused (free_idle_memory).
        names = [settings.stt_model]
        threading.Thread(target=cpp.warm, args=(names, settings.stt_lid_model or None),
                         name="whispercpp-warm", daemon=True).start()
    app.state.media_keys = None
    if services.music and not os.environ.get("PYTEST_CURRENT_TEST"):
        # Music Hub background work (never during tests, which must not read the real Music folder):
        # an incremental library scan now, folder monitoring, and keyboard media keys.
        tasks.append(asyncio.create_task(_first_music_scan(services)))
        services.music.start_monitor()
        from .music.mediakeys import MediaKeys

        app.state.media_keys = MediaKeys(services.media.player, lambda k: _media_key(services, k),
                                         lambda: bool(services.store.get_setting("music_media_keys", True)))
        app.state.media_keys.start()
    # iPad / phone access over the home network: off unless the owner turned it on in Settings.
    app.state.lan = LanServer(app, services.store, settings.data_dir / "lan", settings.lan_port,
                              center=services.security)
    if services.store.get_setting("lan_enabled", False) and not os.environ.get("PYTEST_CURRENT_TEST"):
        if not await app.state.lan.start():
            services.monitor.record_error("lan", app.state.lan.error or "not started")
    if not os.environ.get("PYTEST_CURRENT_TEST"):
        tasks.append(asyncio.create_task(_lan_follow_loop(app)))
        tasks.append(asyncio.create_task(_watch_apps(app)))
        tasks.append(asyncio.create_task(Alerts(services).run()))  # "Battery at 15 percent", "Your reminder is in 5 minutes"
        tasks.append(asyncio.create_task(services.sounds.run()))  # the laptop's temperature, and questions that run out
    yield
    await app.state.lan.stop()
    if cpp is not None:
        cpp.close()
    if app.state.llama:
        app.state.llama.stop()
    if app.state.media_keys:
        app.state.media_keys.stop()
    if services.music:
        services.music.close()
    if services.media:
        services.media.player.stop(wait=True)
    for t in tasks:
        t.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await t


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="KOCHERLA AI", version="0.1.0", lifespan=lifespan,
                  description="Offline-first multilingual voice assistant - local API")
    app.include_router(rest.router)
    app.include_router(openai_api.router)
    app.include_router(voice_ws.router)
    app.include_router(music_api.router)
    app.include_router(music_api.ws_router)
    app.include_router(spotify_api.router)
    app.include_router(spotify_api.callback_router)
    app.include_router(lan_api.router)
    app.include_router(lan_api.pages)
    app.include_router(security_api.router)
    app.include_router(phone_api.router)
    app.include_router(phone_api.pages)
    app.mount("/tools-api", tool_server.app)

    @app.get("/health")
    async def health():
        return {"status": "ok", "app": "KOCHERLA AI"}

    if UI_DIST.exists():
        app.mount("/assets", StaticFiles(directory=UI_DIST / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        async def spa(path: str):
            f = UI_DIST / path
            if path and f.is_file() and UI_DIST in f.resolve().parents:
                return FileResponse(f, headers=NO_CACHE)
            # The page names its scripts by content hash, so a cached copy of index.html would keep
            # loading the previous build after an update (seen in the desktop app's WebView2 cache).
            # "no-cache" makes the browser check with the server every time; the hashed files under
            # /assets can still be cached.
            return FileResponse(UI_DIST / "index.html", headers=NO_CACHE)
    else:
        @app.get("/", include_in_schema=False)
        async def no_ui():
            return JSONResponse({"message": "KOCHERLA AI API is running. Build the UI with scripts/build_ui.ps1."})

    app.state.local_guard = LocalGuard(app, settings.allowed_origins, settings.api_token())
    return app.state.local_guard  # type: ignore[return-value]


app = create_app()

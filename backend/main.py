"""KOCHERLA AI core service.

Run:  python -m backend            (or scripts/dev.ps1)
Binds to 127.0.0.1 only. See docs/architecture.md.
"""
from __future__ import annotations

import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .api import openai_api, rest, tool_server, voice_ws
from .config import get_settings
from .multilingual.detect import detect_language
from .security.guard import LocalGuard
from .services import build_services
from .voice.templates import say

log = logging.getLogger("kocherla")
UI_DIST = Path(__file__).resolve().parent.parent / "apps" / "desktop" / "dist"


async def _reminder_loop(app: FastAPI) -> None:
    s = app.state.services
    while True:
        await asyncio.sleep(2)  # timers need to fire close to on time
        try:
            for r in s.store.due_reminders():
                lang = detect_language(r["text"]).language
                text = say("reminder_due", lang, text=r["text"])
                for sess in list(s.sessions):
                    await sess.speak_notification(text, lang)
        except Exception as e:  # noqa: BLE001
            s.monitor.record_error("reminders", str(e))


async def _idle_unload_loop(app: FastAPI) -> None:
    s = app.state.services
    while True:
        await asyncio.sleep(60)
        if not s.sessions:
            gone = s.stt.unload_idle()
            if gone:
                log.info("unloaded idle speech models: %s", gone)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    services = build_services(settings)
    app.state.services = services
    tool_server.app.state.services = services
    tasks = [asyncio.create_task(_reminder_loop(app)), asyncio.create_task(_idle_unload_loop(app))]
    yield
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
                return FileResponse(f)
            return FileResponse(UI_DIST / "index.html")
    else:
        @app.get("/", include_in_schema=False)
        async def no_ui():
            return JSONResponse({"message": "KOCHERLA AI API is running. Build the UI with scripts/build_ui.ps1."})

    return LocalGuard(app, settings.allowed_origins, settings.api_token())  # type: ignore[return-value]


app = create_app()

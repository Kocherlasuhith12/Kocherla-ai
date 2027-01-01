"""WebSocket endpoints for the voice assistant, and for the room's sound (Sound Sense)."""
from __future__ import annotations

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from ..voice.session import VoiceSession

router = APIRouter()


@router.websocket("/ws/voice")
async def voice(ws: WebSocket):
    await ws.accept()
    services = ws.app.state.services
    session = VoiceSession(services, ws.send_json, ws.send_bytes, device=ws.scope.get("kocherla_device"))
    services.sessions.add(session)
    try:
        await session.start()
        while True:
            msg = await ws.receive()
            if msg["type"] == "websocket.disconnect":
                break
            if msg.get("bytes") is not None:
                await session.on_audio(msg["bytes"])
            elif msg.get("text") is not None:
                await session.on_text(msg["text"])
    except WebSocketDisconnect:
        pass
    finally:
        services.sessions.discard(session)
        await session.close()


@router.websocket("/ws/sounds")
async def sounds(ws: WebSocket):
    """The microphone as it is, 16 kHz and 16 bit, from a page on this computer while Sound Sense is on (backend/sounds)."""
    await ws.accept()
    sense = ws.app.state.services.sounds
    while sense.on:
        msg = await ws.receive()
        if msg["type"] == "websocket.disconnect":
            return
        if msg.get("bytes"):
            await sense.feed(ws, msg["bytes"])
    await ws.close()

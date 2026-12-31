"""WebSocket endpoint for the voice assistant."""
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

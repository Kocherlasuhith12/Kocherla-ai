"""OpenAI-compatible endpoints (/v1/*) so Open WebUI (and other local clients)
can use KOCHERLA's router, multilingual policy, memory and offline speech.

Configure Open WebUI with base URL ``http://127.0.0.1:8765/v1`` and the token
from ``<data_dir>/api_token`` (see integrations/openwebui/README.md).
"""
from __future__ import annotations

import asyncio
import io
import json
import time
import uuid

import numpy as np
from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response, StreamingResponse

from ..inference.base import ChatMessage, GenerationOptions, InferenceError
from ..multilingual.detect import detect_language
from ..multilingual.policy import (build_system_prompt, memory_block, question_with, resolve_response_language,
                                   time_note)
from ..services import Services
from ..speech.stt.whisper_stt import STTUnavailable, load_audio_file
from ..speech.tts.piper_tts import TTSUnavailable, pcm16_to_wav

router = APIRouter(prefix="/v1")
AUTO = "kocherla-auto"


def svc(request: Request) -> Services:
    return request.app.state.services


def _text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):  # multimodal parts: keep text only
        return "\n".join(p.get("text", "") for p in content if isinstance(p, dict) and p.get("type") == "text")
    return ""


@router.get("/models")
async def models(request: Request):
    s = svc(request)
    now = int(time.time())
    data = [{"id": AUTO, "object": "model", "created": now, "owned_by": "kocherla",
             "description": f"Auto-routed local model (default {s.router.default_provider}/{s.router.default_model})"}]
    for m in await s.router.all_models():
        if "embed" in (m.family or "") or "embed" in m.id:
            continue
        data.append({"id": f"{m.provider}/{m.id}", "object": "model", "created": now, "owned_by": m.provider})
    return {"object": "list", "data": data}


@router.post("/chat/completions")
async def chat_completions(request: Request):
    s = svc(request)
    body = await request.json()
    model_id: str = body.get("model") or AUTO
    provider, model = ("auto", None) if model_id == AUTO else (model_id.split("/", 1) + [None])[:2]
    if provider != "auto" and provider not in s.router.providers:
        provider, model = "auto", model_id  # plain model name
    raw = [ChatMessage(m["role"], _text(m.get("content"))) for m in body.get("messages", [])
           if m.get("role") in ("system", "user", "assistant")]
    last_user = next((m.content for m in reversed(raw) if m.role == "user"), "")
    prev_user = next((m.content for m in reversed(raw[:-1]) if m.role == "user"), None)
    previous = detect_language(prev_user).language if prev_user else None
    det = detect_language(last_user, previous=previous)
    lang, style = resolve_response_language(det)
    memories = s.store.steady_memories() if s.memory_enabled else []
    system = build_system_prompt(lang, style, voice=False, memories=memories,
                                 address=s.settings.address_user)
    # What only this question needs goes with it, so the engine reads the start of the chat only once.
    if raw and raw[-1].role == "user":
        more = s.store.matching_memories(last_user, memories) if s.memory_enabled else []
        raw[-1] = ChatMessage("user", question_with(last_user, memory_block(more) if more else None,
                                                    time_note(last_user)))
    # Client system prompts (Open WebUI settings, RAG templates) follow KOCHERLA's.
    msgs = [ChatMessage("system", system), *raw]
    opts = GenerationOptions(
        temperature=float(body.get("temperature", 0.6)), top_p=float(body.get("top_p", 0.9)),
        max_tokens=int(body.get("max_tokens") or body.get("max_completion_tokens") or 1024),
        num_ctx=s.settings.num_ctx, num_threads=s.settings.num_threads,
        stop=body.get("stop") if isinstance(body.get("stop"), list) else ([body["stop"]] if body.get("stop") else []),
    )
    rid = "chatcmpl-" + uuid.uuid4().hex[:24]
    created = int(time.time())

    try:
        await s.router.decide(provider, model)
    except InferenceError as e:
        raise HTTPException(503, str(e)) from e

    if not body.get("stream"):
        parts, metrics, used = [], {}, model_id
        try:
            async for decision, chunk in s.router.stream(msgs, opts, provider, model, request_id=rid):
                parts.append(chunk.text)
                used = f"{decision.provider}/{decision.model}"
                if chunk.done:
                    metrics = chunk.metrics or {}
        except InferenceError as e:
            raise HTTPException(502, str(e)) from e
        return {"id": rid, "object": "chat.completion", "created": created, "model": used,
                "choices": [{"index": 0, "message": {"role": "assistant", "content": "".join(parts)},
                             "finish_reason": "length" if metrics.get("done_reason") == "length" else "stop"}],
                "usage": {"prompt_tokens": metrics.get("prompt_tokens"), "completion_tokens": metrics.get("completion_tokens"),
                          "total_tokens": (metrics.get("prompt_tokens") or 0) + (metrics.get("completion_tokens") or 0)},
                "kocherla": {"language": det.to_dict(), "response_language": lang, "metrics": metrics}}

    async def sse():
        def chunk(delta: dict, finish=None, extra=None):
            d = {"id": rid, "object": "chat.completion.chunk", "created": created, "model": model_id,
                 "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}
            if extra:
                d.update(extra)
            return f"data: {json.dumps(d, ensure_ascii=False)}\n\n"

        yield chunk({"role": "assistant", "content": ""})
        try:
            async for _decision, c in s.router.stream(msgs, opts, provider, model, request_id=rid):
                if c.text:
                    yield chunk({"content": c.text})
                if c.done:
                    m = c.metrics or {}
                    s.monitor.record_turn({"source": "openai_api", "llm_ttft_s": m.get("ttft_s"),
                                           "tokens_per_s": m.get("tokens_per_s")})
                    yield chunk({}, "length" if m.get("done_reason") == "length" else "stop",
                                {"usage": {"prompt_tokens": m.get("prompt_tokens"),
                                           "completion_tokens": m.get("completion_tokens")}})
        except InferenceError as e:
            yield chunk({"content": f"\n\n[KOCHERLA error: {e}]"}, "stop")
        yield "data: [DONE]\n\n"

    return StreamingResponse(sse(), media_type="text/event-stream")


@router.post("/audio/transcriptions")
async def transcriptions(request: Request, file: UploadFile = File(...), model: str = Form("whisper-small"),
                         language: str | None = Form(None), response_format: str = Form("json")):
    s = svc(request)
    size = model.removeprefix("whisper-") if model.startswith("whisper-") else s.settings.stt_model
    data = await file.read()
    try:
        audio: np.ndarray = await asyncio.to_thread(load_audio_file, data)
        tr = await s.stt.transcribe(audio, size, language=language if language in ("en", "te", "hi") else None)
    except STTUnavailable as e:
        raise HTTPException(503, str(e)) from e
    if response_format == "text":
        return Response(tr.text, media_type="text/plain")
    return {"text": tr.text, "language": tr.language, "duration": tr.audio_s}


def _encode(pcm: bytes, sr: int, fmt: str) -> tuple[bytes, str]:
    if fmt in ("wav", "pcm"):
        return (pcm16_to_wav(pcm, sr), "audio/wav") if fmt == "wav" else (pcm, "audio/pcm")
    import av

    codec, container, mime = {"mp3": ("libmp3lame", "mp3", "audio/mpeg"),
                              "opus": ("libopus", "ogg", "audio/ogg"),
                              "aac": ("aac", "adts", "audio/aac")}.get(fmt, ("libmp3lame", "mp3", "audio/mpeg"))
    out = io.BytesIO()
    with av.open(out, "w", format=container) as oc:
        rate = 48000 if codec == "libopus" else sr
        st = oc.add_stream(codec, rate=rate)
        st.layout = "mono"
        samples = np.frombuffer(pcm, dtype=np.int16)
        frame = av.AudioFrame.from_ndarray(samples.reshape(1, -1), format="s16", layout="mono")
        frame.sample_rate = sr
        resampler = av.AudioResampler(format=st.codec_context.format.name, layout="mono", rate=rate)
        for rf in resampler.resample(frame):
            for p in st.encode(rf):
                oc.mux(p)
        for p in st.encode(None):
            oc.mux(p)
    return out.getvalue(), mime


@router.post("/audio/speech")
async def speech(request: Request):
    s = svc(request)
    body = await request.json()
    text = (body.get("input") or "")[:4000]
    voice = body.get("voice")
    voice = voice if voice and s.tts.voice_available(voice) else None  # "alloy" etc. -> auto by script
    try:
        sp = await s.tts.synthesize(text, voice_id=voice, speed=float(body.get("speed") or 1.0))
    except TTSUnavailable as e:
        raise HTTPException(503, str(e)) from e
    data, mime = await asyncio.to_thread(_encode, sp.pcm16, sp.sample_rate, body.get("response_format", "mp3"))
    return Response(data, media_type=mime, headers={"X-Voice": sp.voice})

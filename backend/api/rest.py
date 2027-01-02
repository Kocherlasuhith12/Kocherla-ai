"""KOCHERLA REST API (/api/*)."""
from __future__ import annotations

import asyncio
import re
from typing import Literal
from urllib.parse import unquote

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

from .. import effects
from ..actions import attachments
from ..expenses import CATEGORIES, MOST, PERIODS, Expenses, sort_typed
from ..inference.base import InferenceError
from ..multilingual.detect import detect_language
from ..network import NET
from ..services import Services
from ..speech.catalog import CATALOG, catalog_status
from ..speech.stt.whisper_stt import STTUnavailable, load_audio_file
from ..speech.tts.piper_tts import TTSUnavailable, pcm16_to_wav
from ..tools.registry import WINDOWS_APPS, ToolError

router = APIRouter(prefix="/api")


def svc(request: Request) -> Services:
    return request.app.state.services


# -- status -------------------------------------------------------------------------
@router.get("/status")
async def status(request: Request):
    s = svc(request)
    health = await s.router.health_all()
    return {
        "app": "KOCHERLA AI", "offline_core": True,
        "providers": [h.__dict__ for h in health],
        "default_provider": s.router.default_provider, "default_model": s.router.default_model,
        "voice_excluded_models": s.settings.voice_excluded_models,
        "speech": {"stt_model": s.settings.stt_model, "stt_installed": s.stt.available(s.settings.stt_model),
                   "wake_model_installed": s.stt.available(s.settings.wake_stt_model),
                   "stt_loaded": s.stt.loaded(), "voices": s.tts.installed_voices()},
        "memory_enabled": s.memory_enabled, "internet": not NET.gone,
        "data_dir": str(s.settings.data_dir),
    }


# -- inference ------------------------------------------------------------------------
@router.get("/providers")
async def providers(request: Request, refresh: bool = False):
    s = svc(request)
    health = {h.provider: h.__dict__ for h in await s.router.health_all(force=refresh)}
    return [{**p.describe(), "health": health[p.name]} for p in s.router.providers.values()]


@router.get("/models")
async def models(request: Request):
    s = svc(request)
    return [m.to_dict() for m in await s.router.all_models()]


@router.get("/models/{provider}/{model:path}/details")
async def model_details(request: Request, provider: str, model: str):
    s = svc(request)
    if provider != "ollama":
        raise HTTPException(404, "details are only available for Ollama models")
    try:
        return await s.ollama.show(model)
    except InferenceError as e:
        raise HTTPException(404, str(e)) from e


class ModelAction(BaseModel):
    provider: str
    model: str


@router.post("/models/load")
async def load_model(request: Request, body: ModelAction):
    s = svc(request)
    p = s.router.providers.get(body.provider)
    if p is None:
        raise HTTPException(404, "unknown provider")
    ms = await s.router.models(body.provider, force=True)
    info = next((m for m in ms if m.id == body.model), None)
    ok, why = s.router._memory_ok(info)
    if not ok:
        raise HTTPException(409, f"not enough memory: {why}")
    try:
        return await p.load_model(body.model)
    except InferenceError as e:
        raise HTTPException(400, str(e)) from e


@router.post("/models/unload")
async def unload_model(request: Request, body: ModelAction):
    p = svc(request).router.providers.get(body.provider)
    if p is None:
        raise HTTPException(404, "unknown provider")
    try:
        return await p.unload_model(body.model)
    except InferenceError as e:
        raise HTTPException(400, str(e)) from e


@router.put("/models/default")
async def set_default(request: Request, body: ModelAction):
    s = svc(request)
    if body.provider not in s.router.providers:
        raise HTTPException(404, "unknown provider")
    s.router.default_provider, s.router.default_model = body.provider, body.model
    s.store.set_setting("default_provider", body.provider)
    s.store.set_setting("default_model", body.model)
    return {"default_provider": body.provider, "default_model": body.model}


# -- speech ---------------------------------------------------------------------------
@router.get("/speech/models")
async def speech_models(request: Request):
    s = svc(request)
    jobs = {k: j.to_dict() for k, j in s.downloads.jobs.items()}
    return [{**m, "job": jobs.get(m["id"])} for m in catalog_status(s.settings.models_dir)]


@router.post("/speech/models/{model_id}/download")
async def speech_download(request: Request, model_id: str):
    if model_id not in CATALOG:
        raise HTTPException(404, "unknown speech model")
    return svc(request).downloads.start(model_id).to_dict()


@router.post("/speech/models/{model_id}/cancel")
async def speech_cancel(request: Request, model_id: str):
    return {"cancelled": svc(request).downloads.cancel(model_id)}


@router.delete("/speech/models/{model_id}")
async def speech_delete(request: Request, model_id: str, confirm: bool = False):
    if model_id not in CATALOG:
        raise HTTPException(404, "unknown speech model")
    if not confirm:
        raise HTTPException(400, "add ?confirm=true to delete the model files")
    s = svc(request)
    s.stt.unload_all()
    s.tts.unload_all()
    s.sounds.rest()
    return {"deleted": s.downloads.delete(model_id)}


@router.post("/speech/transcribe")
async def transcribe(request: Request, file: UploadFile = File(...), language: str | None = Form(None),
                     model: str | None = Form(None)):
    s = svc(request)
    data = await file.read()
    if len(data) > 50 * 1024 * 1024:
        raise HTTPException(413, "audio too large")
    try:
        audio = await asyncio.to_thread(load_audio_file, data)
        tr = await s.stt.transcribe(audio, model or s.settings.stt_model,
                                    language=language if language in ("en", "te", "hi") else None)
    except STTUnavailable as e:
        raise HTTPException(503, str(e)) from e
    return tr.to_dict()


class SpeakBody(BaseModel):
    text: str
    language: str | None = None
    voice: str | None = None
    speed: float = 1.0


@router.post("/speech/speak")
async def speak(request: Request, body: SpeakBody):
    s = svc(request)
    try:
        sp = await s.tts.synthesize(body.text[:2000], lang=body.language, voice_id=body.voice, speed=body.speed)
    except TTSUnavailable as e:
        raise HTTPException(503, str(e)) from e
    return Response(pcm16_to_wav(sp.pcm16, sp.sample_rate), media_type="audio/wav",
                    headers={"X-Voice": sp.voice, "X-Synthesis-Seconds": str(sp.processing_s),
                             "X-Audio-Seconds": str(sp.audio_s)})


class VoiceSettings(BaseModel):
    en: str | None = None
    te: str | None = None
    hi: str | None = None


@router.put("/speech/voices")
async def set_voices(request: Request, body: VoiceSettings):
    """Change the voice of the active profile (male or female) for some languages."""
    s = svc(request)
    for lang, v in body.model_dump(exclude_none=True).items():
        if v not in CATALOG or CATALOG[v].kind != "tts" or lang not in CATALOG[v].languages:
            raise HTTPException(400, f"'{v}' is not a {lang} voice")
        s.tts.voices[lang] = v
    s.store.set_setting(f"voices_{s.tts.gender}" if s.tts.gender else "voices", s.tts.voices)
    return s.tts.voices


def _voice_state(s) -> dict:
    return {"gender": s.tts.gender, "voices": dict(s.tts.voices), "profiles": s.tts.profile_status()}


@router.get("/speech/voices")
async def get_voices(request: Request):
    return _voice_state(svc(request))


class GenderBody(BaseModel):
    gender: str


@router.put("/speech/gender")
async def set_gender(request: Request, body: GenderBody):
    """Switch every language to the male or the female voice set (saved for the next start)."""
    s = svc(request)
    if body.gender not in s.tts.profiles:
        raise HTTPException(400, f"voice must be one of {sorted(s.tts.profiles)}")
    s.tts.set_gender(body.gender)
    s.store.set_setting("voice_gender", body.gender)
    return _voice_state(s)


# -- language -------------------------------------------------------------------------------
class DetectBody(BaseModel):
    text: str
    previous: str | None = None


@router.post("/language/detect")
async def detect(body: DetectBody):
    return detect_language(body.text, body.previous).to_dict()


# -- memory ---------------------------------------------------------------------------------
class MemoryBody(BaseModel):
    text: str
    category: str = "fact"
    ttl_days: float | None = None


@router.get("/memory")
async def list_memory(request: Request):
    s = svc(request)
    return {"enabled": s.memory_enabled, "items": s.store.list_memories()}


@router.post("/memory")
async def add_memory(request: Request, body: MemoryBody):
    if body.category not in ("fact", "preference"):
        raise HTTPException(400, "category must be fact or preference")
    return svc(request).store.add_memory(body.text, body.category, source="manual", ttl_days=body.ttl_days)


@router.put("/memory/{mid}")
async def edit_memory(request: Request, mid: str, body: MemoryBody):
    m = svc(request).store.update_memory(mid, body.text)
    if m is None:
        raise HTTPException(404, "not found")
    return m


@router.delete("/memory/{mid}")
async def delete_memory(request: Request, mid: str):
    return {"deleted": svc(request).store.delete_memory(mid)}


class Toggle(BaseModel):
    enabled: bool


@router.put("/memory-settings")
async def memory_settings(request: Request, body: Toggle):
    svc(request).store.set_setting("memory_enabled", body.enabled)
    return {"enabled": body.enabled}


# -- RAM saver: stop the AI model after idle minutes ------------------------------------------
LLM_IDLE_CHOICES = (0, 5, 10, 15, 30, 60)  # minutes; 0 = keep it loaded


def ram_saver_state(request: Request) -> dict:
    s = svc(request)
    llama = getattr(request.app.state, "llama", None)
    cpp = getattr(s.stt, "cpp", None)
    return {"llm_idle_min": int(s.store.get_setting("llm_idle_sleep_min", 0) or 0),
            "choices": list(LLM_IDLE_CHOICES),
            # Only the llama-server KOCHERLA starts itself can be stopped and started again;
            # Ollama unloads its own models after keep_alive (10 minutes).
            "managed": llama is not None,
            "asleep": bool(llama and llama.asleep),
            "speech_models_running": cpp.running() if cpp is not None else []}


@router.get("/ram-saver")
async def ram_saver(request: Request):
    return ram_saver_state(request)


class RamSaver(BaseModel):
    llm_idle_min: int


@router.put("/ram-saver")
async def set_ram_saver(request: Request, body: RamSaver):
    if body.llm_idle_min not in LLM_IDLE_CHOICES:
        raise HTTPException(422, f"llm_idle_min must be one of {list(LLM_IDLE_CHOICES)}")
    svc(request).store.set_setting("llm_idle_sleep_min", body.llm_idle_min)
    return ram_saver_state(request)


# -- conversations ----------------------------------------------------------------------------
@router.get("/conversations")
async def conversations(request: Request, q: str | None = None):
    return svc(request).store.list_conversations(q)


@router.get("/conversations/{cid}")
async def conversation(request: Request, cid: str):
    return svc(request).store.get_messages(cid)


@router.delete("/conversations/{cid}")
async def delete_conversation(request: Request, cid: str):
    return {"deleted": svc(request).store.delete_conversation(cid)}


# -- tools --------------------------------------------------------------------------------------
@router.get("/tools")
async def tools(request: Request):
    s = svc(request)
    t = s.tools
    from ..actions import system as device_sys
    from ..services import music_folders

    return {"tools": t.describe(), "approved_folders": [str(p) for p in t.approved_folders],
            "enabled_apps": t.enabled_apps, "available_apps": await asyncio.to_thread(device_sys.installed_apps),
            "weather_enabled": t.weather_enabled, "youtube_enabled": t.youtube_enabled,
            "music_folders": [str(p) for p in music_folders(s.store)], "llm_router_enabled": s.llm_router_enabled,
            "web_search_enabled": t.web_search_enabled, "news_enabled": t.news_enabled,
            # the key itself is never sent back to the page, only whether one is saved
            "youtube_api_key_set": bool(t.youtube_api_key),
            "serpapi_api_key_set": bool(t.serpapi_api_key), "brave_api_key_set": bool(t.brave_api_key),
            "auto_web_search": t.auto_web_search,
            "typing_enabled": t.typing_enabled, "power_control_enabled": t.power_control_enabled,
            "background_wake": t.background_wake,
            "search_usage": {**t.search_usage(), "limits": {"serpapi": s.settings.serpapi_monthly_limit,
                                                            "brave": s.settings.brave_monthly_limit}}}


@router.get("/actions")
async def actions(request: Request):
    """Action schemas in the OpenAI / MCP function format (for external tool clients)."""
    return {"functions": svc(request).tools.function_specs()}


class ToolCall(BaseModel):
    tool: str
    args: dict = {}


@router.post("/tools/request")
async def tool_request(request: Request, body: ToolCall):
    try:
        return await asyncio.to_thread(svc(request).tools.request, body.tool, body.args, "ui")
    except ToolError as e:
        raise HTTPException(400, str(e)) from e


class Confirm(BaseModel):
    action_id: str
    approve: bool


@router.post("/tools/confirm")
async def tool_confirm(request: Request, body: Confirm):
    try:
        return await asyncio.to_thread(svc(request).tools.confirm, body.action_id, body.approve)
    except ToolError as e:
        raise HTTPException(404, str(e)) from e


class ToolSettings(BaseModel):
    approved_folders: list[str] | None = None
    enabled_apps: list[str] | None = None
    weather_enabled: bool | None = None
    youtube_enabled: bool | None = None
    music_folders: list[str] | None = None
    llm_router_enabled: bool | None = None
    web_search_enabled: bool | None = None
    news_enabled: bool | None = None
    youtube_api_key: str | None = None  # "" removes the saved key
    serpapi_api_key: str | None = None  # "" removes the saved key
    brave_api_key: str | None = None  # "" removes the saved key
    auto_web_search: bool | None = None
    typing_enabled: bool | None = None
    power_control_enabled: bool | None = None
    background_wake: bool | None = None


@router.put("/tools/settings")
async def tool_settings(request: Request, body: ToolSettings):
    from pathlib import Path

    s = svc(request)
    if body.approved_folders is not None:
        folders = []
        for f in body.approved_folders:
            p = Path(f).expanduser()
            if not p.is_dir():
                raise HTTPException(400, f"not a folder: {f}")
            if p.resolve() == Path(p.anchor).resolve():
                raise HTTPException(400, "approving an entire drive is not allowed")
            folders.append(str(p.resolve()))
        s.store.set_setting("approved_folders", folders)
    if body.enabled_apps is not None:
        bad = [a for a in body.enabled_apps if a not in WINDOWS_APPS]
        if bad:
            raise HTTPException(400, f"unknown apps: {bad}")
        s.store.set_setting("enabled_apps", body.enabled_apps)
    if body.weather_enabled is not None:
        s.store.set_setting("weather_enabled", body.weather_enabled)
        s.store.audit("get_weather", {}, "setting", f"weather_enabled={body.weather_enabled}", True, "ui")
    if body.youtube_enabled is not None:
        s.store.set_setting("youtube_enabled", body.youtube_enabled)
        s.store.audit("youtube_open", {}, "setting", f"youtube_enabled={body.youtube_enabled}", True, "ui")
    if body.llm_router_enabled is not None:
        s.store.set_setting("llm_router_enabled", body.llm_router_enabled)
    if body.web_search_enabled is not None:
        s.store.set_setting("web_search_enabled", body.web_search_enabled)
        s.store.audit("web_search", {}, "setting", f"web_search_enabled={body.web_search_enabled}", True, "ui")
    if body.news_enabled is not None:
        s.store.set_setting("news_enabled", body.news_enabled)
        s.store.audit("news", {}, "setting", f"news_enabled={body.news_enabled}", True, "ui")
    if body.youtube_api_key is not None:
        key = body.youtube_api_key.strip()
        if key and not re.fullmatch(r"[A-Za-z0-9_-]{20,60}", key):
            raise HTTPException(400, "that does not look like a YouTube Data API key")
        s.store.set_setting("youtube_api_key", key)
        s.store.audit("youtube_play", {}, "setting", "youtube_api_key " + ("saved" if key else "removed"), True, "ui")
    for field, label in (("serpapi_api_key", "SerpApi"), ("brave_api_key", "Brave Search")):
        val = getattr(body, field)
        if val is None:
            continue
        key = val.strip()
        if key and not re.fullmatch(r"[A-Za-z0-9_-]{20,100}", key):
            raise HTTPException(400, f"that does not look like a {label} API key")
        s.store.set_setting(field, key)
        s.store.audit("web_search", {}, "setting", f"{field} " + ("saved" if key else "removed"), True, "ui")
    if body.auto_web_search is not None:
        s.store.set_setting("auto_web_search", body.auto_web_search)
        s.store.audit("web_search", {}, "setting", f"auto_web_search={body.auto_web_search}", True, "ui")
    for field, tool in (("typing_enabled", "type_text"), ("power_control_enabled", "power")):
        val = getattr(body, field)
        if val is not None:
            s.store.set_setting(field, val)
            s.store.audit(tool, {}, "setting", f"{field}={val}", True, "ui")
    if body.background_wake is not None:
        s.store.set_setting("background_wake", body.background_wake)
        s.store.audit("background_wake", {}, "setting", f"background_wake={body.background_wake}", True, "ui")
    if body.music_folders is not None:
        folders = []
        for f in body.music_folders:
            p = Path(f).expanduser()
            if not p.is_dir():
                raise HTTPException(400, f"not a folder: {f}")
            if p.resolve() == Path(p.anchor).resolve():
                raise HTTPException(400, "an entire drive cannot be a music folder")
            folders.append(str(p.resolve()))
        s.store.set_setting("music_folders", folders)
        if s.media:
            await asyncio.to_thread(s.media.library.scan)
    return await tools(request)


@router.get("/desktop/overlay")
async def desktop_overlay(request: Request):
    """Light read for the desktop overlay, which checks it every few seconds."""
    import time

    s = svc(request)
    return {"background_wake": s.tools.background_wake,
            "quit": s.quit_at is not None and time.time() >= s.quit_at}


# The wake sound and the sound effects are the user's own files, never shipped (backend/effects.py).
@router.get("/sounds")
async def sounds(request: Request):
    return effects.status(svc(request).settings.data_dir)


class SoundsSwitch(BaseModel):
    on: bool


@router.put("/sounds")
async def sounds_switch(request: Request, body: SoundsSwitch):
    s = svc(request)
    effects.switch(s.settings.data_dir, body.on)
    s.store.audit("sounds", {}, "setting", f"sound effects {'on' if body.on else 'off'}", True, "ui")
    return effects.status(s.settings.data_dir)


@router.get("/sounds/{name}")
async def sound_file(request: Request, name: str):
    f = effects.find(svc(request).settings.data_dir, name)
    if f is None:
        raise HTTPException(404, "no such sound file")
    return Response(f.read_bytes(), media_type=effects.TYPES[f.suffix], headers={"Cache-Control": "no-cache"})


class EmailCompose(BaseModel):
    to: str = ""
    subject: str = ""
    body: str
    app: str = "gmail"  # gmail | mail (the default mail app)


@router.post("/email/compose")
async def email_compose(request: Request, body: EmailCompose):
    """Open a draft in Gmail (or the mail app) for the user to check and send themselves.
    Called by the draft card's Send button. Nothing is sent from here."""
    from ..actions import contacts, email_draft, system as device_sys

    s = svc(request)
    if body.app not in ("gmail", "mail"):
        raise HTTPException(400, "app must be gmail or mail")
    try:
        to = email_draft.normalise_email(body.to) if body.to.strip() else ""
    except contacts.ContactError as e:
        raise HTTPException(400, str(e)) from None
    subject, text = body.subject.strip()[:email_draft.MAX_SUBJECT], body.body.strip()
    if not text or len(text) > email_draft.MAX_BODY:
        raise HTTPException(400, f"the email needs 1 to {email_draft.MAX_BODY} characters")
    url = email_draft.compose_url(to, subject, text, body.app)
    try:
        res = await asyncio.to_thread(device_sys.open_gmail, "default", url) if body.app == "gmail" else \
            await asyncio.to_thread(device_sys.open_mailto, url)
    except device_sys.ActionError as e:
        s.store.audit("email_compose", {"to": to}, "error", str(e), True, "ui")
        raise HTTPException(400, str(e)) from None
    # the address only: the subject and body are the user's own words and stay out of the log
    s.store.audit("email_compose", {"to": to, "app": body.app}, "ok" if res.get("verified") else "unverified",
                  "opened for the user to send; " + res.get("verification", ""), True, "ui")
    return res


# -- a file for a question (Home: "Attach") -----------------------------------------------------------
@router.post("/attachments")
async def read_attachment(request: Request, lang: str = "en"):
    """The text of a file (the request body; its name in X-File-Name), read on this PC and not stored: the
    page sends the text along with the question."""
    data = bytearray()  # in memory only: a multipart upload would write larger files to the disk
    async for chunk in request.stream():
        data += chunk
        if len(data) > attachments.MAX_BYTES:
            raise HTTPException(413, "the file is too large")
    try:
        return await asyncio.to_thread(attachments.read, unquote(request.headers.get("x-file-name", "")), bytes(data), lang)
    except attachments.Unreadable as e:
        raise HTTPException(e.status, str(e)) from e


# -- tasks (local to-do list) ------------------------------------------------------------------------
class TaskIn(BaseModel):
    text: str


class TaskPatch(BaseModel):
    done: bool | None = None
    status: Literal["todo", "doing", "done"] | None = None
    text: str | None = None


def _task_text(text: str) -> str:
    text = text.strip()
    if not text or len(text) > 300:
        raise HTTPException(400, "a task needs 1 to 300 characters")
    return text


@router.get("/tasks")
async def list_tasks(request: Request, include_done: bool = False):
    return svc(request).store.list_tasks(include_done=include_done)


@router.post("/tasks")
async def add_task(request: Request, body: TaskIn):
    return svc(request).store.add_task(_task_text(body.text))


@router.patch("/tasks/{tid}")
async def update_task(request: Request, tid: str, body: TaskPatch):
    store = svc(request).store
    if store.get_task(tid) is None:
        raise HTTPException(404, "no such task")
    if body.text is not None:
        store.rename_task(tid, _task_text(body.text))
    if body.done is not None:
        store.set_task_done(tid, body.done)
    if body.status is not None:
        store.set_task_status(tid, body.status)
    return store.get_task(tid)


@router.delete("/tasks/{tid}")
async def delete_task(request: Request, tid: str):
    return {"deleted": svc(request).store.delete_task(tid)}


# -- expenses (told by voice or typed; this device only) -----------------------------------------------
class ExpenseIn(BaseModel):
    amount: float = Field(ge=0.01, le=MOST, allow_inf_nan=False)  # rupees
    what: str = ""
    category: str = ""  # "" = the one that what was typed belongs to


@router.get("/expenses")
async def list_expenses(request: Request, period: str = "this_month"):
    if period not in PERIODS:
        raise HTTPException(400, "period must be one of: " + ", ".join(PERIODS))
    return Expenses(svc(request).store).listed(period, most=2000)


@router.get("/expenses/category")
async def expense_category(what: str = ""):
    return {"category": sort_typed(what[:80])[0]}


@router.post("/expenses")
async def add_expense(request: Request, body: ExpenseIn):
    what = " ".join(re.sub(r"[\x00-\x1f\x7f-\x9f]", " ", body.what).split())
    if len(what) > 80:
        raise HTTPException(400, "what it was for can have at most 80 characters")
    if body.category and body.category not in CATEGORIES:
        raise HTTPException(400, "category must be one of: " + ", ".join(CATEGORIES))
    category, item = sort_typed(what)
    done = Expenses(svc(request).store).add(body.amount, what, body.category or category, item)
    if not done["verified"]:
        raise HTTPException(500, done["verification"])
    return done["expense"]


@router.delete("/expenses/{eid}")
async def delete_expense(request: Request, eid: str):
    return {"deleted": svc(request).store.delete_expense(eid)}


# -- contacts (for WhatsApp; this device only) ---------------------------------------------------------
class ContactIn(BaseModel):
    name: str
    phone: str = ""  # a contact needs a phone number or an email address
    aliases: str = ""
    email: str = ""


class ContactPatch(BaseModel):
    name: str | None = None
    phone: str | None = None
    aliases: str | None = None
    email: str | None = None  # "" removes it


def _contact_fields(name: str | None, phone: str | None, aliases: str | None, email: str | None = None) -> dict:
    from ..actions import contacts
    from ..actions.email_draft import normalise_email

    out: dict = {}
    try:
        if name is not None:
            out["name"] = contacts.clean_name(name)
        if phone is not None:
            out["phone"] = contacts.normalise_phone(phone) if phone.strip() else ""
        if email is not None:
            out["email"] = normalise_email(email) if email.strip() else ""
    except contacts.ContactError as e:
        raise HTTPException(400, str(e)) from None
    if aliases is not None:
        parts = [a.strip() for a in aliases.split(",") if a.strip()]
        if len(parts) > 10 or any(len(a) > 60 for a in parts):
            raise HTTPException(400, "up to 10 other names, each up to 60 characters")
        out["aliases"] = ", ".join(parts)
    return out


@router.get("/contacts")
async def list_contacts(request: Request):
    return svc(request).store.list_contacts()


@router.post("/contacts")
async def add_contact(request: Request, body: ContactIn):
    f = _contact_fields(body.name, body.phone, body.aliases, body.email)
    if not f["phone"] and not f["email"]:
        raise HTTPException(400, "a contact needs a phone number or an email address")
    store = svc(request).store
    c = store.add_contact(f["name"], f["phone"], f.get("aliases", ""), f["email"])
    store.audit("contact_save", {"name": c["name"]}, "ok", "added from the Contacts page", True, "ui")
    return c


@router.patch("/contacts/{cid}")
async def update_contact(request: Request, cid: str, body: ContactPatch):
    store = svc(request).store
    if store.get_contact(cid) is None:
        raise HTTPException(404, "no such contact")
    f = _contact_fields(body.name, body.phone, body.aliases, body.email)
    old = store.get_contact(cid)
    if not f.get("phone", old["phone"]) and not f.get("email", old.get("email") or ""):
        raise HTTPException(400, "a contact needs a phone number or an email address")
    c = store.update_contact(cid, **f)
    store.audit("contact_save", {"name": c["name"]}, "ok", "edited on the Contacts page", True, "ui")
    return c


@router.delete("/contacts/{cid}")
async def delete_contact(request: Request, cid: str):
    store = svc(request).store
    c = store.get_contact(cid)
    ok = store.delete_contact(cid)
    if ok and c:
        store.audit("contact_delete", {"name": c["name"]}, "ok", "deleted on the Contacts page", True, "ui")
    return {"deleted": ok}


# -- routines and media ------------------------------------------------------------------------------
@router.get("/routines")
async def routines(request: Request):
    return svc(request).devices.routines()


@router.put("/routines")
async def save_routines(request: Request, body: list[dict]):
    try:
        return svc(request).devices.save_routines(body)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@router.post("/routines/reset")
async def reset_routines(request: Request):
    """Go back to the built-in routines (Good Morning, Good Night, ...)."""
    from ..actions.routines import DEFAULT_ROUTINES

    s = svc(request)
    return s.devices.save_routines(DEFAULT_ROUTINES)


@router.post("/routines/{rid}/run")
async def run_routine(request: Request, rid: str):
    return await asyncio.to_thread(svc(request).tools.request, "run_routine", {"routine": rid}, "ui")


@router.get("/media/status")
async def media_status(request: Request):
    return svc(request).media.status()


@router.post("/media/rescan")
async def media_rescan(request: Request):
    s = svc(request)
    n = await asyncio.to_thread(s.media.library.scan)
    return {"tracks": n, **s.media.library.stats()}


@router.get("/tools/audit")
async def audit(request: Request, limit: int = 200):
    return svc(request).store.audit_entries(limit)


@router.get("/notes")
async def notes(request: Request):
    return svc(request).store.list_notes()


class NoteIn(BaseModel):
    title: str = ""
    body: str = ""


class NotePatch(BaseModel):
    title: str | None = None
    body: str | None = None


def _note_fields(title: str | None, body: str | None) -> tuple[str | None, str | None]:
    if title is not None:
        title = title.strip()
        if len(title) > 200:
            raise HTTPException(400, "a note title can have up to 200 characters")
    if body is not None:
        body = body.strip()
        if len(body) > 20000:
            raise HTTPException(400, "a note can have up to 20,000 characters")
    return title, body


@router.post("/notes")
async def add_note(request: Request, body: NoteIn):
    title, text = _note_fields(body.title, body.body)
    if not title and not text:
        raise HTTPException(400, "a note needs a title or some text")
    store = svc(request).store
    n = store.add_note(title or (text or "")[:60].split("\n")[0], text or "")
    store.audit("create_note", {"title": n["title"]}, "ok", "added on the Notes page", True, "ui")
    return store.get_note(n["id"])


@router.patch("/notes/{nid}")
async def update_note(request: Request, nid: str, body: NotePatch):
    store = svc(request).store
    if store.get_note(nid) is None:
        raise HTTPException(404, "no such note")
    title, text = _note_fields(body.title, body.body)
    if title is not None and not title:
        raise HTTPException(400, "a note needs a title")
    return store.update_note(nid, title, text)


@router.delete("/notes/{nid}")
async def delete_note(request: Request, nid: str):
    store = svc(request).store
    n = store.get_note(nid)
    ok = store.delete_note(nid)
    if ok and n:
        store.audit("delete_note", {"title": n["title"]}, "ok", "deleted on the Notes page", True, "ui")
    return {"deleted": ok}


@router.get("/alerts")
async def alerts(request: Request):
    """Does KOCHERLA speak up by itself (battery, 5 minutes before a reminder)? Changed with the tool alerts_set."""
    return {"on": bool(svc(request).store.get_setting("proactive_alerts", True))}


@router.get("/sound-sense")
async def sound_sense(request: Request):
    """What Sound Sense is doing and what it heard last. Changed with the tools sound_* (backend/sounds/tools.py)."""
    return svc(request).sounds.status()


@router.get("/reminders")
async def reminders(request: Request):
    return svc(request).store.list_reminders(include_fired=True)


@router.delete("/reminders/{rid}")
async def cancel_reminder(request: Request, rid: str):
    """Cancel an upcoming reminder, alarm or timer (or remove a past one)."""
    store = svc(request).store
    r = store.get_reminder(rid)
    ok = store.delete_reminder(rid)
    if ok and r:
        what = "removed from history" if r["fired"] else "cancelled"
        store.audit("cancel_reminder", {"kind": r.get("kind") or "reminder", "text": r["text"]}, "ok",
                    f"{what} on the Reminders page", True, "ui")
    return {"deleted": ok}


@router.delete("/reminders")
async def clear_past_reminders(request: Request, past: bool = False):
    if not past:
        raise HTTPException(400, "send ?past=true to clear reminders that have already gone off")
    return {"deleted": svc(request).store.clear_fired_reminders()}


# -- monitoring -----------------------------------------------------------------------------------
@router.get("/system")
async def system(request: Request):
    s = svc(request)
    return {**s.monitor.snapshot(), "inference": await s.ollama.get_metrics(), "stt_loaded": s.stt.loaded()}


@router.get("/system-check")
async def last_system_check(request: Request):
    """The last check and the unused apps that are still open; {} before the first one. Checking, closing and ending are
    actions (system_check, apps_close, apps_end) and go through /tools/request."""
    return svc(request).checkup.last or {}


@router.get("/metrics")
async def metrics(request: Request):
    return svc(request).monitor.summary()


# -- privacy ----------------------------------------------------------------------------------------
@router.get("/privacy/export")
async def export(request: Request):
    return JSONResponse(svc(request).store.export_all(),
                        headers={"Content-Disposition": "attachment; filename=kocherla-export.json"})


@router.post("/privacy/erase")
async def erase(request: Request, confirm: str = ""):
    if confirm != "ERASE":
        raise HTTPException(400, "send ?confirm=ERASE to delete all local conversations, memories, notes and logs")
    svc(request).store.erase_all()
    svc(request).sounds.erased()
    svc(request).security.forget_events()
    return {"erased": True}

"""OpenAPI tool server for Open WebUI ("Settings > Tools > Tool Servers").

Mounted at /tools-api. Each operation maps onto KOCHERLA's permission-
controlled ToolRegistry, so audit logging and confirmation rules are the same
as for voice commands. Sensitive tools return ``needs_confirmation``; the user
approves them in the KOCHERLA app, never inside the LLM conversation.
"""
from __future__ import annotations

from fastapi import FastAPI, Request
from pydantic import BaseModel, Field

from ..tools.registry import ToolError

app = FastAPI(title="KOCHERLA AI local tools", version="0.1.0",
              description="Local, permission-controlled tools of KOCHERLA AI. Nothing leaves this device.")


def _reg(request: Request):
    return request.app.state.services.tools


def _call(request: Request, tool: str, args: dict | None = None) -> dict:
    try:
        return _reg(request).request(tool, args or {}, origin="openwebui")
    except ToolError as e:
        return {"status": "error", "error": str(e)}


class Calc(BaseModel):
    expression: str = Field(..., description="Arithmetic expression, e.g. '23 * 47 + 5'")


class Note(BaseModel):
    title: str
    body: str = ""


class Reminder(BaseModel):
    text: str
    minutes: float = Field(..., gt=0, description="Minutes from now")


class Remember(BaseModel):
    fact: str = Field(..., description="A fact the user explicitly asked to remember")


class Recall(BaseModel):
    query: str


class OpenApp(BaseModel):
    app: str = Field(..., description="One of: notepad, calculator, paint, explorer, settings, task_manager")


@app.post("/get_time", operation_id="get_time", summary="Get the current local date and time")
def get_time(request: Request):
    return _call(request, "get_time")


@app.post("/calculate", operation_id="calculate", summary="Evaluate an arithmetic expression exactly")
def calculate(request: Request, body: Calc):
    return _call(request, "calculate", body.model_dump())


@app.post("/system_info", operation_id="system_info", summary="Get CPU, memory and battery status of this PC")
def system_info(request: Request):
    return _call(request, "system_info")


@app.post("/create_note", operation_id="create_note", summary="Save a note locally in KOCHERLA")
def create_note(request: Request, body: Note):
    return _call(request, "create_note", body.model_dump())


@app.post("/set_reminder", operation_id="set_reminder", summary="Create a local reminder N minutes from now")
def set_reminder(request: Request, body: Reminder):
    return _call(request, "set_reminder", body.model_dump())


@app.post("/open_app", operation_id="open_app",
          summary="Ask to open an approved desktop application (user must confirm in the KOCHERLA app)")
def open_app(request: Request, body: OpenApp):
    return _call(request, "open_app", body.model_dump())


@app.post("/remember", operation_id="remember", summary="Store a personal memory the user explicitly asked to keep")
def remember(request: Request, body: Remember):
    s = request.app.state.services
    if not s.memory_enabled:
        return {"status": "error", "error": "memory is disabled by the user"}
    return {"status": "ok", "memory": s.store.add_memory(body.fact, source="openwebui")}


@app.post("/recall", operation_id="recall", summary="Search the user's personal memories")
def recall(request: Request, body: Recall):
    s = request.app.state.services
    if not s.memory_enabled:
        return {"status": "error", "error": "memory is disabled by the user"}
    return {"status": "ok", "memories": s.store.relevant_memories(body.query)}

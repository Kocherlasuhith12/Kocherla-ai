"""Action Engine core: permission-controlled, schema-validated, verified tools.

Rules
-----
* No arbitrary shell execution. Applications are launched only from a fixed list of
  executables (backend/actions/system.py) that the user enables, with no user-supplied arguments.
* File tools work only inside folders the user approved.
* Every call's arguments are validated against the tool's schema before anything runs.
* Tools marked ``confirm=True`` (or whose ``confirm_if`` says so for the given arguments) never
  run directly: ``request`` returns a pending action that must be approved with
  ``confirm(action_id)`` within 2 minutes, from the UI or by voice ("yes" / "avunu" / "haan").
* Tools with ``verifies=True`` check their own effect (volume read back, process seen, audio
  position moving...). The engine reports such a call as ``ok`` only when the tool says it was
  verified; otherwise the status is ``unverified``, and replies never claim success.
* Internet tools (``online=True``) run only when their own setting allows it.
* The security centre (backend/security/center.py) is asked before every action: is automation stopped,
  may the asking device do this, has the owner blocked this kind of action or set it to "ask first".
  It is asked again when a waiting action is confirmed. It can only make the rules above stricter.
* Every request, confirmation, refusal, error and result is written to the audit log.
"""
from __future__ import annotations

import ast
import datetime as dt
import operator
import os
import platform
import shutil
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import psutil

from ..actions.schema import SchemaError, function_spec, normalise, required_params, validate
from ..memory.store import Store

PENDING_TTL_S = 120


class ToolError(RuntimeError):
    def __init__(self, message: str, code: str = "") -> None:
        super().__init__(message)
        self.code = code  # machine-readable reason, e.g. "weather_off", for localised replies


class OfferInstead(ToolError):
    """The tool could not do what was asked, but another action may help; ask the user first.

    Raised by a tool, it becomes an ordinary ``needs_confirmation`` result for the offered tool:
    nothing runs until the user says yes. In a routine or multi-step command it is a plain error.
    """

    def __init__(self, message: str, code: str, tool: str, args: dict, summary: str = "") -> None:
        super().__init__(message, code)
        self.tool, self.offer_args, self.summary = tool, args, summary  # not .args: Exception owns it


@dataclass
class Tool:
    name: str
    description: str
    params: dict[str, Any]
    fn: Callable[..., Any]
    confirm: bool = False
    risk: str = "safe"  # safe | sensitive | destructive
    verifies: bool = False  # fn returns {"verified": bool, "verification": str, ...}
    online: bool = False  # reaches the internet (only when its setting allows)
    category: str = "general"
    confirm_if: Callable[[dict], bool] | None = None
    summarize: Callable[[dict], str] | None = None
    routable: bool = True  # offered to the LLM intent router
    required: list[str] = field(default_factory=list)
    # what the audit log keeps of a result (default: all of it). Screen reading keeps only counts,
    # so text from the user's screen is not copied into the log.
    audit_result: Callable[[Any], str] | None = None

    def __post_init__(self) -> None:
        self.params = normalise(self.params)
        self.required = required_params(self.fn)


@dataclass
class PendingAction:
    id: str
    tool: str
    args: dict
    summary: str
    origin: str
    created: float = field(default_factory=time.time)


# -- safe calculator ------------------------------------------------------------
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: operator.pow,
        ast.USub: operator.neg, ast.UAdd: operator.pos}


def safe_eval(expr: str) -> float:
    expr = expr.replace("×", "*").replace("÷", "/").replace("^", "**")

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            left, right = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Pow) and abs(right) > 100:
                raise ToolError("exponent too large")
            return _OPS[type(n.op)](left, right)
        if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.operand))
        raise ToolError("only arithmetic is allowed")

    if len(expr) > 200:
        raise ToolError("expression too long")
    return ev(ast.parse(expr, mode="eval"))


class ToolRegistry:
    def __init__(self, store: Store) -> None:
        self.store = store
        self.pending: dict[str, PendingAction] = {}
        self.tools: dict[str, Tool] = {}
        self._ctx = threading.local()
        self._usage_lock = threading.Lock()
        self.security = None  # SecurityCenter, attached by services.build_services
        for t in self._builtin():
            self.register(t)

    def register(self, tool: Tool) -> None:
        self.tools[tool.name] = tool

    # -- configuration ----------------------------------------------------------
    @property
    def approved_folders(self) -> list[Path]:
        return [Path(p) for p in self.store.get_setting("approved_folders", [])]

    @property
    def enabled_apps(self) -> list[str]:
        return self.store.get_setting("enabled_apps", ["notepad", "calculator"])

    @property
    def weather_enabled(self) -> bool:
        """Internet tool: off unless the user turns it on in Tools & Permissions."""
        return bool(self.store.get_setting("weather_enabled", False))

    @property
    def youtube_enabled(self) -> bool:
        """Opens youtube.com in the user's own browser, only when asked. On by default."""
        return bool(self.store.get_setting("youtube_enabled", True))

    @property
    def web_search_enabled(self) -> bool:
        """Internet tool: off unless the user turns it on in Tools & Permissions."""
        return bool(self.store.get_setting("web_search_enabled", False))

    @property
    def news_enabled(self) -> bool:
        """Internet tool: off unless the user turns it on in Tools & Permissions."""
        return bool(self.store.get_setting("news_enabled", False))

    @property
    def typing_enabled(self) -> bool:
        """Typing and key presses in other apps (never in terminals or password boxes). On by default."""
        return bool(self.store.get_setting("typing_enabled", True))

    @property
    def background_wake(self) -> bool:
        """Listen for "Hey Kocherla" while the KOCHERLA window is hidden or minimised, and show the
        overlay. Off unless the user turns it on (the microphone stays open in the background)."""
        return bool(self.store.get_setting("background_wake", False))

    @property
    def power_control_enabled(self) -> bool:
        """Shutdown, restart and sleep (each always asks first). On by default."""
        return bool(self.store.get_setting("power_control_enabled", True))

    @property
    def youtube_api_key(self) -> str:
        """The user's own YouTube Data API key (optional). Stored locally, never returned by the API."""
        return str(self.store.get_setting("youtube_api_key", "") or "")

    @property
    def serpapi_api_key(self) -> str:
        """The user's own SerpApi key (Google results). Stored locally, never returned by the API."""
        return str(self.store.get_setting("serpapi_api_key", "") or "")

    @property
    def brave_api_key(self) -> str:
        """The user's own Brave Search API key. Stored locally, never returned by the API."""
        return str(self.store.get_setting("brave_api_key", "") or "")

    @property
    def auto_web_search(self) -> bool:
        """Search the web by itself for clearly current, factual questions (only while web search is on)."""
        return bool(self.store.get_setting("auto_web_search", True))

    def search_usage(self) -> dict:
        """Searches sent to each provider this calendar month (resets on the 1st)."""
        month = dt.date.today().strftime("%Y-%m")
        u = self.store.get_setting("search_usage", {}) or {}
        return u if u.get("month") == month else {"month": month, "serpapi": 0, "brave": 0}

    def count_search(self, provider: str) -> None:
        with self._usage_lock:
            u = self.search_usage()
            u[provider] = int(u.get(provider, 0)) + 1
            self.store.set_setting("search_usage", u)

    @property
    def confirmed(self) -> bool:
        """True while a tool runs after the user confirmed it (used by routines)."""
        return bool(getattr(self._ctx, "confirmed", False))

    def _inside_approved(self, p: str | Path) -> Path:
        path = Path(p).expanduser().resolve()
        for root in self.approved_folders:
            try:
                path.relative_to(root.resolve())
                return path
            except ValueError:
                continue
        raise ToolError("path is outside the folders you approved in Settings")

    # -- tool implementations -----------------------------------------------------
    def _builtin(self) -> list[Tool]:
        return [
            Tool("get_time", "Current local date and time", {}, self._get_time, category="info"),
            Tool("calculate", "Evaluate an arithmetic expression",
                 {"expression": {"type": "string", "maxLength": 200}}, self._calc, category="info"),
            Tool("system_info", "CPU, memory, disk and battery status", {}, self._sysinfo, category="info"),
            Tool("create_note", "Save a local note", {"title": {"type": "string", "maxLength": 200},
                                                      "body": {"type": "string", "maxLength": 20000}},
                 self._note, category="productivity"),
            Tool("list_notes", "List saved notes", {}, lambda: self.store.list_notes(), category="productivity",
                 routable=False),
            Tool("set_reminder", "Create a local reminder after N minutes",
                 {"text": {"type": "string", "maxLength": 300},
                  "minutes": {"type": "number", "minimum": 1, "maximum": 527040}},
                 self._reminder, category="productivity"),
            Tool("list_reminders", "List the reminders, alarms and timers that have not gone off yet", {},
                 lambda: {"reminders": [{"id": r["id"], "text": r["text"], "kind": r.get("kind") or "reminder",
                                         "due_at": r["due_at"]} for r in self.store.list_reminders()]},
                 category="productivity", routable=False),
            # Opens without asking (the user's choice, 2026-12-29): only apps on the approved list,
            # and opening changes nothing. Closing an app and sending messages still ask.
            Tool("open_app", "Open an approved application",
                 {"app": {"type": "string", "maxLength": 40}}, self._open_app,
                 risk="safe", verifies=True, category="apps",
                 summarize=lambda a: f"open {a.get('app', '')}"),
            Tool("get_weather", "Live weather for a city (uses the internet: sends only the city name to "
                 "Open-Meteo; off unless enabled)",
                 {"city": {"type": "string", "maxLength": 80},
                  "day": {"type": "string", "enum": ["today", "tomorrow"]}},
                 self._weather, online=True, category="online"),
            Tool("search_files", "Search file names in approved folders",
                 {"query": {"type": "string", "maxLength": 200}}, self._search, category="files"),
            Tool("open_file", "Open a file in an approved folder with its default app",
                 {"path": {"type": "string", "maxLength": 1000}},
                 self._open_file, confirm=True, risk="sensitive", category="files", routable=False),
            Tool("move_file", "Move/rename a file within approved folders",
                 {"src": {"type": "string", "maxLength": 1000}, "dst": {"type": "string", "maxLength": 1000}},
                 self._move, confirm=True, risk="destructive", category="files", routable=False),
        ]

    def _get_time(self) -> dict:
        now = dt.datetime.now().astimezone()
        return {"iso": now.isoformat(timespec="seconds"), "time": now.strftime("%I:%M %p"),
                "date": now.strftime("%A, %d %B %Y")}

    def _calc(self, expression: str) -> dict:
        v = safe_eval(expression)
        return {"expression": expression, "result": round(v, 10) if isinstance(v, float) else v}

    def _sysinfo(self) -> dict:
        vm = psutil.virtual_memory()
        bat = psutil.sensors_battery()
        return {"os": f"{platform.system()} {platform.release()}", "cpu_percent": psutil.cpu_percent(0.2),
                "ram_used_percent": vm.percent, "ram_available_gb": round(vm.available / 1024**3, 2),
                "battery_percent": bat.percent if bat else None, "plugged_in": bat.power_plugged if bat else None}

    def _note(self, title: str, body: str = "") -> dict:
        return self.store.add_note(title.strip()[:200] or "Note", body.strip())

    def _reminder(self, text: str, minutes: float) -> dict:
        minutes = float(minutes)
        if not 0 < minutes <= 60 * 24 * 30:
            raise ToolError("reminder must be between 1 minute and 30 days away")
        r = self.store.add_reminder(text, time.time() + minutes * 60)
        r["due_local"] = dt.datetime.fromtimestamp(r["due_at"]).strftime("%I:%M %p, %d %b")
        return r

    def _weather(self, city: str = "", day: str = "today") -> dict:
        from . import weather

        if not self.weather_enabled:
            raise ToolError("Live weather uses the internet and is turned off. Turn it on in Tools & Permissions.",
                            "weather_off")
        city = (city or "").strip()[:80] or self.store.get_setting("weather_city", "")
        if not city:
            raise ToolError("Which city? For example: weather in Hyderabad.", "weather_no_city")
        try:
            w = weather.fetch(city, "tomorrow" if day == "tomorrow" else "today")
        except LookupError:
            raise ToolError(f"Could not find a place called '{city}'.", "weather_not_found") from None
        except Exception as e:  # noqa: BLE001 - network errors
            old = weather.from_saved(self.store.get_setting(weather.SAVED, {}), city, "tomorrow" if day == "tomorrow" else "today")
            if old is not None:
                return old  # says itself how old it is
            raise ToolError(f"Could not reach the weather service ({type(e).__name__}).", "weather_offline") from e
        self.store.set_setting(weather.SAVED, weather.keep(self.store.get_setting(weather.SAVED, {}), city, w))
        self.store.set_setting("weather_city", city)  # "weather" with no city next time uses this one
        return w

    def _open_app(self, app: str) -> dict:
        from ..actions import system

        app = app.lower().strip().replace(" ", "_")
        if app not in system.APPS:
            raise ToolError(f"'{app}' is not an application KOCHERLA can open", "app_missing")
        if app not in self.enabled_apps:
            raise ToolError(f"'{app}' is not in your approved applications", "app_disabled")
        return system.open_app(app)

    def _search(self, query: str) -> dict:
        q = query.lower().strip()
        if not q:
            raise ToolError("empty query")
        hits = []
        for root in self.approved_folders:
            for dirpath, _dirs, files in os.walk(root):
                for f in files:
                    if q in f.lower():
                        hits.append(str(Path(dirpath) / f))
                        if len(hits) >= 50:
                            return {"results": hits, "truncated": True}
        return {"results": hits, "truncated": False}

    def _open_file(self, path: str) -> dict:
        p = self._inside_approved(path)
        if not p.is_file():
            raise ToolError("file not found")
        os.startfile(str(p))  # type: ignore[attr-defined]  # noqa: S606 - Windows default handler
        return {"opened": str(p)}

    def _move(self, src: str, dst: str) -> dict:
        s, d = self._inside_approved(src), self._inside_approved(dst)
        if not s.exists():
            raise ToolError("source not found")
        if d.exists():
            raise ToolError("destination already exists; nothing was overwritten")
        d.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(s), str(d))
        return {"moved": str(s), "to": str(d)}

    # -- description ------------------------------------------------------------------
    def describe(self) -> list[dict]:
        return [{"name": t.name, "description": t.description, "params": t.params, "required": t.required,
                 "requires_confirmation": t.confirm or t.confirm_if is not None, "risk": t.risk,
                 "verifies": t.verifies, "online": t.online, "category": t.category} for t in self.tools.values()]

    def function_specs(self, routable_only: bool = False) -> list[dict]:
        """Tool schemas in the OpenAI / MCP function format."""
        return [function_spec(t.name, t.description, t.params, t.required)
                for t in self.tools.values() if t.routable or not routable_only]

    # -- execution -------------------------------------------------------------------
    def check(self, name: str, args: dict | None) -> tuple[Tool, dict]:
        """Validate a call without running it."""
        tool = self.tools.get(name)
        if tool is None:
            raise ToolError(f"unknown tool '{name}'", "unknown_tool")
        try:
            return tool, validate(args or {}, tool.params, tool.required)
        except SchemaError as e:
            raise ToolError(str(e), "bad_args") from None

    def needs_confirmation(self, tool: Tool, args: dict, origin: str = "") -> bool:
        return (tool.confirm or bool(tool.confirm_if and tool.confirm_if(args))
                or bool(self.security and self.security.must_ask(tool, origin)))

    def _refusal(self, tool: Tool, args: dict, origin: str, confirmed: bool = False) -> dict | None:
        """The answer for an action that the owner's security settings do not allow now, else None."""
        why = self.security.refusal(tool, args) if self.security else None
        if why is None:
            return None
        code, message = why
        self.store.audit(tool.name, args, "blocked", message, confirmed, origin)
        return {"status": "error", "tool": tool.name, "error": message, "code": code, "args": args}

    def cancel_pending(self) -> int:
        """Forget every action that waits for a yes (the emergency stop)."""
        n = 0
        while self.pending:
            try:
                _, pa = self.pending.popitem()
            except KeyError:
                break
            self.store.audit(pa.tool, pa.args, "cancelled", "emergency stop", False, pa.origin)
            n += 1
        return n

    def request(self, name: str, args: dict | None = None, origin: str = "api") -> dict:
        args = args or {}
        try:
            tool, args = self.check(name, args)
        except ToolError as e:
            self.store.audit(name, args if isinstance(args, dict) else {}, "rejected", str(e), False, origin)
            if e.code == "unknown_tool":
                raise
            return {"status": "error", "tool": name, "error": str(e), "code": e.code, "args": args}
        if refused := self._refusal(tool, args, origin):
            return refused
        if self.needs_confirmation(tool, args, origin):
            self._expire()
            summary = tool.summarize(args) if tool.summarize else f"{tool.description}: {args}"
            pa = PendingAction(uuid.uuid4().hex[:12], name, args, summary, origin)
            self.pending[pa.id] = pa
            self.store.audit(name, args, "pending_confirmation", pa.id, False, origin)
            return {"status": "needs_confirmation", "action_id": pa.id, "summary": pa.summary, "risk": tool.risk,
                    "tool": name, "args": args}
        return self._execute(tool, args, confirmed=False, origin=origin, offers=True)

    def _offer(self, by: Tool, e: OfferInstead, origin: str) -> dict:
        """Turn an OfferInstead into a pending confirmation of the offered tool."""
        try:
            tool, args = self.check(e.tool, e.offer_args)
        except ToolError as bad:
            self.store.audit(by.name, {}, "error", f"{e} (offer invalid: {bad})", False, origin)
            return {"status": "error", "tool": by.name, "error": str(e), "code": e.code, "args": {}}
        self._expire()
        summary = e.summary or (tool.summarize(args) if tool.summarize else f"{tool.description}: {args}")
        pa = PendingAction(uuid.uuid4().hex[:12], tool.name, args, summary, origin)
        self.pending[pa.id] = pa
        self.store.audit(by.name, {}, "offered", f"{e} → offered {tool.name} {args} ({pa.id})", False, origin)
        return {"status": "needs_confirmation", "action_id": pa.id, "summary": summary, "risk": tool.risk,
                "tool": tool.name, "args": args, "offered_by": by.name, "code": e.code, "reason": str(e)}

    def confirm(self, action_id: str, approve: bool = True) -> dict:
        self._expire()
        pa = self.pending.pop(action_id, None)
        if pa is None:
            raise ToolError("no such pending action (it may have expired)")
        if not approve:
            self.store.audit(pa.tool, pa.args, "declined", "user declined", False, pa.origin)
            return {"status": "declined", "tool": pa.tool}
        # asked again: automation may have been stopped, or the permission taken away, since the question
        if refused := self._refusal(self.tools[pa.tool], pa.args, pa.origin, confirmed=True):
            return refused
        return self._execute(self.tools[pa.tool], pa.args, confirmed=True, origin=pa.origin)

    def run_step(self, name: str, args: dict, origin: str, confirmed: bool) -> dict:
        """Run one step of an already-approved multi-step action (routine, multi-command).

        A step that needs confirmation runs only when the whole action was confirmed.
        """
        try:
            tool, args = self.check(name, args)
        except ToolError as e:
            self.store.audit(name, args, "rejected", str(e), confirmed, origin)
            return {"status": "error", "tool": name, "error": str(e), "code": e.code, "args": args}
        if refused := self._refusal(tool, args, origin, confirmed):
            return refused
        if self.needs_confirmation(tool, args) and not confirmed:
            self.store.audit(name, args, "rejected", "needs confirmation", False, origin)
            return {"status": "error", "tool": name, "error": "needs confirmation", "code": "needs_confirmation",
                    "args": args}
        return self._execute(tool, args, confirmed=confirmed, origin=origin)

    def _execute(self, tool: Tool, args: dict, confirmed: bool, origin: str, offers: bool = False) -> dict:
        from ..actions.system import ActionError

        prev = getattr(self._ctx, "confirmed", False)
        self._ctx.confirmed = confirmed
        try:
            result = tool.fn(**args)
        except OfferInstead as e:
            if offers:
                return self._offer(tool, e, origin)
            self.store.audit(tool.name, args, "error", str(e), confirmed, origin)
            return {"status": "error", "tool": tool.name, "error": str(e), "code": e.code, "args": args}
        except (ToolError, ActionError) as e:
            self.store.audit(tool.name, args, "error", str(e), confirmed, origin)
            return {"status": "error", "tool": tool.name, "error": str(e), "code": e.code, "args": args}
        except Exception as e:  # noqa: BLE001
            self.store.audit(tool.name, args, "error", f"{type(e).__name__}: {e}", confirmed, origin)
            return {"status": "error", "tool": tool.name, "error": f"{type(e).__name__}: {e}", "code": "",
                    "args": args}
        finally:
            self._ctx.confirmed = prev
        verified, note = True, ""
        if tool.verifies:
            verified = bool(isinstance(result, dict) and result.get("verified"))
            note = str(result.get("verification", "")) if isinstance(result, dict) else "no verification reported"
        status = "ok" if verified else "unverified"
        kept = tool.audit_result(result) if tool.audit_result else str(result)
        self.store.audit(tool.name, args, status, (f"[{note}] " if note else "") + kept, confirmed, origin)
        return {"status": status, "tool": tool.name, "result": result, "verified": verified,
                "verification": note, "args": args}

    def _expire(self) -> None:
        now = time.time()
        for k in [k for k, p in self.pending.items() if now - p.created > PENDING_TTL_S]:
            p = self.pending.pop(k)
            self.store.audit(p.tool, p.args, "expired", "confirmation timed out", False, p.origin)


# Kept for compatibility: application names KOCHERLA knows (see backend/actions/system.py).
def _known_apps() -> dict[str, list[str]]:
    from ..actions.system import APPS

    return {k: list(v.candidates) for k, v in APPS.items()}


WINDOWS_APPS = _known_apps()

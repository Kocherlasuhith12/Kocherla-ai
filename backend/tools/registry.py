"""Permission-controlled local tools.

Rules
-----
* No arbitrary shell execution. Applications are launched only from an
  allowlist of fixed executables, with no user-supplied arguments.
* File tools work only inside folders the user approved in Settings.
* Tools marked ``confirm=True`` never run directly: ``request`` returns a
  pending action that must be approved with ``confirm(action_id)`` within
  2 minutes, from the KOCHERLA UI or by voice ("yes" / "avunu" / "haan").
* Every request, confirmation, refusal and result is written to the audit log.
"""
from __future__ import annotations

import ast
import datetime as dt
import operator
import os
import platform
import shutil
import subprocess
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import psutil

from ..memory.store import Store

PENDING_TTL_S = 120

# Fixed executables only. Users can enable/disable entries; they cannot add
# arbitrary commands through the API.
WINDOWS_APPS = {
    "notepad": ["notepad.exe"],
    "calculator": ["calc.exe"],
    "paint": ["mspaint.exe"],
    "explorer": ["explorer.exe"],
    "settings": ["explorer.exe", "ms-settings:"],
    "task_manager": ["taskmgr.exe"],
}


class ToolError(RuntimeError):
    def __init__(self, message: str, code: str = "") -> None:
        super().__init__(message)
        self.code = code  # machine-readable reason, e.g. "weather_off", for localised replies


@dataclass
class Tool:
    name: str
    description: str
    params: dict[str, str]
    fn: Callable[..., Any]
    confirm: bool = False
    risk: str = "safe"  # safe | sensitive | destructive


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
        for t in self._builtin():
            self.tools[t.name] = t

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
            Tool("get_time", "Current local date and time", {}, self._get_time),
            Tool("calculate", "Evaluate an arithmetic expression", {"expression": "str"}, self._calc),
            Tool("system_info", "CPU, memory, disk and battery status", {}, self._sysinfo),
            Tool("create_note", "Save a local note", {"title": "str", "body": "str"}, self._note),
            Tool("list_notes", "List saved notes", {}, lambda: self.store.list_notes()),
            Tool("set_reminder", "Create a local reminder after N minutes", {"text": "str", "minutes": "float"},
                 self._reminder),
            Tool("open_app", "Open an approved application", {"app": "str"}, self._open_app,
                 confirm=True, risk="sensitive"),
            Tool("get_weather", "Live weather for a city (uses the internet: sends only the city name to "
                 "Open-Meteo; off unless enabled)", {"city": "str", "day": "str"}, self._weather),
            Tool("search_files", "Search file names in approved folders", {"query": "str"}, self._search),
            Tool("open_file", "Open a file in an approved folder with its default app", {"path": "str"},
                 self._open_file, confirm=True, risk="sensitive"),
            Tool("move_file", "Move/rename a file within approved folders", {"src": "str", "dst": "str"},
                 self._move, confirm=True, risk="destructive"),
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
            raise ToolError(f"Could not reach the weather service ({type(e).__name__}).", "weather_offline") from e
        self.store.set_setting("weather_city", city)  # "weather" with no city next time uses this one
        return w

    def _open_app(self, app: str) -> dict:
        app = app.lower().strip().replace(" ", "_")
        if app not in WINDOWS_APPS or app not in self.enabled_apps:
            raise ToolError(f"'{app}' is not in your approved applications")
        if platform.system() != "Windows":
            raise ToolError("application launching is only implemented for Windows")
        subprocess.Popen(WINDOWS_APPS[app], close_fds=True)  # noqa: S603 - fixed allowlist, no shell
        return {"opened": app}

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

    # -- execution -------------------------------------------------------------------
    def describe(self) -> list[dict]:
        return [{"name": t.name, "description": t.description, "params": t.params,
                 "requires_confirmation": t.confirm, "risk": t.risk} for t in self.tools.values()]

    def request(self, name: str, args: dict | None = None, origin: str = "api") -> dict:
        args = args or {}
        tool = self.tools.get(name)
        if tool is None:
            self.store.audit(name, args, "rejected", "unknown tool", False, origin)
            raise ToolError(f"unknown tool '{name}'")
        unknown = set(args) - set(tool.params)
        if unknown:
            raise ToolError(f"unexpected arguments: {sorted(unknown)}")
        if tool.confirm:
            self._expire()
            pa = PendingAction(uuid.uuid4().hex[:12], name, args, f"{tool.description}: {args}", origin)
            self.pending[pa.id] = pa
            self.store.audit(name, args, "pending_confirmation", pa.id, False, origin)
            return {"status": "needs_confirmation", "action_id": pa.id, "summary": pa.summary, "risk": tool.risk}
        return self._execute(tool, args, confirmed=False, origin=origin)

    def confirm(self, action_id: str, approve: bool = True) -> dict:
        self._expire()
        pa = self.pending.pop(action_id, None)
        if pa is None:
            raise ToolError("no such pending action (it may have expired)")
        if not approve:
            self.store.audit(pa.tool, pa.args, "declined", "user declined", False, pa.origin)
            return {"status": "declined", "tool": pa.tool}
        return self._execute(self.tools[pa.tool], pa.args, confirmed=True, origin=pa.origin)

    def _execute(self, tool: Tool, args: dict, confirmed: bool, origin: str) -> dict:
        try:
            result = tool.fn(**args)
        except ToolError as e:
            self.store.audit(tool.name, args, "error", str(e), confirmed, origin)
            return {"status": "error", "tool": tool.name, "error": str(e), "code": e.code}
        except Exception as e:  # noqa: BLE001
            self.store.audit(tool.name, args, "error", f"{type(e).__name__}: {e}", confirmed, origin)
            return {"status": "error", "tool": tool.name, "error": f"{type(e).__name__}: {e}"}
        self.store.audit(tool.name, args, "ok", str(result), confirmed, origin)
        return {"status": "ok", "tool": tool.name, "result": result}

    def _expire(self) -> None:
        now = time.time()
        for k in [k for k, p in self.pending.items() if now - p.created > PENDING_TTL_S]:
            p = self.pending.pop(k)
            self.store.audit(p.tool, p.args, "expired", "confirmation timed out", False, p.origin)

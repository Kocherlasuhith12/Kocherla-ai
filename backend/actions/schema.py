"""Tool parameter schemas: a small JSON-Schema subset, validated before any action runs.

Supported keywords: type (string | integer | number | boolean | array), enum, minimum, maximum,
minLength, maxLength, items and maxItems (arrays). Requiredness comes from the tool function's signature (no default = required).
Schemas are exported in the OpenAI / MCP function format by ``function_spec``.
"""
from __future__ import annotations

import inspect
from typing import Any, Callable

LEGACY = {"str": {"type": "string", "maxLength": 2000}, "float": {"type": "number"},
          "int": {"type": "integer"}, "bool": {"type": "boolean"}}


class SchemaError(ValueError):
    pass


def normalise(params: dict[str, Any]) -> dict[str, dict]:
    """Accept the older {"name": "str"} form as well as full schemas."""
    return {k: (dict(LEGACY[v]) if isinstance(v, str) else dict(v)) for k, v in params.items()}


def required_params(fn: Callable) -> list[str]:
    sig = inspect.signature(fn)
    return [n for n, p in sig.parameters.items()
            if p.default is inspect.Parameter.empty and p.kind in (p.POSITIONAL_OR_KEYWORD, p.KEYWORD_ONLY)]


def _coerce(name: str, value: Any, spec: dict) -> Any:
    t = spec.get("type", "string")
    if t == "string":
        if not isinstance(value, str):
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                value = str(value)
            else:
                raise SchemaError(f"'{name}' must be text")
        value = value.strip()
        if len(value) > spec.get("maxLength", 2000):
            raise SchemaError(f"'{name}' is too long (max {spec.get('maxLength', 2000)} characters)")
        if len(value) < spec.get("minLength", 0):
            raise SchemaError(f"'{name}' must not be empty")
    elif t == "array":
        if not isinstance(value, list):
            raise SchemaError(f"'{name}' must be a list")
        if len(value) > spec.get("maxItems", 1000):
            raise SchemaError(f"'{name}' has too many items (max {spec.get('maxItems', 1000)})")
        value = [_coerce(f"{name}[{i}]", v, spec.get("items", {"type": "string"})) for i, v in enumerate(value)]
    elif t in ("integer", "number"):
        if isinstance(value, bool):
            raise SchemaError(f"'{name}' must be a number")
        if isinstance(value, str):
            try:
                value = float(value.strip())
            except ValueError:
                raise SchemaError(f"'{name}' must be a number") from None
        if not isinstance(value, (int, float)):
            raise SchemaError(f"'{name}' must be a number")
        if t == "integer":
            if float(value) != int(value):
                raise SchemaError(f"'{name}' must be a whole number")
            value = int(value)
        if "minimum" in spec and value < spec["minimum"]:
            raise SchemaError(f"'{name}' must be at least {spec['minimum']}")
        if "maximum" in spec and value > spec["maximum"]:
            raise SchemaError(f"'{name}' must be at most {spec['maximum']}")
    elif t == "boolean":
        if isinstance(value, str) and value.lower() in ("true", "false"):
            value = value.lower() == "true"
        if not isinstance(value, bool):
            raise SchemaError(f"'{name}' must be true or false")
    if "enum" in spec and value not in spec["enum"]:
        raise SchemaError(f"'{name}' must be one of {spec['enum']}")
    return value


def validate(args: dict, params: dict[str, dict], required: list[str]) -> dict:
    """Return cleaned arguments, or raise SchemaError."""
    if not isinstance(args, dict):
        raise SchemaError("arguments must be an object")
    unknown = set(args) - set(params)
    if unknown:
        raise SchemaError(f"unexpected arguments: {sorted(unknown)}")
    out = {k: _coerce(k, v, params[k]) for k, v in args.items() if v is not None}
    missing = [k for k in required if k not in out]
    if missing:
        raise SchemaError(f"missing arguments: {missing}")
    return out


def function_spec(name: str, description: str, params: dict[str, dict], required: list[str]) -> dict:
    """OpenAI / MCP style function description."""
    return {"name": name, "description": description,
            "parameters": {"type": "object", "properties": params, "required": required,
                           "additionalProperties": False}}

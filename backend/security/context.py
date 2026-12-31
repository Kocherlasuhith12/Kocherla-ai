"""Which device a request comes from.

The guard of the home-network listener (backend/lan/guard.py) sets ``current_device`` for every request
and connection of a paired device. Tasks and worker threads started from there inherit it, so the action
engine, the audit log and the voice session all know who is asking without passing it around. ``None``
is this computer itself.
"""
from __future__ import annotations

from contextvars import ContextVar

current_device: ContextVar[dict | None] = ContextVar("kocherla_device", default=None)


def device_may(permission: str) -> bool:
    """Whether the device that is asking has this permission. This computer has all of them. A device keeps
    the ones it had when it connected: changing them on the PC closes its connections (SecurityCenter)."""
    dev = current_device.get()
    return dev is None or bool((dev.get("permissions") or {}).get(permission, True))


def device_name() -> str:
    dev = current_device.get()
    return str(dev.get("name") or "paired device") if dev else ""

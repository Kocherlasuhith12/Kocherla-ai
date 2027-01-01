"""Real, measured system and pipeline metrics. Nothing here is simulated:
values that cannot be measured are reported as ``None`` with a reason."""
from __future__ import annotations

import os
import time
from collections import deque

import psutil

_PROC = psutil.Process(os.getpid())


def _proc_rss(names: tuple[str, ...]) -> int | None:
    total, found = 0, False
    for p in psutil.process_iter(["name", "memory_info"]):
        try:
            if p.info["name"] and p.info["name"].lower().startswith(names):
                total += p.info["memory_info"].rss
                found = True
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return total if found else None


class Monitor:
    def __init__(self, maxlen: int = 300) -> None:
        self.turns: deque[dict] = deque(maxlen=maxlen)
        self.errors: deque[dict] = deque(maxlen=100)
        psutil.cpu_percent(None)  # prime the counter

    def record_turn(self, metrics: dict) -> None:
        self.turns.append({"ts": time.time(), **metrics})

    def record_error(self, where: str, message: str) -> None:
        self.errors.append({"ts": time.time(), "where": where, "message": message[:500]})

    @staticmethod
    def battery() -> tuple[float, bool] | None:
        """(percent, plugged in), or None for a computer without a battery."""
        bat = psutil.sensors_battery()
        return (bat.percent, bool(bat.power_plugged)) if bat else None

    def snapshot(self) -> dict:
        vm = psutil.virtual_memory()
        percent, plugged = self.battery() or (None, None)
        ollama_rss = _proc_rss(("ollama", "llama"))
        return {
            "ts": time.time(),
            "cpu_percent": psutil.cpu_percent(None),
            "cpu_per_core": psutil.cpu_percent(None, percpu=True),
            "cpu_count_logical": psutil.cpu_count(),
            "ram_total_gb": round(vm.total / 1024**3, 2),
            "ram_used_percent": vm.percent,
            "ram_available_gb": round(vm.available / 1024**3, 2),
            "kocherla_rss_mb": round(_PROC.memory_info().rss / 1024**2, 1),
            "inference_engine_rss_mb": round(ollama_rss / 1024**2, 1) if ollama_rss else None,
            "battery_percent": percent,
            "plugged_in": plugged,
            "gpu": {"available": False, "reason": "Intel Iris Xe utilisation is not exposed via psutil"},
        }

    def summary(self) -> dict:
        def stats(key: str) -> dict | None:
            vals = sorted(t[key] for t in self.turns if isinstance(t.get(key), (int, float)))
            if not vals:
                return None
            return {"n": len(vals), "median": vals[len(vals) // 2], "p90": vals[int(len(vals) * 0.9) - 1 if len(vals) > 1 else 0],
                    "min": vals[0], "max": vals[-1]}

        keys = ["stt_s", "stt_rtf", "llm_ttft_s", "tokens_per_s", "first_audio_s", "tts_rtf", "turn_s"]
        return {"turns": len(self.turns), **{k: stats(k) for k in keys}, "recent": list(self.turns)[-20:],
                "errors": list(self.errors)[-20:]}

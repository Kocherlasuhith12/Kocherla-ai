"""Entry point of the frozen backend (kocherla-backend.exe), built by packaging/kocherla-backend.spec.

Runs the same FastAPI app as ``python -m backend``: localhost only, no reload.
``--self-check`` imports every speech and device library the app loads on demand, so a build
that is missing one fails at build time instead of during the first voice turn.
"""
from __future__ import annotations

import multiprocessing
import os
import sys

SELF_CHECK_MODULES = (
    "faster_whisper", "ctranslate2", "onnxruntime", "av", "piper", "piper_tts", "sounddevice",
    "pycaw.pycaw", "comtypes", "psutil", "numpy",
    "backend.main", "backend.speech.stt.whisper_stt",
)


def self_check() -> int:
    import importlib

    failed = []
    for name in SELF_CHECK_MODULES:
        try:
            importlib.import_module(name)
        except Exception as e:  # noqa: BLE001
            failed.append(f"{name}: {type(e).__name__}: {e}")
    from backend.main import UI_DIST

    if not (UI_DIST / "index.html").exists():
        failed.append(f"interface missing at {UI_DIST}")
    import faster_whisper

    vad = os.path.join(os.path.dirname(faster_whisper.__file__), "assets", "silero_vad_v6.onnx")
    if not os.path.exists(vad):
        failed.append(f"VAD model missing at {vad}")
    try:  # Piper reads espeak-ng's pronunciation data from its own package folder
        from piper_tts.phonemize_espeak import ESPEAK_DATA_DIR

        if not (ESPEAK_DATA_DIR / "phontab").exists():
            failed.append(f"espeak-ng data missing at {ESPEAK_DATA_DIR}")
    except Exception as e:  # noqa: BLE001
        failed.append(f"piper_tts: {type(e).__name__}: {e}")
    for line in failed:
        print("FAIL", line)
    print("self-check:", "ok" if not failed else f"{len(failed)} problem(s)")
    return 1 if failed else 0


def main() -> int:
    multiprocessing.freeze_support()
    if "--self-check" in sys.argv:
        return self_check()
    import uvicorn

    from backend.config import get_settings
    from backend.main import app

    s = get_settings()
    if s.host not in ("127.0.0.1", "localhost", "::1"):
        print(f"WARNING: binding to {s.host} exposes KOCHERLA AI to your network.")
    uvicorn.run(app, host=s.host, port=s.port, log_level="info", ws_max_size=2**20)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

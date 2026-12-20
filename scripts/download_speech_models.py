"""Explicitly download and verify offline speech models.

Usage:  python scripts/download_speech_models.py whisper-small te_IN-padmavathi-medium ...
        python scripts/download_speech_models.py --list
Requires internet only while downloading. Files go to <data_dir>/models.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.config import get_settings  # noqa: E402
from backend.speech.catalog import CATALOG, DownloadManager, catalog_status  # noqa: E402


def main(argv: list[str]) -> int:
    s = get_settings()
    if not argv or argv[0] == "--list":
        for m in catalog_status(s.models_dir):
            print(f"{m['id']:28} {m['kind']:4} {m['size_mb']:>5} MB  installed={m['installed']!s:5}  {m['license']}")
        return 0
    unknown = [a for a in argv if a not in CATALOG]
    if unknown:
        print("unknown:", unknown)
        return 2
    dm = DownloadManager(s.models_dir)
    for mid in argv:
        dm.start(mid)
    while any(j.status in ("queued", "downloading", "verifying") for j in dm.jobs.values()):
        line = "  ".join(f"{k}:{j.status}:{j.bytes_done / max(j.bytes_total, 1):.0%}" for k, j in dm.jobs.items())
        print(line, flush=True)
        time.sleep(5)
    ok = True
    for k, j in dm.jobs.items():
        print(f"{k}: {j.status} {j.error or ''}")
        ok &= j.status == "done"
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

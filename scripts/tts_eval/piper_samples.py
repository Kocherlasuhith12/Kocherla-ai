"""Synthesize the Telugu evaluation sentences with the current Piper voice (baseline).

Run with the KOCHERLA environment:  .venv\\Scripts\\python.exe scripts/tts_eval/piper_samples.py
Same output layout as synthesize.py.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from backend.config import get_settings  # noqa: E402
from backend.speech.tts.piper_tts import PiperTTS, pcm16_to_wav  # noqa: E402

BASE = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "KocherlaAI" / "tts-eval"


def sentences() -> list[tuple[str, str]]:  # same list and ids as synthesize.py
    data = json.loads((ROOT / "benchmarks/datasets/telugu_tts_sentences.json").read_text(encoding="utf-8"))
    return [(f"te_{i:02d}", s) for i, s in enumerate(data["sentences"], 1)]


def main() -> int:
    s = get_settings()
    tts = PiperTTS(s.models_dir, {"en": s.tts_voice_en, "te": s.tts_voice_te, "hi": s.tts_voice_hi})
    voice_id = s.tts_voice_te
    out = BASE / "samples" / f"runtime-{voice_id}"
    out.mkdir(parents=True, exist_ok=True)
    items = sentences()
    tts.synthesize_sync(items[0][1], lang="te", voice_id=voice_id)  # warm-up
    rows, tsv = [], []
    for sid, text in items:
        t = time.perf_counter()
        sp = tts.synthesize_sync(text, lang="te", voice_id=voice_id)
        syn = time.perf_counter() - t
        (out / f"{sid}.wav").write_bytes(pcm16_to_wav(sp.pcm16, sp.sample_rate))
        rows.append({"id": sid, "synth_s": round(syn, 3), "audio_s": round(sp.audio_s, 3),
                     "rtf": round(syn / sp.audio_s, 3)})
        tsv.append(f"{sid}.wav\tte\t{text}")
    (out / "transcripts.tsv").write_text("\n".join(tsv) + "\n", encoding="utf-8")
    summary = {"voice": f"runtime-{voice_id}", "rtf_median": float(np.median([r["rtf"] for r in rows])), "rows": rows}
    (out / "timing.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "rows"}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

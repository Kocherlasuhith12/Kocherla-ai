"""Synthesize the Telugu evaluation sentences with each candidate TTS voice.

Run with the separate TTS evaluation environment (torch + coqui-tts + transformers), which
is NOT a KOCHERLA runtime dependency:

  %LOCALAPPDATA%\\KocherlaAI\\tts-eval\\.venv\\Scripts\\python.exe scripts/tts_eval/synthesize.py

For each voice it writes <out>/<voice>/<id>.wav, a transcripts.tsv (so that
scripts/eval_speech.py --mode recordings can measure intelligibility with the KOCHERLA
STT), and timing.json (synthesis seconds, audio seconds, real-time factor, load time).
Piper (the current voice) is synthesised separately by scripts/tts_eval/piper_samples.py
because it lives in the KOCHERLA environment.
"""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[2]
BASE = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "KocherlaAI" / "tts-eval"


def sentences() -> list[tuple[str, str]]:
    data = json.loads((ROOT / "benchmarks/datasets/telugu_tts_sentences.json").read_text(encoding="utf-8"))
    return [(f"te_{i:02d}", s) for i, s in enumerate(data["sentences"], 1)]


class MMS:
    name = "mms-tts-tel"

    def __init__(self, d: Path) -> None:
        import torch
        from transformers import AutoTokenizer, VitsModel
        self.torch = torch
        self.model = VitsModel.from_pretrained(d).eval()
        self.tok = AutoTokenizer.from_pretrained(d)
        self.sr = self.model.config.sampling_rate

    def __call__(self, text: str) -> np.ndarray:
        self.torch.manual_seed(0)  # the card notes the output is non-deterministic
        inputs = self.tok(text, return_tensors="pt")
        with self.torch.no_grad():
            return self.model(**inputs).waveform[0].numpy()


class Coqui:
    def __init__(self, d: Path, name: str) -> None:
        from TTS.api import TTS
        self.name = name
        self.tts = TTS(model_path=str(d / "best_model.pth"), config_path=str(d / "config.json"), progress_bar=False)
        self.sr = self.tts.synthesizer.output_sample_rate

    def __call__(self, text: str) -> np.ndarray:
        return np.asarray(self.tts.tts(text), dtype=np.float32)


def main() -> int:
    import torch
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default=str(BASE / "models"))
    ap.add_argument("--out", default=str(BASE / "samples"))
    ap.add_argument("--only", default="")
    ap.add_argument("--threads", type=int, default=8)
    a = ap.parse_args()
    torch.set_num_threads(a.threads)
    m = Path(a.models)
    makers = {
        "mms-tts-tel": lambda: MMS(m / "facebook__mms-tts-tel"),
        "syspin-te-female": lambda: Coqui(m / "SYSPIN__vits_Telugu_Female", "syspin-te-female"),
        "syspin-te-male": lambda: Coqui(m / "SYSPIN__vits_Telugu_Male", "syspin-te-male"),
    }
    items = sentences()
    for name, make in makers.items():
        if a.only and a.only not in name:
            continue
        t0 = time.perf_counter()
        try:
            voice = make()
        except Exception as e:  # noqa: BLE001 - report and continue with the other voices
            print(f"[{name}] could not load: {type(e).__name__}: {e}")
            continue
        load_s = time.perf_counter() - t0
        out = Path(a.out) / name
        out.mkdir(parents=True, exist_ok=True)
        rows, tsv = [], []
        voice(items[0][1])  # warm-up, not timed
        for sid, text in items:
            t = time.perf_counter()
            wav = voice(text)
            syn = time.perf_counter() - t
            dur = len(wav) / voice.sr
            sf.write(out / f"{sid}.wav", wav, voice.sr)
            rows.append({"id": sid, "synth_s": round(syn, 3), "audio_s": round(dur, 3), "rtf": round(syn / dur, 3)})
            tsv.append(f"{sid}.wav\tte\t{text}")
            print(f"[{name}] {sid} rtf={syn / dur:.3f} {dur:.1f}s", flush=True)
        (out / "transcripts.tsv").write_text("\n".join(tsv) + "\n", encoding="utf-8")
        summary = {"voice": name, "sample_rate": voice.sr, "load_s": round(load_s, 2), "threads": a.threads,
                   "rtf_median": float(np.median([r["rtf"] for r in rows])), "rows": rows}
        (out / "timing.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print(f"[{name}] load {load_s:.1f}s, median RTF {summary['rtf_median']:.3f}, sr {voice.sr}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

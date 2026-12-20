"""Export a Coqui VITS checkpoint (e.g. SYSPIN/vits_Telugu_Female) to ONNX for KOCHERLA.

Runs in the TTS evaluation environment (torch + coqui-tts); KOCHERLA itself then needs only
onnxruntime. Writes to <data>/models/vits/<name>/:

  model.onnx       inputs: input [1,T] int64, input_lengths [1] int64, scales [3] float32
  tokenizer.json   character vocabulary, blank/bos/eos ids, cleaner, default scales, sample rate,
                   and test vectors (Coqui's own token ids for reference sentences) so the
                   runtime tokenizer can be verified to match exactly
  SOURCE.json      repo, revision, licence, sha256 of the source checkpoint and of model.onnx
  .verified

  python scripts/tts_eval/export_vits_onnx.py --src DIR --name syspin-te-female \
      --repo SYSPIN/vits_Telugu_Female --revision <sha> --license mit
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
EXTRA_TESTS = [
    "రేపు 9:30 కి meeting - సరేనా?",       # digits, Latin letters, colon and dash
    "కంప్యూటర్‌కు (ZWNJ) \"quotes\"; ఆపై…",  # zero-width non-joiner, brackets, quotes, ellipsis
    "  ఏం   లేదు!\nచెప్పు.  ",                # whitespace and newline
    "ABC abc 123 ₹500",                      # upper case and symbols
]


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main() -> int:
    import torch
    from TTS.api import TTS

    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--revision", required=True)
    ap.add_argument("--license", required=True)
    ap.add_argument("--language", default="te")
    ap.add_argument("--out", default=str(Path(os.environ.get("LOCALAPPDATA", Path.home())) /
                                         "KocherlaAI" / "data" / "models" / "vits"))
    a = ap.parse_args()
    src = Path(a.src)
    out = Path(a.out) / a.name
    tmp = Path(a.out) / (a.name + ".partial")
    tmp.mkdir(parents=True, exist_ok=True)

    tts = TTS(model_path=str(src / "best_model.pth"), config_path=str(src / "config.json"), progress_bar=False)
    model = tts.synthesizer.tts_model
    tok = model.tokenizer
    chars = tok.characters
    sr = tts.synthesizer.output_sample_rate
    scales = [float(model.inference_noise_scale), float(model.length_scale), float(model.inference_noise_scale_dp)]

    sentences = json.loads((ROOT / "benchmarks/datasets/telugu_tts_sentences.json").read_text(encoding="utf-8"))["sentences"]
    tests = [{"text": t, "ids": tok.text_to_ids(t)} for t in sentences + EXTRA_TESTS]

    # Reference audio with noise disabled, to check the ONNX graph against PyTorch.
    ref_text = sentences[8]
    ids = torch.LongTensor([tok.text_to_ids(ref_text)])
    model.inference_noise_scale, model.inference_noise_scale_dp = 0.0, 0.0
    with torch.no_grad():
        ref = model.inference(ids, aux_input={"x_lengths": torch.LongTensor([ids.shape[1]])})["model_outputs"]
    ref = ref.squeeze().numpy()
    model.inference_noise_scale, model.inference_noise_scale_dp = scales[0], scales[2]

    t0 = time.time()
    model.export_onnx(output_path=str(tmp / "model.onnx"), verbose=False)
    print(f"exported in {time.time() - t0:.1f}s: {(tmp / 'model.onnx').stat().st_size / 1e6:.1f} MB")

    import onnxruntime as ort
    sess = ort.InferenceSession(str(tmp / "model.onnx"), providers=["CPUExecutionProvider"])
    got = sess.run(None, {"input": ids.numpy(), "input_lengths": np.array([ids.shape[1]], dtype=np.int64),
                          "scales": np.array([0.0, scales[1], 0.0], dtype=np.float32)})[0].squeeze()
    n = min(len(ref), len(got))
    max_diff = float(np.max(np.abs(ref[:n] - got[:n])))
    print(f"ONNX vs PyTorch (noise off): {len(ref)} vs {len(got)} samples, max |diff| = {max_diff:.2e}")
    if len(ref) != len(got) or max_diff > 1e-3:
        print("ONNX output differs from PyTorch; not installing.")
        return 1

    vocab = [chars.id_to_char(i) for i in range(chars.num_chars)]
    (tmp / "tokenizer.json").write_text(json.dumps({
        "format": "coqui-vits-characters-v1",
        "vocab": vocab, "blank_id": chars.blank_id if tok.add_blank else None,
        "bos_id": chars.bos_id if tok.use_eos_bos else None, "eos_id": chars.eos_id if tok.use_eos_bos else None,
        "add_blank": bool(tok.add_blank), "use_eos_bos": bool(tok.use_eos_bos),
        "cleaner": "multilingual_cleaners", "language": a.language, "sample_rate": sr,
        "scales": {"noise": scales[0], "length": scales[1], "noise_dp": scales[2]},
        "tests": tests,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    (tmp / "SOURCE.json").write_text(json.dumps({
        "repo": a.repo, "revision": a.revision, "license": a.license,
        "source_checkpoint_sha256": sha256(src / "best_model.pth"),
        "model_onnx_sha256": sha256(tmp / "model.onnx"),
        "exported_with": {"coqui_tts": __import__("TTS").__version__, "torch": torch.__version__},
        "date": time.strftime("%Y-%m-%d"),
    }, indent=2), encoding="utf-8")
    (tmp / ".verified").write_text("onnx-vs-pytorch max_abs_diff=%.2e\n" % max_diff, encoding="utf-8")
    if out.exists():
        import shutil
        shutil.rmtree(out)
    tmp.rename(out)
    print("installed", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

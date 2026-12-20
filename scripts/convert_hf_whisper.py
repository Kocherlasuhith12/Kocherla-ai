"""Convert a Hugging Face (transformers) Whisper fine-tune to CTranslate2 INT8
for faster-whisper, e.g. the Telugu model vasista22/whisper-telugu-small.

Needs torch + transformers + ctranslate2. These are heavy, so run this with the
Open WebUI venv (which already has them) instead of adding them to KOCHERLA:

  %LOCALAPPDATA%\\KocherlaAI\\openwebui\\.venv\\Scripts\\python.exe scripts/convert_hf_whisper.py \\
      vasista22/whisper-telugu-small whisper-te-small

Output: <data_dir>/models/whisper/<name>/ (model.bin, config.json, tokenizer.json,
preprocessor_config.json, .verified, SOURCE.txt with repo, revision and licence).
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import time
from pathlib import Path

os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")


def main(repo: str, name: str) -> int:
    import ctranslate2
    from huggingface_hub import HfApi, snapshot_download
    from transformers import WhisperTokenizerFast

    base = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "KocherlaAI" / "data" / "models" / "whisper"
    out = base / name
    tmp = base / (name + ".partial")
    shutil.rmtree(tmp, ignore_errors=True)
    info = HfApi().model_info(repo)
    lic = (info.card_data or {}).get("license") if info.card_data else None
    print(f"repo={repo} revision={info.sha} license={lic}")
    src = Path(snapshot_download(repo, revision=info.sha,
                                 allow_patterns=["*.json", "*.txt", "pytorch_model.bin", "*.safetensors"]))
    t0 = time.time()
    ctranslate2.converters.TransformersConverter(str(src)).convert(str(tmp), quantization="int8", force=True)
    print(f"converted in {time.time() - t0:.0f}s")
    # faster-whisper needs tokenizer.json; build it from vocab/merges offline.
    WhisperTokenizerFast.from_pretrained(str(src)).save_pretrained(str(tmp / "_tok"))
    shutil.copy(tmp / "_tok" / "tokenizer.json", tmp / "tokenizer.json")
    shutil.rmtree(tmp / "_tok")
    if (src / "preprocessor_config.json").exists():
        shutil.copy(src / "preprocessor_config.json", tmp / "preprocessor_config.json")
    digest = hashlib.sha256((tmp / "model.bin").read_bytes()).hexdigest()
    (tmp / "SOURCE.txt").write_text(json.dumps({"repo": repo, "revision": info.sha, "license": lic,
                                                "converted": time.strftime("%Y-%m-%d"), "quantization": "int8",
                                                "model_bin_sha256": digest}, indent=2), encoding="utf-8")
    (tmp / ".verified").write_text(time.strftime("%Y-%m-%dT%H:%M:%S"), encoding="utf-8")
    shutil.rmtree(out, ignore_errors=True)
    tmp.rename(out)
    print("wrote", out, f"({(out / 'model.bin').stat().st_size / 1e6:.0f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1], sys.argv[2]))

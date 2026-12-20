"""Download Telugu TTS candidates for evaluation (explicit, one-time).

Only non-gated repositories, pinned to the revision current at download time, and only
the files needed for inference. Each download is recorded in SOURCE.json (repo, revision,
licence, sha256 of each file) next to the files.

  python scripts/tts_eval/download_telugu_voices.py [--dest DIR]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")

CANDIDATES = {
    # repo: (files, licence as stated on the model card, checked 2026-12-20)
    "facebook/mms-tts-tel": (["config.json", "vocab.json", "tokenizer_config.json", "special_tokens_map.json",
                              "model.safetensors"], "cc-by-nc-4.0"),
    "SYSPIN/vits_Telugu_Female": (["config.json", "best_model.pth"], "mit"),
    "SYSPIN/vits_Telugu_Male": (["config.json", "best_model.pth"], "mit"),
}


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main() -> int:
    from huggingface_hub import HfApi, hf_hub_download

    ap = argparse.ArgumentParser()
    ap.add_argument("--dest", default=str(Path(os.environ.get("LOCALAPPDATA", Path.home())) /
                                          "KocherlaAI" / "tts-eval" / "models"))
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    api = HfApi()
    for repo, (files, lic) in CANDIDATES.items():
        if a.only and a.only not in repo:
            continue
        out = Path(a.dest) / repo.replace("/", "__")
        if (out / "SOURCE.json").exists():
            print("already present:", out)
            continue
        info = api.model_info(repo)
        print(f"{repo} @ {info.sha[:10]}  licence={lic}", flush=True)
        out.mkdir(parents=True, exist_ok=True)
        rec = {"repo": repo, "revision": info.sha, "license": lic, "files": {}}
        for f in files:
            p = Path(hf_hub_download(repo, f, revision=info.sha, local_dir=out))
            rec["files"][f] = {"bytes": p.stat().st_size, "sha256": sha256(p)}
            print(f"  {f}: {p.stat().st_size / 1e6:.1f} MB", flush=True)
        (out / "SOURCE.json").write_text(json.dumps(rec, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Install and run llama.cpp's llama-server for KOCHERLA's "llamacpp" engine (optional).

  python scripts/llama_server.py install --build b13762 --variant vulkan   # or cpu
  python scripts/llama_server.py run --model ollama:gemma3:4b --variant vulkan

install: downloads the official Windows release zip from github.com/ggml-org/llama.cpp, checks it
against the SHA-256 digest GitHub publishes for that file, and unpacks it to
<data_dir>/engines/llama.cpp/<build>-<variant>. Nothing else is downloaded.

run: starts llama-server on 127.0.0.1:8080 (KOCHERLA's llamacpp_url) with a GGUF file.
The backend can also start it itself: KOCHERLA_LLAMACPP_MANAGED=true (see
backend/inference/llamacpp_server.py). ``--model ollama:NAME:TAG`` reuses the GGUF that Ollama already stored, so no second copy of
the model is downloaded. Only loopback addresses are accepted. The "vulkan" build runs on the
Intel iGPU; "cpu" runs on the processor.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.config import get_settings  # noqa: E402
from backend.inference.llamacpp_server import (  # noqa: E402
    LOOPBACK, build_command, find_server, model_alias, ollama_gguf, resolve_model,
)
from backend.inference.llamacpp_server import engines_dir as _engines_dir  # noqa: E402

REPO = "ggml-org/llama.cpp"


def engines_dir() -> Path:
    return _engines_dir(get_settings().data_dir)


def _get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "kocherla-ai-setup",
                                               "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def install(build: str, variant: str) -> Path:
    name = f"llama-{build}-bin-win-{variant}-x64.zip"
    rel = json.loads(_get(f"https://api.github.com/repos/{REPO}/releases/tags/{build}"))
    asset = next((a for a in rel.get("assets", []) if a["name"] == name), None)
    if asset is None:
        raise SystemExit(f"{name} is not in release {build}")
    digest = (asset.get("digest") or "").removeprefix("sha256:")
    if len(digest) != 64:
        raise SystemExit("GitHub published no SHA-256 digest for this file; not installing it unverified")
    dest = engines_dir() / f"{build}-{variant}"
    if (dest / "llama-server.exe").exists():
        print("already installed:", dest)
        return dest
    zpath = engines_dir() / "dl" / name
    zpath.parent.mkdir(parents=True, exist_ok=True)
    print("downloading", asset["browser_download_url"])
    urllib.request.urlretrieve(asset["browser_download_url"], zpath)
    got = hashlib.sha256(zpath.read_bytes()).hexdigest()
    if got != digest:
        zpath.unlink()
        raise SystemExit(f"checksum mismatch: expected {digest}, got {got}; file deleted")
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zpath) as z:
        for m in z.namelist():  # refuse paths that would escape the folder
            if Path(m).is_absolute() or ".." in Path(m).parts:
                raise SystemExit(f"unsafe path in archive: {m}")
        z.extractall(dest)
    print("installed", dest, "sha256 ok")
    return dest


def run(model: str, variant: str, host: str, port: int, threads: int, ctx: int) -> int:
    if host not in LOOPBACK:
        raise SystemExit("llama-server is only started on a loopback address")
    server = find_server(get_settings().data_dir, variant)
    if server is None:
        raise SystemExit(f"no {variant} build installed; run: python scripts/llama_server.py install --variant {variant}")
    gguf = resolve_model(model)
    if not gguf.exists():
        raise SystemExit(f"model file not found: {gguf}")
    cmd = build_command(server, gguf, model_alias(model), host, port, variant=variant, threads=threads, ctx=ctx)
    print(" ".join(cmd), flush=True)
    return subprocess.call(cmd)


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("install")
    i.add_argument("--build", default="b13762")
    i.add_argument("--variant", choices=["cpu", "vulkan"], default="vulkan")
    r = sub.add_parser("run")
    r.add_argument("--model", default="ollama:gemma3:4b")
    r.add_argument("--variant", choices=["cpu", "vulkan"], default="vulkan")
    r.add_argument("--host", default="127.0.0.1")
    r.add_argument("--port", type=int, default=8080)
    r.add_argument("--threads", type=int, default=get_settings().num_threads)
    r.add_argument("--ctx", type=int, default=get_settings().num_ctx)
    a = ap.parse_args()
    if a.cmd == "install":
        install(a.build, a.variant)
        return 0
    return run(a.model, a.variant, a.host, a.port, a.threads, a.ctx)


if __name__ == "__main__":
    raise SystemExit(main())

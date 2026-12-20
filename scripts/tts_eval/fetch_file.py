"""Parallel, resumable download of one Hugging Face file, verified by SHA-256.

The huggingface_hub client stalled indefinitely on this network (0 bytes for minutes),
while plain HTTPS range requests worked; a single connection is throttled to ~0.26 MB/s,
so several ranges are fetched in parallel. Parts are kept on disk, so a re-run resumes.

  python scripts/tts_eval/fetch_file.py REPO FILE DEST_DIR [--sha256 HEX] [--revision REV]
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import hashlib
import sys
import time
from pathlib import Path

import httpx

CHUNK = 16 * 1024 * 1024


def fetch_range(url: str, part: Path, start: int, end: int) -> None:
    want = end - start + 1
    for attempt in range(8):
        have = part.stat().st_size if part.exists() else 0
        if have >= want:
            return
        try:
            with httpx.stream("GET", url, headers={"Range": f"bytes={start + have}-{end}"},
                              follow_redirects=True, timeout=httpx.Timeout(30.0, connect=15.0)) as r:
                if r.status_code != 206:
                    raise RuntimeError(f"expected 206 Partial Content, got {r.status_code}")
                with part.open("ab") as f:
                    for b in r.iter_bytes(1 << 16):
                        f.write(b)
        except (httpx.HTTPError, RuntimeError) as e:
            print(f"  retry {part.name} ({type(e).__name__}: {e})", flush=True)
            time.sleep(2 + attempt * 2)
    if (part.stat().st_size if part.exists() else 0) < want:
        raise RuntimeError(f"could not complete {part.name}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("repo")
    ap.add_argument("file")
    ap.add_argument("dest")
    ap.add_argument("--revision", default="main")
    ap.add_argument("--sha256", default="")
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    url = f"https://huggingface.co/{a.repo}/resolve/{a.revision}/{a.file}"
    head = httpx.head(url, follow_redirects=True, timeout=30)
    head.raise_for_status()
    dest = Path(a.dest)
    dest.mkdir(parents=True, exist_ok=True)
    final = dest / a.file
    if "content-length" not in head.headers:  # small non-LFS files may be sent without a size
        r = httpx.get(url, follow_redirects=True, timeout=60)
        r.raise_for_status()
        final.write_bytes(r.content)
        digest = hashlib.sha256(r.content).hexdigest()
        if a.sha256 and digest != a.sha256:
            final.unlink()
            print(f"SHA-256 MISMATCH: got {digest}, expected {a.sha256}. File removed.")
            return 1
        print(f"OK {final} ({len(r.content)} bytes) sha256={digest}")
        return 0
    size = int(head.headers["content-length"])
    parts_dir = dest / (a.file + ".parts")
    parts_dir.mkdir(exist_ok=True)
    ranges = [(i, s, min(s + CHUNK, size) - 1) for i, s in enumerate(range(0, size, CHUNK))]
    print(f"{a.repo}/{a.file}: {size / 1e6:.1f} MB in {len(ranges)} parts, {a.workers} connections", flush=True)
    t0, done = time.time(), 0
    with cf.ThreadPoolExecutor(a.workers) as ex:
        futs = {ex.submit(fetch_range, url, parts_dir / f"{i:05d}", s, e): e - s + 1 for i, s, e in ranges}
        for f in cf.as_completed(futs):
            f.result()
            done += futs[f]
            el = time.time() - t0
            print(f"  {done / size * 100:5.1f}%  {done / 1e6 / max(el, 1e-6):.2f} MB/s", flush=True)
    h = hashlib.sha256()
    with final.open("wb") as out:
        for i, _, _ in ranges:
            b = (parts_dir / f"{i:05d}").read_bytes()
            h.update(b)
            out.write(b)
    digest = h.hexdigest()
    if a.sha256 and digest != a.sha256:
        final.unlink()
        print(f"SHA-256 MISMATCH: got {digest}, expected {a.sha256}. File removed.")
        return 1
    for p in parts_dir.iterdir():
        p.unlink()
    parts_dir.rmdir()
    print(f"OK {final} sha256={digest}{' (verified)' if a.sha256 else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

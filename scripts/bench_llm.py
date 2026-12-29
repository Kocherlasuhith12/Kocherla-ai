"""Compare local LLM engines on this machine with the same prompts.

Usage:
  python scripts/bench_llm.py --target ollama:qwen3:4b --target openvino:qwen3-4b-int4-ov@GPU \
      --target llamacpp:any --runs 2 --name qwen3-4b

A target is ``provider:model`` with an optional ``@DEVICE`` for OpenVINO (CPU, GPU, AUTO).
The engines must already be running / installed; nothing is downloaded. Each target gets one
untimed warm-up, then every prompt ``--runs`` times. Reported per target (medians):

* load_s: explicit model load, where the engine supports it (cold, so includes disk reads)
* ttft_s: time to the first streamed text
* tokens_per_s: decode speed from the ENGINE's own token count; left empty when the engine does
  not report one (stream chunks are not tokens)
* script_share: for Telugu/Hindi prompts, the share of letters in the expected script

Results go to benchmarks/results/llm-engines-<name>-<date>.{json,md}. Nothing is invented:
an engine that fails is listed with its error.
"""
from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import json
import platform
import statistics
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.config import get_settings  # noqa: E402
from backend.inference.base import ChatMessage, GenerationOptions  # noqa: E402
from backend.inference.providers.ollama import OllamaProvider  # noqa: E402
from backend.inference.providers.openai_compat import OpenAICompatProvider  # noqa: E402
from backend.inference.providers.openvino import OpenVINOProvider  # noqa: E402
from backend.multilingual.policy import build_system_prompt  # noqa: E402

SYSTEM = ("You are KOCHERLA, a helpful offline assistant. Answer in the user's language, "
          "in two or three short sentences.")
PROMPTS = [
    ("en", "Why is the sky blue?"),
    ("en", "Give me three tips to sleep better."),
    ("te", "వర్షాకాలంలో ఆరోగ్యంగా ఉండటానికి ఏం చేయాలి?"),
    ("te", "ఇంటర్వ్యూకి ఎలా సిద్ధం కావాలి?"),
    ("hi", "सुबह जल्दी उठने के फायदे क्या हैं?"),
    ("hi", "पानी ज़्यादा पीना क्यों ज़रूरी है?"),
]
SCRIPT = {"te": (0x0C00, 0x0C7F), "hi": (0x0900, 0x097F)}


def script_share(text: str, lang: str) -> float | None:
    if lang not in SCRIPT:
        return None
    lo, hi = SCRIPT[lang]
    letters = [c for c in text if c.isalpha()]
    return round(sum(lo <= ord(c) <= hi for c in letters) / len(letters), 3) if letters else 0.0


def make_provider(spec: str, s):
    prov, _, rest = spec.partition(":")
    model, _, device = rest.partition("@")
    if prov == "ollama":
        p = OllamaProvider(s.ollama_url, s.keep_alive, s.request_timeout_s,
                           num_ctx=s.num_ctx, num_threads=s.num_threads)
    elif prov == "openvino":
        p = OpenVINOProvider(s.models_dir, device=device or "CPU", cache_dir=s.data_dir / "cache" / "openvino")
    elif prov == "llamacpp":
        p = OpenAICompatProvider("llamacpp", s.llamacpp_url, timeout_s=s.request_timeout_s)
    else:
        raise SystemExit(f"unknown provider {prov!r}")
    return p, model, (device or None)


async def one(p, model, lang, prompt, max_tokens, voice_prompt=False):
    # --voice-prompt: the exact system prompt a KOCHERLA voice turn sends (300-450 tokens), so
    # TTFT includes reading it, as in real use.
    system = build_system_prompt(lang, "native", voice=True) if voice_prompt else SYSTEM
    msgs = [ChatMessage("system", system), ChatMessage("user", prompt)]
    opts = GenerationOptions(temperature=0.0, top_p=1.0, max_tokens=max_tokens, think=False)
    t0 = time.perf_counter()
    text, metrics = "", {}
    async for ch in p.stream_generate(model, msgs, opts, uuid.uuid4().hex):
        if ch.text:
            text += ch.text
        if ch.done:
            metrics = ch.metrics or {}
    wall = time.perf_counter() - t0
    return {
        "lang": lang, "prompt": prompt, "reply": text.strip(),
        "ttft_s": metrics.get("ttft_s"), "wall_s": round(wall, 3),
        "completion_tokens": metrics.get("completion_tokens"),
        "tokens_per_s": metrics.get("tokens_per_s"),
        "prompt_tokens": metrics.get("prompt_tokens"),
        "script_share": script_share(text, lang),
    }


def med(xs):
    xs = [x for x in xs if isinstance(x, (int, float))]
    return round(statistics.median(xs), 3) if xs else None


async def bench(spec, s, runs, max_tokens, voice_prompt=False):
    p, model, device = make_provider(spec, s)
    out = {"target": spec, "provider": p.name, "model": model, "device": device}
    try:
        h = await p.health_check()
        out["health"] = h.detail
        if not h.available:
            raise RuntimeError(h.detail)
        if p.capabilities.load_unload:
            try:
                await p.unload_model(model)
            except Exception:  # noqa: BLE001
                pass
            t0 = time.perf_counter()
            await p.load_model(model)
            out["load_s"] = round(time.perf_counter() - t0, 2)
        await one(p, model, "en", "Say hello.", 16)  # warm-up, not timed
        rows = []
        for r in range(runs):
            for lang, prompt in PROMPTS:
                row = await one(p, model, lang, prompt, max_tokens, voice_prompt)
                row["run"] = r
                rows.append(row)
                print(f"  {spec} {lang} ttft={row['ttft_s']} tok/s={row['tokens_per_s']} "
                      f"script={row['script_share']}", flush=True)
        out["rows"] = rows
        # TTFT from the first run only: a repeated identical prompt can be answered from the
        # engine's prompt cache (Ollama does this), which a real new question never is.
        first = [r for r in rows if r["run"] == 0]
        out["ttft_s"] = med(r["ttft_s"] for r in first)
        out["tokens_per_s"] = med(r["tokens_per_s"] for r in rows)
        out["prompt_tokens"] = med(r["prompt_tokens"] for r in rows)
        out["wall_s"] = med(r["wall_s"] for r in first)
        for lang in ("en", "te", "hi"):
            out[f"ttft_{lang}"] = med(r["ttft_s"] for r in first if r["lang"] == lang)
        out["script_share_te"] = med(r["script_share"] for r in rows if r["lang"] == "te")
        out["script_share_hi"] = med(r["script_share"] for r in rows if r["lang"] == "hi")
    except Exception as e:  # noqa: BLE001
        out["error"] = f"{type(e).__name__}: {e}"
        print(f"  {spec} FAILED: {out['error']}", flush=True)
    finally:
        if p.capabilities.load_unload:
            try:
                await p.unload_model(model)
            except Exception:  # noqa: BLE001
                pass
    return out


def machine():
    import psutil

    info = {"cpu": platform.processor(), "logical_cpus": psutil.cpu_count(),
            "ram_gb": round(psutil.virtual_memory().total / 2**30, 1), "os": platform.platform()}
    b = psutil.sensors_battery()
    if b is not None:
        info["on_battery"] = not b.power_plugged
    return info


def write(name, results, args):
    date = dt.date.today().isoformat()
    out = ROOT / "benchmarks" / "results" / f"llm-engines-{name}-{date}"
    doc = {"date": date, "machine": machine(), "runs": args.runs, "max_tokens": args.max_tokens,
           "system": "KOCHERLA voice prompt (build_system_prompt)" if args.voice_prompt else SYSTEM, "results": results}
    out.with_suffix(".json").write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [f"# LLM engines: {name} ({date})", "",
             f"Machine: {doc['machine']}. System prompt: {doc['system'][:60]}. Prompts: {len(PROMPTS)} (2 en, 2 te, 2 hi) x {args.runs} runs, "
             f"greedy, max {args.max_tokens} tokens. Medians; TTFT from the first run only (repeats can hit a prompt cache). tokens/s only where the engine reports tokens.", "",
             "| Target | Load s | Prompt tokens | TTFT s (en / te / hi) | Decode tok/s | Telugu script | Hindi script | Error |",
             "|---|---|---|---|---|---|---|---|"]
    for r in results:
        lines.append(f"| `{r['target']}` | {r.get('load_s', '—')} | {r.get('prompt_tokens')} | "
                     f"{r.get('ttft_en')} / {r.get('ttft_te')} / {r.get('ttft_hi')} | {r.get('tokens_per_s')} | "
                     f"{r.get('script_share_te')} | {r.get('script_share_hi')} | {r.get('error', '')} |")
    lines += ["", "## Replies (first run)", ""]
    for r in results:
        for row in r.get("rows", []):
            if row["run"] == 0:
                lines.append(f"- `{r['target']}` [{row['lang']}] {row['prompt']} → {row['reply'][:240]}")
    out.with_suffix(".md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote", out.with_suffix(".md"))


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", action="append", required=True)
    ap.add_argument("--runs", type=int, default=2)
    ap.add_argument("--max-tokens", type=int, default=160)
    ap.add_argument("--name", default="run")
    ap.add_argument("--voice-prompt", action="store_true", help="use KOCHERLA's real voice system prompt")
    args = ap.parse_args()
    s = get_settings()
    results = []
    for spec in args.target:  # one engine at a time, so they never compete for CPU or memory
        print("==", spec, flush=True)
        results.append(await bench(spec, s, args.runs, args.max_tokens, args.voice_prompt))
    write(args.name, results, args)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    asyncio.run(main())

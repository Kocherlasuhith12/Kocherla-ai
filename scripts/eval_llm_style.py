"""Compare LLM reply style for voice turns: old vs new system prompt, or between models.

Runs every prompt in benchmarks/datasets/telugu_conversation.json through the real local
model (via the KOCHERLA router) and records OBJECTIVE PROXIES only:

* target_script_ratio: share of letters in the expected script (Telugu/Devanagari/Latin)
* foreign_indic_chars: letters from other Indic scripts (e.g. Kannada) - should be 0
* formal / casual markers: counts of register words (Telugu only), e.g. మీరు vs నువ్వు
* ttft_s, tokens_per_s, completion_tokens from the engine

Naturalness is NOT scored automatically. The replies are written side by side to the
Markdown report so a native speaker can rate them.

  python scripts/eval_llm_style.py --model gemma3:4b --variants old,new
  python scripts/eval_llm_style.py --model some-telugu-model --variants new --langs te
"""
from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import json
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.config import get_settings  # noqa: E402
from backend.inference.base import ChatMessage, GenerationOptions  # noqa: E402
from backend.inference.providers.ollama import OllamaProvider  # noqa: E402
from backend.inference.router.router import InferenceRouter  # noqa: E402
from backend.multilingual.detect import detect_language  # noqa: E402
from backend.multilingual.policy import (BASE_PROMPT, VOICE_STYLE, build_system_prompt,  # noqa: E402
                                         language_instruction, resolve_response_language)

DATA = json.loads((ROOT / "benchmarks/datasets/telugu_conversation.json").read_text(encoding="utf-8"))
RANGES = {"te": (0x0C00, 0x0C7F), "hi": (0x0900, 0x097F)}
INDIC = [(0x0900, 0x097F), (0x0980, 0x09FF), (0x0A00, 0x0A7F), (0x0A80, 0x0AFF), (0x0B00, 0x0B7F),
         (0x0B80, 0x0BFF), (0x0C00, 0x0C7F), (0x0C80, 0x0CFF), (0x0D00, 0x0D7F)]
TE_FORMAL = ["మీరు", "మీకు", "మీ ", "దయచేసి", "గారు", "తెలియజేయ", "కలదు"]
TE_CASUAL = ["నువ్వు", "నీకు", "నీ ", "చెప్పు", "సరే", "చూద్దాం", "చేద్దాం", "ఏం "]


def old_prompt(lang: str, style: str) -> str:
    """The voice prompt as it was before the 2026-12-20 Telugu style changes."""
    return "\n\n".join([BASE_PROMPT, language_instruction(lang, style, True), VOICE_STYLE])


def long_prompt(lang: str, style: str) -> str:
    """The voice prompt with the full Telugu guide and two examples (in use 2026-12-20 to 12-29)."""
    from backend.multilingual import policy as P

    if lang != "te":
        return build_system_prompt(lang, style, voice=True)
    short = build_system_prompt(lang, style, voice=True)
    return short.replace(P.TE_VOICE_STYLE, f"{P.TE_STYLE}\n\n{P.TE_EXAMPLES_SCRIPT}")


def script_stats(text: str, lang: str) -> dict:
    letters = [c for c in text if c.isalpha() or 0x0900 <= ord(c) <= 0x0DFF]
    n = len(letters) or 1
    if lang == "en":
        target = sum(c.isascii() for c in letters)
    else:
        lo, hi = RANGES[lang]
        target = sum(lo <= ord(c) <= hi for c in letters)
    tlo, thi = RANGES.get(lang, (0, 0))
    foreign = sum(any(lo <= ord(c) <= hi for lo, hi in INDIC) and not (tlo <= ord(c) <= thi) for c in letters)
    out = {"target_script_ratio": round(target / n, 3), "foreign_indic_chars": foreign}
    if lang == "te":
        out["formal_markers"] = sum(text.count(w) for w in TE_FORMAL)
        out["casual_markers"] = sum(text.count(w) for w in TE_CASUAL)
    return out


async def run(model: str, variants: list[str], langs: list[str]) -> dict:
    s = get_settings()
    router = InferenceRouter([OllamaProvider(s.ollama_url, keep_alive=s.keep_alive)], "ollama", model,
                             min_free_ram_gb=s.min_free_ram_gb)
    rows = []
    for lang in langs:
        for prompt in DATA[lang]:
            det = detect_language(prompt)
            rlang, style = resolve_response_language(det)
            for v in variants:
                system = (old_prompt(rlang, style) if v == "old" else long_prompt(rlang, style) if v == "long"
                          else build_system_prompt(rlang, style, voice=True))
                opts = GenerationOptions(max_tokens=160, num_ctx=s.num_ctx, num_threads=s.num_threads,
                                         temperature=0.5)
                text, metrics = [], {}
                async for _, chunk in router.stream([ChatMessage("system", system), ChatMessage("user", prompt)],
                                                    opts, model=model):
                    text.append(chunk.text)
                    if chunk.done:
                        metrics = chunk.metrics or {}
                reply = "".join(text).strip()
                row = {"lang": lang, "reply_lang": rlang, "prompt": prompt, "variant": v, "reply": reply,
                       "ttft_s": metrics.get("ttft_s"), "tokens_per_s": metrics.get("tokens_per_s"),
                       "completion_tokens": metrics.get("completion_tokens"), **script_stats(reply, rlang)}
                rows.append(row)
                print(f"[{lang}/{v}] {row['target_script_ratio']:.2f} | {reply[:90]}", flush=True)
    return {"model": model, "date": dt.datetime.now().isoformat(timespec="seconds"), "rows": rows,
            "summary": summarize(rows)}


def summarize(rows: list[dict]) -> dict:
    out: dict = {}
    for key in sorted({(r["lang"], r["variant"]) for r in rows}):
        rs = [r for r in rows if (r["lang"], r["variant"]) == key]
        med = lambda k: round(statistics.median([r[k] for r in rs if r.get(k) is not None]), 3) if any(r.get(k) is not None for r in rs) else None  # noqa: E731
        d = {"n": len(rs), "target_script_ratio_mean": round(statistics.mean(r["target_script_ratio"] for r in rs), 3),
             "replies_with_foreign_indic": sum(r["foreign_indic_chars"] > 0 for r in rs),
             "ttft_s_median": med("ttft_s"), "tokens_per_s_median": med("tokens_per_s"),
             "completion_tokens_median": med("completion_tokens")}
        if key[0] == "te":
            d["formal_markers_total"] = sum(r.get("formal_markers", 0) for r in rs)
            d["casual_markers_total"] = sum(r.get("casual_markers", 0) for r in rs)
            d["replied_in_wrong_language"] = sum(r["reply_lang"] != "te" for r in rs)
        out["/".join(key)] = d
    return out


def write(res: dict) -> Path:
    out = ROOT / "benchmarks/results"
    out.mkdir(parents=True, exist_ok=True)
    tag = f"-{res['tag']}" if res.get("tag") else ""
    stem = f"llm-style-{res['model'].replace(':', '-').replace('/', '-')}{tag}-{dt.date.today().isoformat()}"
    (out / f"{stem}.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [f"# Voice reply style: {res['model']} ({res['date']})", "",
             "Objective proxies only. Naturalness must be rated by a native speaker using the replies below.", "",
             "| lang/variant | n | target script | replies with other Indic script | formal / casual markers (te) "
             "| TTFT median s | tok/s median | tokens median |", "|---|---|---|---|---|---|---|---|"]
    for k, d in res["summary"].items():
        reg = f"{d.get('formal_markers_total', '—')} / {d.get('casual_markers_total', '—')}"
        lines.append(f"| {k} | {d['n']} | {d['target_script_ratio_mean']} | {d['replies_with_foreign_indic']} | {reg} "
                     f"| {d['ttft_s_median']} | {d['tokens_per_s_median']} | {d['completion_tokens_median']} |")
    lines += ["", "## Replies", ""]
    by_prompt: dict = {}
    for r in res["rows"]:
        by_prompt.setdefault((r["lang"], r["prompt"]), []).append(r)
    for (lang, prompt), rs in by_prompt.items():
        lines.append(f"**[{lang}] {prompt}**")
        for r in rs:
            lines.append(f"- *{r['variant']}*: {r['reply'].replace(chr(10), ' ')}")
        lines.append("")
    p = out / f"{stem}.md"
    p.write_text("\n".join(lines), encoding="utf-8")
    return p


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=get_settings().default_model)
    ap.add_argument("--variants", default="old,new")
    ap.add_argument("--langs", default="te,hi,en")
    ap.add_argument("--tag", default="", help="suffix for the result file name, e.g. v2")
    a = ap.parse_args()
    res = asyncio.run(run(a.model, a.variants.split(","), a.langs.split(",")))
    res["tag"] = a.tag
    print(json.dumps(res["summary"], ensure_ascii=False, indent=2))
    print("wrote", write(res))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

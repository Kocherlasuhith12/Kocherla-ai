"""Multilingual voice-command routing benchmark.

Input: benchmarks/datasets/voice_commands.json (text as STT would produce it).
Measures, per language and script style:
  * accuracy: the right action with the right arguments;
  * false actions: conversation that was turned into an action (the costly error);
  * with --llm: the same with the local-LLM fallback router, and its latency.
Nothing is executed: only routing is measured.

  python scripts/bench_commands.py [--llm] [--model gemma3:4b] [--tag NAME]
"""
from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import json
import statistics
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.actions.router import LLMRouter, RouteContext, route  # noqa: E402
from backend.actions.routines import DEFAULT_ROUTINES  # noqa: E402


def _n(v):
    if isinstance(v, str):
        return unicodedata.normalize("NFC", v).replace("\u200c", "").lower().strip()
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return round(float(v), 3)
    return v


def matches(intent, expect) -> bool:
    if expect is None:
        return intent is None or intent.kind not in ("tool", "multi")
    if intent is None:
        return False
    if "multi" in expect:
        if intent.kind != "multi" or len(intent.args["steps"]) != len(expect["multi"]):
            return False
        return all(s["tool"] == e["tool"] and all(_n(s["args"].get(k)) == _n(v) for k, v in e["args"].items())
                   for s, e in zip(intent.args["steps"], expect["multi"]))
    if intent.kind != "tool" or intent.tool != expect["tool"]:
        return False
    return all(_n(intent.args.get(k, "" if isinstance(v, str) else None)) == _n(v) for k, v in expect["args"].items())


def describe(intent) -> str:
    if intent is None:
        return "none"
    if intent.kind == "multi":
        return "multi:" + ";".join(f"{s['tool']}{s['args']}" for s in intent.args["steps"])
    return f"{intent.kind}:{intent.tool}{intent.args}"


async def run(use_llm: bool, model: str, dataset: str = "voice_commands") -> dict:
    data = json.loads((ROOT / f"benchmarks/datasets/{dataset}.json").read_text(encoding="utf-8"))
    ctx = RouteContext(routines=DEFAULT_ROUTINES)
    llm = None
    if use_llm:
        from backend.config import get_settings
        from backend.memory.store import Store
        from backend.tools.registry import ToolRegistry
        from backend.actions.catalog import register_device_actions
        from backend.actions.media import LocalPlayer, MediaActions, MusicLibrary
        import tempfile

        reg = ToolRegistry(Store(Path(tempfile.mkdtemp()) / "bench.db"))
        register_device_actions(reg, MediaActions(MusicLibrary(lambda: []), LocalPlayer()))
        s = get_settings()
        llm = LLMRouter(s.ollama_url, lambda: model, lambda: reg.function_specs(routable_only=True),
                        num_ctx=s.num_ctx, keep_alive=s.keep_alive)
    rows = []
    for c in data["commands"]:
        intent, how = await route(c["text"], ctx, llm)
        rows.append({"text": c["text"], "lang": c["lang"], "style": c["style"], "expect": c["expect"],
                     "got": describe(intent), "how": how, "ok": matches(intent, c["expect"]),
                     "llm_latency_s": llm.last.get("latency_s") if (llm and how == "llm") or
                     (llm and llm.last.get("text") == c["text"]) else None})
    return {"rows": rows}


def summarise(rows: list[dict]) -> dict:
    groups = defaultdict(list)
    for r in rows:
        groups[f"{r['lang']}/{r['style']}" if r["expect"] is not None else "conversation"].append(r)
    by = {k: {"n": len(v), "correct": sum(r["ok"] for r in v)} for k, v in sorted(groups.items())}
    cmds = [r for r in rows if r["expect"] is not None]
    conv = [r for r in rows if r["expect"] is None]
    lat = [r["llm_latency_s"] for r in rows if r["llm_latency_s"] is not None]
    return {"commands": len(cmds), "commands_correct": sum(r["ok"] for r in cmds),
            "conversation": len(conv), "false_actions": sum(not r["ok"] for r in conv),
            "by_group": by, "routed_by": {h: sum(r["how"] == h for r in rows) for h in ("rules", "llm", "none")},
            "llm_calls": len(lat), "llm_latency_median_s": round(statistics.median(lat), 2) if lat else None,
            "llm_latency_max_s": max(lat) if lat else None}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--llm", action="store_true")
    ap.add_argument("--model", default="gemma3:4b")
    ap.add_argument("--tag", default="")
    ap.add_argument("--dataset", default="voice_commands", help="voice_commands | voice_commands_heldout")
    a = ap.parse_args()
    res = asyncio.run(run(a.llm, a.model, a.dataset))
    summ = summarise(res["rows"])
    tag = a.tag or ("rules+llm-" + a.model.replace(":", "-") if a.llm else "rules")
    if a.dataset != "voice_commands":
        tag = f"{a.dataset.replace('voice_commands_', '')}-{tag}"
    day = dt.date.today().isoformat()
    out = ROOT / "benchmarks" / "results" / f"voice-commands-{tag}-{day}"
    out.with_suffix(".json").write_text(json.dumps({"summary": summ, **res}, ensure_ascii=False, indent=2),
                                        encoding="utf-8")
    md = [f"# Voice-command routing: {tag} ({day})", "",
          "Text-level benchmark (transcripts, not audio). The dataset was written by the developer, so these",
          "numbers are an upper bound until commands from real users are added.", "",
          f"- Commands: **{summ['commands_correct']}/{summ['commands']}** routed to the right action and arguments",
          f"- Conversation wrongly turned into an action: **{summ['false_actions']}/{summ['conversation']}**",
          f"- Routed by: {summ['routed_by']}"]
    if summ["llm_calls"]:
        md.append(f"- LLM router calls: {summ['llm_calls']}, median {summ['llm_latency_median_s']} s, "
                  f"max {summ['llm_latency_max_s']} s")
    md += ["", "| Group | Correct |", "|---|---|"]
    md += [f"| {k} | {v['correct']}/{v['n']} |" for k, v in summ["by_group"].items()]
    md += ["", "## Errors", "", "| Text | Expected | Got | Router |", "|---|---|---|---|"]
    for r in res["rows"]:
        if not r["ok"]:
            md.append(f"| {r['text']} | {json.dumps(r['expect'], ensure_ascii=False)} | {r['got']} | {r['how']} |")
    out.with_suffix(".md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps(summ, ensure_ascii=False, indent=1))
    print("wrote", out.with_suffix(".md"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

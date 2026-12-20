"""Build a blind A/B/C/D listening test page for the synthesized Telugu samples.

Writes <samples>/listening_test.html next to the sample folders. Voices are shuffled
independently for every sentence; ratings (1-5 for "sounds native Telugu" and
"naturalness") are kept in the browser's localStorage and can be downloaded as JSON.
The voice names are revealed only after the "Show results" button is pressed.

  python scripts/tts_eval/make_listening_page.py
"""
from __future__ import annotations

import html
import json
import os
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SAMPLES = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "KocherlaAI" / "tts-eval" / "samples"


def main() -> int:
    sentences = json.loads((ROOT / "benchmarks/datasets/telugu_tts_sentences.json").read_text(encoding="utf-8"))["sentences"]
    voices = sorted(p.name for p in SAMPLES.iterdir() if p.is_dir() and (p / "te_01.wav").exists())
    rng = random.Random(20261220)
    items = []
    for i, text in enumerate(sentences, 1):
        order = voices[:]
        rng.shuffle(order)
        items.append({"id": f"te_{i:02d}", "text": text, "order": order})
    labels = "ABCDEFGH"[: len(voices)]
    rows = []
    for it in items:
        cells = []
        for lab, v in zip(labels, it["order"]):
            cells.append(
                f'<div class="cell"><b>{lab}</b><audio controls preload="none" src="{v}/{it["id"]}.wav"></audio>'
                f'<label>Native Telugu <select data-k="{it["id"]}|{v}|native">{opts()}</select></label>'
                f'<label>Natural <select data-k="{it["id"]}|{v}|natural">{opts()}</select></label></div>')
        rows.append(f'<section><p class="te">{it["id"][3:]}. {html.escape(it["text"])}</p>'
                    f'<div class="grid">{"".join(cells)}</div></section>')
    page = TEMPLATE.replace("{{ROWS}}", "\n".join(rows)).replace("{{VOICES}}", json.dumps(voices))
    out = SAMPLES / "listening_test.html"
    out.write_text(page, encoding="utf-8")
    print(out)
    return 0


def opts() -> str:
    return '<option value="">–</option>' + "".join(f'<option value="{n}">{n}</option>' for n in range(1, 6))


TEMPLATE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>KOCHERLA Telugu voice listening test</title>
<style>
body{font-family:'Segoe UI','Nirmala UI',sans-serif;background:#0f1115;color:#e6e6e6;max-width:1100px;margin:auto;padding:24px}
h1{font-size:22px} .te{font-family:'Nirmala UI',sans-serif;font-size:20px;margin:18px 0 8px}
section{border-top:1px solid #2a2d35;padding-bottom:8px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:10px}
.cell{background:#171a21;border-radius:10px;padding:10px;display:flex;flex-direction:column;gap:6px}
audio{width:100%} label{font-size:13px;color:#aab} select{margin-left:6px;background:#0f1115;color:#fff;border:1px solid #444;border-radius:6px}
button{background:#ff8a3d;border:0;color:#111;padding:8px 14px;border-radius:8px;font-weight:600;cursor:pointer;margin-right:8px}
table{border-collapse:collapse;margin-top:12px} td,th{border:1px solid #333;padding:6px 10px;text-align:center}
.note{color:#99a;font-size:14px}
</style></head><body>
<h1>Telugu voice listening test (blind)</h1>
<p class="note">For each sentence, play A–D (the order changes every sentence) and rate 1–5:
<b>Native Telugu</b> (5 = sounds like a native Telugu speaker; 1 = foreign / Kannada-like accent) and
<b>Natural</b> (5 = human-like; 1 = robotic). Ratings save automatically in this browser.
Press <b>Show results</b> only when you have finished.</p>
{{ROWS}}
<p><button id="show">Show results</button><button id="dl">Download ratings (JSON)</button><button id="clear">Clear ratings</button></p>
<div id="res"></div>
<script>
const VOICES = {{VOICES}};
const KEY = 'kocherla-te-listening';
const saved = JSON.parse(localStorage.getItem(KEY) || '{}');
document.querySelectorAll('select').forEach(s => {
  if (saved[s.dataset.k]) s.value = saved[s.dataset.k];
  s.onchange = () => { saved[s.dataset.k] = s.value; localStorage.setItem(KEY, JSON.stringify(saved)); };
});
document.getElementById('show').onclick = () => {
  const agg = {};
  for (const [k, v] of Object.entries(saved)) {
    if (!v) continue;
    const [, voice, dim] = k.split('|');
    agg[voice] ??= {native: [], natural: []};
    agg[voice][dim].push(+v);
  }
  const mean = a => a.length ? (a.reduce((x, y) => x + y, 0) / a.length).toFixed(2) + ` (n=${a.length})` : '–';
  let t = '<table><tr><th>Voice</th><th>Native Telugu (mean 1–5)</th><th>Natural (mean 1–5)</th></tr>';
  for (const v of VOICES) t += `<tr><td>${v}</td><td>${mean(agg[v]?.native ?? [])}</td><td>${mean(agg[v]?.natural ?? [])}</td></tr>`;
  document.getElementById('res').innerHTML = t + '</table>';
};
document.getElementById('dl').onclick = () => {
  const blob = new Blob([JSON.stringify({ratings: saved, voices: VOICES, date: new Date().toISOString()}, null, 2)], {type: 'application/json'});
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'telugu-listening-ratings.json'; a.click();
};
document.getElementById('clear').onclick = () => { if (confirm('Clear all ratings?')) { localStorage.removeItem(KEY); location.reload(); } };
</script></body></html>
"""

if __name__ == "__main__":
    raise SystemExit(main())

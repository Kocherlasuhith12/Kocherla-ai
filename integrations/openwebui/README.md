# Open WebUI workbench

Open WebUI is used **unmodified** as KOCHERLA AI's prototyping workbench for text chat,
conversation history, document RAG and model experiments. KOCHERLA's own voice UI remains
the product interface (ADR-0002).

## Licence and branding (reviewed 2026-12-20, Open WebUI 0.14.3)

The Open WebUI License is BSD-3-style **plus clause 4**: the "Open WebUI" name, logo and
visual identifiers must not be removed, altered or replaced, except for deployments with
≤ 50 end users in a rolling 30 days, with written permission, or under an enterprise licence.

What KOCHERLA does to stay compliant:
* Installs the official package from PyPI into a separate venv; no source changes.
* Does not rebrand or embed Open WebUI inside the KOCHERLA UI; it opens in its own tab.
* Release builds will **not bundle** Open WebUI; it stays an optional, separately installed
  workbench. Re-review the licence before changing that.

## Start

```powershell
# 1. KOCHERLA core (creates the API token on first start)
scripts\start.ps1
# 2. Workbench (first run installs it, ~2.3 GB, needs internet once)
integrations\openwebui\start-openwebui.ps1
```
Open http://127.0.0.1:3000 and create the local admin account (stored only on this PC).

## What is wired up

| Open WebUI feature | Backed by |
|---|---|
| Models `ollama/...` | Ollama directly |
| Model `kocherla-auto` and `ollama/<model>` (OpenAI connection) | KOCHERLA `/v1`: router, Telugu/Hindi/romanised reply policy, personal memory |
| Voice input (microphone button) | KOCHERLA `/v1/audio/transcriptions`: offline Whisper with Telugu/Hindi fine-tunes |
| Read aloud / call mode | KOCHERLA `/v1/audio/speech`: Piper; the voice is chosen from the text's script (te/hi/en) |
| Documents / RAG | Open WebUI + `nomic-embed-text` via Ollama |
| Tools | KOCHERLA tool server `/tools-api` (time, calculator, notes, reminders, memory, approved apps*) |

\* `open_app` only creates a pending request. Approve it in KOCHERLA (voice: "yes" / UI button).
All tool calls appear in KOCHERLA → Tools & Permissions → Audit log.

## Privacy settings applied by the launcher

`OFFLINE_MODE=true`, `HF_HUB_OFFLINE=1`, telemetry off (`SCARF_NO_ANALYTICS`, `DO_NOT_TRACK`,
`ANONYMIZED_TELEMETRY=false`), web search, image generation, community sharing and update
checks off, `CORS_ALLOW_ORIGIN` restricted to the workbench itself (Open WebUI's default is `*`),
bound to 127.0.0.1.

Most settings are applied on the **first** start only (Open WebUI stores them in its
database). Change them later under *Admin Panel → Settings*.

## Known limitations

* `nomic-embed-text` is trained mostly on English, so Telugu and Hindi document retrieval
  is expected to be weaker. Evaluate `bge-m3` (`ollama pull bge-m3`, ~1.2 GB) before relying on it.
* Open WebUI's own memory feature is separate from KOCHERLA's. Use KOCHERLA's (via the
  `kocherla-auto` model or the `remember`/`recall` tools) so voice and text share one memory.

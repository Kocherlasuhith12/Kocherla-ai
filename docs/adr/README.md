# Architecture decision records

## ADR-0001 — Provider abstraction, one adapter for OpenAI-compatible engines
**Status:** accepted · 2026-12-20

**Context.** KOCHERLA must not depend on one engine. llama.cpp `llama-server`, LM Studio,
Jan, GPT4All and LocalAI all expose an OpenAI-compatible `/v1` API on localhost; Ollama has a
richer native API (load/unload, engine metrics, thinking control); OpenVINO GenAI is in-process.

**Decision.** `InferenceProvider` (initialize, health_check, list_models, load_model,
unload_model, generate, stream_generate, cancel_generation, get_metrics) with an explicit
`Capabilities` declaration. Unsupported operations raise `UnsupportedOperation`.
`OllamaProvider` uses the native API; `OpenAICompatProvider` serves the five
OpenAI-compatible engines and **rejects non-loopback URLs**, so it cannot become a cloud
fallback. Router: manual or auto selection, cached health, model availability, memory
check, configurable local fallback list (empty by default), first-token timeout, cancellation.

**Consequences.** Adding an engine is a config entry. Engine-specific metrics are only
reported when the engine provides real token counts (no estimates from chunk counts).

## ADR-0002 — Use Open WebUI as the prototyping workbench, not as the product UI
**Status:** accepted · 2026-12-20

**Context.** Text chat, conversation history, RAG, document ingestion and model
management already exist in Open WebUI. Rebuilding them would delay the voice MVP.
Licence (checked 2026-12-20, v0.14.3): BSD-3-style **plus a branding clause** — the
"Open WebUI" name/logo may not be removed or altered unless deployments have ≤ 50 users
in 30 days, written permission, or an enterprise licence.

**Decision.**
* Run **unmodified** Open WebUI in its own venv (`%LOCALAPPDATA%\KocherlaAI\openwebui`),
  bound to 127.0.0.1:3000, offline mode, telemetry off, CORS restricted.
* KOCHERLA exposes OpenAI-compatible `/v1/chat/completions`, `/v1/audio/transcriptions`,
  `/v1/audio/speech` and an OpenAPI tool server so Open WebUI reuses KOCHERLA's router,
  multilingual policy, memory, offline Telugu/Hindi speech and audited tools.
* The product's primary interface stays KOCHERLA's own voice UI. Open WebUI is **not
  redistributed or rebranded**; release builds link to it as an optional, separately
  installed workbench (branding intact).
* Android never depends on Open WebUI or Ollama.

**Consequences.** RAG quality for Telugu/Hindi depends on the embedding model;
`nomic-embed-text` is English-centric (evaluate `bge-m3` before relying on Indic RAG).

## ADR-0003 — Default LLM: gemma3:4b (measured)
**Status:** accepted · 2026-12-20 · evidence: `benchmarks/results/llm-probe-2026-12-20.md`

The installed `qwen3:4b` is a thinking-only build: it leaked reasoning into replies even
with `think=false` (handled now by an adaptive filter, but it wastes time). `qwen3:8b`
honours thinking-off but runs at ~6 tok/s and needs > 200 tokens for one Telugu sentence.
`gemma3:4b` produced fluent Telugu/Hindi/romanised replies at ~12 tok/s with ~4× fewer
Telugu tokens. **Licence:** Gemma Terms of Use — fine for local use; do not bundle weights
in a distribution without legal review. Qwen3 (Apache-2.0) remains available as an option.

## ADR-0004 — Wake phrase via ASR-based spotting (interim)
**Status:** accepted (interim) · 2026-12-20

No pretrained keyword model exists for "Hey Kocherla". Training one (openWakeWord or
similar) needs hundreds of real recordings across speakers and languages. Interim: Silero
VAD gates short utterances (≤ 8 s) while idle; whisper-base, biased with the prompt
"Hey Kocherla.", transcribes them; fuzzy matching (plus Telugu/Devanagari spellings)
decides. "Hey Kocherla, <command>" is handled in one utterance.
**Costs:** ~0.3–0.6 s CPU per idle utterance; runs only while the user has switched the
assistant on. **Next:** collect consented recordings → train a dedicated KWS model
(target < 1 false wake per 8 h) and measure with `scripts/eval_speech.py --mode wake` on
real audio.

## ADR-0005 — Speech stack
**Status:** accepted · 2026-12-20 · evidence: `benchmarks/results/speech-*`

* STT: faster-whisper (CTranslate2 INT8). Language ID with multilingual Whisper restricted
  to {en, te, hi}, then a **language-specific fine-tune** when installed
  (`vasista22/whisper-telugu-small`, `…-hindi-small`, Apache-2.0, converted locally).
  Whisper-small alone was unusable for Telugu (CER 1.36, 21 s/utterance). With the
  fine-tunes, the final synthetic run measured CER en 0.026, te 0.053, hi 0.086 at 1.7–3.1
  s/utterance, and language ID was 100%.
* TTS: Piper (ONNX). Voices per language; licences differ and are shown in the UI:
  Telugu padmavathi/venkatesh CC-BY-4.0 (redistributable); Hindi priyamvada CC-BY-NC-SA
  (personal use only); English lessac (Blizzard licence, non-commercial).
* Decoding guards (temperature fallback limited, no-repeat n-grams, `max_new_tokens`
  proportional to audio) cap worst-case latency.
* Rejected: browser Web Speech API (sends audio to cloud in Chrome); `edge-tts` (cloud).

## ADR-0006 — Local API security
**Status:** accepted · 2026-12-20

Bind 127.0.0.1. ASGI guard: Host must be loopback (DNS-rebinding defence); browser
requests need an allowed Origin or `Sec-Fetch-Site: same-origin`; other clients need the
per-install bearer token (`<data>/api_token`). No shell tool; app launching from a fixed
allow-list without arguments; file tools confined to user-approved folders (whole drives
rejected); sensitive/destructive tools require explicit confirmation within 2 minutes;
every action is audited. Retrieved text and memories are framed as data, not instructions.

## ADR-0007 — Desktop packaging
**Status:** accepted · 2026-12-20

When this ADR was written, Rust/Cargo were not installed, so Tauri could not be built here.
They are now being installed (rustup + VS 2022 C++ Build Tools). Now: the backend serves the
built UI on http://127.0.0.1:8765 (`scripts/dev.ps1`, `scripts/start.ps1`). Next: Tauri
shell launching the backend as a sidecar (PyInstaller-frozen), Windows installer via
Tauri's NSIS bundler. Models stay explicit downloads, never bundled.

## ADR-0008 — Android
**Status:** deferred · 2026-12-20. The project owner decided Android is not needed for now.

Native Kotlin + Jetpack Compose app, independent of the desktop. On-device LLM via
llama.cpp (JNI, GGUF Q4) or LiteRT-LM; STT via whisper.cpp (JNI) with the same Telugu/Hindi
fine-tunes converted to GGML; TTS via Piper/sherpa-onnx (ONNX Runtime Mobile) or the
platform TTS engine where it has offline Telugu/Hindi voices. Room for memory. Blocked
here: JDK 17 and Android SDK are not installed. See `docs/android-plan.md`.

*Note, 2026-12-31:* the Android Companion (`docs/android-companion.md`) is a separate app, without AI
on the phone, that lets KOCHERLA on the PC control it. This decision is unchanged.

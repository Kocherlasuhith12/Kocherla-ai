# Technology and model compatibility matrix

Legend: ✅ implemented and verified on the dev laptop · 🟡 implemented, not verified (dependency
not installed) · 🧪 experimental · 📋 planned · ❌ not applicable / not supported

## Inference engines

The Android columns describe the deferred plan in `docs/android-plan.md` (engines running on the
phone itself). The Android Companion app (`docs/android-companion.md`) runs no engine: it lets
KOCHERLA on the PC control the phone.

| Engine | Windows desktop | Android | KOCHERLA status | Load/unload | Engine metrics | Notes |
|---|---|---|---|---|---|---|
| Ollama | ✅ | ❌ (desktop service) | ✅ default, integration-tested | ✅ | ✅ tokens, durations | native API |
| llama.cpp `llama-server` | ✅ CPU and Vulkan (iGPU), b13762 | via JNI 📋 | ✅ measured (`engines.md`); optional, can be started by the backend | ❌ (server loads one model) | ✅ usage tokens (requested) | reuses Ollama's GGUF; iGPU: first token ~2× sooner with the voice prompt |
| LM Studio | 🟡 | ❌ | adapter ready | in LM Studio UI | usage tokens if sent | |
| Jan | 🟡 | ❌ | adapter ready | in Jan UI | usage tokens if sent | |
| GPT4All | 🟡 | ❌ | adapter ready | in GPT4All UI | usage tokens if sent | enable "local API server" |
| LocalAI | 🟡 | ❌ | adapter ready | ❌ | usage tokens if sent | port 8081 to avoid llama-server clash |
| OpenVINO GenAI | 🧪 2026.5.1, CPU and iGPU | ❌ | measured with Qwen3-4B (`engines.md`); optional | ✅ | ✅ tokens, TTFT, throughput | fastest measured on the iGPU, but Qwen3-4B's Telugu is poor; gemma3 export is gated; telemetry opted out |
| LiteRT-LM | ❌ | 📋 | — | — | — | Android candidate |

## LLMs (CPU, Q4)

| Model | Size | Licence | Telugu | Hindi | Romanised / mixed | Speed here | Status |
|---|---|---|---|---|---|---|---|
| gemma3:4b | 3.3 GB | Gemma Terms | ✅ fluent (probe + test) | ✅ | ✅ | ~12 tok/s | **default** |
| qwen3:8b | 5.2 GB | Apache-2.0 | ~ token-hungry | ✅ | ~ | ~6 tok/s | optional |
| qwen3:4b (thinking build) | 2.5 GB | Apache-2.0 | reasoning leaks | reasoning leaks | misidentified | ~7 tok/s | not recommended for voice |
| llama3.2:3b | 2.0 GB | Llama 3.2 Community | not evaluated | not evaluated | — | — | not downloaded (avoid extra downloads) |
| phi-4-mini | 2.5 GB | MIT | not evaluated | not evaluated | — | — | not downloaded |

## Speech-to-text

| Model | Langs | Licence | Size (INT8) | CER synthetic en / te / hi | s per utterance | Status |
|---|---|---|---|---|---|---|
| whisper-base | multi | MIT | ~75 MB | wake checks only | ~0.4 | ✅ installed (wake) |
| whisper-small (no guards) | multi | MIT | ~250 MB | 0.02 / 1.36 ❌ / 0.16 | 1.6 / 21 / 1.9 | baseline, superseded |
| whisper-small (with guards) | multi | MIT | ~250 MB | **0.026** / — / — | 3.1 ¹ | ✅ installed (English + language ID for all three) |
| whisper-te-small (vasista22) | te | Apache-2.0 | 248 MB | — / **0.053** / — | 1.9 | ✅ installed (converted locally), default for Telugu |
| whisper-hi-small (vasista22) | hi | Apache-2.0 | 248 MB | — / — / **0.086** ² | 1.7 | ✅ installed (converted locally), default for Hindi |
| whisper-large-v3-turbo | multi | MIT | ~1.6 GB | not evaluated | — | catalog only |
| AI4Bharat IndicConformer | 22 Indic | MIT (gated) | ~600 M params | not evaluated | — | needs HF login; future |
| whisper.cpp | multi | MIT | GGML | — | — | 📋 Android (deferred) |

Final run: `benchmarks/results/speech-roundtrip-small+lang-models-2026-12-20.md`. It covers 8
sentences per language spoken by Piper, so it is **synthetic**. Language ID was 100% for all
three languages. Word error rates: en 0.042, te 0.165, hi 0.115.

¹ English took 1.5 s in an earlier run. The final run shared the CPU with the running backend
and Open WebUI.
² A Hindi-only run earlier the same day measured CER 0.017. That result file was overwritten,
so only the three-language figure is kept here. The difference has not been explained yet.
Real-voice numbers are still needed (see `docs/recording-guide.md`).

### Measured end-to-end voice turn (offline test)

`tests/offline/test_offline_core.py` runs with all non-loopback network access blocked. It
plays a spoken question, which is transcribed, answered by gemma3:4b and spoken back:

| STT | LLM first token | LLM speed | First reply audio | Whole turn |
|---|---|---|---|---|
| 2.9 s | 8.2 s | 8.8 tok/s | 15.0 s | 20.1 s |

This was a **cold** run: the model was loaded during the test while other services were running.
A warm first token measured about 0.9 s earlier (`llm-probe-2026-12-20.md`). No warm
end-to-end voice turn has been measured yet.

## Text-to-speech (Piper and VITS-ONNX)

| Voice | Lang | Licence | Redistributable | RTF here | Status |
|---|---|---|---|---|---|
| syspin-te-female (VITS → ONNX) | te | MIT | ✅ with notice | 0.16 | ✅ installed, **default** (chosen in a listening test; see `docs/telugu-voice.md`) |
| te_IN-padmavathi-medium | te | CC-BY-4.0 | ✅ with attribution | ~0.04 | ✅ installed, fallback |
| te_IN-venkatesh-medium | te | CC-BY-4.0 | ✅ with attribution | — | catalog |
| hi_IN-priyamvada-medium | hi | CC-BY-NC-SA-4.0 | ❌ personal use only | ~0.04 | ✅ installed, default |
| hi_IN-rohan-medium | hi | IITM IndicTTS (review) | ❌ until reviewed | — | catalog |
| en_US-lessac-medium | en | Blizzard 2013 (non-commercial) | ❌ | ~0.04 | ✅ installed, default |

> For a commercial release, a redistributable English and Hindi voice must still be chosen
> (or users download voices themselves, as now).

## Other components

| Component | Choice | Licence | Status |
|---|---|---|---|
| VAD | Silero VAD v6 (bundled with faster-whisper) | MIT | ✅ |
| Language ID (text) | Unicode script + romanised lexicons (own) | — | ✅ 11/11 test phrases |
| Translation fallback | IndicTrans2 | MIT | 📋 not needed so far: gemma3 generates Telugu/Hindi directly |
| Memory search | SQLite FTS5 (BM25) | public domain | ✅ |
| RAG | Open WebUI (chroma + Ollama embeddings) | Open WebUI Licence | ✅ prototyping |
| UI | React 19, Tailwind 4, Vite 8 | MIT | ✅ |
| Orb, ring and wave of the desktop overlay | own drawing on a canvas, no package | — | ✅ |
| Moving orb beside the answer on Home and beside “Thinking…” in the overlay | thinking-orbs 0.3 (part of the UI build, uses no network) | MIT | ✅ |
| Ring on the Voice Assistant page | voice-ring 0.2 (part of the UI build, uses no network; KOCHERLA gives it the loudness only) | MIT | ✅ |
| Metal ring around the round Ask button (Home), microphone (Voice Assistant) and Send button (overlay) | metal-fx 2.0 (part of the UI build, uses no network), with shaders from Paper Shaders | MIT · Apache-2.0 (Paper Shaders) | ✅ |
| Light on the edge of the ask box (Home), the Stop button and the message box (Voice Assistant) and the box in the overlay while KOCHERLA works | border-beam 1.4 (part of the UI build, uses no network) | MIT | ✅ |
| Fonts | Geist, part of the UI build; Windows Nirmala UI / Segoe UI for Telugu and Hindi (system, not redistributed) | OFL-1.1 · system | ✅; Noto Sans Telugu/Devanagari (OFL) for Android 📋 (deferred) |
| Music playback | PyAV (FFmpeg) + sounddevice (own player); VLC / MPV evaluated, not needed | BSD-3 (PyAV) · LGPL (FFmpeg) · MIT (sounddevice) | ✅ verified on real speakers 2026-12-28 |
| Music tags and artwork | PyAV (Mutagen not used: GPL-2.0) | BSD-3 | ✅ |
| Music search | SQLite FTS5 (trigram) + own fuzzy ranking for Telugu/Hindi/romanised names | public domain | ✅ |
| Licensed music catalogue | Internet Archive public API (no key); CC / public-domain items only | each item's own licence | ✅ off by default; real search and download tested 2026-12-28 |
| Desktop shell | Tauri 2 (WebView2) | MIT / Apache-2.0 | ✅ Tauri 2.x window built and tested on 2026-12-28 (starts and stops the backend); installer not built yet |

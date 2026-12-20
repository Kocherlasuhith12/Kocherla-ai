# Environment compatibility report

Inspected 2026-12-20 on the development laptop.

| Item | Found | Impact |
|---|---|---|
| CPU | Intel Core i5-1340P, 12 cores / 16 threads, x64 | CPU inference; KOCHERLA uses 8 LLM threads + 4 STT threads |
| RAM | 15.65 GB total; **~4–6 GB available** with normal desktop apps running | One ≤4B LLM + speech models at a time; models unloaded when idle |
| GPU | Intel Iris Xe (driver 31.0.101.5186), no NVIDIA | No CUDA. OpenVINO iGPU path is experimental and **not yet benchmarked** |
| Disk | ~202 GB free on C: | Ample for models |
| OS | Windows 11 Home (build 26300) | Primary target |
| Python | 3.11.9 | Backend + speech |
| Node.js | 24.16.0 / npm 11.13 | Desktop UI (Vite 8, React 19, Tailwind 4) |
| Git | 2.54 | Repository initialised |
| Ollama | 0.40.24, running on 127.0.0.1:11434 | Default engine |
| Ollama models | qwen3:4b (Q4_K_M, thinking-only build), qwen3:8b (Q4_K_M), nomic-embed-text; **added gemma3:4b** | See benchmarks/results/llm-probe-2026-12-20.md |
| llama.cpp / LM Studio / Jan / GPT4All / LocalAI | not installed | Adapters implemented; report "not running" until installed |
| OpenVINO GenAI | not installed | Adapter implemented, experimental |
| Rust / Cargo | **not installed** | **Tauri packaging blocked** until Rust + MSVC build tools are installed |
| Java | 1.8.0_401 only | **Android build blocked**: Android Gradle Plugin needs JDK 17+ |
| Android SDK / Studio | not found | **Android build blocked** |
| Docker | not found | Not required; Open WebUI runs from a Python venv |
| `edge-tts` (global pip) | installed | Cloud TTS (Microsoft) — **deliberately not used** |
| Workspace location | `OneDrive\Desktop\Kocherla` | OneDrive syncs the repo (incl. `.venv`, `node_modules`). **All personal data and models are stored in `%LOCALAPPDATA%\KocherlaAI` instead**, never in OneDrive. Moving the repo out of OneDrive is recommended. |

## Measured on this machine

* `gemma3:4b`: ~12 tokens/s, ~1 s time-to-first-token (warm), ~6 s cold load.
* `qwen3:8b`: ~6 tokens/s, 5.9 GB resident.
* Whisper small INT8 (CTranslate2): ~1.5 s for a 2 s English utterance (RTF ~0.7).
* Telugu Whisper fine-tune INT8: ~2.0 s per utterance (RTF ~0.8).
* Piper medium voices: RTF ~0.04 (1 s of speech in ~40 ms).

Sources: `benchmarks/results/`.

## Constraints that shaped the design

1. ~4 GB free RAM ⇒ default to a 4B model; refuse loads that cannot fit even with the
   page file; warn when tight; unload LLM after 10 idle minutes, STT after 10 minutes
   without a voice session.
2. No GPU ⇒ INT8 speech models, Q4 LLMs, bounded decoding (Whisper loop guards).
3. No Rust/JDK ⇒ desktop app currently runs as a local web app served by the backend;
   Tauri and Android builds are prepared but cannot be compiled here yet.

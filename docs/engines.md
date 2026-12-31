# Inference engines: Ollama, llama.cpp (iGPU) and OpenVINO

Ollama stays the default engine. Two optional engines are now installed, wired in and measured on
this laptop. Neither is needed to run KOCHERLA AI.

| Engine | What it is | How KOCHERLA uses it | Status |
|---|---|---|---|
| Ollama | the default local engine | native API, load/unload, warm-up | ✅ default |
| llama.cpp `llama-server` | official Windows build, CPU or **Vulkan (Intel iGPU)** | OpenAI-compatible adapter (`llamacpp`); the backend can start/stop it | ✅ optional, measured |
| OpenVINO GenAI | Intel's engine, CPU or **iGPU** | `openvino` adapter, in-process | 🧪 optional, measured; Telugu weak with the only ungated model |

## Results (29 December 2026, i5-1340P + Iris Xe, 16 GB, on mains power)

`scripts/bench_llm.py`: 6 questions (2 English, 2 Telugu, 2 Hindi), greedy, up to 160 tokens,
one engine at a time. "Voice prompt" means KOCHERLA's real voice system prompt
(`build_system_prompt`, ~400 tokens), which every voice turn sends. Time to first token is taken
from the first run only, because a repeated identical prompt can be answered from a cache.
Tokens/s are the engines' own counts. Full numbers and replies are in `benchmarks/results/llm-engines-*-2026-12-29.*`.

### gemma3:4b (the default model), the same GGUF file in every engine

| Engine | First token, voice prompt (en / te / hi) | First token, short prompt | Decode tokens/s |
|---|---|---|---|
| Ollama (CPU) | 4.36 / 6.43 / 5.74 s | 0.79–0.86 s | 11.0 |
| llama.cpp CPU | 4.27 / 6.32 / 5.59 s | 0.66–0.82 s | 11.0 |
| **llama.cpp Vulkan (iGPU)** | **2.54 / 2.97 / 2.87 s** | 0.59–0.60 s | 10.9–11.3 |

- With the voice prompt, the iGPU build reaches the first token **1.7–3.5 s sooner** (about half
  the time for Telugu and Hindi). Reading the prompt is what the GPU speeds up. Writing the reply
  is limited by memory speed, so decode is the same (~11 tokens/s) everywhere.
- Same model file, so the replies are close but not identical (GPU arithmetic differs slightly).
  In one Telugu reply the iGPU run echoed a phrase from the prompt's example ("send your code");
  the Ollama run did not. A Telugu rating by a native speaker has not been done.
- Telugu/Hindi script share: 1.0 in Telugu for all three; Hindi 0.94–1.0 (a few Latin words).

### Qwen3-4B: OpenVINO against Ollama

OpenVINO's gemma3-4b export on Hugging Face is gated (it needs a signed-in account that has
accepted Google's terms), so it was not downloaded. The ungated `OpenVINO/Qwen3-4B-int4-ov`
(Apache-2.0, 2.2 GB, SHA-256 checked against Hugging Face) was compared with Ollama's `qwen3:4b`.

| Engine | Load (cold) | First token, voice prompt (en / te / hi) | Decode tokens/s | Reply language |
|---|---|---|---|---|
| OpenVINO CPU | 7.4 s | 2.68 / 4.21 / 2.76 s | 10.9 | ✅ Telugu / Hindi script |
| **OpenVINO iGPU** | 36.6 s first (compile), 5.8 s from cache | **1.08 / 2.09 / 1.51 s** | **12.8** | ✅ Telugu / Hindi script |
| Ollama qwen3:4b | 5.0 s | 2.57 / 4.29 / 2.85 s | 10.1 | ❌ starts with English "thinking" |

These medians include the second question of each language, where Qwen3's system prompt is
reused from the cache (Ollama's gemma3 never reuses it). First questions alone: OpenVINO iGPU
1.6 / 3.1 / 1.9 s, CPU 4.4 / 6.7 / 4.3 s.

- OpenVINO on the iGPU is the fastest engine measured: first token ~2× sooner than the CPU,
  decode ~17 % faster.
- **But Qwen3-4B's Telugu is poor.** Asked how to stay healthy in the rainy season, it answered
  that "sacrifice is needed, reduce abuse". Hindi was understandable but had errors. So OpenVINO
  is not a replacement for gemma3 in Telugu until a better Telugu model is available in OpenVINO
  format.
- Ollama's `qwen3:4b` ignores the "no thinking" switch and writes its reasoning in English,
  which is why it is excluded from voice (`voice_excluded_models`). OpenVINO honours the switch.

## Recommendation

- For faster voice replies with the same model: run **llama.cpp Vulkan** and set it as the default
  engine on the Models page. Measured saving: about 2–3.5 s per Telugu/Hindi voice turn.
- Keep Ollama installed: it remains the default, it serves the embedding model, and llama.cpp
  reuses Ollama's gemma3 file.
- OpenVINO: keep experimental until there is a good Telugu model in OpenVINO format.

## Whole voice turns (29 December 2026, on battery)

Push-to-talk turns with the real models: synthetic speech streamed in real time, one untimed warm-up
turn per engine, and 2 English + 2 Telugu questions, all different. Runs alternated:
llama.cpp, Ollama, llama.cpp. "First audio" is the time from the end of speech to the first reply sound.

| | Ollama | llama.cpp Vulkan (iGPU) |
|---|---|---|
| First audio, English | 12.4–13.3 s | 9.2–10.5 s |
| First audio, Telugu | 20.5–24.1 s | 13.1–20.9 s |
| Model first token, English | 4.9–5.4 s | 3.2–3.5 s |
| Model first token, Telugu | 7.4–10.4 s | 4.3–5.1 s |
| First question after idle (first audio) | 22.1 s (model load) | 12.0–14.5 s (already loaded) |

These are the numbers of 29 December. Newer ones, about 1 s for English, are in `voice-latency.md`.

The voice turn is about 3 s faster in English and about 5 s faster in Telugu. Telugu
speech-to-text (6–9 s, against ~4 s in English) is now the largest part of a Telugu turn. Both
engines got the same mishearings ("ఒక" heard as "జోక"), and Telugu answer quality was weak on both.
From 29 December 2026 this laptop runs llama.cpp managed, with `llamacpp/gemma3:4b` as the default
and Ollama as the fallback (settings in `%LOCALAPPDATA%\KocherlaAI\.env`).

## How to use

### llama.cpp on the iGPU

```powershell
.\.venv\Scripts\python.exe scripts\llama_server.py install --variant vulkan   # 29 MB, SHA-256 checked
```

Then either start it by hand (`scripts\llama_server.py run --model ollama:gemma3:4b`), or let the
backend start and stop it. Put this in `%LOCALAPPDATA%\KocherlaAI\.env`. Both the installed app and a
project checkout read that file. A `.env` in the working folder is read after it and can override it.

```
KOCHERLA_LLAMACPP_MANAGED=true
KOCHERLA_LLAMACPP_VARIANT=vulkan
KOCHERLA_LLAMACPP_MODEL=ollama:gemma3:4b
KOCHERLA_FALLBACK_PROVIDERS=["ollama"]
```

The last line matters. The chosen default engine is saved in the data folder, which every backend on
this computer shares. Without a fallback, a backend that has not started llama.cpp would refuse to
chat. With it, Ollama (also local) answers instead, and the reply's metrics say so (checked).

Then, on the Models page, choose `gemma3:4b` under `llamacpp` → **Set default**.

- It listens on 127.0.0.1:8080 only. The backend refuses any non-loopback address.
- Web pages open in a browser on this computer are refused too (403, since 31 December 2026,
  `--cors-origins localhost`; before that, llama-server's default let any page use the model). Other
  programs on this computer can still use it: it has no password.
- It keeps what it has read (since 31 December 2026): `--swa-full` keeps gemma3's whole prompt instead of a
  sliding window, `-sps 0.5` lets the English, Telugu and Hindi instructions each keep their own slot, and
  `--cache-ram 0` stops it from emptying the other slots. A question's first word comes after about 0.4 s
  instead of 1.1–4 s, with the same graphics memory (3.5 GB). Details: `voice-latency.md`.
- It keeps the model loaded (~3 GB) while the backend runs. On Windows it is tied to the backend
  process, so it closes even if the backend is killed or reloaded (checked).
- llama.cpp is MIT-licensed.

### OpenVINO

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-openvino.txt
.\.venv\Scripts\opt_in_out.exe --opt_out     # OpenVINO ships a usage-telemetry package; turn it off
```

Put an OpenVINO IR text model in `%LOCALAPPDATA%\KocherlaAI\data\models\openvino\<name>\`
(the folder must contain `openvino_model.xml`). `KOCHERLA_OPENVINO_DEVICE` is `GPU` (default),
`CPU` or `AUTO`. The first iGPU load compiles the model (36.6 s), and the result is cached in
`data\cache\openvino`, so later loads take 5.8 s. Image+text exports (`openvino_language_model.xml`) are not supported.
On the iGPU, Intel's graphics compiler may write a `kernel.errors.txt` diagnostic into the working
folder. It appeared once in testing, and generation still finished correctly. Git ignores it.

## Not done

- **Other engines** (LM Studio, Jan, GPT4All, LocalAI) still have only the shared OpenAI-compatible
  adapter. They are not installed here and have not been tested.
- llama.cpp's SYCL build (Intel's other GPU back-end, 178 MB) was not tried. Vulkan already
  uses the iGPU.
- The installer does not bundle llama.cpp or OpenVINO.

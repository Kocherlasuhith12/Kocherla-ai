# Speech recognition engines

KOCHERLA transcribes speech offline with two engines:

- **faster-whisper** (CTranslate2, INT8, MIT licence) always runs the quick language check
  (whisper-base). It also transcribes whenever whisper.cpp is not installed or fails.
- **whisper.cpp** (MIT licence) transcribes when its engine and models are installed. It can shrink
  Whisper's 30 s encoder window to the clip's length (`-ac`, at least 384 frames = 7.7 s), which
  faster-whisper cannot. This makes short commands faster, and Hindi and Telugu were also more
  accurate in the benchmark (see
  [benchmarks/results/whispercpp-commands-2026-12-29.md](../benchmarks/results/whispercpp-commands-2026-12-29.md)).

whisper.cpp starts on the conversation's language while the language check runs. If the check
confirms that language (most turns), its result is used. If the check finds a switch, the clip is
transcribed again in the new language. Each utterance runs `whisper-cli` once; the model loads in
about 0.3 s. whisper-server is not used because it cannot change the window per request. A failure
is logged (`kocherla.stt`) and the turn falls back to faster-whisper; the transcript's `engine`
field says which engine was used.

## Installing whisper.cpp (optional)

Nothing is downloaded automatically. Files go under `%LOCALAPPDATA%\KocherlaAI\data\`:

| File | Source | Check |
|---|---|---|
| `engines\whisper.cpp\b5907-cpu\Release\whisper-cli.exe` (+ DLLs) | `whisper-bin-x64.zip`, ggml-org/whisper.cpp release b5907 | SHA-256 `ecca07b2…db582b`, as published on the release |
| `models\whisper-ggml\ggml-small-q8_0.bin` | huggingface.co/ggerganov/whisper.cpp (MIT) | SHA-256 `49c8fb02…7f779f` |
| `models\whisper-ggml\ggml-te-small-q8_0.bin` | converted from vasista22/whisper-telugu-small @ 717212f9 (Apache-2.0) | see the `.SOURCE.json` file next to it |
| `models\whisper-ggml\ggml-hi-small-q8_0.bin` | converted from vasista22/whisper-hindi-small @ fb4a24af (Apache-2.0) | see the `.SOURCE.json` file next to it |

To convert a fine-tune, use whisper.cpp's `models/convert-h5-to-ggml.py` (v1.7.6) with
`whisper/assets/mel_filters.npz` from openai/whisper, then run `whisper-quantize <in> <out> q8_0`.
The conversion needs torch and transformers; use the Open WebUI venv, not KOCHERLA's.

Model weights are never committed to Git. Check the licences before redistributing them in an
installer: the ggml models are MIT, and the vasista22 fine-tunes are Apache-2.0.

## Settings

| Setting | Default | Meaning |
|---|---|---|
| `stt_engine` | `auto` | `auto` uses whisper.cpp when installed; `faster-whisper` never uses it |
| `stt_cpp_min_ctx` | `384` | smallest whisper.cpp window in encoder frames (50 per second); `0` = full 30 s |
| `stt_threads` | `4` | threads for both engines (4 was fastest on an i5-1340P) |
| `stt_lid_unsure` | `hint` | when the language check is unsure, keep the conversation's language |
| `stt_lid_leave_threshold` | `0.98` | confidence needed to switch away from Telugu or Hindi; their commands are full of English names ("नोटपैड खोलो" scored up to 0.97 English) |

## Measured (2026-12-29, i5-1340P, synthetic commands)

In the app, with the language check, process start and model load included: faster-whisper took
2.8–3.0 s per command and whisper.cpp 1.9–2.2 s. Most of what remains is the 0.7 s language check
(whisper-base, full 30 s window) and about 0.5 s to start whisper-cli and load the model. Ideas
that have not been tried yet: a resident whisper.cpp server with a fixed short window for short
clips, and running the language check with whisper.cpp too.

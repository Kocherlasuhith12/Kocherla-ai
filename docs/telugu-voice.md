# Telugu voice: SYSPIN female (VITS, ONNX)

KOCHERLA's default Telugu voice is `syspin-te-female`. It comes from
[SYSPIN/vits_Telugu_Female](https://huggingface.co/SYSPIN/vits_Telugu_Female) (MIT licence).
It was chosen on 2026-12-20 by the project owner in a blind listening test, as the most
native-sounding of four Telugu voices. The full comparison is in
`benchmarks/results/tts-telugu-comparison-2026-12-20.md`.

If this voice is not installed, KOCHERLA falls back to the Piper voice `te_IN-padmavathi-medium`.

## How it runs

The published model is a 1 GB Coqui TTS training checkpoint. KOCHERLA does not need PyTorch or
Coqui at runtime. The checkpoint is exported **once** to a 114 MB ONNX model, which runs on
onnxruntime (`backend/speech/tts/vits_onnx.py`).

The export writes these files to `%LOCALAPPDATA%\KocherlaAI\data\models\vits\syspin-te-female\`:

| File | Contents |
|---|---|
| `model.onnx` | The VITS generator. Inputs: `input` [1,T] int64, `input_lengths` [1] int64, `scales` [3] float32 |
| `tokenizer.json` | The character vocabulary, cleaner, sample rate (22050 Hz), default scales and test vectors |
| `SOURCE.json` | The repo, revision and licence, plus SHA-256 hashes of the source checkpoint and of `model.onnx` |
| `.verified` | Marks a completed export |

`tokenizer.json` contains the token ids that Coqui itself produced for 18 reference sentences.
Each time the voice loads, KOCHERLA re-tokenises those sentences and **refuses to load the voice
if any id differs**. This guards against a wrong pronunciation caused by a tokenizer mismatch.

## Installing

These steps download about 1 GB and need a separate Python environment with PyTorch and Coqui
TTS, about 2 GB. Only the export uses that environment; it can be deleted afterwards.

```powershell
# 1. Evaluation environment (one time)
$eval = "$env:LOCALAPPDATA\KocherlaAI\tts-eval"
py -3.12 -m venv "$eval\.venv"
& "$eval\.venv\Scripts\python.exe" -m pip install --timeout 60 --retries 5 `
    torch torchaudio --index-url https://download.pytorch.org/whl/cpu
& "$eval\.venv\Scripts\python.exe" -m pip install --timeout 60 --retries 5 coqui-tts torchcodec onnx onnxruntime

# 2. Download the checkpoint at a fixed revision, with SHA-256 verification
$rev = "dbbe1cbbfec4b2fb48f1ab3435142b932eca5766"
$src = "$eval\models\SYSPIN__vits_Telugu_Female"
& "$eval\.venv\Scripts\python.exe" scripts\tts_eval\fetch_file.py SYSPIN/vits_Telugu_Female best_model.pth $src `
    --revision $rev --sha256 f4b915659564f6f42e63e5beea29f48d4b80b3c6931f8d5cdcc2401ff3f5e106
& "$eval\.venv\Scripts\python.exe" scripts\tts_eval\fetch_file.py SYSPIN/vits_Telugu_Female config.json $src --revision $rev

# 3. Export to ONNX
& "$eval\.venv\Scripts\python.exe" scripts\tts_eval\export_vits_onnx.py --src $src --name syspin-te-female `
    --repo SYSPIN/vits_Telugu_Female --revision $rev --license mit
```

Run these from the `kocherla-ai` folder. The export also checks the ONNX model against PyTorch.
On 2026-12-20 the two outputs had the same length, and the largest sample difference was
7.6e-05, with sampling noise turned off.

Then restart the backend. The **Models** page lists the voice as installed. To use a different
Telugu voice, set `KOCHERLA_TTS_VOICE_TE` in `.env`. The UI has no voice picker yet.

## Measured performance

These were measured on an i5-1340P CPU, 4 threads, over the 14 sentences in
`benchmarks/datasets/telugu_tts_sentences.json`.

| | Value |
|---|---|
| Load time | 0.7 s |
| Median real-time factor | 0.16 (1 s of speech takes 0.16 s to make) |
| Intelligibility proxy (Whisper round trip), CER / WER | 0.206 / 0.347 |
| Language ID of the output by STT | 14/14 Telugu |

The CER/WER figures show whether KOCHERLA's own STT recognises the words. They do not measure
naturalness; the listening test decided that. Piper padmavathi scored 0.191 / 0.318 on the same
proxy but was judged less native.

## Limitations

- **Telugu script only.** The voice's vocabulary has almost no Latin letters, so English words
  written in Latin script (for example "meeting") are skipped or mispronounced. In voice mode,
  the system prompt asks the LLM to write English loanwords in Telugu script ("మీటింగ్"). Text
  chat is unaffected.
- **Digits** are not expanded into words, so numbers may be read poorly. Expanding numbers into
  Telugu words is not implemented yet.
- **Slower than Piper** (RTF 0.16 compared with about 0.04). It is still more than six times
  faster than real time, and replies are spoken sentence by sentence.
- One speaker per model. The SYSPIN male voice (also MIT) scored lower on the STT proxy on
  2026-12-20, but it was added to the catalog on 2026-12-29 as `syspin-te-male` for users who
  want a deeper voice. Export it with the same steps, using `SYSPIN/vits_Telugu_Male` at
  revision `cf04058b94123801f7742ebe1b604af160c4f677` (best_model.pth SHA-256
  `214d77ee7bea202b12a2315254d88af601b49ff1d2776a49ad43b933d6d91f32`) and
  `--name syspin-te-male`. ONNX matched PyTorch to 2.7e-05. See "A deeper voice" in
  [user-guide.md](user-guide.md).

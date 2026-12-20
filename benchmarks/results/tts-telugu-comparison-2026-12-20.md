# Telugu TTS voice comparison (2026-12-20)

**Machine:** i5-1340P, 16 GB RAM, CPU only.
**Text:** the 14 sentences in `benchmarks/datasets/telugu_tts_sentences.json`. They include 8
STT test sentences and 6 casual replies with English loanwords.
**Scripts:** `scripts/tts_eval/` (`synthesize.py`, `piper_samples.py`, `make_listening_page.py`).

| Voice | Licence | Engine | Model size | Load s | Median RTF | Intelligibility: CER / WER ¹ |
|---|---|---|---|---|---|---|
| Piper te_IN-padmavathi-medium (current) | CC-BY-4.0 | Piper / ONNX | 61 MB | — | 0.12 ² | **0.191** / 0.318 |
| SYSPIN vits_Telugu_Female | MIT | Coqui VITS / PyTorch | 998 MB checkpoint | 15.2 | 0.40 | 0.211 / 0.372 |
| SYSPIN vits_Telugu_Male | MIT | Coqui VITS / PyTorch | 998 MB checkpoint | 7.5 | 0.37 | 0.273 / 0.432 |
| Meta MMS mms-tts-tel | **CC-BY-NC-4.0** | VITS / transformers | 145 MB | 4.0 | 0.35 | 0.248 / 0.380 |

¹ **What CER/WER measure here.** Each sample was transcribed by KOCHERLA's Telugu STT
(whisper-small, with whisper-te-small for Telugu) and compared with the input text. This shows
whether the words are recognisable. It does **not** measure accent or naturalness, and the STT
has its own errors. These sentences give higher CER than the earlier 8-sentence set (0.053 for
Piper) because of the loanwords and casual phrasing.

² The Piper samples were made while an LLM benchmark was running. Unloaded, Piper measured
about 0.04 earlier.

**SYSPIN and MMS speeds** were measured in PyTorch with 8 threads. Converting them to ONNX,
the runtime KOCHERLA already uses, is expected to be faster. This has not been measured yet.

## Not yet evaluated

| Model | Reason |
|---|---|
| ai4bharat/indic-parler-tts (Apache-2.0, 0.9B) | **gated**: the owner must accept the terms with a Hugging Face account. 3.75 GB |
| ai4bharat/IndicF5 (MIT, 0.4B) | **gated**, and needs a consented reference voice clip |

Both are much larger than VITS and are likely too slow for real-time speech on this CPU. That
has to be measured before any decision.

## Decision (2026-12-20): SYSPIN vits_Telugu_Female

There was no clear winner on the objective proxies. The complaint was a "Kannada-like" accent,
which only a native listener can judge. In the blind test
(`%LOCALAPPDATA%\KocherlaAI\tts-eval\samples\listening_test.html`), the project owner
judged **SYSPIN female** the most native-sounding. It is now KOCHERLA's default Telugu
voice; Piper padmavathi remains the fallback.

It was exported to ONNX (114 MB) and runs on onnxruntime, so the runtime does not need PyTorch.
With sampling noise turned off, the ONNX and PyTorch outputs had the same length and a largest
sample difference of 7.6e-05. The same 14 sentences were measured through KOCHERLA's runtime
(`tts-intelligibility-runtime-syspin-te-female-2026-12-20.*`):

| | PyTorch (evaluation) | ONNX (runtime, 4 threads) |
|---|---|---|
| Load s | 15.2 | 0.7 |
| Median RTF | 0.40 | **0.16** |
| CER / WER | 0.211 / 0.372 | 0.206 / 0.347 |
| Language ID by STT | 14/14 | 14/14 |

The proxy scores are within noise of each other, which is what you would expect if the export
is faithful. See `docs/telugu-voice.md` for how to install it and for its limitations (it does
not speak Latin script; digits are not expanded).

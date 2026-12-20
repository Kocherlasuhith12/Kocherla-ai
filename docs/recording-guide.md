# Recording guide: measuring speech accuracy on real voices

The published speech numbers come from **synthetic** audio: Piper speaks and Whisper
transcribes. Real voices, accents, rooms and microphones are harder. This guide explains how
to record a small real test set and measure it on your machine.

## Consent and privacy

- Only record yourself, or people who have **explicitly agreed** to be recorded for this test.
- Recordings stay on your computer. Keep them in a `recordings/` folder: it is git-ignored and
  must never be committed.
- Delete the recordings when you no longer need them.

## What to record

The sentences are in `benchmarks/datasets/speech_sentences.json`: 8 each in English, Telugu
and Hindi. Read each one naturally, as you would speak to an assistant. Do not read slowly or
over-pronounce.

For a useful first measurement:

1. All 24 sentences, by one speaker, with the laptop's built-in microphone, in a quiet room.
2. *(Better)* The same with a second speaker, and once with background noise (fan, TV).
3. *(Wake phrase)* Say "Hey Kocherla" 20 times at different distances and speeds. Then record
   5–10 minutes of normal room talk without the phrase, to count false wake-ups.

## How to record

Any recorder works: Windows *Sound Recorder*, Audacity, or a phone.
- Formats: WAV, M4A, MP3, OGG and WEBM are all decoded.
- Leave about half a second of silence before and after each sentence.
- Save one file per sentence, e.g. `te_01.wav`, `te_02.wav`, `hi_01.wav`, …

## The transcript file

Next to the audio files, create `transcripts.tsv` (UTF-8). It has one line per file, with
three columns separated by **tabs**: the file name, the language code and the exact sentence.

```
# file	lang	reference text
en_01.wav	en	What is the weather like today?
te_01.wav	te	ఈరోజు వాతావరణం ఎలా ఉంది?
hi_01.wav	hi	आज मौसम कैसा है?
```

Lines starting with `#` are ignored. If you said something slightly different from the
sentence, write down what you **actually said**.

## Run the evaluation

```powershell
.\.venv\Scripts\python.exe scripts\eval_speech.py --mode recordings --dir recordings\speaker1 --stt small
```

For each file it prints the transcription and its character error rate (CER). It then writes
a summary to `benchmarks/results/speech-recordings-small-<date>.md`, with CER, WER,
language-ID accuracy and speed per language.

## Reading the results

| Measure | Meaning | Rough target for a usable assistant |
|---|---|---|
| CER | share of characters wrong | < 0.10 |
| WER | share of words wrong (strict for Telugu, where words are long) | < 0.25 |
| Language ID | detected language was correct | > 95% |
| STT RTF | processing time ÷ audio length | < 1.0 (faster than real time) |

If Telugu or Hindi results are much worse than English, check that `whisper-te-small` and
`whisper-hi-small` are installed (on the AI Models page). Share the `.md` summary, not the
recordings, if you want help tuning.

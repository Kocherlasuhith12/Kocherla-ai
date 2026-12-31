# Speech recognition engines

KOCHERLA transcribes speech offline with two engines:

- **faster-whisper** (CTranslate2, INT8, MIT licence) runs the language check (whisper-base) and
  transcribes whenever whisper.cpp is not installed or fails.
- **whisper.cpp** (MIT licence) transcribes when its engine and models are installed. It can shrink
  Whisper's 30 s encoder window to the clip's length (`-ac`, at least 384 frames = 7.7 s), which
  faster-whisper cannot. This makes short commands faster, and Hindi and Telugu were also more
  accurate in the benchmark (see
  [benchmarks/results/whispercpp-commands-2026-12-29.md](../benchmarks/results/whispercpp-commands-2026-12-29.md)).

When the app starts, it launches resident `whisper-server` processes in the background, one per model
(small, te-small, hi-small, and base for the language check). Each loads its model once and listens
on 127.0.0.1 only, on a free port, with the window fixed at `stt_cpp_min_ctx`. They are tied to a
Windows job object, so they end with the backend even if it is killed. Together they use about
900 MB of RAM. A clip too long for that window (over about 5.7 s) runs `whisper-cli` once with a
larger window instead.

For each utterance, transcription in the conversation's language and the language check (the base
server) run side by side. If the check confirms the language (most turns), the transcription is
used. If it finds a sure switch, the clip is transcribed again in the new language. Any failure is
logged (`kocherla.stt`) and the turn falls back to faster-whisper; the transcript's `engine` field
says which engine was used.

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
| `stt_threads` | `4` | faster-whisper threads (4 was fastest on an i5-1340P) |
| `stt_cpp_threads` | `6` | whisper.cpp transcription threads |
| `stt_cpp_lid_threads` | `4` | whisper.cpp language-check threads (6 + 4 side by side measured fastest) |
| `stt_lid_unsure` | `hint` | when the language check is unsure, keep the conversation's language |
| `stt_lid_leave_threshold` | `0.98` | confidence needed to switch away from Telugu or Hindi; their commands are full of English names ("नोटपैड खोलो" scored up to 0.97 English) |

## Listening until you finish, and ignoring noise

These rules work the same for every speaker. Nothing is trained on one person's voice
(`backend/voice/hearing.py`, `backend/speech/vad.py`).

- **A pause is not the end.** An utterance ends after 1.0 s of silence (it was 0.7 s, which cut
  people off while they thought: "Can you...", "My mobile."). This adds about 0.3 s to each reply.
  Speech-to-text already starts after 0.19 s of silence, and its text is dropped if you go on
  (`voice-latency.md`).
- **Unfinished sentences wait for the rest.** Some transcripts end on a word that needs more:
  - "Can you...", "Open.", "Amma ki", "phone lo";
  - "Open YouTube and", "..., " (a joining word or a trailing comma).

  KOCHERLA then keeps listening for up to 3 s. When you go on, both parts are transcribed together.
  If nothing more comes, it answers what you said. A known command ("Play", "Lock my phone") is
  answered at once, unless it ends in a joining word. Typed text is never held.
- **Background sound is ignored:**
  - less than 0.3 s of clear speech, as counted by the voice detector (a fan, a tap, a click);
  - transcripts made only of tags like "[music]", "[inaudible]", "(fan noise)" or "♪";
  - phrases Whisper invents from noise ("Thanks for watching!", a lone "you"), when there was
    little real speech.

  Each one shows as a notice instead of being answered.
- **Command words Whisper confuses** in real use are corrected: "Log my phone" → "Lock my phone";
  "Player <song> on YouTube" → "Play …".

## Measured (2026-12-29, i5-1340P, 36 synthetic commands, conversation already in that language)

Time from audio to text, language check included:

| | English | Hindi | Telugu |
|---|---|---|---|
| faster-whisper (before) | 2.8–3.0 s | not measured this way | 3.0 s (one clip) |
| whisper-cli per utterance | 1.9–2.2 s | | |
| **resident servers (now)** | **0.81 s** median, 0.83 max | **0.96 s** median, 1.07 max | **1.10 s** median, 3.85 max |
| commands understood | 11/12 | 7/12 | 2/12 |
| language detected right | 12/12 | 12/12 | 12/12 |

Short Telugu commands take 0.65–0.8 s. Longer ones take 1.5–3.2 s, because Telugu script needs many
tokens per word, so a 2.4 s phrase needs about 100 decoder steps. Telugu accuracy on these synthetic
clips is low with either engine. Pitfalls found on the way: without `-nt`, the server decodes with
timestamps and the fine-tunes produce garbage; with `verbose_json`, it runs an extra language pass
(~0.5 s), so only the language check asks for it; and Python's HTTP client needs TCP_NODELAY, or
every request waits ~0.5 s on Nagle and delayed ACK.

# Voice WebSocket protocol (`/ws/voice`)

One socket per assistant window. Client = browser/Tauri webview today; Android will use the
same state machine natively (no socket).

## Client → server

| Frame | Meaning |
|---|---|
| binary | little-endian **int16 PCM, mono, 16 kHz**; any length (server re-frames to 512 samples) |
| `{"type":"config", ...}` | any of: `wake_enabled`, `language` (auto/en/te/hi), `provider`, `model`, `speed` (0.5–2), `barge_in`, `barge_in_threshold`, `barge_in_ms`, `follow_up_s`, `stt_model`, `wake_model`, `save_history`, `max_tokens` |
| `{"type":"ptt_start"}` / `{"type":"ptt_end"}` | push-to-talk; bypasses wake phrase and VAD end-pointing |
| `{"type":"listen"}` | open the listening window now, as after "Hey Kocherla" (the microphone button on Home); a reply that is being spoken stops. It closes after `follow_up_s` seconds without speech. Takes `file` like `text` |
| `{"type":"text","text":"...","file":{"name":"...","text":"...","cut":false}}` | typed input; reply is still spoken. `file` is optional: what `POST /api/attachments` returned. The question is then about that file, so it is not read as a command and not searched on the web |
| `{"type":"interrupt"}` | stop generation and playback |
| `{"type":"playback_done","seq":N}` | client finished playing audio chunk N and has nothing queued |
| `{"type":"confirm","action_id":"...","approve":true}` | approve/deny a pending tool action |
| `{"type":"new_conversation"}` | clear short-term context |

The browser streams microphone audio **only** while: wake phrase enabled and idle, or in
`listening`/`speaking` (follow-ups, barge-in), or push-to-talk is held.

## Server → client

| Frame | Meaning |
|---|---|
| binary `KAUD` + uint32 seq + uint32 sample_rate + int16 PCM | one synthesized sentence, or part of one; play in order, gap-free |
| `ready` | config, installed STT/wake models, voices, memory flag |
| `state` | `idle` / `listening` / `thinking` / `speaking` |
| `vad` | `{speaking: bool}` user speech start/end |
| `wake_check`, `wake` | wake-phrase attempt (heard text, score) / detection |
| `stt` | transcript details incl. model used, language candidates, processing time, RTF |
| `transcript` | final user text + language analysis + response language/style; `file`: the name of the file the question was about |
| `assistant_delta` / `assistant_done` | streamed reply text / final text + measured turn metrics |
| `audio_meta` | text, voice and duration of the next audio frame |
| `tool`, `confirm_required` | tool request/result; pending sensitive action |
| `memory_saved` | a fact the user asked to remember |
| `interrupted` | reason: `barge_in`, `user`, `ptt`, `text`, `call` (the phone stopped ringing, or the talk button was pressed, while the caller was being announced) |
| `notice` | e.g. missing voice → text-only reply, reminders, `key: "call"` (who is calling the phone), `ignored: "ringing"` (see below) |
| `error` | `{where, message}` |

### While the paired phone rings

After KOCHERLA has said who is calling, the state stays `listening` until the ringing stops, for
longer than a follow-up window. Without the wake phrase only call commands, "stop" and "no" are
taken; anything else gives a `notice` with `ignored: "ringing"`, because the microphone may be hearing
the ringtone. Push-to-talk, typed text and "Hey Kocherla, …" take any command. While a call is on,
replies are not followed by a listening window.

## Turn metrics (`assistant_done.metrics`)

`audio_s`, `stt_s`, `stt_rtf`, `stt_language`, `stt_language_p`, `stt_language_model` (the Whisper
model that decided the language; absent when the language was fixed), `provider`, `model`,
`llm_ttft_s`, `llm_load_s` (model loading inside this reply), `prompt_tokens` (length of the
prompt), `cached_tokens` (how many of those the engine had read already), `tokens_per_s`,
`completion_tokens`, `llm_wall_s`, `first_audio_s` (end of user speech → first synthesized audio
ready), `tts_rtf`, `turn_s`. All measured; absent when not measured.

The turn ends after one second of silence, and `first_audio_s` counts from there. `end_silence_s` is
that silence; it is absent for push-to-talk, for typed text, after the wake phrase and for a sentence
that was held for its rest. `stt_ahead` and `llm_ahead` say whether the text and the answer were begun during it, and
`stt_wait_s` is how long the turn still waited for the text. An answer begun early counts its
`llm_ttft_s` from its own start.

A `notice` with `warm` is sent when the reply model was loaded while the user was speaking
(see `voice-latency.md`).

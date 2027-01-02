# Voice WebSocket protocol (`/ws/voice`)

One socket per assistant window. Client = browser/Tauri webview today; Android will use the
same state machine natively (no socket).

## Client → server

| Frame | Meaning |
|---|---|
| binary | little-endian **int16 PCM, mono, 16 kHz**; any length (server re-frames to 512 samples) |
| `{"type":"config", ...}` | any of: `wake_enabled`, `language` (auto/en/te/hi), `provider`, `model`, `speed` (0.5–2), `barge_in`, `barge_in_threshold`, `barge_in_ms`, `follow_up_s`, `stt_model`, `wake_model`, `save_history`, `max_tokens` |
| `{"type":"ptt_start"}` / `{"type":"ptt_end"}` | push-to-talk; bypasses wake phrase and VAD end-pointing |
| `{"type":"mic","on":true,"front":false}` | the page opened or closed its microphone. `on: false` also ends `awake`. `front`: this window is the one to answer (the overlay, while the main window is out of the way). If another window of this computer is awake, it goes on in the window that sends `on: true` |
| `{"type":"hand_over"}` | the overlay, when the main window is back on the screen: it goes on there if that window's microphone is on |
| `{"type":"overlay","main_visible":false}` | the overlay says that it is the overlay, and whether the main window is on the screen: new notifications of the phone are shown in the one that you see |
| `{"type":"listen"}` | open the listening window now, as after "Hey Kocherla" (the microphone button on Home); a reply that is being spoken stops. It closes after `follow_up_s` seconds without speech. Takes `file` like `text` |
| `{"type":"text","text":"...","file":{"name":"...","text":"...","cut":false}}` | typed input; reply is still spoken. `file` is optional: what `POST /api/attachments` returned. The question is then about that file, so it is not read as a command and not searched on the web |
| `{"type":"interrupt"}` | stop generation and playback |
| `{"type":"playback_done","seq":N}` | client finished playing audio chunk N and has nothing queued |
| `{"type":"confirm","action_id":"...","approve":true}` | approve/deny a pending tool action |
| `{"type":"apps","do":"close"\|"end"\|"keep","apps":["..."]}` | the buttons of the system check on the card: the same as saying it. Not for paired devices |
| `{"type":"new_conversation"}` | clear short-term context |

The browser streams microphone audio **only** while: wake phrase enabled and idle, or in
`listening`/`speaking` (follow-ups, barge-in), or push-to-talk is held.

## Server → client

| Frame | Meaning |
|---|---|
| binary `KAUD` + uint32 seq + uint32 sample_rate + int16 PCM | one synthesized sentence, or part of one; play in order, gap-free |
| `ready` | config, installed STT/wake models, voices, memory flag |
| `state` | `idle` / `listening` / `thinking` / `speaking`. `awake`: called by name, it listens on until "take rest" (see below) |
| `vad` | `{speaking: bool}` user speech start/end |
| `wake_check`, `wake` | wake-phrase attempt (heard text, score) / detection |
| `stt` | transcript details incl. model used, language candidates, processing time, RTF |
| `transcript` | final user text + language analysis + response language/style; `file`: the name of the file the question was about |
| `assistant_delta` / `assistant_done` | streamed reply text / final text + measured turn metrics |
| `audio_meta` | text, voice and duration of the next audio frame |
| `tool`, `confirm_required` | tool request/result; pending sensitive action |
| `system_check` | first `{order, text}`: the check begins; then `{item}` for each check as soon as it is done. The whole result follows in `tool` |
| `memory_saved` | a fact the user asked to remember |
| `interrupted` | reason: `barge_in`, `user`, `ptt`, `text`, `call` (the phone stopped ringing, or the talk button was pressed, while the caller was being announced) |
| `notice` | e.g. missing voice → text-only reply, reminders, `key: "call"` (who is calling the phone), `key: "alert"` (KOCHERLA speaks up by itself: low battery, the internet is gone or back, a doorbell, 5 minutes before a reminder), `key: "phone_note"` (new notifications on the phone, one per line; read aloud unless the phone is silent; `reply: true` when one of them can be answered), `ignored: "no_reply"` (see below), `ignored: "ringing"` (see below), `ignored: "echo"` (the microphone heard KOCHERLA read a message) |
| `effect` | `{name, plain}`: play a sound effect now (`alarm`, `reminder`, `notify`, `done`, `error`, `rest`); what is said next waits until it is nearly over. `plain`: the sounds are off, so an alarm or reminder only beeps |
| `sounds` | `{on}`: Sound Sense was turned on or off. Only to windows of this computer, which then open or close `/ws/sounds` (16 kHz PCM16 mono, half a second a message, from a second microphone stream without echo or noise removal). It is refused for paired devices and closes when Sound Sense is off |
| `error` | `{where, message}` |

### Staying awake

Woken by its name, a session is `awake`, and `listening` does not close after `follow_up_s`. It ends with
"take rest" (and the like), with `mic` off, or with `wake_enabled` off. `listen` (the microphone button on Home),
push-to-talk and typed text do not make it awake. `state` is `idle` with `awake: true` while something is in the way: the computer
plays sound, a phone call is on, or the other window is answering. The name is needed then, and it
goes back to `listening` by itself afterwards. A yes or no counts for 120 seconds after the question.

### While the paired phone rings

After KOCHERLA has said who is calling, the state stays `listening` until the ringing stops, for
longer than a follow-up window. Without the wake phrase only call commands, "stop" and "no" are
taken; anything else gives a `notice` with `ignored: "ringing"`, because the microphone may be hearing
the ringtone. Push-to-talk, typed text and "Hey Kocherla, …" take any command. While a call is on,
replies are not followed by a listening window.

### After a message is read out

If it can be answered and the session is not awake, the state stays `listening` for `follow_up_s`. Without the wake phrase
only "reply …", "stop" and "no" are taken; anything else gives a `notice` with `ignored: "no_reply"` and does not
keep the window open.

### While the phone rings because it is looked for

After "where's my phone?", "stop ringing" and "I found my phone" are taken without the wake phrase, as the call
commands are during a call. In a session that is `awake`, "stop" and "found it" are enough.

### During a quiz or a pronunciation exercise

The next words are the answer, for up to two minutes after the question. Speech recognition writes English then, whatever
`language` says. A command is still carried out, and the question stays open. Without an answer the question is asked
once more as a `greeting`, and then the exercise ends. When the other window of this computer takes over, the exercise
goes on there.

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

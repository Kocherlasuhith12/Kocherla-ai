# KOCHERLA AI

**Your Language. Your Intelligence. Your Privacy.**

KOCHERLA AI is a voice-first personal assistant for **English, Telugu and Hindi**, including
mixed speech (Tenglish, Hinglish) and Telugu/Hindi typed in English letters. After the
one-time model downloads, it runs entirely on your own computer: no cloud services, no paid
APIs and no account. Your conversations and memories stay on the machine.

> **Status: working prototype (Windows; CPU, or the Intel iGPU through llama.cpp).** The voice
> pipeline works end to end and is tested offline. Speech accuracy has so far been measured on
> **synthetic** speech only.
>
> - **Installer:** a Windows installer (Tauri + a frozen backend) installs it without Python.
>   Ollama and the speech models are installed separately
>   ([docs/desktop-app.md](docs/desktop-app.md)). Don't share it until the licence questions
>   below are settled.
> - **Android:** the **Android Companion** app, which lets KOCHERLA control your phone, is
>   experimental and has been tested on one phone. KOCHERLA itself does not run on Android yet.
>
> See [docs/roadmap.md](docs/roadmap.md).

## What it does

- **Talk to it.** Say *"Hey Kocherla"*, or hold **Space**, then speak. It listens, thinks
  and answers aloud in the language you used. Talk over it to interrupt. After it answers,
  it keeps listening for a follow-up for 8 seconds.
- **Offline speech in three languages.** Speech is transcribed with Whisper, using
  Telugu- and Hindi-specific models where installed, and spoken with Piper voices.
- **A local LLM.** Ollama `gemma3:4b` is the default. llama.cpp (also on the Intel iGPU, measured
  faster), LM Studio, Jan, GPT4All and LocalAI are supported through one adapter, and OpenVINO is
  experimental ([docs/engines.md](docs/engines.md)). The router
  never falls back to a cloud API.
- **Personal memory.** Say *"remember that …"*. It stores memories in a local SQLite
  database, where you can review, edit, delete, export or erase them, or switch memory
  off.
- **Device actions with permission.** Anything sensitive asks for confirmation first, every
  action is logged, and it has no shell access. It can:
  - tell the time, do calculations, take notes, keep a to-do list, and set reminders, timers
    and alarms;
  - open apps from an allow-list, and search, open or move files inside folders you approve;
  - control the volume, brightness and windows, and type into an app;
  - send WhatsApp messages to saved contacts (always read back and confirmed first);
  - play YouTube and Spotify (with your own free key or account), and open Gmail drafts;
  - answer from web search, news and weather (internet, off by default);
  - give a daily briefing: a greeting, your tasks and the news.

  A reply says an action worked only when the result was checked.
  See [docs/actions.md](docs/actions.md).
- **Reads your screen.** *"Read this"* reads the window you were using aloud, and *"what's on
  my screen?"* summarises it. It uses the text recognition built into Windows, on the PC, and
  nothing is saved.
- **Music Hub.** Plays the songs on your computer by voice or from the Music page: search in
  English, Telugu or Hindi (spelling needn't be exact), playlists, favourites, queue, shuffle,
  repeat, a separate music volume and media keys. The music fades while you talk to it.
  If you turn it on, it can also find free, Creative Commons music on the Internet Archive and
  download it with its licence. It never downloads from YouTube or Spotify, which only open in
  your browser. See [docs/music-hub.md](docs/music-hub.md).
- **From an iPad or phone browser (optional).** Use KOCHERLA from an iPad or phone on the same
  Wi-Fi, over an encrypted connection. Only devices you pair can connect, and it is off by
  default. See [docs/ipad.md](docs/ipad.md).
- **Control your Android phone (experimental).** With the **KOCHERLA Companion** app, say *"unlock
  my phone"*, *"lock my phone"*, *"open YouTube on my phone"* or *"what's my phone battery"*, in
  any of the three languages.
  - KOCHERLA never stores or types your PIN. Unlocking relies on Android's own Extend Unlock
    (Smart Lock) or face unlock.
  - It works even when the PC is on the phone's own hotspot.
  - See [docs/android-companion.md](docs/android-companion.md).
- **Uses less memory.** The Telugu and Hindi speech models load on first use and unload after 5
  idle minutes. When KOCHERLA runs llama.cpp itself, the language model can also sleep when idle
  (Settings → Memory (RAM) saver).
- **Open WebUI workbench (optional).** For text chat, RAG over documents and model
  experiments, an unmodified [Open WebUI](https://github.com/open-webui/open-webui) can run
  alongside it, using KOCHERLA's models, speech and tools. See
  [integrations/openwebui](integrations/openwebui/README.md).

## Measured on the development laptop

The development laptop has an Intel i5-1340P, 16 GB RAM and no GPU acceleration.

| Language | Character error rate | Seconds per sentence |
|---|---|---|
| English | 2.6% | 3.1 |
| Telugu | 5.3% | 1.9 |
| Hindi | 8.6% | 1.7 |

- Language detection was 100% correct in all three languages.
- Wake phrase: 8 of 9 synthetic positives detected, 0 of 5 false accepts.
- Fully offline spoken turn with a cold model: 15 s to the first spoken words. A warm run is
  expected to be much faster but has not been measured yet.
- Speech to text with whisper.cpp: the median for short commands was 0.81 s in English, 0.96 s in
  Hindi and 1.10 s in Telugu ([docs/speech.md](docs/speech.md)).

These figures come from **synthetic** speech: the test sentences are spoken by Piper and
transcribed by Whisper. Real voices will score worse. Details are in
[benchmarks/results](benchmarks/results) and
[docs/compatibility-matrix.md](docs/compatibility-matrix.md).

## Requirements

- Windows 10 or 11, 16 GB RAM recommended. Models take about 5 GB of disk.
- Python 3.11, Node.js 20 or later, and [Ollama](https://ollama.com).
- A microphone, and Chrome or Edge.
- Optional, for the Android Companion: an Android 8.0 or later phone. Building the app needs
  Java 17 and the Android SDK (platform 35); see
  [docs/android-companion.md](docs/android-companion.md#building-the-app).

## Quick start

```powershell
# 1. Get a language model (3.3 GB, one time)
ollama pull gemma3:4b

# 2. Install dependencies and build the UI (needs internet once)
.\scripts\start.ps1 -Setup

# 3. Download speech models. Downloads are verified against pinned checksums.
.\.venv\Scripts\python.exe scripts\download_speech_models.py --list
.\.venv\Scripts\python.exe scripts\download_speech_models.py whisper-small whisper-base `
    te_IN-padmavathi-medium hi_IN-priyamvada-medium en_US-lessac-medium

# 4. Run it, then open http://127.0.0.1:8765
.\scripts\start.ps1
```

Or build the desktop window once (needs Rust; see [docs/desktop-app.md](docs/desktop-app.md))
and double-click it: `cd apps\desktop; npm run tauri build`.

You can also download speech models from the **AI Models** page in the app.

The Telugu and Hindi recognition models (`whisper-te-small`, `whisper-hi-small`) are
converted locally from Hugging Face, which needs `torch` and `transformers`. See
[scripts/convert_hf_whisper.py](scripts/convert_hf_whisper.py). Without them, Telugu
recognition falls back to generic Whisper, which is much worse (see the benchmarks).

Data and models are stored in `%LOCALAPPDATA%\KocherlaAI\data`, outside the repository and
outside OneDrive. To change settings, copy [.env.example](.env.example) to `.env`.

For development with hot reload, run `.\scripts\dev.ps1`. It starts the API with
`--reload` and Vite on http://localhost:5173.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest                     # unit tests, no models needed
.\.venv\Scripts\python.exe -m pytest -m integration      # real gemma3:4b via Ollama
.\.venv\Scripts\python.exe -m pytest tests/offline -m offline -v -s   # network blocked, real models
.\.venv\Scripts\python.exe -m pytest tests/integration/test_music_hub_real.py -m "device or online"  # real speakers; real Internet Archive
cd apps/desktop; npm test                                  # frontend helper tests
cd apps/android; .\gradlew.bat testDebugUnitTest          # Android Companion unit tests (needs JAVA_HOME = Java 17)
```

Integration and offline tests use the real models, never mocked responses. They are skipped
when the models are not installed.

Speech benchmarks are run with
`scripts/eval_speech.py --mode roundtrip | recordings | wake`.

## Repository layout

```
apps/desktop/        React 19 + TypeScript + Tailwind 4 voice UI (Vite), Tauri desktop window
apps/android/        KOCHERLA Companion: Kotlin app that lets KOCHERLA control your phone
backend/
  api/               REST, voice WebSocket, OpenAI-compatible /v1, OpenAPI tool server
  actions/           device actions: media, windows, typing, WhatsApp, Spotify, screen reading
  inference/         provider interface, Ollama / OpenAI-compatible / OpenVINO, router
  multilingual/      language and script detection, response-language policy
  speech/            VAD, Whisper STT, Piper TTS, wake phrase, sentence segmenter
  voice/             voice session state machine, intents, spoken templates
  memory/            SQLite store: memories, conversations, notes, reminders, audit
  music/             Music Hub: local library, playlists, queue, media keys
  lan/               iPad and phone access: HTTPS listener, pairing, home certificate authority
  phone/             Android Companion: connection hub, phone commands, voice intents
  evaluation/        metrics for the speech benchmarks
  tools/             permissioned tool registry
  monitoring/        CPU/RAM/latency metrics (real values only)
  security/          localhost guard and API token
integrations/openwebui/  optional workbench launcher
benchmarks/          datasets and measured results
scripts/             setup, start, model download/conversion, evaluation
tests/               unit, integration, offline
docs/                architecture, ADRs, API, voice protocol, guides
```

## Documentation

- [User guide](docs/user-guide.md) · [Recording guide](docs/recording-guide.md) ·
  [Privacy policy](docs/privacy-policy.md)
- [Architecture](docs/architecture.md) · [Decisions (ADRs)](docs/adr/README.md) ·
  [Roadmap](docs/roadmap.md) · [Compatibility matrix](docs/compatibility-matrix.md)
- [REST API](docs/api.md) · [Voice WebSocket protocol](docs/voice-protocol.md) ·
  [Environment report](docs/environment-report.md)
- [Actions](docs/actions.md) · [Music Hub](docs/music-hub.md) · [Speech engines](docs/speech.md) ·
  [LLM engines](docs/engines.md) · [Desktop app and installer](docs/desktop-app.md)
- [iPad and phone browser access](docs/ipad.md) ·
  [Android Companion app (phone control, experimental)](docs/android-companion.md) ·
  [Android plan (on-device, deferred)](docs/android-plan.md)

## Security

- The main service listens on `127.0.0.1` only.
- Requests must come from a loopback host. Browsers need an allowed origin; other clients
  need the per-install token stored in `<data>/api_token`.
- **iPad and phone access is off by default.** When you turn it on, a second, HTTPS-only
  listener opens on the home network (port 8766).
  - Only paired devices can use it. Pairing uses a one-time code that lasts 5 minutes.
  - Its certificate comes from a home certificate authority limited to home-network addresses.
  - The sharing and phone-control settings can only be changed on the PC itself.
- **The Android Companion** accepts only the PC's own certificate (pinned at pairing) and a
  fixed list of commands, which both sides check.
  - It never stores, sends or types your PIN.
  - **Emergency disconnect** on the PC cuts the phone off at once.
- Every action is written to a local audit log.
- Retrieved documents, memories and screen text are treated as data, never as instructions.

See [ADR-0006](docs/adr/README.md#adr-0006--local-api-security).

**Why there is no `docker-compose.yml`:** the assistant needs the host microphone, speakers
and local hardware. Docker is not installed on the target machine, and containers would add
weight without any benefit for a single-user desktop app.

## Licences

The KOCHERLA AI source code is © 2026 Kocherlasuhith12, all rights reserved (see
[LICENSE](LICENSE)).

Third-party components and models have their own licences; see
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). The Android Companion app uses OkHttp,
ZXing / zxing-android-embedded and AndroidX Core, all under Apache-2.0. Several of them restrict commercial use or
redistribution:
- The default Hindi and English voices are non-commercial.
- Gemma is covered by the Gemma Terms of Use.
- Open WebUI must keep its branding.

No model weights are included in this repository.

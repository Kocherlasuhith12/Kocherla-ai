# KOCHERLA AI — system architecture

KOCHERLA AI is a **voice-first, offline** personal assistant for English, Telugu and Hindi
(including romanised and code-mixed speech). Everything runs on the user's device.

## 1. Layers

```mermaid
flowchart TB
    subgraph Clients
        UI["KOCHERLA desktop UI<br/>(React · voice orb · settings)"]
        OW["Open WebUI workbench<br/>(text chat · RAG · model experiments)"]
        AND["Android app (planned)<br/>Kotlin · Compose · on-device runtime"]
    end
    subgraph Core["KOCHERLA core service · FastAPI · 127.0.0.1:8765"]
        G["LocalGuard<br/>Host / Origin / token checks"]
        VS["Voice session<br/>state machine · barge-in"]
        API["REST /api · OpenAI-compatible /v1 · tools-api"]
        ML["Multilingual<br/>script + romanised detection · policy"]
        R["Inference router<br/>health · memory · fallback · cancel"]
        ST["Speech<br/>Silero VAD · Whisper INT8 · Piper"]
        WW["Wake phrase<br/>“Hey Kocherla”"]
        MEM["Memory store<br/>SQLite + FTS5"]
        T["Tool registry<br/>allow-list · confirmations · audit"]
        MON["Monitor<br/>measured metrics only"]
        MH["Music Hub<br/>library index · player · licensed providers"]
    end
    subgraph Engines["Local inference engines (loopback only)"]
        O[Ollama]
        L[llama.cpp server]
        LM[LM Studio]
        J[Jan]
        GA[GPT4All]
        LA[LocalAI]
        OV["OpenVINO GenAI<br/>(experimental)"]
    end
    UI -- "WebSocket /ws/voice<br/>16 kHz PCM ↔ events + TTS audio" --> G
    UI -- REST --> G
    OW -- "/v1 chat · /v1/audio · tools-api<br/>(bearer token)" --> G
    OW -- direct --> O
    G --> VS & API
    VS --> ST & WW & ML & R & MEM & T & MON
    API --> ML & R & MEM & T & ST & MON & MH
    T --> MH
    R --> O & L & LM & J & GA & LA & OV
```

## 2. Voice turn (the MVP path)

```mermaid
sequenceDiagram
    participant B as Browser (mic + speakers)
    participant S as VoiceSession
    participant V as Silero VAD
    participant W as Whisper (base/small/te/hi)
    participant R as Router → Ollama gemma3:4b
    participant P as Piper (en/te/hi voice)
    B->>S: PCM frames (only after user pressed Start)
    S->>V: 32 ms frames
    V-->>S: pause (0.19 s) ⇒ text and answer begun, dropped if speech goes on
    V-->>S: end of utterance (1.0 s of silence)
    alt idle + wake enabled
        S->>W: whisper-base, prompt "Hey Kocherla."
        W-->>S: "Hey Kocherla, what time is it?"
        Note over S: fuzzy match ⇒ wake; command present ⇒ continue
    end
    S->>W: language ID (en/te/hi only) → language-specific model
    W-->>S: transcript + language
    S->>S: intent? (time, apps, notes, reminders, remember, yes/no)
    S->>R: system prompt (voice style, reply language, memories) + history
    loop streaming tokens
        R-->>S: tokens
        S->>S: sentence segmenter (। . ? ! , clause; first words sooner)
        S->>P: sentence or its first part → PCM
        P-->>S: audio
        S-->>B: KAUD frame (played gap-free)
    end
    B-->>S: playback_done ⇒ listening without the wake phrase (until “take rest”, or 8 s if not called by name)
    Note over B,S: User speech while speaking ⇒ barge-in: cancel LLM + TTS, listen
```

States: `idle → listening → thinking → speaking → listening → idle`. Called by name, a session is
`awake`: it stays in `listening` until "take rest" (`rest_command` in `backend/voice/app_commands.py`),
and is `idle` in between only while the computer plays sound, the user is on a phone call or the other
window answers (`_stays_awake` in `backend/voice/session.py`). Of the main window and the overlay, one is awake at a time.

## 3. Key design decisions

| Concern | Decision | ADR |
|---|---|---|
| Engine independence | `InferenceProvider` interface; one OpenAI-compatible adapter covers 5 engines | 0001 |
| Reuse vs build | Open WebUI for text chat/RAG/model UI; custom code only for voice, memory, tools, routing | 0002 |
| Default LLM | `gemma3:4b` chosen by measurement | 0003 |
| Wake word | ASR-based phrase spotting until a trained KWS model exists | 0004 |
| Speech | faster-whisper INT8 + language-specific fine-tunes; Piper voices | 0005 |
| Security | Loopback bind, Host/Origin/token guard, no shell tool; one security center for devices, permissions and the emergency stop ([security.md](security.md)) | 0006 |
| Desktop packaging | Local web app now; Tauri once Rust is installed | 0007 |
| Android | Native Kotlin, llama.cpp/LiteRT-LM on device, no desktop dependency | 0008 |

## 4. Data and privacy

* `%LOCALAPPDATA%\KocherlaAI\data\` — `kocherla.db` (memories, voice conversations,
  notes, reminders, audit log, security events, settings; saved API keys encrypted), `api_token`, `models/` (Whisper, Piper).
* Microphone audio is processed in memory and never written to disk.
* Network access: only explicit model downloads. No telemetry.
* Open WebUI keeps its own data in `%LOCALAPPDATA%\KocherlaAI\openwebui\data`.

## 5. Resource management (16 GB, CPU-only)

* LLM: `keep_alive=10m` (Ollama unloads after idle), 8 threads, 4K context.
* Router refuses a load that cannot fit in RAM + page file; warns when RAM is tight.
* Whisper: INT8, 4 threads, loaded on first use, unloaded after 10 idle minutes with no
  voice session. Decoding is bounded (`max_new_tokens` ∝ audio length, no-repeat n-grams)
  so a hallucination loop cannot stall the assistant.
* Piper: ~64 MB per voice, loaded lazily.

## 6. Repository map

| Path | Purpose |
|---|---|
| `backend/inference` | provider interface, adapters, router, `<think>` stripper |
| `backend/multilingual` | language detection, response-language policy |
| `backend/speech` | VAD, STT, TTS, wake phrase, segmenter, model catalog/downloads |
| `backend/voice` | voice session state machine, intents, spoken templates |
| `backend/memory` | SQLite store |
| `backend/tools` | permission-controlled tools |
| `backend/security` | localhost guard, security center, encrypted keys ([security.md](security.md)) |
| `backend/music` | Music Hub: library index, text matching, providers, licensed downloads, music intents, media keys ([music-hub.md](music-hub.md)) |
| `backend/api` | REST, OpenAI-compatible API, tool server, WebSocket |
| `apps/desktop` | React UI |
| `integrations/openwebui` | workbench launcher + guide |
| `scripts` | dev launcher, downloads, conversions, evaluations |
| `benchmarks` | datasets + measured results |
| `tests` | unit (no network) and integration (real models) |

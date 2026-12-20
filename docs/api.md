# KOCHERLA AI local API

Base URL `http://127.0.0.1:8765`. Interactive OpenAPI docs: `/docs` (same auth rules).

## Authentication

| Caller | How |
|---|---|
| KOCHERLA UI (same origin) | automatic (`Sec-Fetch-Site: same-origin`) |
| Vite dev server | allowed origin `http://127.0.0.1:5173` |
| Other local programs (Open WebUI, scripts) | `Authorization: Bearer <token>`; token in `%LOCALAPPDATA%\KocherlaAI\data\api_token` |

Requests with a non-loopback `Host`, or a foreign `Origin`, get `403`.

## REST (`/api`)

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/status` | engines, default model, speech readiness, memory flag |
| GET | `/api/providers[?refresh=true]` | engines + capabilities + health |
| GET | `/api/models` | LLMs from all running engines |
| GET | `/api/models/{provider}/{model}/details` | Ollama details (quantisation, context, licence line) |
| POST | `/api/models/load` / `/api/models/unload` | `{provider, model}`; load refuses if RAM is insufficient (409) |
| PUT | `/api/models/default` | `{provider, model}` |
| GET | `/api/speech/models` | speech catalog, licences, install state, download progress |
| POST | `/api/speech/models/{id}/download` / `/cancel` | explicit, verified download |
| DELETE | `/api/speech/models/{id}?confirm=true` | delete model files |
| POST | `/api/speech/transcribe` | multipart `file`, optional `language` (en/te/hi), `model` |
| POST | `/api/speech/speak` | `{text, language?, voice?, speed?}` → `audio/wav` |
| PUT | `/api/speech/voices` | `{en?, te?, hi?}` default voice per language |
| POST | `/api/language/detect` | `{text, previous?}` → language, script, transliterated, code_switched |
| GET/POST | `/api/memory` | list / add `{text, category: fact|preference, ttl_days?}` |
| PUT/DELETE | `/api/memory/{id}` | edit / delete |
| PUT | `/api/memory-settings` | `{enabled}` |
| GET | `/api/conversations[?q=]`, `/api/conversations/{id}` | voice conversation history |
| DELETE | `/api/conversations/{id}` | delete one |
| GET | `/api/tools` | tools, approved folders, enabled apps |
| POST | `/api/tools/request` | `{tool, args}` → result or `needs_confirmation` + `action_id` |
| POST | `/api/tools/confirm` | `{action_id, approve}` |
| PUT | `/api/tools/settings` | `{approved_folders?, enabled_apps?}` |
| GET | `/api/tools/audit` | audit log |
| GET | `/api/notes`, `/api/reminders` | local notes / reminders |
| GET | `/api/system` | live CPU/RAM/battery, engine memory, loaded models |
| GET | `/api/metrics` | measured voice-turn latencies (medians, p90) and recent errors |
| GET | `/api/privacy/export` | all local data as JSON |
| POST | `/api/privacy/erase?confirm=ERASE` | delete conversations, memories, notes, reminders, audit log |

## OpenAI-compatible (`/v1`)

| Path | Notes |
|---|---|
| `GET /v1/models` | `kocherla-auto` + `<provider>/<model>` |
| `POST /v1/chat/completions` | streaming (SSE) and non-streaming; KOCHERLA system prompt (reply-language policy + memories) is prepended |
| `POST /v1/audio/transcriptions` | Whisper; `model` `whisper-small` etc. |
| `POST /v1/audio/speech` | Piper; `voice` = voice id or anything else for automatic per-script choice; `response_format` mp3/wav/opus/aac/pcm |

## Tool server (`/tools-api`)

OpenAPI spec at `/tools-api/openapi.json`. Operations: `get_time`, `calculate`, `system_info`,
`create_note`, `set_reminder`, `open_app` (confirmation required), `remember`, `recall`.

## Voice WebSocket (`/ws/voice`)

See `docs/voice-protocol.md`.

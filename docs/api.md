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
| GET | `/api/speech/voices` | `{gender, voices, profiles: {male, female}}`; each profile has its voices, `pitch`, `bass_db` and which voices are installed |
| PUT | `/api/speech/voices` | `{en?, te?, hi?}` voice per language for the active profile (male or female) |
| PUT | `/api/speech/gender` | `{gender: "male" \| "female"}` switches all languages to that voice set; saved |
| POST | `/api/language/detect` | `{text, previous?}` → language, script, transliterated, code_switched |
| GET/POST | `/api/memory` | list / add `{text, category: fact|preference, ttl_days?}` |
| PUT/DELETE | `/api/memory/{id}` | edit / delete |
| PUT | `/api/memory-settings` | `{enabled}` |
| GET | `/api/conversations[?q=]`, `/api/conversations/{id}` | voice conversation history |
| DELETE | `/api/conversations/{id}` | delete one |
| POST | `/api/attachments[?lang=]` | the file itself as the body, its name percent-encoded in `X-File-Name` → `{name, text, cut}`: the beginning of its text, read in memory and not kept. PDF, .docx, plain text and pictures up to 20 MB. 413 too large, 415 cannot be read, 422 no text in it, 423 locked with a password |
| GET | `/api/tools` | tools, approved folders, enabled apps |
| POST | `/api/tools/request` | `{tool, args}` → result or `needs_confirmation` + `action_id` |
| POST | `/api/tools/confirm` | `{action_id, approve}` |
| PUT | `/api/tools/settings` | `{approved_folders?, enabled_apps?}` |
| GET | `/api/tools/audit` | audit log |
| GET | `/api/notes`, `/api/reminders` | local notes / reminders |
| GET | `/api/alerts` | `{on}`: does KOCHERLA speak up by itself (low battery, no internet, 5 minutes before a reminder)? Changed with the tool `alerts_set` `{on}` |
| GET | `/api/system-check` | the last system check: `{checks: [{id, state, value, n?}], apps: [{name, why, minutes, mb}], apps_mb, at}`, or `{}`. Made with the tool `system_check`; apps are closed with `apps_close` and `apps_end` `{apps: [name]}`, which need a confirmation. Not for paired devices |
| GET | `/api/sounds` | the sound effects (`backend/effects.py`): `{on, files: {name: mark}, folder}`; the mark changes when the file does |
| PUT | `/api/sounds` | `{on}`: turn them on or off |
| GET | `/api/sounds/{name}` | the user's own sound file: `wake`, `start`, `alarm`, `reminder`, `notify`, `done`, `error`, `rest` or `click`; 404 without one |
| GET | `/api/sound-sense` | Sound Sense on this computer: on, listening, model installed, doorbell learned, whistles, fan, temperature, last heard. Changed with the tools `sound_…`. Not for paired devices |
| GET/POST | `/api/tasks[?include_done=true]` | list / add `{text}`; `started_at` is set while a task is in progress |
| PATCH/DELETE | `/api/tasks/{id}` | change `{text?, status?: "todo" \| "doing" \| "done"}` / delete |
| GET/POST | `/api/expenses[?period=this_month]` | total, by category and every expense of `today`, `yesterday`, `this_week`, `last_week`, `this_month`, `last_month` or `this_year` / add `{amount, what?, category?}` in rupees; without a category it is found from `what` |
| GET | `/api/expenses/category?what=petrol` | the category that a thing belongs to |
| DELETE | `/api/expenses/{id}` | delete one expense |
| GET | `/api/system` | live CPU/RAM/battery, engine memory, loaded models |
| GET | `/api/metrics` | measured voice-turn latencies (medians, p90) and recent errors |
| GET | `/api/privacy/export` | all local data as JSON |
| POST | `/api/privacy/erase?confirm=ERASE` | delete conversations, memories, notes, reminders, expenses, quiz results, audit log, security events, pairing history |

## Security (`/api/security`)

For this computer only: refused on the home-network listener, whatever the device. Details in
[security.md](security.md).

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/security/status` | light: `level` (ok, attention, stopped), new alerts, number of connected devices |
| GET | `/api/security/overview` | everything the Security page shows |
| POST | `/api/security/events/seen` | mark all alerts as seen |
| POST | `/api/security/stop` / `/resume` | emergency stop; turn automation back on |
| POST | `/api/security/devices/{id}/disconnect` / `/allow` | keep a paired device out; let it in again |
| PUT | `/api/security/devices/{id}/permissions` | `{voice?, actions?, data?, settings?}` for a paired browser |
| DELETE | `/api/security/sessions/{id}` | close one connection of a paired device |
| PUT | `/api/security/permissions` | `{<kind of action>: "allow" \| "ask" \| "block"}` |
| PUT | `/api/security/policies` | `{show_alerts?, speak_alerts?, watch_sensors?, remove_unused_days?}` |
| DELETE | `/api/security/credentials/{name}` | forget a saved key |
| POST | `/api/security/local-key/renew` | a new `api_token`; the old one stops working at once |

An action that these settings refuse returns `status: "error"` from `/api/tools/request` with the code
`automation_stopped`, `permission_blocked` or `device_not_allowed`. On the home network, a paired
browser gets `403` for requests its permissions do not cover.

## Music Hub (`/api/music`)

Same protection as the rest of `/api`. Details in [music-hub.md](music-hub.md).

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/music/status` | player state, current track, position, volume, shuffle, repeat, library stats |
| GET | `/api/music/library?q=&artist=&album=&genre=&language=&favourites=&limit=&offset=` | browse / fuzzy search the library |
| GET | `/api/music/facets` | artists, albums, genres, languages (for filters) |
| GET | `/api/music/duplicates` | groups of duplicate files |
| GET | `/api/music/recent` | recently played |
| POST | `/api/music/scan` | rescan the music folders now |
| GET | `/api/music/tracks/{id}`, `/api/music/art/{id}` | one track; its artwork |
| POST | `/api/music/tracks/{id}/favourite` | `{favourite}` |
| POST | `/api/music/play` | `{query?, language?, favourites?, playlist?, shuffle?}` (local first, then online if enabled), or `{track_ids, start?, shuffle?}`; `verified` says whether audio started |
| POST | `/api/music/control` | `{action: pause|resume|stop|next|previous|play_queue}` |
| POST | `/api/music/seek`, `/volume`, `/mode` | `{position_s}`, `{level}` (0-100, music only), `{shuffle?, repeat?: off|all|one}` |
| GET/POST | `/api/music/queue` | the queue; add `{track_ids, play_next?}` |
| POST | `/api/music/queue/move`, `/queue/jump/{pos}`, `/queue/clear` | reorder `{from_pos, to_pos}`; play from a position; clear upcoming |
| DELETE | `/api/music/queue/{pos}` | remove one |
| GET/POST | `/api/music/playlists` | list; create `{name}` |
| GET/PATCH/DELETE | `/api/music/playlists/{id}` | tracks; rename `{name}`; delete |
| POST/DELETE | `/api/music/playlists/{id}/tracks[/{pos}]` | add `{track_ids}`; remove one |
| GET/PUT | `/api/music/settings` | online, downloads, download folder, size limit, monitor, media keys (changes are audited) |
| GET | `/api/music/online/search?q=` | Internet Archive + YouTube candidates with licence; 409 if Online music is off |
| POST | `/api/music/downloads` | `{provider, item_id}` from an earlier search; 409 if Downloads is off, 400 if the licence or source forbids it |
| GET/DELETE | `/api/music/downloads[/{id}]` | download jobs; cancel |
| GET | `/api/music/providers` | providers and what each may do |

**WebSocket `/ws/music`:** sends `{"type":"status", ...}` when the player changes and
`{"type":"downloads", ...}` when a download progresses. Same host and origin checks as `/ws/voice`.

## OpenAI-compatible (`/v1`)

| Path | Notes |
|---|---|
| `GET /v1/models` | `kocherla-auto` + `<provider>/<model>` |
| `POST /v1/chat/completions` | streaming (SSE) and non-streaming; KOCHERLA system prompt (reply-language policy + memories) is prepended |
| `POST /v1/audio/transcriptions` | Whisper; `model` `whisper-small` etc. |
| `POST /v1/audio/speech` | Piper; `voice` = voice id or anything else for automatic per-script choice; `response_format` mp3/wav/opus/aac/pcm |

## Tool server (`/tools-api`)

OpenAPI spec at `/tools-api/openapi.json`. Operations: `get_time`, `calculate`, `system_info`,
`create_note`, `set_reminder`, `open_app` (approved apps only; opens without asking), `remember`, `recall`.

## Voice WebSocket (`/ws/voice`)

See `docs/voice-protocol.md`.

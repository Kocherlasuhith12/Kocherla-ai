# Actions: device automation in KOCHERLA

KOCHERLA can act on the computer: play local music, control the volume, open and close apps,
open YouTube or Spotify, set timers and alarms, and run routines. Commands work by voice or
typed, in English, Telugu or Hindi, in native script, romanised, or mixed.

Status on 2026-12-20: **Windows only**. Android automation, smart-home control and Spotify
playback control through its API are not built yet (see [Not yet built](#not-yet-built)).

## How a command is handled

```
text (from STT or typed)
  └─ intent router (backend/actions/router.py)
       1. core intents: stop, yes/no, remember, notes, reminders, time, weather, calculator, open app
       2. routine triggers: "good morning", "coding mode on", "స్టడీ మోడ్ ఆన్ చేయి"
       3. device command rules: backend/actions/commands.py
       4. multi-step: "set volume to 30 and play some music" (every part must match a rule)
       5. optional local-LLM classifier (OFF by default, see below)
  └─ action engine (backend/tools/registry.py)
       validate arguments against the action's schema
       check permissions (enabled apps, online settings)
       ask for confirmation when needed, once per command or routine
       run, then verify the effect
       write everything to the audit log
  └─ spoken reply (backend/actions/phrases.py), in the user's language
```

Anything the router does not recognise as a command goes to the LLM as normal conversation.

## Actions

| Action | What it does | Confirmation | How the result is verified |
|---|---|---|---|
| `media_play` | Plays songs from your music folders (by song, artist, album or folder name; no name = shuffle all) | no | audio samples reached the output device |
| `media_control` | Pause, resume, next, previous, stop | no | KOCHERLA's player: the playback position stops or moves again. Other players: see below |
| `media_status` | What is playing | no | (read-only) |
| `volume_set`, `volume_change`, `volume_mute` | System volume | no | the new level and mute state are read back from Windows |
| `open_app` | Opens an app you allowed | **yes** | its process is seen running (or a new window, for File Explorer) |
| `close_app` | Asks an app you allowed to close, like clicking ✕ | **yes** | its windows are gone. Apps can still ask to save; nothing is force-closed |
| `youtube_open` | Opens YouTube search results in your browser | no | your default browser is seen running. The page itself cannot be checked |
| `spotify_open` | Opens Spotify search in the Spotify app (or on the web) | no | Spotify (or the browser) is seen running |
| `set_timer`, `set_alarm` | Timers and alarms, announced by voice when due | no | saved in the local reminder list |
| `run_routine` | Runs a routine | **yes** if any step needs it, asked once | each step is verified on its own |
| `get_weather` | Live weather (internet, off by default) | no | (data) |

All schemas are available in the OpenAI / MCP function format at `GET /api/actions`.

### Verification and honest replies

An action that checks its effect is reported as `ok` only if the check passed. Otherwise the
status is `unverified`, and the reply says what was attempted, not that it worked: for example
"I asked Notepad to close, but it is still open. It may be asking to save your work."

**Media keys:** when KOCHERLA's own player is idle, "pause", "next" and so on are sent as
Windows media keys to whatever player has media focus (Spotify, a YouTube tab). Windows does
not report whether that player reacted, so these are always `unverified`, and the reply says
"I sent the pause command to your media player".

## Example commands

| | English | Telugu | Hindi |
|---|---|---|---|
| Music | "play arijit singh songs", "pause", "next song" | "ఇళయరాజా పాటలు పెట్టు", "పాట ఆపు", "తర్వాతి పాట", "paata pettu" | "किशोर कुमार के गाने बजाओ", "गाना रोको", "agla gaana" |
| Volume | "volume up", "set volume to 40", "mute" | "సౌండ్ పెంచు", "వాల్యూమ్ యాభై పెట్టు", "sound penchu" | "आवाज़ बढ़ाओ", "वॉल्यूम 60 करो", "awaaz kam karo" |
| YouTube | "play believer on youtube" | "యూట్యూబ్ లో బాహుబలి పాటలు పెట్టు", "youtube lo pushpa songs pettu" | "यूट्यूब पर भजन चलाओ", "youtube pe lofi chalao" |
| Apps | "open notepad", "close the calculator" | "నోట్‌ప్యాడ్ ఓపెన్ చేయి", "vs code close cheyyi" | "नोटपैड खोलो", "chrome band karo" |
| Timers | "set a timer for 5 minutes", "set an alarm for 6:30 am" | "ఐదు నిమిషాలు టైమర్ పెట్టు", "ఉదయం ఆరు గంటలకి అలారం పెట్టు" | "दस मिनट का टाइमर लगाओ", "सुबह 6 बजे का अलार्म लगाओ" |
| Routines | "good morning", "start coding mode" | "శుభోదయం", "కోడింగ్ మోడ్ ఆన్ చేయి" | "सुप्रभात", "coding mode chalu karo" |

Numbers can be digits or words in all three languages ("యాభై", "पचास", "fifty").

## Routines

Five routines are built in. Each step goes through the action engine on its own.

| Routine | Says it with | Steps |
|---|---|---|
| Good Morning | "good morning", "శుభోదయం", "सुप्रभात" | greeting, time, weather (if on), volume 40, shuffle music (if any) |
| Good Night | "good night", "గుడ్ నైట్", "शुभ रात्रि" | stop music, volume 15, good-night message |
| Coding Mode | "coding mode", "కోడింగ్ మోడ్", "कोडिंग मोड" | open VS Code (asks first; skipped if not installed), volume 30, lofi music (if any) |
| Study Mode | "study mode", "స్టడీ మోడ్", "स्टडी मोड" | stop music, volume 25, 25-minute timer |
| Entertainment Mode | "entertainment mode", "fun mode" | volume 60, open YouTube |

A routine runs only when the whole utterance is its trigger, optionally with words like
"start", "on", "ఆన్ చేయి", "चालू करो". "Good morning, can you explain recursion?" is
conversation.

**Customising:** `GET /api/routines` returns the routines as JSON. `PUT /api/routines` replaces
them, after validation: 1-12 steps, known actions only, valid arguments, no routine calling
another routine. Steps marked `"optional": true` are skipped quietly when they fail. The UI does
not have a routine editor yet.

## Music

* **Folders:** the Windows Music folder by default (here `C:\Users\<you>\Music`), plus any
  folders approved in Tools & Permissions. Change them with `PUT /api/tools/settings`
  `{"music_folders": [...]}`.
* **Formats:** mp3, m4a, aac, flac, wav, ogg, opus, wma (decoded by FFmpeg through PyAV).
* **OneDrive** "online-only" files are skipped, so a search never starts a download.
* While you talk to KOCHERLA and while it answers, the music is lowered to 20% ("ducking").
* "stop" stops the music, as on a smart speaker.
* The library is rescanned every 10 minutes when used, or with `POST /api/media/rescan`.

## Permissions

| Setting | Default | Where |
|---|---|---|
| Apps KOCHERLA may open/close | Notepad, Calculator | Tools & Permissions (the existing app list) |
| YouTube / Spotify links in your browser | on | `PUT /api/tools/settings {"youtube_enabled": false}` |
| Live weather (internet) | off | Tools & Permissions |
| LLM command router | off | `PUT /api/tools/settings {"llm_router_enabled": true}` |
| Music folders | Windows Music folder | `PUT /api/tools/settings {"music_folders": [...]}` |

KOCHERLA cannot run shell commands. Apps come from a fixed list (`backend/actions/system.py`),
launched without arguments. Links are built from fixed https templates. Every request,
confirmation, refusal, error and result is in the audit log (Tools & Permissions).

## The LLM command router (off by default)

For short, command-like text that no rule matched, KOCHERLA can ask the local model (Ollama,
offline) to choose an action. The model's answer is constrained to a JSON schema of the
actions, and the action engine validates it like any other call. It was measured on
2026-12-20 with gemma3:4b on 50 held-out phrasings (`benchmarks/results/voice-commands-heldout-*-firstrun-*`):

| | Rules only | Rules + LLM |
|---|---|---|
| Commands routed correctly | 36/45 | 39/45 |
| Conversation turned into an action | 0/5 | **2/5** |
| Extra delay when the LLM is asked | — | median 8.4 s, max 16.7 s |

One wrong action was "my friend told me to open a bakery" → open Chrome (it would still have
asked for confirmation). Because of the wrong actions and the delay, it is off. The gate that
decides when to ask the LLM has since been tightened, but this has not been re-measured.

## Benchmarks

`python scripts/bench_commands.py [--dataset voice_commands_heldout] [--llm]`

| Set | Rules only |
|---|---|
| `voice_commands.json` (88 commands + 13 conversation lines) | first run 81/88, 1 false action. After tuning: 88/88, 0 |
| `voice_commands_heldout.json` (45 + 5), written after tuning | **first run 36/45 (80%), 0 false actions**. After fixing general gaps: 45/45, 0 |

The "after tuning" numbers are on data the rules were adjusted for, so the 80% first run is the
honest estimate for new phrasings. Both sets were written by the developer and are text-level
(transcripts). Commands from real users, and audio through STT, are still to be measured.

## Tests

* `tests/unit/test_action_engine.py`: schemas, verification rules, permissions, routing,
  routines, phrases. A guard (`tests/unit/conftest.py`) fails any unit test that would touch
  the real volume, apps, browser or speakers.
* `tests/integration/test_device_actions.py` (`pytest -m device`; never part of the default run or CI): **real** volume
  round trip (restored afterwards), real audio playback with verified pause/resume/next/stop,
  opening and closing Notepad (skipped if you have Notepad open), all with the network blocked.

## Not yet built

* Brightness control, web search and news (online mode), Spotify playback control through the
  Spotify Web API (needs the user's own Spotify login; media keys work now).
* Task lists beyond notes and reminders.
* A UI editor for routines, music folders and the YouTube/LLM-router switches (API only for now).
* A standalone MCP server. The schemas are MCP-compatible (`GET /api/actions`), and Open WebUI
  already uses the OpenAPI tool server at `/tools-api`.
* Home Assistant / smart home, and Android automation.
* Known limit: music playing loudly near the microphone can trigger the wake-word check
  often, which uses CPU. Ducking lowers it only while KOCHERLA is listening or speaking.

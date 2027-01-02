<div align="center">

<img src="docs/assets/readme/hero.svg" alt="KOCHERLA AI: Your Language. Your Intelligence. Your Privacy." width="100%"/>

<br/>

<img alt="Platform: Windows 10 and 11" src="https://img.shields.io/badge/Windows-10%20%7C%2011-0078D4?style=for-the-badge&logo=windows&logoColor=white"/>
<img alt="Python 3.11" src="https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white"/>
<img alt="React 19" src="https://img.shields.io/badge/React-19-61DAFB?style=for-the-badge&logo=react&logoColor=black"/>
<img alt="Tauri" src="https://img.shields.io/badge/Tauri-desktop-24C8DB?style=for-the-badge&logo=tauri&logoColor=white"/>
<img alt="Ollama" src="https://img.shields.io/badge/Ollama-gemma3%3A4b-000000?style=for-the-badge&logo=ollama&logoColor=white"/>
<br/>
<img alt="Offline-first" src="https://img.shields.io/badge/cloud%20APIs-none-34D399?style=flat-square"/>
<img alt="No account" src="https://img.shields.io/badge/account-not%20needed-34D399?style=flat-square"/>
<img alt="Languages" src="https://img.shields.io/badge/speaks-English%20%C2%B7%20Telugu%20%C2%B7%20Hindi-FF9933?style=flat-square"/>
<img alt="Status: working prototype" src="https://img.shields.io/badge/status-working%20prototype-FBBF24?style=flat-square"/>

<h3>
  <a href="#-what-it-does">Features</a> ·
  <a href="#-how-a-spoken-turn-works">How it works</a> ·
  <a href="#-measured-on-the-development-laptop">Benchmarks</a> ·
  <a href="#-quick-start">Quick start</a> ·
  <a href="#-documentation">Docs</a> ·
  <a href="#-security">Security</a>
</h3>

</div>

**KOCHERLA AI** is a voice-first personal assistant for **English, Telugu and Hindi**, including
mixed speech (Tenglish, Hinglish) and Telugu/Hindi typed in English letters. After the
one-time model downloads, it runs entirely on your own computer: **no cloud services, no paid
APIs and no account.** Your conversations and memories stay on the machine.

<img src="docs/assets/readme/languages.svg" alt="Example requests in English, Telugu, Hindi, Tenglish and Hinglish" width="100%"/>

> [!IMPORTANT]
> **Status: working prototype** (Windows; CPU, or the Intel iGPU through llama.cpp). The voice
> pipeline works end to end and is tested offline. Speech accuracy has so far been measured on
> **synthetic** speech only.
>
> - **Installer:** a Windows installer (Tauri + a frozen backend) installs it without Python.
>   Ollama and the speech models are installed separately
>   ([docs/desktop-app.md](docs/desktop-app.md)). Don't share it until the [licence](#-licences)
>   questions are settled.
> - **Android:** the **Android Companion** app, which lets KOCHERLA control your phone, is
>   experimental and has been tested on one phone. KOCHERLA itself does not run on Android yet.
>
> See the [roadmap](docs/roadmap.md).

<img src="docs/assets/readme/wave.svg" alt="" width="100%"/>

## ✨ What it does

<table>
<tr>
<td width="50%" valign="top">

### 🎙️ Talk to it
Say ***"Hey Kocherla"***, or hold <kbd>Space</kbd>, then speak. It listens, thinks and answers
aloud in the language you used. Talk over it to interrupt. Called by name, it **stays awake**: keep
talking without the name until you say ***"take rest"***.

</td>
<td width="50%" valign="top">

### 🗣️ Offline speech in three languages
Speech is transcribed with **Whisper**, using Telugu- and Hindi-specific models where installed,
and spoken with **Piper** voices.

</td>
</tr>
<tr>
<td valign="top">

### 🧠 A local LLM
Ollama `gemma3:4b` is the default. **llama.cpp** (also on the Intel iGPU, measured faster),
LM Studio, Jan, GPT4All and LocalAI are supported through one adapter, and OpenVINO is
experimental ([docs/engines.md](docs/engines.md)). The router **never** falls back to a cloud API.

</td>
<td valign="top">

### 📒 Personal memory
Say *"remember that …"*. It stores memories in a local SQLite database, where you can
**review, edit, delete, export or erase** them, or switch memory off.

</td>
</tr>
<tr>
<td valign="top">

### 👀 Reads your screen
*"Read this"* reads the window you were using aloud, and *"what's on my screen?"* summarises
it. It uses the text recognition built into Windows, on the PC, and **nothing is saved**.

</td>
<td valign="top">

### 🎵 Music Hub
Plays the songs on your computer by voice or from the Music page, with search in English,
Telugu or Hindi (spelling needn't be exact). The music fades while you talk to it.
[More below ↓](#music-hub)

</td>
</tr>
<tr>
<td valign="top">

### 📱 From an iPad or phone browser <sub>(optional)</sub>
Use KOCHERLA from an iPad or phone on the same Wi-Fi, over an encrypted connection. Only
devices you pair can connect, and it is **off by default**. See [docs/ipad.md](docs/ipad.md).

</td>
<td valign="top">

### 🤖 Control your Android phone <sub>(experimental)</sub>
With the **KOCHERLA Companion** app, say *"unlock my phone"*, *"open YouTube on my phone"*,
*"call Amma"*, *"what are my notifications?"*, *"where's my phone?"* or *"order biryani on Swiggy"*, in any
of the three languages.
[More below ↓](#android-companion)

</td>
</tr>
<tr>
<td valign="top">

### 🎓 English, a word at a time
A new word in the morning briefing. *"Quiz me"* asks five spoken questions, and words you got wrong come back.
*"How do I say entrepreneur?"*: KOCHERLA says it slowly, you repeat it, and it tells you which word it heard.

</td>
<td valign="top">

### 🩺 System check
*"Check the system"* looks at memory, disk, battery, internet, Windows security and more, tells you what is wrong, and lists open
apps you aren't using. *"Close them all"* closes them. It always asks before it ends one.

### 💸 Expenses by voice
*"Spent 250 on lunch"*, *"పెట్రోల్‌కి 500"* or *"auto ke 80 diye"*. Then *"how much did I spend this week?"* gives
the total in rupees, by category. The Expenses page shows them all. Kept only on your PC.

### 🔗 Reads web pages
*"Summarise gov.uk/bank-holidays"*, *"read the link I copied"* or *"summarise this article"*. Ask on: *"what does it say about
Scotland?"*. *"Find a GitHub project for web scraping"* works too. The AI on your PC answers. Sites that refuse programs are left alone.

### ▶️ Uses YouTube for you
*"Search for how to cook biryani on YouTube"*, *"play the second one"*, *"skip 30 seconds"*, *"full screen"*, *"what video is this?"*.
It works in the YouTube page of your own browser and checks that the video really plays.

</td>
</tr>
<tr>
<td valign="top">

### 🪶 Uses less memory
The Telugu and Hindi speech models load on first use and unload after **5 idle minutes**. When
KOCHERLA runs llama.cpp itself, the language model can also sleep when idle
(*Settings → Memory (RAM) saver*).

</td>
<td valign="top">

### 🧪 Open WebUI workbench <sub>(optional)</sub>
For text chat, RAG over documents and model experiments, an unmodified
[Open WebUI](https://github.com/open-webui/open-webui) can run alongside it, using KOCHERLA's
models, speech and tools. See [integrations/openwebui](integrations/openwebui/README.md).

</td>
</tr>
</table>

<details>
<summary><b>⚡ Device actions, with permission</b> (click to expand)</summary>
<br/>

Anything sensitive asks for confirmation first, every action is logged, and it has **no shell
access**. It can:

| | |
|---|---|
| ⏰ | tell the time, do calculations, take notes, keep a to-do list, and set reminders, timers and alarms |
| 📂 | open apps from an allow-list, and search, open or move files inside folders you approve |
| 🔊 | control the volume, brightness and windows, and type into an app |
| 💬 | send WhatsApp messages to saved contacts (always read back and confirmed first) |
| ▶️ | search, play and control YouTube in your browser ([details](docs/actions.md#youtube)), play Spotify (with your own account), and open Gmail drafts |
| 🌐 | answer from web search, news and weather (internet, off by default) |
| 🔗 | read a public web page and answer questions about it (internet, comes with web search, [details](docs/actions.md#web-pages)) |
| ☀️ | give a daily briefing: a greeting, your tasks, the news and a new English word |
| 🔔 | speak up by itself when the laptop's battery is low, when the internet goes, and 5 minutes before a reminder (you can turn this off) |
| 👂 | notice the doorbell, count the pressure cooker's whistles and watch the laptop's fan and heat (off by default, [details](docs/sound-sense.md)) |
| 📴 | keep working without internet, with the last forecast and headlines, and say what it can't look up ([details](docs/offline.md)) |

A reply says an action worked **only when the result was checked**. See [docs/actions.md](docs/actions.md).

</details>

<a name="music-hub"></a>
<details>
<summary><b>🎵 Music Hub</b></summary>
<br/>

- Plays the songs on your computer by voice or from the Music page.
- Search in English, Telugu or Hindi (spelling needn't be exact).
- Playlists, favourites, queue, shuffle, repeat, a separate music volume and media keys.
- The music fades while you talk to it.
- If you turn it on, it can also find free, Creative Commons music on the Internet Archive and
  download it with its licence.
- It **never** downloads from YouTube or Spotify, which only open in your browser.

See [docs/music-hub.md](docs/music-hub.md).

</details>

<a name="android-companion"></a>
<details>
<summary><b>🤖 Android Companion (experimental)</b></summary>
<br/>

- Say *"unlock my phone"*, *"lock my phone"*, *"open YouTube on my phone"*, *"close YouTube on my
  phone"*, *"phone volume up"*, *"phone brightness 40"*, *"call Amma"*, *"decline the call"* or
  *"what's my phone battery"*, in any of the three languages.
- When the phone rings, KOCHERLA says who is calling, and *"answer it"* or *"decline"* needs no wake
  phrase. You talk on the phone.
- *"Pause the music on my phone"*, *"turn on the flashlight"*, *"set an alarm for 6:30 am on my
  phone"* and *"set a 10 minute timer on my phone"* work too (checked on one real phone; answering
  calls and saying who is calling have not been yet).
- New notifications are read to you as they come, if you allow it on the phone. *"What are the recent
  notifications?"* and *"what's on my mobile screen?"* read them, or the open app's text, when you ask. One-time codes
  are hidden, and nothing that is read is saved (checked on one real phone with a sample message).
- After a message is read, say *"reply, yes, I'm on my way"*. KOCHERLA repeats your words and the name, and sends
  them only after you say yes (new; checked with a simulated phone, not yet on a real one).
- *"Where's my phone?"* lets the phone ring at full volume, also on silent, until you find it (checked on one
  real phone, but not yet while it was on silent).
- Calls always ask first (*"Shall I call Amma on your phone?"*), and go only to a contact saved in
  KOCHERLA or a number you say. The app does not read your phone's contacts or call history.
- *"Order biryani on Swiggy"*, *"blinkit lo milk kavali"* or *"zepto se doodh mangao"* opens
  Swiggy, Instamart, Zomato, Blinkit or Zepto on a search for it (on the laptop's browser when the
  phone is not connected). KOCHERLA never orders or pays: you add to the cart and pay in the app,
  with your own fingerprint or UPI PIN.
- KOCHERLA **never stores or types your PIN**. Unlocking relies on Android's own Extend Unlock
  (Smart Lock) or face unlock.
- It works even when the PC is on the phone's own hotspot.

See [docs/android-companion.md](docs/android-companion.md).

</details>

<img src="docs/assets/readme/wave.svg" alt="" width="100%"/>

## 🔄 How a spoken turn works

<img src="docs/assets/readme/pipeline.svg" alt="Wake phrase, listen, Whisper speech to text, language detection, local LLM with actions and memory, Piper text to speech, all on your PC" width="100%"/>

<img src="docs/assets/readme/wave.svg" alt="" width="100%"/>

## 📊 Measured on the development laptop

The development laptop has an **Intel i5-1340P, 16 GB RAM and no GPU acceleration**.

<img src="docs/assets/readme/benchmarks.svg" alt="Character error rate and seconds per sentence for English, Telugu and Hindi" width="100%"/>

| Language | Character error rate | Seconds per sentence |
|---|---:|---:|
| English | 2.6% | 3.1 |
| Telugu | 5.3% | 1.9 |
| Hindi | 8.6% | 1.7 |

- 🎯 Language detection was **100% correct** in all three languages.
- 👂 Wake phrase: **8 of 9** synthetic positives detected, **0 of 5** false accepts.
- 🧊 Fully offline spoken turn with a cold model: **15 s** to the first spoken words.
- 🚀 With the model loaded (llama.cpp on the Intel iGPU), AI answers in English start about **2 s** after your
  last word, 1 s of which is the pause that shows you have finished
  ([docs/voice-latency.md](docs/voice-latency.md)).
- ⚡ Speech to text with whisper.cpp: the median for short commands was **0.81 s** in English,
  **0.96 s** in Hindi and **1.10 s** in Telugu ([docs/speech.md](docs/speech.md)).

> [!WARNING]
> These figures come from **synthetic** speech: the test sentences are spoken by Piper and
> transcribed by Whisper. Real voices will score worse. Details are in
> [benchmarks/results](benchmarks/results) and
> [docs/compatibility-matrix.md](docs/compatibility-matrix.md).

<img src="docs/assets/readme/wave.svg" alt="" width="100%"/>

## 🧰 Requirements

| | |
|---|---|
| 💻 **System** | Windows 10 or 11, 16 GB RAM recommended. Models take about 5 GB of disk. |
| 🛠️ **Software** | Python 3.11, Node.js 20 or later, and [Ollama](https://ollama.com). |
| 🎧 **Hardware** | A microphone, and Chrome or Edge. |
| 📱 **Optional** | For the Android Companion: an Android 8.0 or later phone. Building the app needs Java 17 and the Android SDK (platform 35); see [docs/android-companion.md](docs/android-companion.md#building-the-app). |

## 🚀 Quick start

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

> [!TIP]
> Prefer a desktop window? Build it once (needs Rust; see [docs/desktop-app.md](docs/desktop-app.md))
> and double-click it: `cd apps\desktop; npm run tauri build`.
> You can also download speech models from the **AI Models** page in the app.

<details>
<summary><b>🔤 Better Telugu and Hindi recognition</b></summary>
<br/>

The Telugu and Hindi recognition models (`whisper-te-small`, `whisper-hi-small`) are converted
locally from Hugging Face, which needs `torch` and `transformers`. See
[scripts/convert_hf_whisper.py](scripts/convert_hf_whisper.py). Without them, Telugu recognition
falls back to generic Whisper, which is much worse (see the benchmarks).

</details>

<details>
<summary><b>📁 Where data lives, settings and hot reload</b></summary>
<br/>

- Data and models are stored in `%LOCALAPPDATA%\KocherlaAI\data`, outside the repository and
  outside OneDrive.
- To change settings, copy [.env.example](.env.example) to `.env`.
- For development with hot reload, run `.\scripts\dev.ps1`. It starts the API with `--reload`
  and Vite on http://localhost:5173.

</details>

## 🧪 Tests

<details>
<summary><b>Show the test commands</b></summary>
<br/>

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest                     # unit tests, no models needed
.\.venv\Scripts\python.exe -m pytest -m integration      # real gemma3:4b via Ollama
.\.venv\Scripts\python.exe -m pytest tests/offline -m offline -v -s   # network blocked, real models
.\.venv\Scripts\python.exe -m pytest tests/integration/test_music_hub_real.py -m "device or online"  # real speakers; real Internet Archive
cd apps/desktop; npm test                                  # frontend helper tests
cd apps/android; .\gradlew.bat testDebugUnitTest          # Android Companion unit tests (needs JAVA_HOME = Java 17)
```

Integration and offline tests use the real models, **never mocked responses**. They are skipped
when the models are not installed.

Speech benchmarks are run with `scripts/eval_speech.py --mode roundtrip | recordings | wake`.

</details>

## 🗂️ Repository layout

<details>
<summary><b>Show the tree</b></summary>
<br/>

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
  dictionary/        offline English dictionary
  learning/          word of the day, vocabulary quiz, pronunciation coach
  expenses/          spoken expenses, in rupees
  checkup/           system check, unused apps
  web/               reading web pages: links, the copied link, the open page
  youtube/           YouTube's page in the browser: search box, videos, player, channels
  sounds/            Sound Sense: doorbell, pressure cooker, the laptop's fan
  music/             Music Hub: local library, playlists, queue, media keys
  lan/               iPad and phone access: HTTPS listener, pairing, home certificate authority
  phone/             Android Companion: connection hub, phone commands, voice intents
  evaluation/        metrics for the speech benchmarks
  tools/             permissioned tool registry
  monitoring/        CPU/RAM/latency metrics (real values only), low-battery and reminder alerts
  security/          localhost guard, security center, permissions, encrypted keys
integrations/openwebui/  optional workbench launcher
benchmarks/          datasets and measured results
scripts/             setup, start, model download/conversion, evaluation
tests/               unit, integration, offline
docs/                architecture, ADRs, API, voice protocol, guides
```

</details>

<img src="docs/assets/readme/wave.svg" alt="" width="100%"/>

## 📚 Documentation

| 🧭 Guides | 🏗️ Design | 🔌 Interfaces | 🎛️ Features |
|---|---|---|---|
| [User guide](docs/user-guide.md) | [Architecture](docs/architecture.md) | [REST API](docs/api.md) | [Actions](docs/actions.md) |
| [Recording guide](docs/recording-guide.md) | [Decisions (ADRs)](docs/adr/README.md) | [Voice WebSocket protocol](docs/voice-protocol.md) | [Music Hub](docs/music-hub.md) |
| [Privacy policy](docs/privacy-policy.md) | [Roadmap](docs/roadmap.md) | [Environment report](docs/environment-report.md) | [Speech engines](docs/speech.md) |
| [Desktop app and installer](docs/desktop-app.md) | [Compatibility matrix](docs/compatibility-matrix.md) | [iPad and phone browser access](docs/ipad.md) | [LLM engines](docs/engines.md) |
| [Security center](docs/security.md) | [Android plan (on-device, deferred)](docs/android-plan.md) | | [Android Companion (experimental)](docs/android-companion.md) |

## 🔐 Security

- 🏠 The main service listens on `127.0.0.1` only.
- 🔑 Requests must come from a loopback host. Browsers need an allowed origin; other clients
  need the per-install token stored in `<data>/api_token`.
- 📡 **iPad and phone access is off by default.** When you turn it on, a second, HTTPS-only
  listener opens on the home network (port 8766).
  - Only paired devices can use it. Pairing uses a one-time code that lasts 5 minutes.
  - Its certificate comes from a home certificate authority limited to home-network addresses.
  - The sharing and phone-control settings can only be changed on the PC itself.
- 📱 **The Android Companion** accepts only the PC's own certificate (pinned at pairing) and a
  fixed list of commands, which both sides check.
  - It never stores, sends or types your PIN.
  - 🛑 **Emergency disconnect** on the PC cuts the phone off at once.
- 🛡️ **The Security page** shows connected devices, refused connection attempts and pairing history.
  - Every kind of action can be allowed, asked first or blocked, and each paired browser has its own
    permissions.
  - 🛑 **Emergency stop** (*"stop all running automations"*) halts all automation until you turn it
    back on.
  - Saved API keys and sign-ins are encrypted by Windows for your account.
  - It sees only what reaches KOCHERLA. It is not an antivirus. See [docs/security.md](docs/security.md).
- 📝 Every action is written to a local audit log.
- 🧱 Retrieved documents, memories and screen text are treated as data, never as instructions.

See [ADR-0006](docs/adr/README.md#adr-0006--local-api-security).

<details>
<summary><b>🐳 Why there is no <code>docker-compose.yml</code></b></summary>
<br/>

The assistant needs the host microphone, speakers and local hardware. Docker is not installed on
the target machine, and containers would add weight without any benefit for a single-user
desktop app.

</details>

## 📜 Licences

The KOCHERLA AI source code is © 2026 Kocherlasuhith12, all rights reserved (see
[LICENSE](LICENSE)).

Third-party components and models have their own licences; see
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). The Android Companion app uses OkHttp,
ZXing / zxing-android-embedded and AndroidX Core, all under Apache-2.0.

> [!CAUTION]
> Several third-party components restrict commercial use or redistribution:
> - The default Hindi and English voices are non-commercial.
> - Gemma is covered by the Gemma Terms of Use.
> - Open WebUI must keep its branding.
>
> No model weights are included in this repository.

<br/>

<div align="center">

<img src="docs/assets/readme/wave.svg" alt="" width="100%"/>

**మీ భాష · आपकी भाषा · Your language**

<sub>Made for voices that switch languages mid-sentence. Runs on your PC.</sub>

<a href="#top">⬆ Back to top</a>

</div>

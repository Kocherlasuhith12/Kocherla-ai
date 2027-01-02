# Third-party notices

KOCHERLA AI uses the components below. **No model weights and no third-party binaries are
included in this repository.** Models are downloaded or converted on the user's machine, from
the sources listed, after the user asks for them. Before any redistribution (installers,
bundles), recheck each licence.

Licence details were checked on 2026-12-20.

## Models

| Model | Used for | Source | Licence | Redistribution |
|---|---|---|---|---|
| Gemma 3 4B (`gemma3:4b`) | default LLM | Google, via Ollama | Gemma Terms of Use + Prohibited Use Policy | only under the Gemma Terms; do not bundle without review |
| Qwen3 4B / 8B | optional LLM | Alibaba, via Ollama | Apache-2.0 | yes, with notice |
| Whisper base / small (CTranslate2 INT8) | speech recognition, wake phrase | OpenAI weights, converted by Systran (`Systran/faster-whisper-*`) | MIT | yes, with notice |
| whisper-telugu-small, whisper-hindi-small | Telugu/Hindi recognition | `vasista22/*` on Hugging Face (IIT Madras SPRING Lab); converted locally to CTranslate2 INT8 | Apache-2.0 | yes, with notice |
| SYSPIN vits_Telugu_Female (`syspin-te-female`) | Telugu speech (default) | `SYSPIN/vits_Telugu_Female` on Hugging Face (revision `dbbe1cb`), exported locally to ONNX | MIT | yes, with notice |
| Piper voice te_IN-padmavathi-medium, te_IN-venkatesh-medium | Telugu speech (fallback) | `rhasspy/piper-voices`, trained on IndicVoices-R (AI4Bharat) | CC-BY-4.0 | yes, **with attribution** |
| Piper voice hi_IN-priyamvada-medium | Hindi speech | `rhasspy/piper-voices` | CC-BY-NC-SA-4.0 | **no**: non-commercial and share-alike; personal use only |
| Piper voice hi_IN-rohan-medium | Hindi speech (catalog) | `rhasspy/piper-voices`, IIT Madras IndicTTS data | IndicTTS licence | **not until reviewed** |
| Piper voice en_US-lessac-medium | English speech | `rhasspy/piper-voices`, Blizzard 2013 Lessac data | Blizzard Challenge licence (non-commercial) | **no** |
| SYSPIN vits_Telugu_Male (`syspin-te-male`) | Telugu male speech (optional) | `SYSPIN/vits_Telugu_Male` on Hugging Face (revision `cf04058`), exported locally to ONNX | MIT | yes, with notice |
| Piper voice en_US-ryan-medium | English male speech (optional) | `rhasspy/piper-voices`, RyanSpeech data | CC-BY-NC-SA-4.0 | **no**: non-commercial; personal use only |
| Piper voice en_US-joe-medium | English male speech (optional) | `rhasspy/piper-voices`, OHF-Voice voice-datasets | CC0 | yes |
| Piper voice en_US-norman-medium | English male speech (optional) | `rhasspy/piper-voices`, LibriVox recordings | Public domain | yes |
| Silero VAD v6 | voice activity detection | `snakers4/silero-vad`, shipped inside faster-whisper | MIT | yes, with notice |
| CED-tiny (`ced-tiny`, optional) | Sound Sense: doorbell and steam | `mispeech/ced-tiny` (trained on AudioSet), ONNX copy `k2-fsa/sherpa-onnx-ced-tiny-audio-tagging-2024-04-19`, one pinned revision | weights Apache-2.0; the ONNX copy states no licence | **no**: downloaded by the user, not bundled |
| nomic-embed-text | RAG embeddings in Open WebUI | Nomic AI, via Ollama | Apache-2.0 | yes, with notice |

**Attribution for the Telugu voices:** Piper voices "padmavathi" and "venkatesh", from the
rhasspy/piper-voices project, trained on IndicVoices-R by AI4Bharat. Licensed under CC BY 4.0.

**SYSPIN voice:** "vits_Telugu_Female" from the SYSPIN project (SPIRE Lab, Indian Institute of
Science), MIT licence. KOCHERLA converts the published checkpoint to ONNX on the user's machine
(`scripts/tts_eval/export_vits_onnx.py`) and does not modify the weights.

**Evaluated, not used:** Meta `facebook/mms-tts-tel` (CC-BY-NC-4.0, non-commercial) was compared
on 2026-12-20 and is not part of KOCHERLA. (SYSPIN vits_Telugu_Male was compared then too and was
added on 2026-12-29 as an optional male voice, converted the same way as the female voice.) The
evaluation-only Python environment (`coqui-tts` MPL-2.0, `torch` BSD-3-Clause, `transformers`
Apache-2.0) is not a runtime dependency.

## Dictionary data (downloaded by the user, not bundled)

| Data | Used for | Source | Licence | Redistribution |
|---|---|---|---|---|
| Open English WordNet 2024 | word meanings, examples, synonyms, opposites | github.com/globalwordnet/english-wordnet, release `2024-edition` (SHA-256 pinned in `backend/dictionary/build.py`) | CC BY 4.0 | yes, **with attribution** |
| english-words `words_alpha.txt` | the full English word list ("is X a word?", spelling) | github.com/dwyl/english-words, commit `20f5cc9` | Unlicense (public domain) | yes |

**Attribution for the dictionary:** word meanings from Open English WordNet (2024 edition), by John P.
McCrae and the Open English WordNet contributors, based on Princeton WordNet 3.0. Licensed under CC BY 4.0.
KOCHERLA converts it to a local SQLite file and does not change the meanings.

## Online services (optional, off by default)

| Service | Used for | Terms |
|---|---|---|
| Open-Meteo (open-meteo.com) | the "Live weather" tool, only when turned on in Tools & Permissions | free API for **non-commercial** use, no key; data licensed CC BY 4.0, with attribution shown in the Tools page. A commercial release would need an Open-Meteo subscription or another provider. |
| SerpApi (serpapi.com), Google results | the "Web search" tool, only when turned on and the user saved their own key | the user's own account (free plan 250 searches a month); results are Google's, fetched by SerpApi; shown with their links and named "Google"; not stored or redistributed |
| Brave Search API (api.search.brave.com) | the "Web search" tool, as the backup, only with the user's own key | the user's own account (free monthly credit); answers say "according to Brave Search" and show the links, as Brave's attribution terms ask; not stored or redistributed |
| Wikipedia / MediaWiki API (wikipedia.org) | the "Web search" tool, only when turned on | free, no key; article text is licensed CC BY-SA 4.0. Answers name Wikipedia as the source; results are not stored or redistributed. Requests send a descriptive User-Agent, as Wikimedia's API policy asks. |
| DuckDuckGo Instant Answer API (api.duckduckgo.com) | the "Web search" tool, only when turned on | free, no key; answers name the source DuckDuckGo gives |
| Google News RSS (news.google.com) | the "News headlines" tool, only when turned on | public feed, free, no key, for **personal, non-commercial** use. Headlines are shown with their publisher and a link, never republished or stored. A commercial release would need a licensed news API. |
| BBC News RSS (feeds.bbci.co.uk) | fallback for "News headlines" top stories | public feeds, free, no key, for personal, non-commercial use under the BBC's terms; headlines are credited to BBC News / BBC Telugu / BBC Hindi and linked |
| Internet Archive (archive.org) | "Online music" in the Music Hub, only when turned on in Music → Settings | public search and metadata APIs, free, no key, under the Internet Archive's Terms of Use. Only items marked Creative Commons or public domain are used. Each downloaded song keeps its own licence, source page and licence link (shown in the Music page and saved next to the file); KOCHERLA does not redistribute them. CC BY songs need the artist credited if the user shares them. |
| YouTube Data API v3 (Google) | "play … on YouTube", only with the user's own API key | free quota (10,000 units a day) under the YouTube API Services Terms of Service; the video is opened on youtube.com, never downloaded or embedded |

## Runtime software (installed separately, not bundled)

| Component | Licence | Notes |
|---|---|---|
| Ollama | MIT | separate install |
| Open WebUI 0.14.3 | Open WebUI Licence: BSD-3-Clause **plus a branding clause** | runs unmodified in its own venv; its name and logo must not be removed or altered unless ≤ 50 users in 30 days, with written permission, or under an enterprise licence |
| Microsoft Edge WebView2 (for Tauri) | Microsoft software licence | part of Windows 11 |
| llama.cpp `llama-server` (optional, b13762) | MIT | downloaded by `scripts/llama_server.py` from the official GitHub release, SHA-256 checked; not bundled |
| OpenVINO, OpenVINO GenAI, OpenVINO Tokenizers 2026.5.1 (optional) | Apache-2.0 | `requirements-openvino.txt`; ships `openvino-telemetry` (Apache-2.0), opted out after install; not bundled |
| OpenVINO/Qwen3-4B-int4-ov (optional, evaluated) | Apache-2.0 | Hugging Face, SHA-256 checked; not bundled |

## Bundled in the Windows installer

The installer (`docs/desktop-app.md`) contains the Tauri window (Tauri: MIT / Apache-2.0), a Python 3.11
runtime (PSF licence) frozen with PyInstaller (GPL-2.0 with a bootloader exception that allows
bundling), and the Python libraries listed below. **piper-tts is GPL-3.0**, so the installer must
not be distributed with KOCHERLA's current "All rights reserved" licence until that is resolved.
No model weights or voices are bundled.

## Python libraries (`requirements.txt`)

| Package | Licence |
|---|---|
| fastapi, starlette | MIT / BSD-3-Clause |
| uvicorn | BSD-3-Clause |
| httpx | BSD-3-Clause |
| pydantic, pydantic-settings | MIT |
| python-multipart | Apache-2.0 |
| psutil | BSD-3-Clause |
| numpy | BSD-3-Clause |
| faster-whisper | MIT |
| ctranslate2 | MIT |
| onnxruntime | MIT |
| av (PyAV) | BSD-3-Clause; bundles FFmpeg (LGPL-2.1+) and libmp3lame (LGPL) as shared libraries |
| piper-tts | GPL-3.0-or-later (piper1-gpl) — **see note below** |
| sounddevice (bundles PortAudio, MIT) | MIT |
| pycaw | MIT |
| comtypes | MIT |
| cffi, pycparser (sounddevice dependencies) | MIT / BSD-3-Clause |
| pypdf | BSD-3-Clause |
| python-docx | MIT |
| scrapling (only its parser; its browsers are not installed) | BSD-3-Clause |
| cssselect, w3lib, msgspec, lxml (scrapling dependencies) | BSD-3-Clause |
| tld (scrapling dependency) | MPL-1.1 or GPL-2.0-only or LGPL-2.1-or-later |
| frostwork (scrapling dependency) | Apache-2.0 |
| pytest, pytest-asyncio (dev) | MIT / Apache-2.0 |
| ScrapeGraphAI 2.3.1 (optional) | MIT; `requirements-webtools.txt`, installed by the user into its own environment, not bundled; its telemetry is switched off |
| Agent-Reach 1.6.3 (optional) | MIT; the same; from its GitHub repository, because the PyPI package of that name is another project |

> **Note on Piper.** The maintained `piper-tts` 1.3+ package is the GPL-3.0 "piper1-gpl"
> project. KOCHERLA loads it as a separate library inside the user's own environment and does
> not distribute it. A packaged installer that ships it would have to comply with GPL-3.0.
> The alternative is to run the Piper ONNX voices directly with onnxruntime (MIT) or
> sherpa-onnx (Apache-2.0). Decide this before release.

## JavaScript libraries (`apps/desktop/package.json`)

| Package | Licence |
|---|---|
| react, react-dom | MIT |
| @fontsource-variable/geist (the Geist font, see below) | OFL-1.1 |
| vite, @vitejs/plugin-react | MIT |
| tailwindcss, @tailwindcss/vite | MIT |
| typescript | Apache-2.0 |
| oxlint (dev) | MIT |
| @types/* (dev) | MIT |

## Android Companion app (`apps/android`)

These libraries are compiled into the app (APK). The list is from Gradle's `debugRuntimeClasspath`,
checked on 2026-12-31. Each is Apache-2.0, so anyone sharing the APK must include the Apache-2.0
licence text and the libraries' notices.

| Library | Version | Licence |
|---|---|---|
| OkHttp (`com.squareup.okhttp3:okhttp`) | 4.12.0 | Apache-2.0 |
| Okio (`com.squareup.okio`) | 3.6.0 | Apache-2.0 |
| zxing-android-embedded (`com.journeyapps`) | 4.3.0 | Apache-2.0 |
| ZXing core (`com.google.zxing:core`) | 3.4.1 | Apache-2.0 |
| AndroidX Core (`androidx.core:core`) | 1.13.1 | Apache-2.0 |
| AndroidX libraries pulled in by Core: annotation, arch core, collection, concurrent-futures, interpolator, lifecycle, profileinstaller, startup, tracing, versionedparcelable | various | Apache-2.0 |
| Guava `listenablefuture` | 1.0 | Apache-2.0 |
| Kotlin standard library, kotlinx-coroutines, JetBrains annotations | 2.0.21 / 1.6.4 / 13.0 | Apache-2.0 |

Used only to build the app and not part of it:
- Gradle 8.11.1, including the committed wrapper `gradle-wrapper.jar`: Apache-2.0.
- Android Gradle Plugin 8.7.3: Apache-2.0.
- Kotlin compiler 2.0.21: Apache-2.0.
- Android SDK (platform 35, build-tools 35.0.0): Android Software Development Kit License
  Agreement. Installed on the developer's PC and not redistributed.
- Eclipse Temurin JDK 17: GPLv2 with the Classpath Exception. Installed on the developer's PC
  and not redistributed.

## Fonts

The main window uses **Geist** (variable font, from `@fontsource-variable/geist` 6.0.2). Copyright
2024 The Geist Project Authors (https://github.com/vercel/geist-font.git), SIL Open Font License 1.1.
The font files are part of the UI build, unchanged, so the window looks the same without internet. The
licence text ships next to them: `apps/desktop/public/licenses/Geist-OFL.txt`.

Telugu and Hindi letters, and the desktop overlay, use system fonts that ship with Windows (Nirmala
UI, Segoe UI). They are not redistributed.

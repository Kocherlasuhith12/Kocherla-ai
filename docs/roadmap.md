# Implementation roadmap and status

On 2026-12-20 the plan was reprioritised:
- **The voice-first MVP comes first.** Open WebUI covers text chat, RAG and model experiments
  during prototyping.
- **KOCHERLA itself running on Android is deferred.** The project owner decided it is not needed for
  now. The design is kept in `android-plan.md`.

Since 2026-12-31 there is the **Android Companion** instead: a small app that lets KOCHERLA on the PC
control the phone. The AI and the voice stay on the PC.

| Phase | Scope | Status |
|---|---|---|
| 1 Foundation | env inspection, monorepo, FastAPI core, Ollama, streaming, desktop UI | ✅ done |
| 2 Engines | provider interface, router, Ollama + 5 OpenAI-compatible adapters, OpenVINO adapter | ✅ Ollama default · ✅ llama.cpp (CPU and Vulkan iGPU) and OpenVINO (CPU and iGPU) installed, measured and optional (`engines.md`) · 🟡 LM Studio, Jan, GPT4All, LocalAI not installed or tested |
| 3 Multilingual | script + romanised detection, code-switching, explicit requests, continuity, policy | ✅ · translation fallback not needed yet (documented) |
| 4 Voice (MVP) | VAD, wake phrase, STT with Telugu/Hindi fine-tunes, Piper TTS, streaming sentences, barge-in, follow-up window, PTT, intents, spoken confirmations | ✅ backend + UI · offline end-to-end voice turn tested · speech quality measured on synthetic audio only · **real-voice evaluation needs user recordings** |
| 5 Memory & RAG | SQLite memory (FTS5), voice history, review/edit/delete/disable, export/erase · RAG via Open WebUI | ✅ memory · ✅ RAG via workbench · Indic embedding evaluation pending |
| 6 Advanced desktop | tools + permissions + audit, system dashboard, evaluation scripts, Windows packaging | ✅ tools, dashboard, eval scripts · ✅ Tauri window that starts the backend · ✅ self-contained installer (frozen backend, `desktop-app.md`) · Ollama and speech models installed separately |
| 7 Android | Companion app: KOCHERLA on the PC controls the phone · KOCHERLA itself on the phone | 🟡 Companion: phase 1 (unlock, lock, apps, volume, calls, store searches) and phase 4 (answering and announcing calls, music, flashlight, alarms, finding the phone), notifications with replies (phase 2) and screen reading (phase 3) built, experimental (`android-companion.md`) · ⏸ on-device: deferred by decision, design in `android-plan.md` |
| 8 Release | E2E, offline verification, licence/security review, installers | ✅ offline test passing · ✅ CI workflow, privacy policy, third-party notices · ✅ NSIS installer built and install/uninstall tested · 🟡 not to be shared until the licence decisions (piper-tts GPL-3.0) |

## Measured so far (dev laptop: i5-1340P, 16 GB RAM, CPU only)

These numbers come from synthetic speech: Piper speaks the test sentences and Whisper
transcribes them. Expect them to get worse with real voices.

| | Character error rate | Seconds per sentence |
|---|---|---|
| English | 0.026 | 3.1 |
| Telugu | 0.053 | 1.9 |
| Hindi | 0.086 | 1.7 |

- Language ID was 100% in all three languages.
- Wake phrase (synthetic): 8 of 9 detected, 0 of 5 false accepts.
- Offline voice turn, cold start: first reply audio after 15 s. A warm turn has not been
  measured yet.

**Music Hub (2026-12-28):** offline-first music library, player, playlists, queue, Music page,
licensed Internet Archive downloads (off by default), and music voice commands in English,
Telugu and Hindi. Details and test results: `music-hub.md`. Still open: Spotify Web API control,
trying it on a real music collection, and real spoken commands with music playing.

**Everyday helpers (2027-01-01):** the word of the day, a vocabulary quiz and a pronunciation coach
(`backend/learning`), spoken expenses (`backend/expenses`), "where's my phone?" and alerts that KOCHERLA gives by itself
(`backend/monitoring/alerts.py`). Checked with unit tests, a simulated phone and artificial voices, and the ringing also on one real phone. Still open:
real voices and the ringing on silent. The page that shows the expenses followed on 2027-01-02.

**Sound effects (2027-01-02):** for the opening, alarms and reminders, speaking by itself, done, not done, rest and presses, with one
switch in Settings (`backend/effects.py`, `lib/sfx.ts`). The files are the user's own and are not part of KOCHERLA.

**Sound Sense and working without internet (2027-01-02):** the doorbell, the pressure cooker's whistles and the laptop's fan
(`backend/sounds`, `sound-sense.md`), and what KOCHERLA does when the internet is gone (`backend/network.py`, `offline.md`). Also fixed: reminders
for another day, and alarms that were spoken by two windows at once. Checked with unit tests, recordings from the internet and the real
pages. Still open: a real doorbell and cooker, the laptop's own microphone, and the real desktop windows with Sound Sense on.

**System check (2027-01-02):** "check the system" looks at nine things and lists open apps that are not being used, to close or
end them (`backend/checkup`, `actions.md`). On the card, and on top of Settings > System Resources. Checked with unit tests, and with
real windows that were started for the test. Still open: closing everyday apps, and the sentences with a real voice.

**Reading web pages (2027-01-02):** "summarise <link>", the copied link, the page open in the browser, and "tell me more" after a
search (`backend/web`, `actions.md`). Checked with unit tests, with public pages and the real AI in the card, and the address bar in Edge and
Chrome windows that were started for the test. Lists from a page (ScrapeGraphAI) and GitHub projects (Agent-Reach) run as helper programs in an
environment of their own. Still open: a real voice, Firefox, Wikipedia's API live, faster lists, and Telugu and Hindi sentences.

**YouTube on the page (2027-01-02):** searching in YouTube's search box, playing the video that was named, choosing from the page, the
player, YouTube's pages and channels (`backend/youtube`, `actions.md`). Checked with unit tests, and on the real page in Chrome and Edge
windows that were started for the test, signed out. Still open: a real voice, a signed-in YouTube, YouTube in Telugu or Hindi, and a real
advert.

## Next steps (in order)

1. **Tauri desktop shell and installer.** Window done on 28 December 2026. Self-contained NSIS
   installer done on 29 December 2026 (`desktop-app.md`): it bundles Python and the backend, but not
   Ollama or the models. Still open: the licence decisions before sharing it, a check on a clean
   second computer, and the window starting its bundled backend (tested separately).
2. **Warm voice-turn latency.** Target: first reply audio under 3 s. Met for English on 31 December
   2026 (`voice-latency.md`, on battery, synthetic speech): AI answers start 0.96 s after the end of
   speech is detected, 2.0 s after the last word (medians). Hindi measured the same, and Telugu 4.2 s and
   5.2 s. Still open: a check of the Hindi and Telugu replies by a native speaker, faster Telugu
   speech-to-text (2–3.7 s per question), and a measurement with real voices.
3. **Real-voice evaluation.** Record the 24 sentences in `benchmarks/datasets/speech_sentences.json`
   (see `docs/recording-guide.md`), then run `scripts/eval_speech.py --mode recordings`.
4. **Wake word on real audio.** Measure false-accept and false-reject rates with 50 positives and
   30 minutes of room audio. Then decide whether to train a dedicated keyword-spotting model.
5. **Barge-in echo test.** Compare laptop speakers with headphones and tune
   `barge_in_threshold`.
6. **Indic RAG.** Evaluate `bge-m3` embeddings for Telugu/Hindi RAG in Open WebUI.
7. **Engines.** Done on 29 December 2026 (`engines.md`). llama.cpp Vulkan on the iGPU reads the
   voice prompt about twice as fast as Ollama on the same gemma3 file, so the first token comes
   1.7–3.5 s sooner. Still open: a voice end-to-end timing with it as the default, and a Telugu-capable
   model in OpenVINO format (the gemma3 export is gated; Qwen3-4B's Telugu is poor).
8. **Android Companion.** Try the features not yet tested on a real phone (`android-companion.md`,
   at the top), answering real messages first.
9. *(Deferred)* KOCHERLA itself on Android: see `android-plan.md`.

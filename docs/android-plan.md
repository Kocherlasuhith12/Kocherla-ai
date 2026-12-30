# Android plan (deferred)

**Status: deferred.** On 2026-12-20 the project owner decided an on-device Android app is not
needed for now. This page records its intended design, so the desktop work does not close the
door on it.

Since 2026-12-31 a different, smaller app exists: the **KOCHERLA Companion**
([android-companion.md](android-companion.md), `apps/android`). It lets KOCHERLA on the PC
control the phone over the home Wi-Fi. The design below (everything on the phone, no PC) is
still deferred.

## Principles

- **A native app**, independent of the desktop. It does not depend on Ollama, Open WebUI or
  a PC on the network.
- **On-device only.** All inference runs on the phone, with no cloud fallback.
- **Same voice behaviour as desktop.** Wake phrase, listening/thinking/speaking states,
  barge-in, and the same intents and confirmations.

## Intended stack

| Part | Choice | Notes |
|---|---|---|
| UI | Kotlin + Jetpack Compose | Material 3 with the KOCHERLA colours; Noto Sans Telugu/Devanagari (OFL) |
| LLM | llama.cpp via JNI (GGUF Q4), or LiteRT-LM | gemma3 1B–4B depending on RAM; benchmark on a mid-range phone first |
| STT | whisper.cpp via JNI | the same Telugu/Hindi fine-tunes converted to GGML |
| VAD | Silero VAD (ONNX Runtime Mobile) | the same model as desktop |
| TTS | Piper voices via sherpa-onnx | Hindi/English voices with redistributable licences are needed first (see `THIRD_PARTY_NOTICES.md`) |
| Storage | Room (SQLite) | same schema ideas as the desktop store |
| Automation | Android intents, with user confirmation | no accessibility-service control |

## Shareable with desktop

The following can be shared:
- the intent patterns and spoken templates (port to Kotlin or keep them as JSON);
- the speech test sentences and the evaluation method;
- the model conversion scripts.

## Before starting

1. Install Android Studio (bundles JDK 17 and the Android SDK).
2. Choose a target device class, and measure LLM tokens/s and STT speed on it.
3. Resolve voice licences for redistribution.
4. **Play Store.** Do not claim the app is approved or published until Google Play review has
   actually passed. Prepare these first:
   - data-safety form: no data collected or shared;
   - microphone permission rationale;
   - privacy policy URL (`docs/privacy-policy.md`, adapted);
   - content rating;
   - target API level.

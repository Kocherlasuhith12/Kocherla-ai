# Speech evaluation (roundtrip, small+lang-models)

Run: 2026-12-29T15:31:31 on Intel64 Family 6 Model 186 Stepping 2, GenuineIntel (16 threads, 15.6 GB RAM)

> SYNTHETIC: Piper TTS audio transcribed by Whisper. Real human speech will score worse; use `--mode recordings` for real accuracy.

| lang | n | lang-ID acc | CER (forced lang) | CER (auto lang) | WER (forced) | STT RTF | STT s | TTS RTF |
|---|---|---|---|---|---|---|---|---|
| en | 12 | 100% | 0.046 | 0.046 | 0.104 | 1.479 | 1.651 | 0.043 |
| hi | 12 | 75% | 0.187 | 0.399 | 0.453 | 1.221 | 1.76 | 0.042 |
| te | 12 | 67% | 0.253 | 0.473 | 0.622 | 1.531 | 1.889 | 0.266 |

App path (the app's STT settings: {'stt_threads': 4, 'lid_model': 'base', 'lid_threshold': 0.9, 'lid_unsure': 'hint', 'hint': 'other'}; hint = the conversation's language: same / other (a language switch) / none):

| lang | n | audio s (median) | app STT s (median) | app STT s (max) | lang-ID acc | CER | routes right |
|---|---|---|---|---|---|---|---|
| en | 12 | 1.097 | 2.239 | 2.553 | 100% | 0.046 | 10/12 (text itself: 12/12) |
| hi | 12 | 1.364 | 2.399 | 2.645 | 67% | 0.466 | 3/12 (text itself: 12/12) |
| te | 12 | 1.19 | 2.509 | 3.244 | 33% | 0.753 | 0/12 (text itself: 12/12) |

| lang | reference | transcript (forced) | transcript (app) | CER | app s |
|---|---|---|---|---|---|
| en | play some music | Play some music. | Play some music. | 0.0 | 2.553 |
| en | play arijit singh songs | Play Aragyat's Sing Songs. | Play Aragyat's Sing Songs. | 0.3 | 2.266 |
| en | put on some lofi music | Put on some lofi music. | Put on some lofi music. | 0.0 | 2.212 |
| en | pause the music | Pause the music. | Pause the music. | 0.0 | 2.235 |
| en | pause | Pause. | Pause. | 0.0 | 2.249 |
| en | resume | Resume. | Resume. | 0.0 | 2.231 |
| en | next song | Next zone. | Next zone. | 0.25 | 2.18 |
| en | skip this song | Skip this song. | Skip this song. | 0.0 | 2.243 |
| en | play the previous song | Play the previous song. | Play the previous song. | 0.0 | 2.232 |
| en | stop the music | Stop the music. | Stop the music. | 0.0 | 2.194 |
| en | what's playing? | What's playing? | What's playing? | 0.0 | 2.258 |
| en | play believer on youtube | Play believer on YouTube. | Play believer on YouTube. | 0.0 | 2.295 |
| te | పాట పెట్టు | పాట పెట్టు |  | 0.0 | 2.349 |
| te | ఇళయరాజా పాటలు పెట్టు | రాజ పాటలు పెట్టు | రాజ పాటలు పెట్టు | 0.222 | 3.244 |
| te | పాట ఆపు | పాట ఆపు | Pata, Aapu. | 0.0 | 2.37 |
| te | తర్వాతి పాట | తర్వాత పాలరు | Thank you. | 0.4 | 2.315 |
| te | మ్యూజిక్ ఆపేయి | మ్యూజిక్ ఆపే | Music Ape. | 0.154 | 2.334 |
| te | సౌండ్ పెంచు | సాం పెన్చు |  | 0.5 | 2.4 |
| te | వాల్యూమ్ తగ్గించు | వాల్యూమ్ తదించు | వాల్యూమ్ తదించు | 0.188 | 2.612 |
| te | వాల్యూమ్ యాభై పెట్టు | వాల్యూ యాభై పెట్టు | వాల్యూ యాభై పెట్టు | 0.111 | 2.62 |
| te | మ్యూట్ చేయి | న్యూ చేయి | Mutate. | 0.3 | 2.406 |
| te | యూట్యూబ్ లో బాహుబలి పాటలు పెట్టు | యూ ట్యుబ్ లో బావుభలి పాటలు పెటు | యూ ట్యుబ్ లో బావుభలి పాటలు పెటు | 0.179 | 2.793 |
| te | నోట్‌ప్యాడ్ ఓపెన్ చేయి | నో పాట్ ఓపెన్ జే | Knock pad open check. | 0.45 | 3.045 |
| te | కాలిక్యులేటర్ మూసేయి | కాల్ కిలేటర్ జో | काले की लेटर मुंह से | 0.526 | 2.983 |
| hi | गाना चलाओ | गाना चला | गाना चला | 0.125 | 2.389 |
| hi | किशोर कुमार के गाने बजाओ | किश्नोर कुमार के गाने बजा | किश्नोर कुमार के गाने बजा | 0.15 | 2.645 |
| hi | अगला गाना | गाना | A Blagana. | 0.5 | 2.568 |
| hi | गाना रोको | गाना रोको | गाना रोको | 0.0 | 2.402 |
| hi | आवाज़ बढ़ाओ | आवास बढाओ | Avaaz Badhav | 0.3 | 2.322 |
| hi | आवाज़ कम करो | आवाज कम करो | आवाज कम करो | 0.1 | 2.352 |
| hi | वॉल्यूम 60 करो | वॉल्यूम सात करो | वॉल्यूम सात करो | 0.25 | 2.397 |
| hi | यूट्यूब पर भजन चलाओ | यूट्यू पर भजन चला | यूट्यू पर भजन चला | 0.125 | 2.441 |
| hi | नोटपैड खोलो | पैड खोलो | Noob pad KOLO. | 0.3 | 2.312 |
| hi | नोटपैड बंद करो | नोट पैद बंद करो | Note pad, bandh karo. | 0.083 | 2.357 |
| hi | दस मिनट का टाइमर लगाओ | दस मिनट का टाइमर लगा | दस मिनट का टाइमर लगा | 0.059 | 2.488 |
| hi | सुबह 6 बजे का अलार्म लगाओ | सुबह छह बजे का अलाम लगा | सुबह छह बजे का अलाम लगा | 0.25 | 2.465 |

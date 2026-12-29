# Speech evaluation (roundtrip, small+lang-models)

Run: 2026-12-29T15:26:36 on Intel64 Family 6 Model 186 Stepping 2, GenuineIntel (16 threads, 15.6 GB RAM)

> SYNTHETIC: Piper TTS audio transcribed by Whisper. Real human speech will score worse; use `--mode recordings` for real accuracy.

| lang | n | lang-ID acc | CER (forced lang) | CER (auto lang) | WER (forced) | STT RTF | STT s | TTS RTF |
|---|---|---|---|---|---|---|---|---|
| en | 12 | 100% | 0.026 | 0.026 | 0.069 | 1.532 | 1.597 | 0.044 |
| hi | 12 | 83% | 0.197 | 0.334 | 0.607 | 1.288 | 1.772 | 0.041 |
| te | 12 | 75% | 0.232 | 0.419 | 0.692 | 1.759 | 1.935 | 0.272 |

App path (the app's STT settings: {'stt_threads': 4, 'lid_model': 'base', 'lid_threshold': 0.9, 'lid_unsure': 'model', 'hint': 'other'}; hint = the conversation's language: same / other (a language switch) / none):

| lang | n | audio s (median) | app STT s (median) | app STT s (max) | lang-ID acc | CER | routes right |
|---|---|---|---|---|---|---|---|
| en | 12 | 1.039 | 3.777 | 4.077 | 100% | 0.026 | 10/12 (text itself: 12/12) |
| hi | 12 | 1.365 | 4.102 | 4.684 | 83% | 0.334 | 1/12 (text itself: 12/12) |
| te | 12 | 1.115 | 3.364 | 4.755 | 75% | 0.419 | 2/12 (text itself: 12/12) |

| lang | reference | transcript (forced) | transcript (app) | CER | app s |
|---|---|---|---|---|---|
| en | play some music | Play some music. | Play some music. | 0.0 | 4.077 |
| en | play arijit singh songs | Play Aragit sing songs. | Play Aragit sing songs. | 0.15 | 3.803 |
| en | put on some lofi music | Put on some lofi music. | Put on some lofi music. | 0.0 | 3.715 |
| en | pause the music | Pause the music. | Pause the music. | 0.0 | 3.818 |
| en | pause | Pause. | Pause. | 0.0 | 3.708 |
| en | resume | Resume. | Resume. | 0.0 | 3.778 |
| en | next song | Next song. | Next song. | 0.0 | 3.776 |
| en | skip this song | Skip the song. | Skip the song. | 0.167 | 3.782 |
| en | play the previous song | Play the previous song. | Play the previous song. | 0.0 | 3.761 |
| en | stop the music | Stop the music. | Stop the music. | 0.0 | 3.734 |
| en | what's playing? | What's playing? | What's playing? | 0.0 | 3.836 |
| en | play believer on youtube | Play believer on YouTube. | Play believer on YouTube. | 0.0 | 3.674 |
| te | పాట పెట్టు | పాట పెట్టు | పాట పెట్టు | 0.0 | 4.755 |
| te | ఇళయరాజా పాటలు పెట్టు | ఇళయ రాజా పాటలు పెట్టు | ఇళయ రాజా పాటలు పెట్టు | 0.0 | 2.606 |
| te | పాట ఆపు | పాట ఆపు | పాట ఆపు | 0.0 | 4.022 |
| te | తర్వాతి పాట | తర్వాత పద | తర్వాత పద | 0.3 | 2.456 |
| te | మ్యూజిక్ ఆపేయి | మ్యూజిక్ ఆపే | Music, AAPE. | 0.154 | 4.026 |
| te | సౌండ్ పెంచు | సాం పెన్చు | సాం పెన్చు | 0.5 | 4.278 |
| te | వాల్యూమ్ తగ్గించు | వాల్యూమ్ తదించు | వాల్యూమ్ తదించు | 0.188 | 2.553 |
| te | వాల్యూమ్ యాభై పెట్టు | వాళ్లు యాభై పెట్టు | వాళ్లు యాభై పెట్టు | 0.278 | 2.674 |
| te | మ్యూట్ చేయి | మ్యూట్ చెయ్ | Mute AI. | 0.2 | 4.009 |
| te | యూట్యూబ్ లో బాహుబలి పాటలు పెట్టు | యూట్యుబ్ లో బావులు పాటలే | యూట్యుబ్ లో బావులు పాటలే | 0.393 | 2.719 |
| te | నోట్‌ప్యాడ్ ఓపెన్ చేయి | నో పాడ్ ఓపెన్ జే | Not bad open take. | 0.4 | 2.387 |
| te | కాలిక్యులేటర్ మూసేయి | కాలీ కి లేతర్ మూసే | కాలీ కి లేతర్ మూసే | 0.368 | 4.316 |
| hi | गाना चलाओ | गाना चला | गाना चला | 0.125 | 4.684 |
| hi | किशोर कुमार के गाने बजाओ | किशोर कुमार के गाने बजा | किशोर कुमार के गाने बजा | 0.05 | 4.234 |
| hi | अगला गाना | अब लगाना | Abla Gana. | 0.25 | 2.377 |
| hi | गाना रोको | गाना रुको | गाना रुको | 0.125 | 4.102 |
| hi | आवाज़ बढ़ाओ | आवास बढ़ाओ | Avaas Badhav | 0.2 | 4.102 |
| hi | आवाज़ कम करो | आवाज कम करो | आवाज कम करो | 0.1 | 4.029 |
| hi | वॉल्यूम 60 करो | वॉल्यूम सात करो | वॉल्यूम सात करो | 0.25 | 4.203 |
| hi | यूट्यूब पर भजन चलाओ | यूट्यू पर भसन चला | यूट्यू पर भसन चला | 0.188 | 4.184 |
| hi | नोटपैड खोलो | मोट पैड खोलो | मोट पैड खोलो | 0.1 | 4.084 |
| hi | नोटपैड बंद करो | नोट पैद बंद करो | नोट पैद बंद करो | 0.083 | 4.018 |
| hi | दस मिनट का टाइमर लगाओ | टाइम लगा | टाइम लगा | 0.588 | 4.051 |
| hi | सुबह 6 बजे का अलार्म लगाओ | सुबह छह बजे का आलाम लगा | सुबह छह बजे का आलाम लगा | 0.3 | 4.192 |

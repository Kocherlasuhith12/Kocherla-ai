# Speech evaluation (roundtrip, small+lang-models)

Run: 2026-12-29T15:15:49 on Intel64 Family 6 Model 186 Stepping 2, GenuineIntel (16 threads, 15.6 GB RAM)

> SYNTHETIC: Piper TTS audio transcribed by Whisper. Real human speech will score worse; use `--mode recordings` for real accuracy.

| lang | n | lang-ID acc | CER (forced lang) | CER (auto lang) | WER (forced) | STT RTF | STT s | TTS RTF |
|---|---|---|---|---|---|---|---|---|
| en | 12 | 100% | 0.019 | 0.019 | 0.069 | 1.498 | 1.63 | 0.043 |
| hi | 12 | 67% | 0.193 | 0.555 | 0.486 | 1.509 | 2.029 | 0.045 |
| te | 12 | 75% | 0.214 | 0.435 | 0.525 | 1.507 | 1.899 | 0.273 |

App path (the app's STT settings: {'stt_threads': 4, 'lid_model': 'base', 'lid_threshold': 0.9, 'lid_unsure': 'model', 'hint': 'same'}; hint = the conversation's language: same / other (a language switch) / none):

| lang | n | audio s (median) | app STT s (median) | app STT s (max) | lang-ID acc | CER | routes right |
|---|---|---|---|---|---|---|---|
| en | 12 | 1.068 | 2.224 | 2.352 | 100% | 0.019 | 10/12 (text itself: 12/12) |
| hi | 12 | 1.347 | 2.807 | 7.789 | 67% | 0.555 | 2/12 (text itself: 12/12) |
| te | 12 | 1.446 | 3.977 | 6.849 | 75% | 0.435 | 3/12 (text itself: 12/12) |

| lang | reference | transcript (forced) | transcript (app) | CER | app s |
|---|---|---|---|---|---|
| en | play some music | Play some music. | Play some music. | 0.0 | 2.222 |
| en | play arijit singh songs | Play Aragit sing songs. | Play Aragit sing songs. | 0.15 | 1.978 |
| en | put on some lofi music | Put on some lofi music. | Put on some lofi music. | 0.0 | 2.352 |
| en | pause the music | Pause the music. | Pause the music. | 0.0 | 2.302 |
| en | pause | Pause. | Pause. | 0.0 | 2.135 |
| en | resume | Resume. | Resume. | 0.0 | 2.218 |
| en | next song | Next song. | Next song. | 0.0 | 2.235 |
| en | skip this song | Skip this song. | Skip this song. | 0.0 | 2.346 |
| en | play the previous song | Play the previous song. | Play the previous song. | 0.0 | 2.217 |
| en | stop the music | Top the music. | Top the music. | 0.083 | 2.225 |
| en | what's playing? | What's playing? | What's playing? | 0.0 | 2.182 |
| en | play believer on youtube | Play believer on YouTube. | Play believer on YouTube. | 0.0 | 2.271 |
| te | పాట పెట్టు | పాట పెట్టు | పాట పెట్టు | 0.0 | 3.146 |
| te | ఇళయరాజా పాటలు పెట్టు | ఇళయ రాజా పాటలు పెట్టు | ఇళయ రాజా పాటలు పెట్టు | 0.0 | 4.254 |
| te | పాట ఆపు | పాట ఆపు | పాట ఆపు | 0.0 | 4.019 |
| te | తర్వాతి పాట | తరువాత పాలర్ | తరువాత పాలర్ | 0.5 | 2.496 |
| te | మ్యూజిక్ ఆపేయి | మ్యూజిక్ ఆపే | Music Apei. | 0.154 | 3.934 |
| te | సౌండ్ పెంచు | సాంగ్ పెంచు | SoundPen 2 | 0.2 | 3.923 |
| te | వాల్యూమ్ తగ్గించు | వ్యాల్మీ తదించు | వ్యాల్మీ తదించు | 0.5 | 2.624 |
| te | వాల్యూమ్ యాభై పెట్టు | వాల్యూమ్ యాభై పెట్టు | వాల్యూమ్ యాభై పెట్టు | 0.0 | 4.704 |
| te | మ్యూట్ చేయి | మ్యూట్ చేయి | Mutate. | 0.0 | 4.258 |
| te | యూట్యూబ్ లో బాహుబలి పాటలు పెట్టు | యూ ట్యుబ్ లో బాహుభలి పాటలు పెటు | యూ ట్యుబ్ లో బాహుభలి పాటలు పెటు | 0.143 | 3.053 |
| te | నోట్‌ప్యాడ్ ఓపెన్ చేయి | ఓపెన్ చేయి | ఓపెన్ చేయి | 0.55 | 5.211 |
| te | కాలిక్యులేటర్ మూసేయి | కాల్ కిలేటర్ జో | కాల్ కిలేటర్ జో | 0.526 | 6.849 |
| hi | गाना चलाओ | गाना चला | Ghana, Chelaou. | 0.125 | 6.19 |
| hi | किशोर कुमार के गाने बजाओ | किशोर कुमार के गाने बजाओ | किशोर कुमार के गाने बजाओ | 0.0 | 6.884 |
| hi | अगला गाना | अलावन | A blogger now. | 0.5 | 7.789 |
| hi | गाना रोको | गाना रोक | गाना रोक | 0.125 | 2.869 |
| hi | आवाज़ बढ़ाओ | आवास बढ़ाओ | Abbas Badhav | 0.2 | 5.345 |
| hi | आवाज़ कम करो | आवाज कम करो | आवाज कम करो | 0.1 | 2.635 |
| hi | वॉल्यूम 60 करो | वॉल्यूम सात करो | वॉल्यूम सात करो | 0.25 | 2.745 |
| hi | यूट्यूब पर भजन चलाओ | यूट्यू पर भजन चला | यूट्यू पर भजन चला | 0.125 | 2.717 |
| hi | नोटपैड खोलो | नोटपैड खोलो | Notepad Kholu. | 0.0 | 4.552 |
| hi | नोटपैड बंद करो | नोट पैड बंद करो | नोट पैड बंद करो | 0.0 | 2.662 |
| hi | दस मिनट का टाइमर लगाओ | टाइम लगा | टाइम लगा | 0.588 | 2.56 |
| hi | सुबह 6 बजे का अलार्म लगाओ | सुबह छह बजे का आलाम लगा | सुबह छह बजे का आलाम लगा | 0.3 | 2.673 |

# Speech evaluation (roundtrip, small+lang-models)

Run: 2026-12-29T15:20:54 on Intel64 Family 6 Model 186 Stepping 2, GenuineIntel (16 threads, 15.6 GB RAM)

> SYNTHETIC: Piper TTS audio transcribed by Whisper. Real human speech will score worse; use `--mode recordings` for real accuracy.

| lang | n | lang-ID acc | CER (forced lang) | CER (auto lang) | WER (forced) | STT RTF | STT s | TTS RTF |
|---|---|---|---|---|---|---|---|---|
| en | 12 | 100% | 0.031 | 0.031 | 0.090 | 1.72 | 1.671 | 0.045 |
| hi | 12 | 67% | 0.208 | 0.501 | 0.439 | 1.347 | 1.787 | 0.042 |
| te | 12 | 83% | 0.182 | 0.332 | 0.636 | 1.422 | 1.911 | 0.275 |

App path (the app's STT settings: {'stt_threads': 4, 'lid_model': 'base', 'lid_threshold': 0.9, 'lid_unsure': 'hint', 'hint': 'same'}; hint = the conversation's language: same / other (a language switch) / none):

| lang | n | audio s (median) | app STT s (median) | app STT s (max) | lang-ID acc | CER | routes right |
|---|---|---|---|---|---|---|---|
| en | 12 | 0.993 | 2.255 | 3.19 | 100% | 0.031 | 10/12 (text itself: 12/12) |
| hi | 12 | 1.317 | 2.443 | 2.658 | 100% | 0.208 | 3/12 (text itself: 12/12) |
| te | 12 | 1.359 | 2.58 | 3.271 | 75% | 0.347 | 4/12 (text itself: 12/12) |

| lang | reference | transcript (forced) | transcript (app) | CER | app s |
|---|---|---|---|---|---|
| en | play some music | Play some music. | Play some music. | 0.0 | 3.19 |
| en | play arijit singh songs | Play Aragit's Sing Songs. | Play Aragit's Sing Songs. | 0.2 | 2.531 |
| en | put on some lofi music | Put on some lofi music. | Put on some lofi music. | 0.0 | 2.709 |
| en | pause the music | Pause the music. | Pause the music. | 0.0 | 2.241 |
| en | pause | Pause. | Pause. | 0.0 | 2.179 |
| en | resume | Resume. | Resume. | 0.0 | 2.171 |
| en | next song | Next song. | Next song. | 0.0 | 2.392 |
| en | skip this song | Skip this on. | Skip this on. | 0.167 | 2.239 |
| en | play the previous song | Play the previous song. | Play the previous song. | 0.0 | 2.248 |
| en | stop the music | Stop the music. | Stop the music. | 0.0 | 2.267 |
| en | what's playing? | What's playing? | What's playing? | 0.0 | 2.2 |
| en | play believer on youtube | Play believer on YouTube. | Play believer on YouTube. | 0.0 | 2.261 |
| te | పాట పెట్టు | పాట పెట్టు | పాట పెట్టు | 0.0 | 3.03 |
| te | ఇళయరాజా పాటలు పెట్టు | ఇళయ రాజా పాటలు పెట్టు | ఇళయ రాజా పాటలు పెట్టు | 0.0 | 2.621 |
| te | పాట ఆపు | పాట ఆపు | పాట ఆపు | 0.0 | 2.494 |
| te | తర్వాతి పాట | తర్వాత పాల | తర్వాత పాల | 0.2 | 2.49 |
| te | మ్యూజిక్ ఆపేయి | మ్యూజిక్ ఆపే | మ్యూజిక్ ఆపే | 0.154 | 2.52 |
| te | సౌండ్ పెంచు | సాం పెన్చు | సాం పెన్చు | 0.5 | 2.579 |
| te | వాల్యూమ్ తగ్గించు | వాల్యూమ్ తగ్గించు | వాల్యూమ్ తగ్గించు | 0.0 | 2.582 |
| te | వాల్యూమ్ యాభై పెట్టు | వాల్ యు యాభై పెట్టు | వాల్ యు యాభై పెట్టు | 0.167 | 2.643 |
| te | మ్యూట్ చేయి | మ్యూట్ చే | Mute change. | 0.2 | 2.325 |
| te | యూట్యూబ్ లో బాహుబలి పాటలు పెట్టు | యూ ట్యుబ్ లో బాహుభలి పాటలు పెటు | యూ ట్యుబ్ లో బాహుభలి పాటలు పెటు | 0.143 | 2.846 |
| te | నోట్‌ప్యాడ్ ఓపెన్ చేయి | నోట పాయింట్ ఓపెన్ జే | Open the Notepad. | 0.45 | 2.311 |
| te | కాలిక్యులేటర్ మూసేయి | కాలీ కిలేటర్ మూస | काली के लेटर मुंह से | 0.368 | 3.271 |
| hi | गाना चलाओ | गाना चलाओ | गाना चलाओ | 0.0 | 2.428 |
| hi | किशोर कुमार के गाने बजाओ | किशोर कुमार के गाने बजा | किशोर कुमार के गाने बजा | 0.05 | 2.54 |
| hi | अगला गाना | गाम | गाम | 0.75 | 2.369 |
| hi | गाना रोको | गाना रोको | गाना रोको | 0.0 | 2.369 |
| hi | आवाज़ बढ़ाओ | आवास बढ़ा | आवास बढ़ा | 0.3 | 2.475 |
| hi | आवाज़ कम करो | आवास कम करो | आवास कम करो | 0.2 | 2.382 |
| hi | वॉल्यूम 60 करो | वॉयून सात करो | वॉयून सात करो | 0.5 | 2.658 |
| hi | यूट्यूब पर भजन चलाओ | यूट्यू पर भजन चला | यूट्यू पर भजन चला | 0.125 | 2.425 |
| hi | नोटपैड खोलो | नोटपैड खोलो | नोटपैड खोलो | 0.0 | 2.458 |
| hi | नोटपैड बंद करो | नोट पैर बंद करो | नोट पैर बंद करो | 0.083 | 2.41 |
| hi | दस मिनट का टाइमर लगाओ | दस मिनट का तायबर लगा | दस मिनट का तायबर लगा | 0.235 | 2.516 |
| hi | सुबह 6 बजे का अलार्म लगाओ | सुबह छह बजे का अलाम लगा | सुबह छह बजे का अलाम लगा | 0.25 | 2.492 |

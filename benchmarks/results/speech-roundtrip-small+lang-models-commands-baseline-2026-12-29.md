# Speech evaluation (roundtrip, small+lang-models)

Run: 2026-12-29T15:04:10 on Intel64 Family 6 Model 186 Stepping 2, GenuineIntel (16 threads, 15.6 GB RAM)

> SYNTHETIC: Piper TTS audio transcribed by Whisper. Real human speech will score worse; use `--mode recordings` for real accuracy.

| lang | n | lang-ID acc | CER (forced lang) | CER (auto lang) | WER (forced) | STT RTF | STT s | TTS RTF |
|---|---|---|---|---|---|---|---|---|
| en | 12 | 100% | 0.051 | 0.051 | 0.118 | 2.272 | 2.367 | 0.05 |
| hi | 12 | 67% | 0.178 | 0.518 | 0.528 | 1.765 | 2.442 | 0.058 |
| te | 12 | 67% | 0.293 | 0.516 | 0.736 | 1.805 | 2.567 | 0.291 |

App path (light-model language check with the conversation's language as hint, then transcription; the app's STT settings):

| lang | n | audio s (median) | app STT s (median) | app STT s (max) | lang-ID acc | CER | routes right |
|---|---|---|---|---|---|---|---|
| en | 12 | 1.045 | 3.09 | 3.755 | 100% | 0.051 | 10/12 (text itself: 12/12) |
| hi | 12 | 1.37 | 3.301 | 6.008 | 67% | 0.518 | 2/12 (text itself: 12/12) |
| te | 12 | 1.405 | 5.572 | 6.03 | 67% | 0.516 | 3/12 (text itself: 12/12) |

| lang | reference | transcript (forced) | transcript (app) | CER | app s |
|---|---|---|---|---|---|
| en | play some music | Play some music. | Play some music. | 0.0 | 3.755 |
| en | play arijit singh songs | Play Aragit's Sing Songs. | Play Aragit's Sing Songs. | 0.2 | 3.096 |
| en | put on some lofi music | Put on some lofi music. | Put on some lofi music. | 0.0 | 3.035 |
| en | pause the music | Pause the music. | Pause the music. | 0.0 | 3.003 |
| en | pause | Pause! | Pause! | 0.0 | 2.98 |
| en | resume | Resume. | Resume. | 0.0 | 3.053 |
| en | next song | Next song. | Next song. | 0.0 | 3.13 |
| en | skip this song | Keep the song. | Keep the song. | 0.417 | 3.163 |
| en | play the previous song | Play the previous song. | Play the previous song. | 0.0 | 3.122 |
| en | stop the music | Stop the music. | Stop the music. | 0.0 | 3.13 |
| en | what's playing? | What's playing? | What's playing? | 0.0 | 3.084 |
| en | play believer on youtube | Play believer on YouTube. | Play believer on YouTube. | 0.0 | 3.04 |
| te | పాట పెట్టు | పాత పెట్టు | పాత పెట్టు | 0.111 | 4.271 |
| te | ఇళయరాజా పాటలు పెట్టు | ఎన్ రాజా పాటలు పెట్టు | ఎన్ రాజా పాటలు పెట్టు | 0.167 | 3.463 |
| te | పాట ఆపు | పాట ఆపు | పాట ఆపు | 0.0 | 5.574 |
| te | తర్వాతి పాట | తర్వాత పరే | తర్వాత పరే | 0.3 | 5.571 |
| te | మ్యూజిక్ ఆపేయి | మ్యూజిక్ ఆపై | Music Ape. | 0.231 | 5.489 |
| te | సౌండ్ పెంచు | సాంగ్ పెన్సు | సాంగ్ పెన్సు | 0.5 | 5.583 |
| te | వాల్యూమ్ తగ్గించు | వాల్యూమ్ తగ్గించు | Volume Tug Into. | 0.0 | 5.471 |
| te | వాల్యూమ్ యాభై పెట్టు | వ్యాల్మీ యబై పెట్టు | వ్యాల్మీ యబై పెట్టు | 0.389 | 5.661 |
| te | మ్యూట్ చేయి | మ్యూజి | Mute. | 0.5 | 6.03 |
| te | యూట్యూబ్ లో బాహుబలి పాటలు పెట్టు | యూ ట్యుబ్ లో బాహుమలి పాఠాలు పెట | యూ ట్యుబ్ లో బాహుమలి పాఠాలు పెట | 0.25 | 5.885 |
| te | నోట్‌ప్యాడ్ ఓపెన్ చేయి | నోట్ పార్క్ జీ | Open the Notepad. | 0.6 | 5.328 |
| te | కాలిక్యులేటర్ మూసేయి | కాల్ కిలేటర్ జి | కాల్ కిలేటర్ జి | 0.474 | 5.676 |
| hi | गाना चलाओ | गाना चला | गाना चला | 0.125 | 4.078 |
| hi | किशोर कुमार के गाने बजाओ | किशोर कुमार के गाने बजाओ | किशोर कुमार के गाने बजाओ | 0.0 | 3.187 |
| hi | अगला गाना | बला गाना | A blogger. | 0.25 | 5.268 |
| hi | गाना रोको | गाना रोको | गाना रोको | 0.0 | 3.108 |
| hi | आवाज़ बढ़ाओ | आवास बढ़ा | Abbas Badhau | 0.3 | 6.008 |
| hi | आवाज़ कम करो | आवास कम करो | आवास कम करो | 0.2 | 3.146 |
| hi | वॉल्यूम 60 करो | वॉल्यूम सात करो | वॉल्यूम सात करो | 0.25 | 3.181 |
| hi | यूट्यूब पर भजन चलाओ | यूट्यू पर भजन चला | यूट्यू पर भजन चला | 0.125 | 3.262 |
| hi | नोटपैड खोलो | नोट पैड खोलो | Notepad Gholo | 0.0 | 5.406 |
| hi | नोटपैड बंद करो | नोट पैड बंद करो | Note pad BANDH KARU | 0.0 | 5.413 |
| hi | दस मिनट का टाइमर लगाओ | टाइम लगा | टाइम लगा | 0.588 | 3.177 |
| hi | सुबह 6 बजे का अलार्म लगाओ | सुबह छह बजे का आलाम लगा | सुबह छह बजे का आलाम लगा | 0.3 | 3.341 |

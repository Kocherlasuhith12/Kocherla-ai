# Speech evaluation (roundtrip, small+lang-models)

Run: 2026-12-29T14:56:53 on Intel64 Family 6 Model 186 Stepping 2, GenuineIntel (16 threads, 15.6 GB RAM)

> SYNTHETIC: Piper TTS audio transcribed by Whisper. Real human speech will score worse; use `--mode recordings` for real accuracy.

| lang | n | lang-ID acc | CER (forced lang) | CER (auto lang) | WER (forced) | STT RTF | STT s | TTS RTF |
|---|---|---|---|---|---|---|---|---|
| en | 8 | 100% | 0.026 | 0.026 | 0.042 | 1.1 | 2.323 | 0.061 |
| hi | 8 | 100% | 0.116 | 0.116 | 0.115 | 1.167 | 2.489 | 0.05 |
| te | 8 | 100% | 0.045 | 0.045 | 0.165 | 1.319 | 2.761 | 0.276 |

App path (light-model language check with the conversation's language as hint, then transcription; the app's STT settings):

| lang | n | audio s (median) | app STT s (median) | app STT s (max) | lang-ID acc | CER | routes right |
|---|---|---|---|---|---|---|---|
| en | 8 | 2.136 | 2.967 | 3.047 | 100% | 0.026 | - |
| hi | 8 | 2.159 | 3.237 | 4.243 | 100% | 0.116 | - |
| te | 8 | 2.101 | 3.487 | 5.727 | 100% | 0.045 | - |

| lang | reference | transcript (forced) | transcript (app) | CER | app s |
|---|---|---|---|---|---|
| en | What is the weather like today? | What is the weather like today? | What is the weather like today? | 0.0 | 2.986 |
| en | Please set a reminder for my meeting at five. | Please set a reminder for my meeting at 5. | Please set a reminder for my meeting at 5. | 0.111 | 2.835 |
| en | Explain how a neural network learns. | Explain how a neural network learns. | Explain how a neural network learns. | 0.0 | 2.808 |
| en | Open the calculator application. | Open the calculator application. | Open the calculator application. | 0.0 | 2.948 |
| en | My sister lives in Vijayawada. | My sister lives in Vijayawada. | My sister lives in Vijayawada. | 0.0 | 2.928 |
| en | How many kilometres is it from Hyderabad to Chennai? | How many kilometers is it from Haiderabad to Chennai? | How many kilometers is it from Haiderabad to Chennai? | 0.093 | 3.047 |
| en | Tell me a short story about a clever crow. | Tell me a short story about a clever crow. | Tell me a short story about a clever crow. | 0.0 | 2.992 |
| en | What time is it right now? | What time is it right now? | What time is it right now? | 0.0 | 2.989 |
| te | ఈరోజు వాతావరణం ఎలా ఉంది? | ఈ రోజు వాతావరణం ఎలా ఉంది | ఈ రోజు వాతావరణం ఎలా ఉంది | 0.0 | 4.297 |
| te | కృత్రిమ మేధస్సు అంటే ఏమిటి? | కృత్రిమ మేధస్సు అంటే ఏమిటి | కృత్రిమ మేధస్సు అంటే ఏమిటి | 0.0 | 3.347 |
| te | నాకు ఒక చిన్న కథ చెప్పండి. | నాకు ఒక చిన్న కథ చెప్పండి | నాకు ఒక చిన్న కథ చెప్పండి | 0.0 | 3.379 |
| te | రేపు ఉదయం ఏడు గంటలకు నన్ను నిద్ర లేపండి. | రేపు ఉదయం ఏడు జట్లకు ‌ నన్ను  ‌ మిత్రలేబండి | రేపు ఉదయం ఏడు జట్లకు ‌ నన్ను  ‌ మిత్రలేబండి | 0.242 | 3.703 |
| te | హైదరాబాద్ నుండి విజయవాడకు ఎంత దూరం? | హైదరాబాద్ నుండి విజయవాడకు ఎంత దూరం | హైదరాబాద్ నుండి విజయవాడకు ఎంత దూరం | 0.0 | 3.577 |
| te | మా అమ్మ పేరు లక్ష్మి. | మా అమ్మ పేరు లక్ష్యం | మా అమ్మ పేరు లక్ష్యం | 0.118 | 5.727 |
| te | ఈ పాట చాలా బాగుంది. | ఈ పాట చాలా బాగుంది | ఈ పాట చాలా బాగుంది | 0.0 | 3.398 |
| te | ఇప్పుడు సమయం ఎంత? | ఇప్పుడు సమయం ఎంత | ఇప్పుడు సమయం ఎంత | 0.0 | 3.249 |
| hi | आज मौसम कैसा है? | आज मौसम कैसा है | आज मौसम कैसा है | 0.0 | 4.243 |
| hi | कृत्रिम बुद्धिमत्ता क्या है? | पृथ्वी क्या है | पृथ्वी क्या है | 0.667 | 3.098 |
| hi | मुझे एक छोटी सी कहानी सुनाओ। | मुझे एक छोटी सी कहानी सुनाओ | मुझे एक छोटी सी कहानी सुनाओ | 0.0 | 3.398 |
| hi | कल सुबह सात बजे मुझे जगा देना। | कल सुबह सात बजे मुझे जगा देना | कल सुबह सात बजे मुझे जगा देना | 0.0 | 3.313 |
| hi | दिल्ली से मुंबई कितनी दूर है? | दिल्ली से मुंबई कितनी दूर है | दिल्ली से मुंबई कितनी दूर है | 0.0 | 3.24 |
| hi | मेरी बहन का नाम प्रिया है। | मेरी बहन का नाम प्रिय है | मेरी बहन का नाम प्रिय है | 0.05 | 3.134 |
| hi | यह गाना बहुत अच्छा है। | यह गाना बहुत अच्छा है | यह गाना बहुत अच्छा है | 0.0 | 3.234 |
| hi | अभी कितने बजे हैं? | अभी कितने बच्चे हैं | अभी कितने बच्चे हैं | 0.214 | 3.203 |

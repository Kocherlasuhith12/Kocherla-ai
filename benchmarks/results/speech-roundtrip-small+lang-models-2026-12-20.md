# Speech evaluation (roundtrip, small+lang-models)

Run: 2026-12-20T05:32:02 on Intel64 Family 6 Model 186 Stepping 2, GenuineIntel (16 threads, 15.6 GB RAM)

> SYNTHETIC: Piper TTS audio transcribed by Whisper. Real human speech will score worse; use `--mode recordings` for real accuracy.

| lang | n | lang-ID acc | CER (forced lang) | CER (auto lang) | WER (forced) | STT RTF | STT s | TTS RTF |
|---|---|---|---|---|---|---|---|---|
| en | 8 | 100% | 0.026 | 0.026 | 0.042 | 1.409 | 3.1 | 0.05 |
| hi | 8 | 100% | 0.086 | 0.086 | 0.115 | 0.9 | 1.735 | 0.042 |
| te | 8 | 100% | 0.053 | 0.053 | 0.165 | 0.887 | 1.906 | 0.049 |

| lang | reference | transcript (forced) | CER |
|---|---|---|---|
| en | What is the weather like today? | What is the weather like today? | 0.0 |
| en | Please set a reminder for my meeting at five. | Please set a reminder for my meeting at 5. | 0.111 |
| en | Explain how a neural network learns. | Explain how a neural network learns. | 0.0 |
| en | Open the calculator application. | Open the calculator application. | 0.0 |
| en | My sister lives in Vijayawada. | My sister lives in Vijayawada. | 0.0 |
| en | How many kilometres is it from Hyderabad to Chennai? | How many kilometers is it from Haiderabad to Chennai? | 0.093 |
| en | Tell me a short story about a clever crow. | Tell me a short story about a clever crow. | 0.0 |
| en | What time is it right now? | What time is it right now? | 0.0 |
| te | ఈరోజు వాతావరణం ఎలా ఉంది? | ఈ రోజు వాతావరణం ఎలా ఉంది | 0.0 |
| te | కృత్రిమ మేధస్సు అంటే ఏమిటి? | కృత్రిమ మేధస్సు అంటే ఏమిటి | 0.0 |
| te | నాకు ఒక చిన్న కథ చెప్పండి. | నాకు ఒక చిన్న కథ చెప్పండి | 0.0 |
| te | రేపు ఉదయం ఏడు గంటలకు నన్ను నిద్ర లేపండి. | రేపు ఉదయం ఏడు జట్లకు ‌నన్ను ।ిగ్రా | 0.364 |
| te | హైదరాబాద్ నుండి విజయవాడకు ఎంత దూరం? | హైదరాబాద్ నుండి విజయవాడకు ఎంత దూరం | 0.0 |
| te | మా అమ్మ పేరు లక్ష్మి. | మా అమ్మ పేరు లక్ష్ని | 0.059 |
| te | ఈ పాట చాలా బాగుంది. | ఈ పాట చాలా బాగుంది | 0.0 |
| te | ఇప్పుడు సమయం ఎంత? | ఇప్పుడు సమయం ఎంత | 0.0 |
| hi | आज मौसम कैसा है? | आज मौसम कैसा है | 0.0 |
| hi | कृत्रिम बुद्धिमत्ता क्या है? | बुद्धिमता क्या है | 0.375 |
| hi | मुझे एक छोटी सी कहानी सुनाओ। | मुझे एक छोटी सी कहानी सुनाओ | 0.0 |
| hi | कल सुबह सात बजे मुझे जगा देना। | कल सुबह सात बजे मुझे जगा देना | 0.0 |
| hi | दिल्ली से मुंबई कितनी दूर है? | दिल्ली से मुंबई कितनी दूर है | 0.0 |
| hi | मेरी बहन का नाम प्रिया है। | मेरी बहन का नाम पिया है | 0.1 |
| hi | यह गाना बहुत अच्छा है। | यह गाना बहुत अच्छा है | 0.0 |
| hi | अभी कितने बजे हैं? | अभी कितने बच्चे हैं | 0.214 |

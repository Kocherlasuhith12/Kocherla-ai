# Speech evaluation (roundtrip, small)

Run: 2026-12-20T04:57:30 on Intel64 Family 6 Model 186 Stepping 2, GenuineIntel (16 threads, 15.6 GB RAM)

> SYNTHETIC: Piper TTS audio transcribed by Whisper. Real human speech will score worse; use `--mode recordings` for real accuracy.

| lang | n | lang-ID acc | CER (forced lang) | CER (auto lang) | WER (forced) | STT RTF | STT s | TTS RTF |
|---|---|---|---|---|---|---|---|---|
| en | 8 | 100% | 0.020 | 0.020 | 0.078 | 0.718 | 1.574 | 0.04 |
| hi | 8 | 100% | 0.163 | 0.163 | 0.308 | 0.984 | 1.948 | 0.052 |
| te | 8 | 100% | 1.359 | 1.593 | 1.031 | 9.612 | 21.428 | 0.057 |

| lang | reference | transcript (forced) | CER |
|---|---|---|---|
| en | What is the weather like today? | What is the weather like today? | 0.0 |
| en | Please set a reminder for my meeting at five. | Please set a reminder for my meeting at 5. | 0.111 |
| en | Explain how a neural network learns. | Explain how a neural network learns. | 0.0 |
| en | Open the calculator application. | Open the calculator application. | 0.0 |
| en | My sister lives in Vijayawada. | My sister lives in Vijaya Wada. | 0.0 |
| en | How many kilometres is it from Hyderabad to Chennai? | How many kilometers is it from Hyderabad to Chennai? | 0.047 |
| en | Tell me a short story about a clever crow. | Tell me a short story about a clever crow. | 0.0 |
| en | What time is it right now? | What time is it right now? | 0.0 |
| te | ఈరోజు వాతావరణం ఎలా ఉంది? | సిలులుసిలు. | 0.9 |
| te | కృత్రిమ మేధస్సు అంటే ఏమిటి? | ఆది మారికికినినినాసినినికినిని. | 1.043 |
| te | నాకు ఒక చిన్న కథ చెప్పండి. | లిల్వాద్రు. | 0.857 |
| te | రేపు ఉదయం ఏడు గంటలకు నన్ను నిద్ర లేపండి. | త్త్త్స్వారినినింభారి సారెలునిందారెని. | 0.97 |
| te | హైదరాబాద్ నుండి విజయవాడకు ఎంత దూరం? | 5 అనిల్ట్తో ఇదిలులు. | 0.9 |
| te | మా అమ్మ పేరు లక్ష్మి. | పని సంవాస్లి సంవాస్లార్ సంవార్ నోనోన్సంవర్. | 2.0 |
| te | ఈ పాట చాలా బాగుంది. | తులులలలు సంభాస్ని సంవాలితురోయసింటి సల్స్రంట్పాదార్రోకుతుసి | 3.2 |
| te | ఇప్పుడు సమయం ఎంత? |  | 1.0 |
| hi | आज मौसम कैसा है? | आज मोस्सम कैसा है। | 0.25 |
| hi | कृत्रिम बुद्धिमत्ता क्या है? | क्रित्ट्टिन बूद्ही मत्ता क्या है? | 0.417 |
| hi | मुझे एक छोटी सी कहानी सुनाओ। | मुजी एक चोटी सी कहानी सूनाव | 0.227 |
| hi | कल सुबह सात बजे मुझे जगा देना। | कर सुबहा साथ बजे मुझे जगा देना | 0.13 |
| hi | दिल्ली से मुंबई कितनी दूर है? | दिल्ली से बूमबै कितनी दूर है। | 0.174 |
| hi | मेरी बहन का नाम प्रिया है। | मेरी बहन का नाम प्रीया है. | 0.05 |
| hi | यह गाना बहुत अच्छा है। | यहे गाना बहुत अच्छा है। | 0.059 |
| hi | अभी कितने बजे हैं? | अभी कितने बजे हैं? | 0.0 |

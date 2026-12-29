# LLM engines: qwen3-4b-voiceprompt (2026-12-29)

Machine: {'cpu': 'Intel64 Family 6 Model 186 Stepping 2, GenuineIntel', 'logical_cpus': 16, 'ram_gb': 15.6, 'os': 'Windows-10-10.0.26300-SP0', 'on_battery': False}. System prompt: KOCHERLA voice prompt (build_system_prompt). Prompts: 6 (2 en, 2 te, 2 hi) x 1 runs, greedy, max 160 tokens. Medians; TTFT from the first run only (repeats can hit a prompt cache). tokens/s only where the engine reports tokens.

| Target | Load s | Prompt tokens | TTFT s (en / te / hi) | Decode tok/s | Telugu script | Hindi script | Error |
|---|---|---|---|---|---|---|---|
| `openvino:qwen3-4b-int4-ov@CPU` | 7.44 | 446.5 | 2.681 / 4.211 / 2.762 | 10.9 | 1.0 | 1.0 |  |
| `openvino:qwen3-4b-int4-ov@GPU` | 36.61 | 446.5 | 1.083 / 2.085 / 1.51 | 12.765 | 1.0 | 1.0 |  |
| `ollama:qwen3:4b` | 5.04 | 444.5 | 2.572 / 4.29 / 2.849 | 10.105 | 0.036 | 0.03 |  |

## Replies (first run)

- `openvino:qwen3-4b-int4-ov@CPU` [en] Why is the sky blue? → The sky appears blue because shorter wavelengths of light, like blue, are scattered more by the atmosphere than longer wavelengths, like red. Our eyes are more sensitive to blue light, which makes the sky look blue during the day.
- `openvino:qwen3-4b-int4-ov@CPU` [en] Give me three tips to sleep better. → To sleep better, try keeping a consistent bedtime routine, create a relaxing sleep environment, and limit screen time before bed.
- `openvino:qwen3-4b-int4-ov@CPU` [te] వర్షాకాలంలో ఆరోగ్యంగా ఉండటానికి ఏం చేయాలి? → వర్షాకాలంలో ఆరోగ్యంగా ఉండటానికి త్యాగం అవసరం. దూషణ తగ్గించడానికి బాహ్య వాతావరణం గురించి తీవ్రంగా గుర్థావు.
- `openvino:qwen3-4b-int4-ov@CPU` [te] ఇంటర్వ్యూకి ఎలా సిద్ధం కావాలి? → ఇంటర్వ్యూకి సిద్ధం కావడానికి అవుట్ కామ్ప్యూటర్ గురించి తెలుసు, అందు ద్వారా ప్రశ్నాలను చూసి సమాధానాలను ర�
- `openvino:qwen3-4b-int4-ov@CPU` [hi] सुबह जल्दी उठने के फायदे क्या हैं? → सुबह जल्दी उठना आपके स्वास्थ्य के लिए बहुत फायदेमंड़ होता है। इससे आपका शरीर अच्छी तरह से चलता है और आप अपने कार्य के लिए ऊर्जा भरे रहते हैं। इससे आपके मन के लिए भी अच
- `openvino:qwen3-4b-int4-ov@CPU` [hi] पानी ज़्यादा पीना क्यों ज़रूरी है? → पानी लगभग सभी शरीर के अंगों में आवश्यक है। इसके बिना शरीर ठंडा हो जाता है और ऊत्सर्जन बढ़ जाता है। आप अपने शरीर के लिए पानी के साथ रहें।
- `openvino:qwen3-4b-int4-ov@GPU` [en] Why is the sky blue? → The sky appears blue because shorter wavelengths of light, like blue, scatter more easily in the atmosphere than longer wavelengths, like red or yellow. Our eyes are more sensitive to blue light, which makes the sky look blue during the day
- `openvino:qwen3-4b-int4-ov@GPU` [en] Give me three tips to sleep better. → Try to keep a consistent sleep schedule, create a relaxing bedtime routine, and make sure your sleeping environment is cool, dark, and quiet.
- `openvino:qwen3-4b-int4-ov@GPU` [te] వర్షాకాలంలో ఆరోగ్యంగా ఉండటానికి ఏం చేయాలి? → వర్షాకాలంలో ఆరోగ్యంగా ఉండటానికి త్వరిని బాధించడం, దూషణ నుంచి అవుట్ చేయడం, చిటిక్కులు తప్పనిసరిగా గుణించడ
- `openvino:qwen3-4b-int4-ov@GPU` [te] ఇంటర్వ్యూకి ఎలా సిద్ధం కావాలి? → ఇంటర్వ్యూకి సిద్ధం కావడానికి అవుట్ కమ్యూనికేషన్ గురించి తెలుసుకోవడం, స్క్రీన్ ప్రైవేట్ కోసం సిద్ధం కావడం
- `openvino:qwen3-4b-int4-ov@GPU` [hi] सुबह जल्दी उठने के फायदे क्या हैं? → सुबह जल्दी उठना आपके स्वास्थ्य के लिए बहुत फायदेमंड़ होता है। इससे आपका शरीर अच्छी तरह से चलता है और आप अपने कार्य के लिए ऊर्जा भरे रहते हैं। इससे आपके मन के लिए भी अच
- `openvino:qwen3-4b-int4-ov@GPU` [hi] पानी ज़्यादा पीना क्यों ज़रूरी है? → पानी लगभग सभी शरीर के अंगों के लिए आवश्यक है। इसके बिना शरीर ठंडा रहता है और ऊर्जा कम हो जाती है। आप अपने शरीर में जल के संतुलन को बनाए रखने के लिए दैनिक आवश्यकता भरे पान
- `ollama:qwen3:4b` [en] Why is the sky blue? → Okay, the user asked why the sky is blue. I need to explain that in a simple way without any markdown or technical jargon. Let me recall: the sky appears blue because of Rayleigh scattering. Short wavelengths like blue and violet light scat
- `ollama:qwen3:4b` [en] Give me three tips to sleep better. → We are in a chat where I am KOCHERLA AI, an offline personal assistant running on the user's device.
 The user asked for three tips to sleep better.
 Since I cannot do anything on the device or open apps/websites, etc., I must give advice w
- `ollama:qwen3:4b` [te] వర్షాకాలంలో ఆరోగ్యంగా ఉండటానికి ఏం చేయాలి? → Okay, the user is asking about what to do to stay healthy during the rainy season. Let me think.

First, I need to recall common health tips for monsoon in Telugu. Monsoon brings rain, so things like staying hydrated, avoiding standing wate
- `ollama:qwen3:4b` [te] ఇంటర్వ్యూకి ఎలా సిద్ధం కావాలి? → Okay, the user is asking how to prepare for an interview. Let me think about this.

First, I need to respond in Telugu using spoken language. The example given uses phrases like "నీ కోడ్ పంపించు..." so I should keep it conversational.

The 
- `ollama:qwen3:4b` [hi] सुबह जल्दी उठने के फायदे क्या हैं? → Okay, let's see. The user is asking about the benefits of waking up early in the morning. I need to respond in Hindi using Devanagari script.

First, I should recall common health benefits related to early rising. Things like better sleep q
- `ollama:qwen3:4b` [hi] पानी ज़्यादा पीना क्यों ज़रूरी है? → Okay, the user is asking in Hindi: "पानी ज़्यादा पीना क्यों ज़रूरी है?" which translates to "Why is it necessary to drink more water?"

First, I need to recall the correct medical advice. Drinking water is important for hydration, but "more

# LLM engines: gemma3-4b-llamacpp-vulkan (2026-12-29)

Machine: {'cpu': 'Intel64 Family 6 Model 186 Stepping 2, GenuineIntel', 'logical_cpus': 16, 'ram_gb': 15.6, 'os': 'Windows-10-10.0.26300-SP0', 'on_battery': False}. System prompt: You are KOCHERLA, a helpful offline assistant. Answer in the. Prompts: 6 (2 en, 2 te, 2 hi) x 2 runs, greedy, max 160 tokens. Medians; TTFT from the first run only (repeats can hit a prompt cache). tokens/s only where the engine reports tokens.

| Target | Load s | Prompt tokens | TTFT s (en / te / hi) | Decode tok/s | Telugu script | Hindi script | Error |
|---|---|---|---|---|---|---|---|
| `llamacpp:gemma3:4b` | — | 45.5 | 0.594 / 0.596 / 0.585 | 11.33 | 1.0 | 1.0 |  |

## Replies (first run)

- `llamacpp:gemma3:4b` [en] Why is the sky blue? → The sky appears blue because of a phenomenon called Rayleigh scattering! Shorter wavelengths of light, like blue, are scattered more by the Earth's atmosphere than longer wavelengths like red. That scattered blue light is what we see when w
- `llamacpp:gemma3:4b` [en] Give me three tips to sleep better. → Okay, here are three tips to help you sleep better: 

1.  Establish a relaxing bedtime routine to signal your body it's time to wind down. 
2.  Make sure your bedroom is dark, quiet, and cool for optimal sleep. 
3.  Avoid screens and caffei
- `llamacpp:gemma3:4b` [te] వర్షాకాలంలో ఆరోగ్యంగా ఉండటానికి ఏం చేయాలి? → వర్షాకాలంలో ఆరోగ్యంగా ఉండటానికి, మీరు బాగా తినాలి మరియు తగినంత నీరు త్రాగాలి. అలాగే, మీ శరీరాన్ని పొడిగా ఉంచడానికి తడి దుస్తులను వెంటనే మార్చండి మరియు మీ ఇంటిని శుభ్రంగా ఉంచుకోండి.
- `llamacpp:gemma3:4b` [te] ఇంటర్వ్యూకి ఎలా సిద్ధం కావాలి? → ఖచ్చితంగా! ఇంటర్వ్యూకి సిద్ధం కావడానికి, మీరు కంపెనీ గురించి పరిశోధన చేయండి మరియు సాధారణ ప్రశ్నలకు సమాధానాలను ప్రాక్టీస్ చేయండి. మీ బలాలు మరియు అనుభవాలను నొక్కి చెప్పడానికి సిద్ధంగా ఉండండి.
- `llamacpp:gemma3:4b` [hi] सुबह जल्दी उठने के फायदे क्या हैं? → सुबह जल्दी उठने के कई फायदे हैं, जैसे कि आप अधिक उत्पादक और ऊर्जावान महसूस करते हैं। यह आपको अपने दिन की शुरुआत शांति से करने और अपने लक्ष्यों को प्राप्त करने में मदद कर सकता है। इसके अतिरिक्त, यह आपके स्वास्थ्य और कल्याण के लिए भी अच्छा है
- `llamacpp:gemma3:4b` [hi] पानी ज़्यादा पीना क्यों ज़रूरी है? → पानी पीना हमारे शरीर के लिए बहुत ज़रूरी है क्योंकि यह हमें हाइड्रेटेड रखता है और हमारे अंगों को ठीक से काम करने में मदद करता है। यह हमारे शरीर के तापमान को नियंत्रित करने और कोशिकाओं को पोषण देने में भी मदद करता है।

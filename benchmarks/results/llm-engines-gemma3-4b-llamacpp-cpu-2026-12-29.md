# LLM engines: gemma3-4b-llamacpp-cpu (2026-12-29)

Machine: {'cpu': 'Intel64 Family 6 Model 186 Stepping 2, GenuineIntel', 'logical_cpus': 16, 'ram_gb': 15.6, 'os': 'Windows-10-10.0.26300-SP0', 'on_battery': False}. System prompt: You are KOCHERLA, a helpful offline assistant. Answer in the. Prompts: 6 (2 en, 2 te, 2 hi) x 2 runs, greedy, max 160 tokens. Medians; TTFT from the first run only (repeats can hit a prompt cache). tokens/s only where the engine reports tokens.

| Target | Load s | Prompt tokens | TTFT s (en / te / hi) | Decode tok/s | Telugu script | Hindi script | Error |
|---|---|---|---|---|---|---|---|
| `llamacpp:gemma3:4b` | — | 45.5 | 0.657 / 0.821 / 0.716 | 10.96 | 1.0 | 1.0 |  |

## Replies (first run)

- `llamacpp:gemma3:4b` [en] Why is the sky blue? → The sky appears blue because of a phenomenon called Rayleigh scattering! Shorter wavelengths of light, like blue, are scattered more by the Earth's atmosphere than other colors. That's why we see blue when we look up!
- `llamacpp:gemma3:4b` [en] Give me three tips to sleep better. → Okay, here are three tips to help you sleep better: 

1.  Establish a relaxing bedtime routine to signal your body it's time to wind down. 
2.  Make sure your bedroom is dark, quiet, and cool for optimal sleep. 
3.  Avoid screens and caffei
- `llamacpp:gemma3:4b` [te] వర్షాకాలంలో ఆరోగ్యంగా ఉండటానికి ఏం చేయాలి? → వర్షాకాలంలో ఆరోగ్యంగా ఉండటానికి, తగినంత నీరు త్రాగాలి మరియు పండ్లు, కూరగాయలు ఎక్కువగా తినాలి. అలాగే, మీ శరీరాన్ని పొడిగా ఉంచడానికి తడిసిన దుస్తులను వెంటనే మార్చుకోండి. ఈ జాగ్రత్తలు తీసుకోవడం ద్వారా మీరు ఆరోగ్యంగా ఉండగలరు.
- `llamacpp:gemma3:4b` [te] ఇంటర్వ్యూకి ఎలా సిద్ధం కావాలి? → సరే, ఇంటర్వ్యూకి సిద్ధం కావడానికి, మీరు కంపెనీ గురించి తెలుసుకోవాలి మరియు మీ అనుభవం గురించి ఆలోచించాలి. మీ నైపుణ్యాలను ప్రదర్శించడానికి సిద్ధంగా ఉండండి మరియు ప్రశ్నలకు స్పష్టంగా సమాధానం చెప్పండి.
- `llamacpp:gemma3:4b` [hi] सुबह जल्दी उठने के फायदे क्या हैं? → सुबह जल्दी उठने के कई फायदे हैं, जैसे कि आप अधिक उत्पादक हो सकते हैं और दिन की शुरुआत शांत तरीके से कर सकते हैं। यह आपके स्वास्थ्य और कल्याण के लिए भी अच्छा है।
- `llamacpp:gemma3:4b` [hi] पानी ज़्यादा पीना क्यों ज़रूरी है? → पानी पीना हमारे शरीर के लिए बहुत ज़रूरी है क्योंकि यह हमारे अंगों को ठीक से काम करने में मदद करता है। यह हमें हाइड्रेटेड रखता है और हमारे शरीर के तापमान को नियंत्रित करता है।

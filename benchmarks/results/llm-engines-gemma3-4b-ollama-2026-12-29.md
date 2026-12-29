# LLM engines: gemma3-4b-ollama (2026-12-29)

Machine: {'cpu': 'Intel64 Family 6 Model 186 Stepping 2, GenuineIntel', 'logical_cpus': 16, 'ram_gb': 15.6, 'os': 'Windows-10-10.0.26300-SP0', 'on_battery': False}. System prompt: You are KOCHERLA, a helpful offline assistant. Answer in the. Prompts: 6 (2 en, 2 te, 2 hi) x 2 runs, greedy, max 160 tokens. Medians; TTFT from the first run only (repeats can hit a prompt cache). tokens/s only where the engine reports tokens.

| Target | Load s | Prompt tokens | TTFT s (en / te / hi) | Decode tok/s | Telugu script | Hindi script | Error |
|---|---|---|---|---|---|---|---|
| `ollama:gemma3:4b` | 6.44 | 50.5 | 0.786 / 0.855 / 0.802 | 11.21 | 1.0 | 1.0 |  |

## Replies (first run)

- `ollama:gemma3:4b` [en] Why is the sky blue? → The sky appears blue because of a phenomenon called Rayleigh scattering! Shorter wavelengths of light, like blue and violet, are scattered more by the Earth’s atmosphere than longer wavelengths like red.  That's why we see blue dominating t
- `ollama:gemma3:4b` [en] Give me three tips to sleep better. → Okay, here are three quick tips for better sleep: Try establishing a relaxing bedtime routine, ensure your bedroom is dark and quiet, and avoid screens before bed. Sweet dreams!
- `ollama:gemma3:4b` [te] వర్షాకాలంలో ఆరోగ్యంగా ఉండటానికి ఏం చేయాలి? → వర్షాకాలంలో ఆరోగ్యంగా ఉండాలంటే, తగినంత నీరు త్రాగాలి మరియు విటమిన్ సి అధికంగా ఉండే ఆహార పదార్థాలు తీసుకోవాలి. అంతేకాకుండా, శరీరాన్ని పొడిగా ఉంచడానికి తడి దుస్తులను వెంటనే మార్చుకోవాలి.
- `ollama:gemma3:4b` [te] ఇంటర్వ్యూకి ఎలా సిద్ధం కావాలి? → మీరు ఇంటర్వ్యూ కోసం బాగా సిద్ధం కావడానికి, మీ రెజ్యూమెను సమీక్షించండి మరియు సాధారణంగా అడిగే ప్రశ్నలకు సమాధానాలను ప్రాక్టీస్ చేయండి. అలాగే, కంపెనీ గురించి పరిశోధన చేయండి మరియు మీరు ఎందుకు ఆ ఉద్యోగానికి సరిపోతారో తెలియజేయండి.
- `ollama:gemma3:4b` [hi] सुबह जल्दी उठने के फायदे क्या हैं? → सुबह जल्दी उठने से आप तरोताजा महसूस करते हैं और दिन की शुरुआत सकारात्मक तरीके से कर पाते हैं। इसके अतिरिक्त, यह आपको अधिक उत्पादक बनाता है और स्वस्थ जीवनशैली अपनाने में मदद करता है।
- `ollama:gemma3:4b` [hi] पानी ज़्यादा पीना क्यों ज़रूरी है? → पानी हमारे शरीर के लिए बहुत ज़रूरी है क्योंकि यह हमें हाइड्रेटेड रखता है और हमारे अंगों को ठीक से काम करने में मदद करता है। पर्याप्त पानी पीने से हम स्वस्थ रहते हैं और बीमारियों से बचते हैं।

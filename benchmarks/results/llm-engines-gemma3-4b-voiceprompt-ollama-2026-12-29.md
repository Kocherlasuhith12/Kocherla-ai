# LLM engines: gemma3-4b-voiceprompt-ollama (2026-12-29)

Machine: {'cpu': 'Intel64 Family 6 Model 186 Stepping 2, GenuineIntel', 'logical_cpus': 16, 'ram_gb': 15.6, 'os': 'Windows-10-10.0.26300-SP0', 'on_battery': False}. System prompt: KOCHERLA voice prompt (build_system_prompt). Prompts: 6 (2 en, 2 te, 2 hi) x 1 runs, greedy, max 160 tokens. Medians; TTFT from the first run only (repeats can hit a prompt cache). tokens/s only where the engine reports tokens.

| Target | Load s | Prompt tokens | TTFT s (en / te / hi) | Decode tok/s | Telugu script | Hindi script | Error |
|---|---|---|---|---|---|---|---|
| `ollama:gemma3:4b` | 6.67 | 400.0 | 4.357 / 6.427 / 5.738 | 11.025 | 1.0 | 1.0 |  |

## Replies (first run)

- `ollama:gemma3:4b` [en] Why is the sky blue? → The sky appears blue because of a phenomenon called Rayleigh scattering. Shorter wavelengths of light, like blue, are scattered more by the Earth’s atmosphere than longer wavelengths like red.
- `ollama:gemma3:4b` [en] Give me three tips to sleep better. → Certainly! Here are three tips for helping you get a better night’s sleep. Try establishing a relaxing bedtime routine, ensuring your bedroom is dark and quiet, and avoiding screens before bed.
- `ollama:gemma3:4b` [te] వర్షాకాలంలో ఆరోగ్యంగా ఉండటానికి ఏం చేయాలి? → అవును, వర్షాకాలంలో ఆరోగ్యంగా ఉండాలంటే నీకు కొన్ని చిట్కాలు చెప్పనా. ఎక్కువగా నీరు త్రాగడం, పండ్ల గురించి శ్రద్ధ తీసుకోవడం మంచిది.
- `ollama:gemma3:4b` [te] ఇంటర్వ్యూకి ఎలా సిద్ధం కావాలి? → సరే, ఇంటర్వ్యూకి ప్రిపేర్ అవ్వడానికి చాలా మార్గాలున్నాయి. నీకోసం కొన్ని చిట్కాలు చెబుతాను, నువ్వు బాగా రాణించాలని కోరుకుంటున్నాను!
- `ollama:gemma3:4b` [hi] सुबह जल्दी उठने के फायदे क्या हैं? → सुबह जल्दी उठने से कई फ़ायदे हो सकते हैं। यह आपको ज़्यादा समय देता है और आप अपने दिन को बेहतर तरीके से प्लान कर सकते हैं। अगर आप चाहें तो इस बारे में और जानकारी मांग सकते हैं।
- `ollama:gemma3:4b` [hi] पानी ज़्यादा पीना क्यों ज़रूरी है? → पानी ज़्यादा पीना ज़रूरी है क्योंकि ये हमारे शरीर के लिए बहुत अच्छा होता है। ये हमें हाइड्रेटेड रखता है और कई तरह की बीमारियों से बचाता है। माफ़ कीजिए, मुझे इस बारे में ज़्यादा जानकारी नहीं है।

# LLM engines: gemma3-4b-voiceprompt-llamacpp-vulkan (2026-12-29)

Machine: {'cpu': 'Intel64 Family 6 Model 186 Stepping 2, GenuineIntel', 'logical_cpus': 16, 'ram_gb': 15.6, 'os': 'Windows-10-10.0.26300-SP0', 'on_battery': False}. System prompt: KOCHERLA voice prompt (build_system_prompt). Prompts: 6 (2 en, 2 te, 2 hi) x 1 runs, greedy, max 160 tokens. Medians; TTFT from the first run only (repeats can hit a prompt cache). tokens/s only where the engine reports tokens.

| Target | Load s | Prompt tokens | TTFT s (en / te / hi) | Decode tok/s | Telugu script | Hindi script | Error |
|---|---|---|---|---|---|---|---|
| `llamacpp:gemma3:4b` | — | 395.0 | 2.544 / 2.97 / 2.873 | 10.905 | 1.0 | 0.95 |  |

## Replies (first run)

- `llamacpp:gemma3:4b` [en] Why is the sky blue? → The sky appears blue due to a phenomenon called Rayleigh scattering. Sunlight is scattered by the tiny air molecules in the atmosphere, and blue light is scattered more than other colors.
- `llamacpp:gemma3:4b` [en] Give me three tips to sleep better. → Certainly, here are three tips to help you sleep better. Try establishing a relaxing bedtime routine, ensuring your bedroom is dark and quiet, and avoiding screens before bed. Would you like to explore any of these tips in more detail?
- `llamacpp:gemma3:4b` [te] వర్షాకాలంలో ఆరోగ్యంగా ఉండటానికి ఏం చేయాలి? → నీకు వర్షాకాలంలో ఆరోగ్యంగా ఉండాలని ఉంటే, నీకు తగినంత నీరు త్రాగాలి. అంతేకాకుండా, ఆరోగ్యకరమైన ఆహారం తీసుకోవడం చాలా ముఖ్యం.
- `llamacpp:gemma3:4b` [te] ఇంటర్వ్యూకి ఎలా సిద్ధం కావాలి? → సరే, ఇంటర్వ్యూకి ఎలా ప్రిపేర్ అవ్వాలో చూద్దాం. నీ కోడ్ పంపివ్వు, ఎక్కడ ఎర్రర్ వస్తుందో చూసి ఫిక్స్ చేద్దాం.
- `llamacpp:gemma3:4b` [hi] सुबह जल्दी उठने के फायदे क्या हैं? → सुबह जल्दी उठने के कई फायदे हैं, जैसे कि आप ज़्यादा productive हो सकते हैं और दिन की शुरुआत शांत तरीके से कर सकते हैं। यह आपके स्वास्थ्य के लिए भी अच्छा है। क्या आप जानना चाहेंगे कि यह कैसे काम करता है?
- `llamacpp:gemma3:4b` [hi] पानी ज़्यादा पीना क्यों ज़रूरी है? → पानी ज़्यादा पीना ज़रूरी है क्योंकि ये हमारे शरीर के लिए बहुत अच्छा है। ये हमें हाइड्रेटेड रखता है और हमारे अंगों को ठीक से काम करने में मदद करता है। माफ़ कीजिए, मैं ये नहीं बता सकता कि पानी पीने से आपको क्या फायदे होंगे।

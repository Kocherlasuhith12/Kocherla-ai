"""Short localised phrases the assistant speaks for commands (not LLM output)."""
from __future__ import annotations

T: dict[str, dict[str, str]] = {
    "time": {"en": "It's {time}, {date}.", "te": "ఇప్పుడు సమయం {time}, {date}.", "hi": "अभी {time} बजे हैं, {date}।"},
    "confirm": {"en": "Shall I {summary}? Say yes or no.",
                "te": "{summary} చేయాలా? అవును లేదా వద్దు అని చెప్పండి.",
                "hi": "क्या मैं {summary} करूँ? हाँ या नहीं कहिए।"},
    "opened": {"en": "Opened {app}.", "te": "{app} ఓపెన్ చేశాను.", "hi": "{app} खोल दिया।"},
    "done": {"en": "Done.", "te": "పూర్తయింది.", "hi": "हो गया।"},
    "declined": {"en": "Okay, cancelled.", "te": "సరే, రద్దు చేశాను.", "hi": "ठीक है, रद्द कर दिया।"},
    "nothing_pending": {"en": "There is nothing waiting for confirmation.",
                        "te": "నిర్ధారించాల్సినది ఏమీ లేదు.", "hi": "पुष्टि के लिए कुछ भी बाकी नहीं है।"},
    "remembered": {"en": "Okay, I'll remember that.", "te": "సరే, గుర్తుపెట్టుకుంటాను.", "hi": "ठीक है, यह याद रहेगा।"},
    "memory_off": {"en": "Memory is turned off, so I did not save that.",
                   "te": "మెమరీ ఆఫ్‌లో ఉంది, కాబట్టి దాన్ని సేవ్ చేయలేదు.",
                   "hi": "मेमोरी बंद है, इसलिए यह सेव नहीं हुआ।"},
    "note": {"en": "Saved your note.", "te": "మీ నోట్ సేవ్ చేశాను.", "hi": "आपका नोट सेव कर दिया।"},
    "reminder": {"en": "Okay, I'll remind you at {due_local}.", "te": "సరే, {due_local}కి గుర్తు చేస్తాను.",
                 "hi": "ठीक है, {due_local} पर याद दिलाया जाएगा।"},
    "reminder_due": {"en": "Reminder: {text}", "te": "గుర్తు: {text}", "hi": "याद दिलाना: {text}"},
    "calc": {"en": "{expression} equals {result}.", "te": "{expression} సమాధానం {result}.",
             "hi": "{expression} का उत्तर {result} है।"},
    "tool_error": {"en": "Sorry, that didn't work. {error}", "te": "క్షమించండి, అది కుదరలేదు.",
                   "hi": "माफ़ कीजिए, यह नहीं हो पाया।"},
    "weather_off": {"en": "Live weather needs the internet, and it is turned off. You can turn it on in Tools and "
                          "Permissions.",
                    "te": "వాతావరణం చెప్పాలంటే ఇంటర్నెట్ కావాలి, అది ఆఫ్‌లో ఉంది. టూల్స్ పేజీలో ఆన్ చేయొచ్చు.",
                    "hi": "मौसम बताने के लिए इंटरनेट चाहिए, और यह बंद है। टूल्स पेज में इसे चालू कर सकते हैं।"},
    "weather_no_city": {"en": "Which city? For example, say: weather in Hyderabad.",
                        "te": "ఏ ఊరి వాతావరణం కావాలి? ఉదాహరణకు, హైదరాబాద్ వాతావరణం అని అడుగు.",
                        "hi": "किस शहर का? जैसे कहिए: हैदराबाद का मौसम।"},
    "weather_not_found": {"en": "Sorry, I couldn't find that place. {error}",
                          "te": "క్షమించు, ఆ ఊరు దొరకలేదు. ఊరి పేరు ఇంకోసారి చెప్పు.",
                          "hi": "माफ़ कीजिए, वह जगह नहीं मिली। शहर का नाम फिर से बताइए।"},
    "weather_offline": {"en": "Sorry, I couldn't reach the weather service. Check the internet connection.",
                        "te": "క్షమించు, వాతావరణ సర్వీస్ అందడం లేదు. ఇంటర్నెట్ చూడు.",
                        "hi": "माफ़ कीजिए, मौसम सेवा से संपर्क नहीं हो पाया। इंटरनेट जाँचिए।"},
    "llm_error": {"en": "Sorry, the local AI model is not responding right now.",
                  "te": "క్షమించండి, లోకల్ AI మోడల్ ప్రస్తుతం స్పందించడం లేదు.",
                  "hi": "माफ़ कीजिए, लोकल AI मॉडल अभी जवाब नहीं दे रहा है।"},
    "listening": {"en": "Yes?", "te": "చెప్పండి?", "hi": "जी, बताइए?"},
}


def say(key: str, lang: str, **kw) -> str:
    table = T[key]
    text = table.get(lang) or table["en"]
    try:
        return text.format(**kw)
    except (KeyError, IndexError):
        return table["en"].format(**{k: kw.get(k, "") for k in kw})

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
    "music_empty": {"en": "I couldn't find any music files. Add songs to your Music folder and ask again.",
                    "te": "మ్యూజిక్ ఫోల్డర్‌లో పాటలు ఏమీ లేవు. ముందు అందులో పాటలు పెట్టు.",
                    "hi": "म्यूज़िक फ़ोल्डर में कोई गाना नहीं मिला। पहले वहाँ गाने रखिए।"},
    "music_no_match": {"en": "I couldn't find that song in your music. You can say: play it on YouTube.",
                       "te": "ఆ పాట నీ మ్యూజిక్‌లో దొరకలేదు. యూట్యూబ్‌లో పెట్టమని అడగొచ్చు.",
                       "hi": "वह गाना आपकी म्यूज़िक में नहीं मिला। यूट्यूब पर चलाने को कह सकते हैं।"},
    "music_idle": {"en": "Nothing is playing right now.", "te": "ఇప్పుడు ఏ పాటా ప్లే అవ్వడం లేదు.",
                   "hi": "अभी कुछ नहीं चल रहा है।"},
    "app_missing": {"en": "That app isn't installed on this computer.", "te": "ఆ యాప్ ఈ కంప్యూటర్‌లో లేదు.",
                    "hi": "वह ऐप इस कंप्यूटर पर नहीं है।"},
    "app_disabled": {"en": "{app} isn't in your allowed apps. You can allow it in Tools and Permissions.",
                     "te": "{app} అనుమతి ఉన్న యాప్స్‌లో లేదు. టూల్స్ పేజీలో అనుమతి ఇవ్వొచ్చు.",
                     "hi": "{app} अनुमति वाले ऐप्स में नहीं है। टूल्स पेज में अनुमति दे सकते हैं।"},
    "app_not_running": {"en": "{app} isn't open.", "te": "{app} తెరిచి లేదు.", "hi": "{app} खुला नहीं है।"},
    "youtube_off": {"en": "Opening YouTube is turned off in Tools and Permissions.",
                    "te": "యూట్యూబ్ తెరవడం టూల్స్ పేజీలో ఆఫ్‌లో ఉంది.",
                    "hi": "यूट्यूब खोलना टूल्स पेज में बंद है।"},
    "bad_args": {"en": "Sorry, I didn't get the details of that command. {error}",
                 "te": "క్షమించు, ఆ కమాండ్ వివరాలు అర్థం కాలేదు.", "hi": "माफ़ कीजिए, उस कमांड की जानकारी समझ नहीं आई।"},
    "routine_unknown": {"en": "I don't have a routine with that name.", "te": "ఆ పేరుతో రొటీన్ ఏదీ లేదు.",
                        "hi": "उस नाम का कोई रूटीन नहीं है।"},
    "unsupported": {"en": "That isn't supported on this device yet.", "te": "ఇది ఈ పరికరంలో ఇంకా పని చేయదు.",
                    "hi": "यह इस डिवाइस पर अभी काम नहीं करता।"},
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

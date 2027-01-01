"""What Sound Sense says, in English, Telugu and Hindi. Telugu and Hindi checked by rule, not yet by a native speaker."""
from __future__ import annotations

import datetime as dt

P: dict[str, tuple[str, str, str]] = {
    # by itself
    "bell": ("I heard the doorbell.", "డోర్‌బెల్ మోగింది.", "दरवाज़े की घंटी बजी है।"),
    "whistle": ("That's cooker whistle number {n}.", "కుక్కర్ విజిల్, నంబర్ {n}.", "कुकर की सीटी, नंबर {n}।"),
    "whistles_done": ("That's {n} whistles. You can turn off the cooker.", "కుక్కర్ {n} విజిల్స్ అయ్యాయి. స్టవ్ ఆపేయవచ్చు.",
                      "कुकर की {n} सीटियाँ हो गईं। गैस बंद कर सकते हैं।"),
    "whistles_done_1": ("The cooker has whistled. You can turn it off.", "కుక్కర్ ఒక విజిల్ వేసింది. స్టవ్ ఆపేయవచ్చు.",
                        "कुकर की एक सीटी हो गई। गैस बंद कर सकते हैं।"),
    "rattle": ("There's a new rattle near the laptop. It may be its fan, so please have a look.",
               "ల్యాప్‌టాప్ దగ్గర కొత్తగా గరగర శబ్దం వస్తోంది. దాని ఫ్యాన్ కావచ్చు, ఒకసారి చూడండి.",
               "लैपटॉप के पास नई खड़खड़ाहट सुनाई दे रही है। शायद उसका पंखा है, एक बार देख लीजिए।"),
    "whine": ("There's a new whine near the laptop. It may be its fan, so please have a look.",
              "ల్యాప్‌టాప్ దగ్గర కొత్తగా కీచు శబ్దం వస్తోంది. దాని ఫ్యాన్ కావచ్చు, ఒకసారి చూడండి.",
              "लैपटॉप के पास नई तीखी आवाज़ सुनाई दे रही है। शायद उसका पंखा है, एक बार देख लीजिए।"),
    "hot": ("The laptop is very hot, {t} degrees. Please check that its fan is running and its vents are free.",
            "ల్యాప్‌టాప్ బాగా వేడెక్కింది, {t} డిగ్రీలు. ఫ్యాన్ తిరుగుతోందో లేదో, గాలి రంధ్రాలు మూసుకుపోయాయేమో చూడండి.",
            "लैपटॉप बहुत गर्म है, {t} डिग्री। देख लीजिए कि पंखा चल रहा है और हवा के छेद खुले हैं।"),
    # on and off
    "on": ("Okay. As long as I'm open, I'll listen for the doorbell, the cooker's whistles and the laptop's fan. "
           "So that I know your own doorbell, say: learn my doorbell.",
           "సరే. నేను ఆన్‌లో ఉన్నంతసేపు డోర్‌బెల్, కుక్కర్ విజిల్స్, ల్యాప్‌టాప్ ఫ్యాన్ కోసం వింటూ ఉంటాను. మీ డోర్‌బెల్ నాకు తెలియాలంటే, నా డోర్‌బెల్ నేర్చుకో అని చెప్పండి.",
           "ठीक है। जब तक मैं चालू हूँ, दरवाज़े की घंटी, कुकर की सीटियाँ और लैपटॉप का पंखा सुनता रहूँगा। आपकी घंटी पहचानने के लिए कहिए: मेरी घंटी सीखो।"),
    "on_again": ("Okay. As long as I'm open, I'll listen for the doorbell, the cooker's whistles and the laptop's fan.",
                 "సరే. నేను ఆన్‌లో ఉన్నంతసేపు డోర్‌బెల్, కుక్కర్ విజిల్స్, ల్యాప్‌టాప్ ఫ్యాన్ కోసం వింటూ ఉంటాను.",
                 "ठीक है। जब तक मैं चालू हूँ, दरवाज़े की घंटी, कुकर की सीटियाँ और लैपटॉप का पंखा सुनता रहूँगा।"),
    "only_here": ("Sound Sense can only be turned on at the computer itself.", "సౌండ్ సెన్స్‌ని కంప్యూటర్ దగ్గరే ఆన్ చేయాలి.",
                  "साउंड सेंस को कंप्यूटर पर ही चालू किया जा सकता है।"),
    "off": ("Okay, Sound Sense is off. I only listen for you now.", "సరే, సౌండ్ సెన్స్ ఆఫ్ చేశాను. ఇక మీ మాటలే వింటాను.",
            "ठीक है, साउंड सेंस बंद है। अब मैं सिर्फ़ आपकी बात सुनूँगा।"),
    "offer_download": ("Sound Sense needs a small sound model, 6 megabytes from the internet. Shall I download it?",
                       "సౌండ్ సెన్స్‌కి ఒక చిన్న సౌండ్ మోడల్ కావాలి, ఇంటర్నెట్ నుంచి ఆరు మెగాబైట్లు. డౌన్‌లోడ్ చేయమంటారా?",
                       "साउंड सेंस को एक छोटा साउंड मॉडल चाहिए, इंटरनेट से 6 मेगाबाइट। डाउनलोड करूँ?"),
    "offer_on": ("Sound Sense is off. With it, the microphone stays on as long as I'm open. Shall I turn it on?",
                 "సౌండ్ సెన్స్ ఆఫ్‌లో ఉంది. ఆన్ చేస్తే, నేను ఆన్‌లో ఉన్నంతసేపు మైక్ కూడా ఆన్‌లో ఉంటుంది. ఆన్ చేయమంటారా?",
                 "साउंड सेंस बंद है। चालू करने पर, जब तक मैं चालू हूँ, माइक भी चालू रहेगा। चालू करूँ?"),
    "download_failed": ("Sorry, I couldn't download the sound model. Please check the internet connection and try again.",
                        "క్షమించండి, సౌండ్ మోడల్ డౌన్‌లోడ్ కాలేదు. ఇంటర్నెట్ చూసి మళ్లీ ప్రయత్నించండి.",
                        "माफ़ कीजिए, साउंड मॉडल डाउनलोड नहीं हुआ। इंटरनेट देखकर फिर कोशिश कीजिए।"),
    "no_mic": ("I can't hear the room right now. Please check that the microphone is connected and allowed.",
               "ఇప్పుడు గదిలో శబ్దాలు వినిపించడం లేదు. మైక్ కనెక్ట్ అయి ఉందో, దానికి అనుమతి ఉందో చూడండి.",
               "अभी कमरे की आवाज़ नहीं आ रही। देख लीजिए कि माइक जुड़ा है और उसकी अनुमति है।"),
    # learning the doorbell
    "learn": ("Please ring your doorbell twice, a few seconds apart. I'm listening for one minute.",
              "మీ డోర్‌బెల్ రెండు సార్లు, కొన్ని సెకన్ల తేడాతో మోగించండి. ఒక నిమిషం పాటు వింటాను.",
              "अपनी घंटी दो बार, कुछ सेकंड के अंतर से बजाइए। मैं एक मिनट तक सुनूँगा।"),
    "learned": ("Thank you. I know your doorbell now.", "థ్యాంక్స్. మీ డోర్‌బెల్ ఇప్పుడు నాకు తెలుసు.", "धन्यवाद। अब मैं आपकी घंटी पहचानता हूँ।"),
    "learned_once": ("I heard it only once, and learned that. If I miss it some day, please teach me again.",
                     "ఒక్కసారే వినిపించింది, అదే నేర్చుకున్నాను. ఎప్పుడైనా గుర్తుపట్టకపోతే మళ్లీ నేర్పించండి.",
                     "मुझे वह एक ही बार सुनाई दी, वही सीख ली। कभी चूक जाऊँ तो फिर से सिखा दीजिए।"),
    "learned_some": ("The rings sounded different, so I learned each of them. If I ever mistake something else for your doorbell, say: forget my doorbell.",
                     "ప్రతిసారీ వేరుగా వినిపించింది, అన్నీ నేర్చుకున్నాను. వేరే శబ్దాన్ని డోర్‌బెల్ అనుకుంటే, నా డోర్‌బెల్ మర్చిపో అని చెప్పండి.",
                     "हर बार आवाज़ अलग थी, मैंने सब सीख लीं। किसी और आवाज़ को घंटी समझ लूँ तो कहिए: मेरी घंटी भूल जाओ।"),
    "not_learned": ("I didn't hear a doorbell. It may be too far from the microphone. You can try again any time.",
                    "డోర్‌బెల్ వినిపించలేదు. మైక్‌కి దూరంగా ఉండొచ్చు. ఎప్పుడైనా మళ్లీ ప్రయత్నించవచ్చు.",
                    "घंटी सुनाई नहीं दी। शायद माइक से दूर है। आप कभी भी फिर कोशिश कर सकते हैं।"),
    "forgot": ("Okay, I forgot your doorbell. I still know common ones.", "సరే, మీ డోర్‌బెల్ మర్చిపోయాను. మామూలు డోర్‌బెల్స్ ఇంకా గుర్తుపడతాను.",
               "ठीक है, आपकी घंटी भुला दी। आम घंटियाँ मैं अब भी पहचानता हूँ।"),
    "none_known": ("I hadn't learned your doorbell yet.", "మీ డోర్‌బెల్ ఇంకా నేర్చుకోలేదు.", "मैंने आपकी घंटी अभी सीखी नहीं थी।"),
    "cancelled": ("Okay, another time.", "సరే, ఇంకోసారి.", "ठीक है, फिर कभी।"),
    # whistles
    "count_0": ("No whistle so far.", "ఇంకా విజిల్ రాలేదు.", "अब तक कोई सीटी नहीं।"),
    "count_1": ("One whistle so far, at {at}.", "ఇప్పటికి ఒక విజిల్ వచ్చింది, {at}.", "अब तक एक सीटी, {at}।"),
    "count": ("{n} whistles so far, the last one at {at}.", "ఇప్పటికి {n} విజిల్స్ వచ్చాయి, చివరిది {at}.", "अब तक {n} सीटियाँ, आख़िरी {at}।"),
    "tell_1": ("Okay, I'll tell you at the first whistle.", "సరే, మొదటి విజిల్ రాగానే చెప్తాను.", "ठीक है, पहली सीटी पर बता दूँगा।"),
    "tell": ("Okay, I'll tell you after {n} whistles.", "సరే, {n} విజిల్స్ అయ్యాక చెప్తాను.", "ठीक है, {n} सीटियों के बाद बता दूँगा।"),
    "reset": ("Okay, I'm counting from zero.", "సరే, మళ్లీ మొదటి నుంచి లెక్కపెడతాను.", "ठीक है, फिर से गिनता हूँ।"),
    # the fan
    "fan_listening": ("I'm listening to the laptop for a moment. Please be quiet.", "ల్యాప్‌టాప్ శబ్దం వింటున్నాను. ఒక్క క్షణం నిశ్శబ్దంగా ఉండండి.",
                      "लैपटॉप की आवाज़ सुन रहा हूँ। एक पल शांत रहिए।"),
    "fan_usual": ("The laptop sounds as usual.", "ల్యాప్‌టాప్ శబ్దం ఎప్పటిలాగే ఉంది.", "लैपटॉप की आवाज़ हमेशा जैसी है।"),
    "fan_rattle": ("I hear a rattle that wasn't there before. It may be the fan.", "ఇంతకు ముందు లేని గరగర శబ్దం వినిపిస్తోంది. ఫ్యాన్ కావచ్చు.",
                   "पहले न सुनी हुई खड़खड़ाहट सुनाई दे रही है। शायद पंखा है।"),
    "fan_whine": ("I hear a whine that wasn't there before. It may be the fan.", "ఇంతకు ముందు లేని కీచు శబ్దం వినిపిస్తోంది. ఫ్యాన్ కావచ్చు.",
                  "पहले न सुनी हुई तीखी आवाज़ सुनाई दे रही है। शायद पंखा है।"),
    "fan_learning": ("I'm still learning how the laptop usually sounds: {n} percent so far.", "ల్యాప్‌టాప్ మామూలుగా ఎలా ఉంటుందో ఇంకా నేర్చుకుంటున్నాను, ఇప్పటికి {n} శాతం.",
                     "लैपटॉप की आम आवाज़ अभी सीख रहा हूँ, अब तक {n} प्रतिशत।"),
    "fan_noisy": ("There's too much other sound, so I can't judge the fan now.", "వేరే శబ్దాలు ఎక్కువగా ఉన్నాయి, ఫ్యాన్ గురించి ఇప్పుడు చెప్పలేను.",
                  "और आवाज़ें बहुत हैं, इसलिए अभी पंखे के बारे में नहीं बता सकता।"),
    "degrees": ("It is at {t} degrees.", "వేడి {t} డిగ్రీలు.", "तापमान {t} डिग्री है।"),
    "degrees_laptop": ("The laptop is at {t} degrees.", "ల్యాప్‌టాప్ వేడి {t} డిగ్రీలు.", "लैपटॉप का तापमान {t} डिग्री है।"),
    "no_degrees": ("This computer doesn't report its temperature.", "ఈ కంప్యూటర్ తన వేడిని చెప్పడం లేదు.", "यह कंप्यूटर अपना तापमान नहीं बताता।"),
    "fan_again": ("Okay, I'm learning the laptop's usual sound again.", "సరే, ల్యాప్‌టాప్ మామూలు శబ్దం మళ్లీ నేర్చుకుంటాను.", "ठीक है, लैपटॉप की आम आवाज़ फिर से सीखता हूँ।"),
    # what was heard
    "heard_none": ("I haven't heard the doorbell or the cooker today.", "ఈ రోజు డోర్‌బెల్ గానీ కుక్కర్ గానీ వినిపించలేదు.", "आज न घंटी सुनाई दी, न कुकर।"),
    "heard_no_bell": ("No, I haven't heard the doorbell today.", "లేదు, ఈ రోజు డోర్‌బెల్ వినిపించలేదు.", "नहीं, आज घंटी सुनाई नहीं दी।"),
    "heard_bell": ("The doorbell rang at {at}.", "డోర్‌బెల్ {at} మోగింది.", "घंटी {at} बजी थी।"),
    "heard_bells": ("The doorbell rang {n} times today, the last time at {at}.", "ఈ రోజు డోర్‌బెల్ {n} సార్లు మోగింది, చివరిసారి {at}.",
                    "आज घंटी {n} बार बजी, आख़िरी बार {at}।"),
    "heard_whistles": ("The cooker whistled {n} times, the last time at {at}.", "కుక్కర్ {n} విజిల్స్ వేసింది, చివరిది {at}.", "कुकर ने {n} सीटियाँ दीं, आख़िरी {at}।"),
    "heard_whistle": ("The cooker whistled once, at {at}.", "కుక్కర్ ఒక విజిల్ వేసింది, {at}.", "कुकर ने एक सीटी दी, {at}।"),
}
_I = {"en": 0, "te": 1, "hi": 2}


def number(n: int, lang: str) -> str:
    from ..tools.weather import te_number

    return te_number(n) if lang == "te" else str(n)  # the Telugu voice cannot read digits


def clock(at: float, lang: str) -> str:
    t = dt.datetime.fromtimestamp(at)
    if lang == "te":
        from ..actions.phrases import te_at

        return te_at(t)
    if lang == "hi":
        return f"{t.hour % 12 or 12}:{t:%M} बजे"
    return f"{t.hour % 12 or 12}:{t:%M} {t:%p}"


def text(key: str, lang: str, **kw) -> str:
    """One sentence. Numbers and times are written so that the voice of the language can read them."""
    lang = lang if lang in _I else "en"
    for k in ("n", "t"):
        if k in kw:
            kw[k] = number(round(kw[k]), lang)
    if "at" in kw:
        kw["at"] = clock(kw["at"], lang)
    return P[key][_I[lang]].format(**kw)


def sound_phrase(tool: str, res: dict, lang: str) -> str | None:
    """The reply to an action of Sound Sense (None: the general wording for errors)."""
    if res.get("status") == "error":
        code = str(res.get("code", "")).removeprefix("sound_")
        return text(code, lang) if code in P else None
    r = res.get("result") or {}
    return " ".join(text(k, lang, **{a: b for a, b in kw.items()}) for k, kw in r.get("say", [])) or None

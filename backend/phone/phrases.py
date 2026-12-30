"""Spoken replies for the phone actions, in English, Telugu and Hindi."""
from __future__ import annotations

from ..tools.weather import te_number

P = {
    "phone_off": ("Phone control is turned off. Turn it on in KOCHERLA's Mobile page.",
                  "ఫోన్ కంట్రోల్ ఆఫ్‌లో ఉంది. KOCHERLA మొబైల్ పేజీలో ఆన్ చేయండి.",
                  "फ़ोन कंट्रोल बंद है। KOCHERLA के मोबाइल पेज में इसे चालू करें।"),
    "phone_offline": ("Your phone is not connected. Open the KOCHERLA Companion app on it.",
                      "మీ ఫోన్ కనెక్ట్ కాలేదు. ఫోన్‌లో KOCHERLA Companion యాప్ తెరవండి.",
                      "आपका फ़ोन कनेक्ट नहीं है। फ़ोन पर KOCHERLA Companion ऐप खोलें।"),
    "phone_timeout": ("Your phone did not answer in time.", "మీ ఫోన్ సమయానికి స్పందించలేదు.",
                      "आपके फ़ोन ने समय पर जवाब नहीं दिया।"),
    "phone_no_apps": ("Your phone has not sent its app list yet. Try again in a moment.",
                      "మీ ఫోన్ ఇంకా యాప్‌ల జాబితా పంపలేదు. కాసేపట్లో మళ్ళీ ప్రయత్నించండి.",
                      "आपके फ़ोन ने अभी ऐप सूची नहीं भेजी है। थोड़ी देर में फिर कोशिश करें।"),
    "phone_app_not_found": ("I couldn't find {app} on your phone.", "మీ ఫోన్‌లో {app} కనిపించలేదు.",
                            "आपके फ़ोन पर {app} नहीं मिला।"),
    "phone_lock_needs_admin": ("To lock your phone, turn on 'Lock like the side key' in the Companion app first.",
                               "ఫోన్ లాక్ చేయడానికి, ముందు Companion యాప్‌లో 'Lock like the side key' ఆన్ చేయండి.",
                               "फ़ोन लॉक करने के लिए पहले Companion ऐप में 'Lock like the side key' चालू करें।"),
    "phone_needs_overlay": ("Allow 'Display over other apps' for the Companion app, then try again.",
                            "Companion యాప్‌కి 'ఇతర యాప్‌లపై చూపించు' అనుమతి ఇచ్చి మళ్ళీ ప్రయత్నించండి.",
                            "Companion ऐप को 'दूसरे ऐप्स के ऊपर दिखाएँ' की अनुमति दें, फिर कोशिश करें।"),
    "phone_error": ("Your phone could not do that: {error}", "మీ ఫోన్ అది చేయలేకపోయింది: {error}",
                    "आपका फ़ोन यह नहीं कर पाया: {error}"),
    "unlocked": ("Your phone is unlocked.", "మీ ఫోన్ అన్‌లాక్ అయింది.", "आपका फ़ोन अनलॉक हो गया।"),
    "already_unlocked": ("Your phone is already unlocked.", "మీ ఫోన్ ఇప్పటికే అన్‌లాక్‌లో ఉంది.",
                         "आपका फ़ोन पहले से अनलॉक है।"),
    "needs_you": ("Your phone is asking for your PIN or face. Unlock it on the phone.",
                  "మీ ఫోన్ PIN లేదా ఫేస్ అడుగుతోంది. ఫోన్‌లో అన్‌లాక్ చేయండి.",
                  "आपका फ़ोन PIN या चेहरा माँग रहा है। फ़ोन पर अनलॉक करें।"),
    "cancelled": ("The unlock was cancelled on the phone.", "ఫోన్‌లో అన్‌లాక్ రద్దయింది.",
                  "फ़ोन पर अनलॉक रद्द हो गया।"),
    "unlock_unknown": ("I asked your phone to unlock, but it did not say whether it did.",
                       "ఫోన్‌ని అన్‌లాక్ చేయమన్నాను, కానీ అయిందో లేదో చెప్పలేదు.",
                       "मैंने फ़ोन को अनलॉक करने को कहा, पर उसने नहीं बताया कि हुआ या नहीं।"),
    "woke": ("Your phone's screen is on.", "మీ ఫోన్ స్క్రీన్ ఆన్ అయింది.", "आपके फ़ोन की स्क्रीन चालू हो गई।"),
    "wake_failed": ("Your phone's screen did not turn on.", "మీ ఫోన్ స్క్రీన్ ఆన్ కాలేదు.",
                    "आपके फ़ोन की स्क्रीन चालू नहीं हुई।"),
    "locked": ("Your phone is locked.", "మీ ఫోన్ లాక్ అయింది.", "आपका फ़ोन लॉक हो गया।"),
    "locked_admin": ("Your phone is locked. It used the admin lock, so it will ask for your PIN next time. Turn on "
                     "'Lock like the side key' in the Companion app to avoid that.",
                     "మీ ఫోన్ లాక్ అయింది. అడ్మిన్ లాక్ వాడాను, కాబట్టి తర్వాత PIN అడుగుతుంది. అది రాకుండా Companion "
                     "యాప్‌లో 'Lock like the side key' ఆన్ చేయండి.",
                     "आपका फ़ोन लॉक हो गया। एडमिन लॉक इस्तेमाल हुआ, इसलिए अगली बार PIN माँगेगा। इससे बचने के लिए "
                     "Companion ऐप में 'Lock like the side key' चालू करें।"),
    "lock_failed": ("Your phone did not lock.", "మీ ఫోన్ లాక్ కాలేదు.", "आपका फ़ोन लॉक नहीं हुआ।"),
    "closed": ("Closed {app} on your phone.", "మీ ఫోన్‌లో {app} మూసేశాను.", "आपके फ़ोन पर {app} बंद कर दिया।"),
    "close_home": ("I went to your phone's home screen. Allow Usage access in the Companion app so I can check "
                   "which app was open.",
                   "మీ ఫోన్ హోమ్ స్క్రీన్‌కి వెళ్ళాను. ఏ యాప్ తెరిచి ఉందో చూడడానికి Companion యాప్‌లో Usage access అనుమతి ఇవ్వండి.",
                   "मैं आपके फ़ोन की होम स्क्रीन पर गया। कौन सा ऐप खुला था यह देखने के लिए Companion ऐप में Usage access "
                   "की अनुमति दें।"),
    "close_failed": ("I asked your phone to close {app}, but I couldn't confirm it closed.",
                     "మీ ఫోన్‌లో {app} మూసేయమన్నాను, కానీ మూసిందో లేదో తెలియలేదు.",
                     "मैंने फ़ोन पर {app} बंद करने को कहा, पर पक्का नहीं हो पाया कि बंद हुआ।"),
    "close_not_open": ("{app} is not open on your phone's screen.", "మీ ఫోన్ స్క్రీన్ మీద {app} తెరిచి లేదు.",
                       "आपके फ़ोन की स्क्रीन पर {app} खुला नहीं है।"),
    "close_locked": ("Your phone is locked, so no app is open on its screen.",
                     "మీ ఫోన్ లాక్‌లో ఉంది, కాబట్టి స్క్రీన్ మీద ఏ యాప్ తెరిచి లేదు.",
                     "आपका फ़ोन लॉक है, इसलिए उसकी स्क्रीन पर कोई ऐप खुला नहीं है।"),
    "phone_needs_call_permission": ("To make and decline calls, allow 'Phone calls' in the Companion app.",
                                    "కాల్స్ చేయడానికి, కట్ చేయడానికి Companion యాప్‌లో 'Phone calls' అనుమతి ఇవ్వండి.",
                                    "कॉल करने और काटने के लिए Companion ऐप में 'Phone calls' की अनुमति दें।"),
    "phone_needs_write_settings": ("To change the brightness, allow 'Modify system settings' in the Companion app.",
                                   "బ్రైట్‌నెస్ మార్చడానికి Companion యాప్‌లో 'Modify system settings' అనుమతి ఇవ్వండి.",
                                   "ब्राइटनेस बदलने के लिए Companion ऐप में 'Modify system settings' की अनुमति दें।"),
    "phone_contact_not_found": ("I don't have a number for {name}. Add it on KOCHERLA's Contacts page.",
                                "{name} నంబర్ నా దగ్గర లేదు. KOCHERLA కాంటాక్ట్స్ పేజీలో చేర్చండి.",
                                "मेरे पास {name} का नंबर नहीं है। इसे KOCHERLA के कॉन्टैक्ट्स पेज में जोड़ें।"),
    "phone_contact_ambiguous": ("More than one contact matches {name}. Please say the full name.",
                                "{name} పేరుతో ఒకటి కంటే ఎక్కువ కాంటాక్ట్స్ ఉన్నాయి. పూర్తి పేరు చెప్పండి.",
                                "{name} नाम से एक से ज़्यादा कॉन्टैक्ट हैं। पूरा नाम बताइए।"),
    "phone_bad_number": ("That doesn't sound like a phone number.", "అది ఫోన్ నంబర్‌లా లేదు.",
                         "यह फ़ोन नंबर जैसा नहीं लगता।"),
    "phone_no_dialer": ("Your phone has no dialer app.", "మీ ఫోన్‌లో డయలర్ యాప్ లేదు.",
                        "आपके फ़ोन में डायलर ऐप नहीं है।"),
    "phone_unsupported": ("Your phone's Android version can't do that.", "మీ ఫోన్ Android వెర్షన్ అది చేయలేదు.",
                          "आपके फ़ोन का Android वर्ज़न यह नहीं कर सकता।"),
    "phone_volume_failed": ("Your phone did not allow the volume change.", "మీ ఫోన్ వాల్యూమ్ మార్చనివ్వలేదు.",
                            "आपके फ़ोन ने वॉल्यूम बदलने नहीं दिया।"),
    "volume": ("Your phone's media volume is {level} percent.", "మీ ఫోన్ మీడియా వాల్యూమ్ {level} శాతం.",
               "आपके फ़ोन का मीडिया वॉल्यूम {level} प्रतिशत है।"),
    "volume_held": ("Your phone kept its media volume at {level} percent. With headphones in, Android asks on the "
                    "phone before a loud volume.",
                    "మీ ఫోన్ మీడియా వాల్యూమ్ {level} శాతం దగ్గరే ఉంది. హెడ్‌ఫోన్స్ ఉంటే, ఎక్కువ వాల్యూమ్‌కి ముందు ఫోన్ అడుగుతుంది.",
                    "आपके फ़ोन का मीडिया वॉल्यूम {level} प्रतिशत पर ही है। हेडफ़ोन लगे हों तो तेज़ वॉल्यूम से पहले फ़ोन "
                    "पूछता है।"),
    "brightness": ("Your phone's brightness is {level} percent.", "మీ ఫోన్ బ్రైట్‌నెస్ {level} శాతం.",
                   "आपके फ़ोन की ब्राइटनेस {level} प्रतिशत है।"),
    "brightness_auto_off": (" I turned off adaptive brightness so it stays.",
                            " అది మారకుండా అడాప్టివ్ బ్రైట్‌నెస్ ఆఫ్ చేశాను.",
                            " यह बनी रहे, इसलिए अडैप्टिव ब्राइटनेस बंद कर दी।"),
    "brightness_failed": ("Your phone did not keep the new brightness.", "మీ ఫోన్ కొత్త బ్రైట్‌నెస్ ఉంచలేదు.",
                          "आपके फ़ोन ने नई ब्राइटनेस नहीं रखी।"),
    "dialer": ("Opened the dialer on your phone.", "మీ ఫోన్‌లో డయలర్ తెరిచాను.", "आपके फ़ोन पर डायलर खोल दिया।"),
    "dialer_number": ("Opened the dialer on your phone with the number typed in. Tap call when you're ready.",
                      "మీ ఫోన్‌లో డయలర్‌లో నంబర్ పెట్టాను. సిద్ధంగా ఉన్నప్పుడు కాల్ నొక్కండి.",
                      "आपके फ़ोन के डायलर में नंबर डाल दिया। तैयार हों तो कॉल दबाइए।"),
    "phone_still_locked": ("Your phone is locked. Unlock it, then ask again.",
                           "మీ ఫోన్ లాక్‌లో ఉంది. అన్‌లాక్ చేసి మళ్ళీ అడగండి.",
                           "आपका फ़ोन लॉक है। अनलॉक करके फिर कहिए।"),
    "calling": ("Calling {name} on your phone.", "మీ ఫోన్ నుండి {name}కి కాల్ చేస్తున్నాను.",
                "आपके फ़ोन से {name} को कॉल कर रहा हूँ।"),
    "call_not_started": ("Your phone did not start the call. It may be asking which SIM to use.",
                         "మీ ఫోన్ కాల్ మొదలుపెట్టలేదు. ఏ SIM వాడాలో అడుగుతుండవచ్చు.",
                         "आपके फ़ोन ने कॉल शुरू नहीं की। शायद वह पूछ रहा है कि कौन सा SIM इस्तेमाल करें।"),
    "call_busy": ("A call is already on your phone, so I didn't call.", "మీ ఫోన్‌లో ఇప్పటికే కాల్ నడుస్తోంది, అందుకే కాల్ చేయలేదు.",
                  "आपके फ़ोन पर पहले से कॉल चल रही है, इसलिए कॉल नहीं की।"),
    "declined": ("Declined the call.", "కాల్ కట్ చేశాను.", "कॉल काट दी।"),
    "call_ended": ("Ended the call.", "కాల్ ముగించాను.", "कॉल खत्म कर दी।"),
    "no_call": ("There is no call on your phone right now.", "మీ ఫోన్‌లో ఏ కాల్ లేదు.", "आपके फ़ोन पर कोई कॉल नहीं है।"),
    "call_still_on": ("I asked your phone to end the call, but it is still on.",
                      "కాల్ ముగించమని ఫోన్‌కి చెప్పాను, కానీ ఇంకా నడుస్తోంది.",
                      "मैंने फ़ोन को कॉल खत्म करने को कहा, पर वह अभी भी चल रही है।"),
    "opening": ("Opening {app} on your phone.", "మీ ఫోన్‌లో {app} తెరుస్తున్నాను.", "आपके फ़ोन पर {app} खोल रहा हूँ।"),
    "battery": ("Your phone's battery is at {pct} percent{charging}.", "మీ ఫోన్ బ్యాటరీ {pct} శాతం ఉంది{charging}.",
                "आपके फ़ोन की बैटरी {pct} प्रतिशत है{charging}।"),
    "charging": (", and charging", ", ఛార్జ్ అవుతోంది", ", और चार्ज हो रही है"),
    "apps": ("Your phone has {n} apps, including {names}.", "మీ ఫోన్‌లో {n} యాప్‌లు ఉన్నాయి, ఉదాహరణకు {names}.",
             "आपके फ़ोन में {n} ऐप हैं, जैसे {names}।"),
}
_I = {"en": 0, "te": 1, "hi": 2}


def _p(key: str, lang: str, **kw) -> str:
    return P[key][_I.get(lang, 0)].format(**kw)


def phone_phrase(tool: str, res: dict, lang: str) -> str:
    n = te_number if lang == "te" else (lambda x: x)
    status = res.get("status")
    if status == "error":
        code = res.get("code", "")
        if code == "phone_app_not_found":
            return _p(code, lang, app=(res.get("args") or {}).get("app", ""))
        if code in ("phone_contact_not_found", "phone_contact_ambiguous"):
            return _p(code, lang, name=(res.get("args") or {}).get("contact", ""))
        if code in P:
            return _p(code, lang)
        return _p("phone_error", lang, error=res.get("error", ""))
    r = res.get("result") or {}
    if tool == "phone_unlock":
        return _p(r.get("state") if r.get("state") in P else "unlock_unknown", lang)
    if tool == "phone_wake":
        return _p("woke" if r.get("screen_on") else "wake_failed", lang)
    if tool == "phone_lock":
        if not r.get("locked"):
            return _p("lock_failed", lang)
        return _p("locked_admin" if r.get("method") == "admin" else "locked", lang)
    if tool == "phone_close_app":
        key = {"closed": "closed", "home": "close_home", "not_in_front": "close_not_open",
               "on_home": "close_not_open", "locked": "close_locked"}.get(r.get("state"), "close_failed")
        return _p(key, lang, app=r.get("app", ""))
    if tool == "phone_volume":
        if not isinstance(r.get("level"), int):
            return _p("phone_volume_failed", lang)
        return _p("volume" if r.get("verified") else "volume_held", lang, level=n(r["level"]))
    if tool == "phone_brightness":
        if not r.get("verified") or not isinstance(r.get("level"), int):
            return _p("brightness_failed", lang)
        return _p("brightness", lang, level=n(r["level"])) + (_p("brightness_auto_off", lang) if r.get("auto_off") else "")
    if tool == "phone_dialer":
        if r.get("state") == "locked":
            return _p("phone_still_locked", lang)
        return _p("dialer_number" if r.get("number") else "dialer", lang)
    if tool == "phone_call":
        state = r.get("state")
        if state == "calling":
            return _p("calling", lang, name=_callee_name(r, lang))
        return _p({"busy": "call_busy", "locked": "phone_still_locked"}.get(state, "call_not_started"), lang)
    if tool == "phone_end_call":
        return _p({"declined": "declined", "ended": "call_ended", "no_call": "no_call"}.get(r.get("state"),
                                                                                           "call_still_on"), lang)
    if tool == "phone_open_app":
        return _p("opening", lang, app=r.get("app", ""))
    if tool == "phone_status":
        if not isinstance(r.get("battery"), int) or r["battery"] < 0:
            return _p("phone_error", lang, error="no battery reading")
        return _p("battery", lang, pct=n(r["battery"]), charging=_p("charging", lang) if r.get("charging") else "")
    if tool == "phone_list_apps":
        names = r.get("apps") or []
        return _p("apps", lang, n=n(len(names)), names=", ".join(names[:5]))
    return _p("phone_error", lang, error="")


def _callee_name(r: dict, lang: str) -> str:
    """The contact's name in the reply's script when one is saved; "that number" for a number."""
    if not r.get("name"):
        return {"te": "ఆ నంబర్", "hi": "उस नंबर"}.get(lang, "that number")
    from ..actions.phrases import _spoken_name

    return _spoken_name(r.get("contact", ""), r.get("names") or [r["name"]], lang)

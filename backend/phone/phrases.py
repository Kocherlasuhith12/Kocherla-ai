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

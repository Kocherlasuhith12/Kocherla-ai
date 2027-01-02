"""What KOCHERLA says about a system check, in English, Telugu and Hindi."""
from __future__ import annotations

_T: dict[str, tuple[str, str, str]] = {
    "checking": ("Checking everything.", "అన్నీ చెక్ చేస్తున్నాను.", "सब जाँच रहा हूँ।"),
    "memory": ("Memory is nearly full, at {n} percent.", "మెమరీ దాదాపు నిండిపోయింది, {n} శాతం వాడుకలో ఉంది.", "मेमोरी लगभग भर गई है, {n} प्रतिशत।"),
    "processor": ("The processor is very busy, at {n} percent.", "ప్రాసెసర్ చాలా బిజీగా ఉంది, {n} శాతం.", "प्रोसेसर बहुत व्यस्त है, {n} प्रतिशत।"),
    "disk": ("The disk is nearly full, with {n} gigabytes left.", "డిస్క్ దాదాపు నిండిపోయింది, {n} జీబీ మాత్రమే ఖాళీ ఉంది.", "डिस्क लगभग भर गई है, सिर्फ़ {n} जीबी खाली है।"),
    "battery": ("The battery is low, at {n} percent.", "బ్యాటరీ {n} శాతమే ఉంది.", "बैटरी कम है, {n} प्रतिशत।"),
    "internet.none": ("There is no internet.", "ఇంటర్నెట్ లేదు.", "इंटरनेट नहीं है।"),
    "internet.local": ("The network has no internet.", "నెట్‌వర్క్ ఉంది, కానీ ఇంటర్నెట్ లేదు.", "नेटवर्क है, पर इंटरनेट नहीं है।"),
    "internet.sign_in": ("This Wi-Fi wants you to sign in first.", "ఈ వైఫైలో ముందు సైన్ ఇన్ అవ్వాలి.", "इस वाईफाई में पहले साइन इन करना होगा।"),
    "security.virus_off": ("Virus protection is off.", "వైరస్ రక్షణ ఆఫ్‌లో ఉంది.", "वायरस सुरक्षा बंद है।"),
    "security.firewall_off": ("The firewall is off.", "ఫైర్‌వాల్ ఆఫ్‌లో ఉంది.", "फ़ायरवॉल बंद है।"),
    "security": ("Windows Security needs a look.", "విండోస్ సెక్యూరిటీని ఒకసారి చూడండి.", "विंडोज़ सिक्योरिटी को एक बार देख लीजिए।"),
    "microphone.none": ("I can't find a microphone.", "మైక్రోఫోన్ కనిపించడం లేదు.", "माइक्रोफ़ोन नहीं मिल रहा।"),
    "microphone.muted": ("The microphone is muted.", "మైక్రోఫోన్ మ్యూట్‌లో ఉంది.", "माइक्रोफ़ोन म्यूट है।"),
    "microphone.blocked": ("Windows' settings block the microphone.", "విండోస్ సెట్టింగ్స్‌లో మైక్రోఫోన్‌కి అనుమతి లేదు.", "विंडोज़ की सेटिंग्स में माइक्रोफ़ोन बंद है।"),
    "ai": ("The AI model is not running.", "ఏఐ మోడల్ నడవడం లేదు.", "एआई मॉडल नहीं चल रहा है।"),
    "fine": ("Everything is fine.", "అంతా బాగానే ఉంది.", "सब ठीक है।"),
    "rest_fine": ("Everything else is fine.", "మిగతావన్నీ బాగానే ఉన్నాయి.", "बाकी सब ठीक है।"),
    "unknown": ("I could not check everything.", "కొన్నిటిని చెక్ చేయలేకపోయాను.", "कुछ चीज़ें मैं जाँच नहीं पाया।"),
    "apps_0": ("No unused apps are open.", "వాడని యాప్‌లు ఏవీ ఓపెన్‌లో లేవు.", "कोई बेकार खुला ऐप नहीं है।"),
    "apps_1": ("{names} is open, but you aren't using it.", "{names} ఓపెన్‌లో ఉంది, కానీ మీరు వాడటం లేదు.", "{names} खुला है, पर आप उसे इस्तेमाल नहीं कर रहे।"),
    "apps": ("{N} apps are open that you aren't using.", "మీరు వాడని {n} యాప్‌లు ఓపెన్‌లో ఉన్నాయి.", "{n} ऐप खुले हैं जिन्हें आप इस्तेमाल नहीं कर रहे।"),
    "apps_named": ("{N} apps are open that you aren't using: {names}.", "మీరు వాడని {n} యాప్‌లు ఓపెన్‌లో ఉన్నాయి: {names}.",
                   "{n} ऐप खुले हैं जिन्हें आप इस्तेमाल नहीं कर रहे: {names}।"),
    "close_1?": ("Should I close it?", "దాన్ని మూసేయనా?", "क्या मैं उसे बंद कर दूँ?"),
    "close?": ("Should I close them?", "వాటిని మూసేయనా?", "क्या मैं उन्हें बंद कर दूँ?"),
    "kept": ("Okay, I'll leave them open.", "సరే, వాటిని అలాగే ఉంచుతాను.", "ठीक है, उन्हें खुला रहने देता हूँ।"),
    "kept_1": ("Okay, I'll leave it open.", "సరే, దాన్ని అలాగే ఉంచుతాను.", "ठीक है, उसे खुला रहने देता हूँ।"),
    "closed_1": ("{names} is closed", "{names} మూసేశాను", "{names} बंद कर दिया"),
    "closed": ("{N} apps are closed", "{n} యాప్‌లు మూసేశాను", "{n} ऐप बंद कर दिए"),
    "down_to": (", and memory is down to {n} percent.", ", మెమరీ ఇప్పుడు {n} శాతానికి తగ్గింది.", ", और मेमोरी अब {n} प्रतिशत पर आ गई है।"),
    "asking_1": ("{names} is still open.", "{names} ఇంకా ఓపెన్‌లో ఉంది.", "{names} अभी भी खुला है।"),
    "asking": ("{names} are still open.", "{names} ఇంకా ఓపెన్‌లో ఉన్నాయి.", "{names} अभी भी खुले हैं।"),
    "background_1": ("{names} is still running in the background.", "{names} ఇంకా వెనుక నడుస్తోంది.", "{names} अभी भी पीछे चल रहा है।"),
    "background": ("{names} are still running in the background.", "{names} ఇంకా వెనుక నడుస్తున్నాయి.", "{names} अभी भी पीछे चल रहे हैं।"),
    "in_use_1": ("I left {names} open, because you are using it now.", "{names} మీరు ఇప్పుడు వాడుతున్నారు, అందుకే మూసేయలేదు.", "{names} आप अभी इस्तेमाल कर रहे हैं, इसलिए उसे बंद नहीं किया।"),
    "in_use": ("I left {names} open, because you are using them now.", "{names} మీరు ఇప్పుడు వాడుతున్నారు, అందుకే మూసేయలేదు.", "{names} आप अभी इस्तेमाल कर रहे हैं, इसलिए उन्हें बंद नहीं किया।"),
    "not_ended_1": ("Windows did not let me end {names}.", "{names} ఆపడానికి విండోస్ ఒప్పుకోలేదు.", "विंडोज़ ने {names} को बंद नहीं करने दिया।"),
    "not_ended": ("Windows did not let me end {names}.", "{names} ఆపడానికి విండోస్ ఒప్పుకోలేదు.", "विंडोज़ ने {names} को बंद नहीं करने दिया।"),
    "end_1?": ("Should I end it? Unsaved work in it would be lost.", "దాన్ని ఆపేయనా? అందులో సేవ్ చేయని పని పోతుంది.", "क्या मैं उसे ज़बरदस्ती बंद कर दूँ? उसमें जो सेव नहीं किया, वह चला जाएगा।"),
    "end?": ("Should I end them? Unsaved work in them would be lost.", "వాటిని ఆపేయనా? వాటిలో సేవ్ చేయని పని పోతుంది.", "क्या मैं उन्हें ज़बरदस्ती बंद कर दूँ? उनमें जो सेव नहीं किया, वह चला जाएगा।"),
    "check_not_listed": ("That app is not on the list any more. Say “check the system” for a new one.", "ఆ యాప్ ఇప్పుడు లిస్ట్‌లో లేదు. కొత్త లిస్ట్ కోసం “సిస్టమ్ చెక్ చెయ్” అనండి.",
                         "वह ऐप अब सूची में नहीं है। नई सूची के लिए “सिस्टम चेक करो” कहिए।"),
    "check_only_here": ("Apps on the computer can only be closed at the computer.", "కంప్యూటర్‌లోని యాప్‌లను కంప్యూటర్ దగ్గరే మూసేయాలి.", "कंप्यूटर के ऐप सिर्फ़ कंप्यूटर पर ही बंद किए जा सकते हैं।"),
    "q_close": ("close {names}", "{names} క్లోజ్", "{names} को बंद"),
    "q_end": ("end {names} and lose unsaved work in it", "సేవ్ చేయని పని పోయినా {names} ఆపేయడం", "सेव न किया हुआ काम छोड़कर {names} को बंद"),
}
_LANG = {"en": 0, "te": 1, "hi": 2}
_EN_N = ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")
_AND = (" and ", ", ", " और ")


def text(key: str, lang: str, n: float | None = None, names: list[str] | None = None) -> str:
    from ..monitoring.alerts import number

    kw = {}
    if n is not None:
        kw["n"] = number(round(n), lang)
        kw["N"] = _EN_N[n].capitalize() if isinstance(n, int) and n < len(_EN_N) else str(n)
    if names is not None:
        kw["names"] = _AND[_LANG.get(lang, 0)].join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names)
    return _T[key][_LANG.get(lang, 0)].format(**kw)


def _some(key: str, lang: str, names: list[str]) -> str:
    return text(f"{key}_1" if len(names) == 1 else key, lang, len(names), names)


def check_phrase(r: dict, lang: str, seen: bool = False, ask: bool = False) -> str:
    """"Memory is nearly full, at 91 percent. Everything else is fine. Four apps are open that you aren't using. Should I
    close them?" ``seen``: the list is on the screen, so the apps need no names. ``ask``: yes closes them."""
    out = []
    for c in r["checks"]:
        if c["state"] == "bad":
            key = f"{c['id']}.{c['value']}"
            out.append(text(key if key in _T else c["id"], lang, c.get("n")))
    if any(c["value"] == "unknown" for c in r["checks"]):
        out.append(text("unknown", lang))
    out.append(text("rest_fine" if out else "fine", lang))
    if r.get("listed", True):
        names = [a["name"] for a in r["apps"]]
        out.append(text("apps_0", lang) if not names else text("apps", lang, len(names)) if seen and len(names) > 1
                   else text("apps_1" if len(names) == 1 else "apps_named", lang, len(names), names))
        if names and ask:
            out.append(text("close_1?" if len(names) == 1 else "close?", lang))
    return " ".join(out)


def closed_phrase(r: dict, lang: str, ask: bool = False) -> str:
    """"Three apps are closed, and memory is down to 82 percent. Paint is still open. Should I end it? ..." """
    out = []
    if r["closed"]:
        down = r["memory"] < r["memory_before"]
        end = "।" if lang == "hi" else "."
        out.append(_some("closed", lang, [a["name"] for a in r["closed"]]) + (text("down_to", lang, r["memory"]) if down else end))
    for why in ("asking", "background", "in_use", "not_ended"):
        if names := [a["name"] for a in r["open"] if a["why"] == why]:
            out.append(_some(why, lang, names))
    if ask:
        out.append(text("end_1?" if sum(a["why"] in ENDABLE for a in r["open"]) == 1 else "end?", lang))
    return " ".join(out)


ENDABLE = ("asking", "background")


def checkup_phrase(tool: str, res: dict, lang: str) -> str | None:
    """The reply where nothing can be asked (several commands at once, a routine), and for what went wrong."""
    if res.get("status") == "error":
        return text(res["code"], lang) if res.get("code") in ("check_not_listed", "check_only_here") else None
    return check_phrase(res["result"], lang) if tool == "system_check" else closed_phrase(res["result"], lang)


def question(tool: str, args: dict, lang: str) -> str:
    """The middle of "Shall I ...?" """
    return text("q_end" if tool == "apps_end" else "q_close", lang, names=args.get("apps") or [""])

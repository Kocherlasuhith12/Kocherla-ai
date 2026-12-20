"""Multilingual command rules for device actions.

Covers English, Telugu and Hindi in native script, romanised Telugu/Hindi, and mixed speech
("youtube lo arijit songs pettu", "volume యాభై పెట్టు"). Rules are deliberately explicit: a
missed command falls through to the LLM router or to conversation, but a wrong action is worse.
"""
from __future__ import annotations

import datetime as dt
import re

from ..voice.intents import Intent

# -- numbers -------------------------------------------------------------------------------
_NUM = {
    # English
    "zero": 0, "one": 1, "a": 1, "an": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20, "thirty": 30,
    "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90, "hundred": 100,
    # Telugu (script)
    "సున్నా": 0, "ఒకటి": 1, "ఒక": 1, "రెండు": 2, "మూడు": 3, "నాలుగు": 4, "ఐదు": 5, "అయిదు": 5, "ఆరు": 6,
    "ఏడు": 7, "ఎనిమిది": 8, "తొమ్మిది": 9, "పది": 10, "పదకొండు": 11, "పన్నెండు": 12, "పదిహేను": 15,
    "ఇరవై": 20, "ముప్పై": 30, "నలభై": 40, "యాభై": 50, "అరవై": 60, "డెబ్బై": 70, "ఎనభై": 80, "తొంభై": 90,
    "వంద": 100,
    # Telugu (romanised)
    "okati": 1, "oka": 1, "rendu": 2, "moodu": 3, "mudu": 3, "nalugu": 4, "aidu": 5, "ayidu": 5, "aaru": 6,
    "yedu": 7, "edu": 7, "enimidi": 8, "tommidi": 9, "padi": 10, "padihenu": 15, "iravai": 20, "muppai": 30,
    "nalabhai": 40, "yabhai": 50, "aravai": 60, "debbai": 70, "enabhai": 80, "tombhai": 90, "vanda": 100,
    # Hindi (script)
    "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाँच": 5, "छह": 6, "छः": 6, "सात": 7, "आठ": 8, "नौ": 9,
    "दस": 10, "बारह": 12, "पंद्रह": 15, "बीस": 20, "पच्चीस": 25, "तीस": 30, "चालीस": 40, "पैंतालीस": 45,
    "पचास": 50, "साठ": 60, "सत्तर": 70, "पचहत्तर": 75, "अस्सी": 80, "नब्बे": 90, "सौ": 100,
    # Hindi (romanised)
    "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5, "chhe": 6, "saat": 7,
    "aath": 8, "nau": 9, "das": 10, "pandrah": 15, "bees": 20, "pachees": 25, "tees": 30, "chalis": 40,
    "pachas": 50, "pachaas": 50, "saath": 60, "sattar": 70, "assi": 80, "nabbe": 90, "sau": 100,
}
_TENS = {20, 30, 40, 50, 60, 70, 80, 90}
_HALF = re.compile(r"\b(half an hour|half hour|ara ganta|aadha ghanta|adha ghanta)\b|అర\s*గంట|आधा\s*घंटा", re.I)


def find_number(text: str, allow_article: bool = False) -> float | None:
    """First number in the text: digits, or number words (with tens + ones: 'ఇరవై ఐదు' = 25)."""
    m = re.search(r"\d+(?:\.\d+)?", text)
    if m:
        return float(m.group())
    words = re.findall(r"[\w\u0C00-\u0C7F\u0900-\u097F]+", text.lower())
    for i, w in enumerate(words):
        if w in _NUM and (allow_article or w not in ("a", "an", "do", "oka", "ఒక", "ek")):
            v = _NUM[w]
            if v in _TENS and i + 1 < len(words) and words[i + 1] in _NUM and 0 < _NUM[words[i + 1]] < 10:
                v += _NUM[words[i + 1]]
            return float(v)
    return None


# -- vocab ---------------------------------------------------------------------------------
MUSIC_N = (r"(?:music|songs?|tracks?|paatalu|patalu|paata|pata|gaana|gana|gaane|gane|sangeet|"
           r"పాటలు|పాట|సాంగ్స్|సాంగ్|మ్యూజిక్|गाना|गाने|म्यूज़िक|म्यूजिक|संगीत)")
PLAY_V = (r"(?:play cheyyandi|play cheyyi|play chey|play karo|play kar do|pettandi|pettu|vinipinchu|chalao|"
          r"chala do|bajao|baja do|lagao|laga do|sunao|suna do|ప్లే చేయండి|ప్లే చేయి|ప్లే చెయ్యి|పెట్టండి|"
          r"పెట్టు|వినిపించు|चलाओ|चला दो|बजाओ|बजा दो|लगाओ|लगा दो|सुनाओ|सुना दो|प्ले करो)")
VOL_N = (r"(?:volume|sound|awaaz|awaz|aawaz|vol|వాల్యూమ్|సౌండ్|ధ్వని|आवाज़|आवाज|वॉल्यूम|वोल्यूम|साउंड)")
UP_V = (r"(?:up|increase|raise|louder|higher|badhao|badha do|barhao|penchu|pencu|penchandi|ekkuva|"
        r"పెంచు|పెంచండి|ఎక్కువ|बढ़ाओ|बढ़ा दो|बढ़ाइए|बढ़ाइये|तेज़|तेज)")
DOWN_V = (r"(?:down|decrease|lower|reduce|quieter|softer|kam karo|kam kar do|kam|ghatao|thagginchu|tagginchu|"
          r"taggincu|takkuva|తగ్గించు|తగ్గించండి|తక్కువ|कम करो|कम कर दो|कम|घटाओ|धीमा)")
YT_N = r"(?:you\s*tube|యూట్యూబ్|यूट्यूब|यू\s*ट्यूब)"
SP_N = r"(?:spotify|స్పాటిఫై|स्पॉटिफ़ाई|स्पॉटिफाई)"
CLOSE_V = (r"(?:close|quit|exit|shut down|band karo|band kar do|band chey|close cheyyi|close chey|close karo|"
           r"మూసేయి|మూసివేయి|మూసెయ్|క్లోజ్ చేయి|క్లోజ్ చెయ్యి|బంద్ చేయి|बंद करो|बंद कर दो|क्लोज़ करो|क्लोज करो)")

# Coding/explanation questions are conversation, not commands: "how to increase volume in python"
QUESTION = re.compile(r"\b(how (?:to|do|can)|what is|what are|why|explain|meaning|code|python|java|javascript|"
                      r"api|program|script|function|html|css|tutorial|ela cheyyali|enduku|kaise|kyon|matlab)\b|"
                      r"ఎలా\s*చేయాలి|ఎందుకు|अर्थ|कैसे करें|क्यों", re.I)

APPS: dict[str, list[str]] = {
    "notepad": ["notepad", "నోట్‌ప్యాడ్", "నోట్ప్యాడ్", "नोटपैड"],
    "calculator": ["calculator", "calc", "కాలిక్యులేటర్", "कैलकुलेटर"],
    "paint": ["paint", "పెయింట్", "पेंट"],
    "explorer": ["file explorer", "explorer", "files", "ఫైల్ ఎక్స్‌ప్లోరర్", "फ़ाइल एक्सप्लोरर"],
    "settings": ["settings", "సెట్టింగ్స్", "सेटिंग्स"],
    "task_manager": ["task manager", "టాస్క్ మేనేజర్", "टास्क मैनेजर"],
    "vscode": ["vs code", "vscode", "visual studio code", "వీఎస్ కోడ్", "वीएस कोड"],
    "chrome": ["google chrome", "chrome", "క్రోమ్", "क्रोम"],
    "edge": ["microsoft edge", "edge browser", "ఎడ్జ్", "एज ब्राउज़र"],
    "spotify": ["spotify", "స్పాటిఫై", "स्पॉटिफ़ाई", "स्पॉटिफाई"],
    "camera": ["camera", "కెమెరా", "कैमरा"],
}

# (?<![\w-]) / (?![\w-]): a hyphen joins words, so "lo-fi" keeps its "lo"
_FILLER = (r"(?<![\w-])(?:please|some|any|a|an|the|on|in|from|for|me|to|for me|lo|pe|par|mein|me|oka|ek|koi|kuch|"
           r"search|find|show|open|watch|put|start|play|chupinchu|choopinchu|chudu|vetuku|dikhao|kholo|"
           r"dekhna|dekho|cheyyi|chey|karo|kar|do|now|ippudu|abhi|naaku|naku|manchi|konchem|emaina|edaina|"
           r"yedaina|edo|mujhe|mere|achhe|acche|accha|ke|ka|ki|bhi)(?![\w-])|"
           r"(?<!\w)(?:లో|ఒక|కొన్ని|చూపించు|వెతుకు|ఓపెన్|తెరువు|చేయి|చెయ్యి|ఇప్పుడు|పై|నాకు|మంచి|కొంచెం|ఏదైనా|"
           r"पर|पे|में|कोई|कुछ|एक|दिखाओ|खोलो|सर्च|करो|अभी|मुझे|अच्छे|अच्छा|के|का|की)(?!\w)")
# A YouTube/Spotify request needs a verb: "I watched a youtube video yesterday" is conversation
MEDIA_SITE_V = (r"\b(?:play|search|open|show|find|put|start|launch|watch|chudu|choopinchu|chupinchu|vetuku|"
                r"dikhao|kholo|lagao|chalao|pettu|cheyyi|chey|karo)\b|" + PLAY_V +
                r"|చూపించు|వెతుకు|ఓపెన్|తెరువు|దిఖావో|दिखाओ|खोलो|सर्च|चलाओ|लगाओ")
SITE_QUESTION = re.compile(r"\b(how (?:to|do|can)|what is|what are|why|explain|api|meaning|kaise|ela|enduku)\b|"
                           r"ఎలా|ఎందుకు|कैसे|क्यों", re.I)


def _strip(text: str, *patterns: str) -> str:
    for pat in patterns:
        text = re.sub(pat, " ", text, flags=re.I)
    text = re.sub(_FILLER, " ", text, flags=re.I)
    return re.sub(r"\s+", " ", re.sub(r"[?.!,।|]+", " ", text)).strip(" -:")


def _whole(pattern: str) -> re.Pattern:
    return re.compile(rf"^(?:hey kocherla\s*,?\s*)?(?:{pattern})(?:\s+(?:please|kocherla))?[\s.!?।]*$", re.I)


PAUSE = _whole(r"pause|pause (?:it|this|the music|the song|music|song|playback)|hold on|"
               r"hold (?:the )?(?:music|song)|pause (?:cheyyi|chey|karo)|"
               r"(?:paata|pata|song|music|gaana) (?:aapu|aapey|ruko|roko|pause cheyyi)|పాజ్(?:\s*(?:చేయి|చెయ్యి))?|"
               r"(?:పాట(?:ను|ని)?|మ్యూజిక్(?:ని|ను)?)\s*(?:ఆపు|ఆపేయి|పాజ్ చేయి)|पॉज़(?:\s*करो)?|पॉज(?:\s*करो)?|"
               r"(?:गाना|गाने|म्यूज़िक)\s*(?:को\s*)?(?:रोको|पॉज़ करो)|रोको")
RESUME = _whole(r"resume|continue|unpause|play again|resume (?:music|song|it|playing|playback)|continue playing|"
                r"resume (?:cheyyi|chey|karo)|malli (?:pettu|play cheyyi)|phir se chalao|wapas chalao|"
                r"కొనసాగించు|మళ్ళీ\s*(?:పెట్టు|ప్లే\s*చేయి)|రెస్యూమ్(?:\s*చేయి)?|फिर से चलाओ|जारी रखो|"
                r"दोबारा चलाओ|रिज़्यूम करो")
NEXT = _whole(rf"(?:next|skip|next (?:song|track|one)|skip (?:this|it|song|this song|track|this one)|"
              rf"play (?:the )?next(?: song| track| one)?|next (?:paata|pata|gaana|song)|tarvata (?:paata|pata)|"
              rf"agla(?: gaana)?|తర్వాతి\s*పాట|తర్వాత\s*పాట|నెక్స్ట్(?:\s*(?:పాట|సాంగ్))?|"
              rf"अगला(?:\s*गाना)?|नेक्स्ट(?:\s*गाना)?)(?:\s+{PLAY_V})?")
PREV = _whole(rf"(?:previous|go back|previous (?:song|track|one)|last song|play (?:the )?previous(?: song| track)?|"
              rf"mundu (?:paata|pata)|mundati (?:paata|pata)|pichla(?: gaana)?|ముందటి\s*పాట|ముందు\s*పాట|"
              rf"పాత\s*పాట|पिछला(?:\s*गाना)?)(?:\s+{PLAY_V})?")
STOP_MUSIC = re.compile(rf"(?:\b(?:stop|band karo|band kar do|band chey|off)\b|ఆపు|ఆపేయి|ఆపండి|బంద్|बंद करो|बंद कर दो)",
                        re.I)
STATUS = _whole(r"what(?:'s| is) playing|what song is this|which song is this|what is this song|"
                r"ee (?:paata|pata) (?:enti|edi)|ye kaun ?sa gaana hai|kaun ?sa gaana hai|"
                r"ఈ\s*పాట\s*(?:ఏంటి|ఏది)|ఏ\s*పాట\s*ఇది|यह कौन सा गाना है|ये कौन सा गाना है")

MUTE = re.compile(r"^(?:mute|mute (?:the )?(?:sound|volume|audio)|mute (?:cheyyi|chey|karo|kar do)|silence|"
                  r"(?:sound|volume) mute (?:cheyyi|karo)|మ్యూట్(?:\s*(?:చేయి|చెయ్యి))?|"
                  r"(?:సౌండ్|వాల్యూమ్)\s*మ్యూట్\s*చేయి|म्यूट(?:\s*(?:करो|कर दो))?|आवाज़ बंद करो)[\s.!।]*$", re.I)
UNMUTE = re.compile(r"^(?:unmute|unmute (?:the )?(?:sound|volume|audio)|unmute (?:cheyyi|karo)|"
                    r"అన్‌?మ్యూట్(?:\s*చేయి)?|मूट हटाओ|म्यूट हटाओ|अनम्यूट(?:\s*करो)?)[\s.!।]*$", re.I)

EN_PLAY = (r"^(?:hey kocherla\s*,?\s*)?(?:(?:can|could|would|will) you\s+|please\s+|"
           r"i (?:want|would like|'d like|wanna) (?:to )?|let me\s+|let'?s\s+)?(?:please\s+)?"
           r"(?:play|listen to|put on|start playing)\b")
TIMER_N = r"(?:timer|టైమర్|टाइमर)"
UNIT = (r"(?P<u>sec(?:ond)?s?|min(?:ute)?s?|hours?|hrs?|nimishalu|nimishala|nimisham|minute|ganta|gantalu|gantala|"
        r"ghante|ghanta|సెకన్లు|సెకన్ల|సెకండ్లు|నిమిషాలు|నిమిషాల|నిమిషం|గంటలు|గంటల|గంట|सेकंड|मिनट|घंटे|घंटा)")
ALARM_N = r"(?:alarm|wake me up|wake me|అలారం|అలారమ్|अलार्म)"
AM_W = r"(?:am|a\.m\.|morning|udayam|subah|ఉదయం|తెల్లవారుజాము|सुबह)"
PM_W = r"(?:pm|p\.m\.|evening|night|afternoon|sayantram|ratri|shaam|raat|dopahar|సాయంత్రం|రాత్రి|మధ్యాహ్నం|शाम|रात|दोपहर)"


def _unit_minutes(u: str) -> float:
    u = u.lower()
    if u.startswith(("sec", "సెక", "सेक")):
        return 1 / 60
    if u.startswith(("h", "gant", "ghant", "గంట", "घंट")):
        return 60
    return 1


def _alarm_time(text: str) -> str | None:
    m = re.search(r"(\d{1,2})(?:[:.](\d{2}))?", text)
    if m:
        h, mi = int(m.group(1)), int(m.group(2) or 0)
    else:
        n = find_number(text)
        if n is None:
            return None
        h, mi = int(n), 0
    if h > 23 or mi > 59:
        return None
    if re.search(PM_W, text, re.I) and h < 12:
        h += 12
    elif re.search(AM_W, text, re.I) and h == 12:
        h = 0
    elif not re.search(AM_W, text, re.I) and h <= 12:
        # no am/pm: the next time this hour comes round
        now = dt.datetime.now()
        if (h, mi) <= (now.hour, now.minute) and (h + 12, mi) > (now.hour, now.minute) and h + 12 < 24:
            h += 12
    return f"{h:02d}:{mi:02d}"


def _app_in(text: str) -> str | None:
    low = text.lower()
    for app, names in APPS.items():
        if any(re.search(rf"(?<!\w){re.escape(n.lower())}(?!\w)", low) for n in names):
            return app
    return None


def parse_command(text: str, player_active: bool = False, player_paused: bool = False) -> Intent | None:
    t = text.strip()
    if not t or len(t) > 200:
        return None
    low = t.lower()

    # media controls (short, whole-utterance commands)
    if PAUSE.match(t):
        return Intent("tool", "media_control", {"action": "pause"})
    if RESUME.match(t) or (player_paused and _whole(r"play|play it|ప్లే|प्ले").match(t)):
        return Intent("tool", "media_control", {"action": "resume"})
    if NEXT.match(t):
        return Intent("tool", "media_control", {"action": "next"})
    if PREV.match(t):
        return Intent("tool", "media_control", {"action": "previous"})
    if STATUS.match(t):
        return Intent("tool", "media_status")
    if re.search(MUSIC_N, t, re.I) and STOP_MUSIC.search(t) and len(t.split()) <= 6 and not re.search(PLAY_V, t, re.I):
        return Intent("tool", "media_control", {"action": "stop"})

    # volume
    if UNMUTE.match(t):
        return Intent("tool", "volume_mute", {"muted": False})
    if MUTE.match(t):
        return Intent("tool", "volume_mute", {"muted": True})
    if not QUESTION.search(t):
        if re.search(rf"\b(?:max(?:imum)?|full|poora|purti) {VOL_N}|{VOL_N} (?:full|max(?:imum)?)", t, re.I):
            return Intent("tool", "volume_set", {"level": 100})
        if re.search(VOL_N, t, re.I) or re.fullmatch(
                r"(?:(?:make it|a bit|a little|little|bit) )?(?:louder|quieter|softer|lower)|turn (?:it )?(?:up|down)"
                r"(?: a bit| a little)?[\s.!]*", low):
            up = re.search(rf"(?<!\w){UP_V}(?!\w)", t, re.I)
            down = re.search(rf"(?<!\w){DOWN_V}(?!\w)", t, re.I)
            n = find_number(t)
            by = re.search(r"\bby\b", t, re.I)
            # "volume 50", "volume 50 pettu", "increase volume to 70", "volume 30 ki taggincu" -> absolute
            if n is not None and 0 <= n <= 100 and not by and (
                    not (up or down) or re.search(r"\bto\b|\bki\b|\bku\b|\btak\b|కి|కు|तक|पर", t, re.I)):
                return Intent("tool", "volume_set", {"level": int(n)})
            if up or down:  # "volume up", "increase volume by 20", "సౌండ్ తగ్గించు"
                step = int(n) if by and n is not None and 0 < n <= 100 else 10
                return Intent("tool", "volume_change", {"delta": step if up and not down else -step})

    # YouTube / Spotify (before local music: "play X on youtube")
    for noun, tool in ((YT_N, "youtube_open"), (SP_N, "spotify_open")):
        if re.search(noun, t, re.I) and not SITE_QUESTION.search(t) and len(t.split()) <= 12 and (
                re.search(MEDIA_SITE_V, t, re.I) or re.fullmatch(rf"\s*{noun}[\s.!]*", t, re.I)):
            if tool == "spotify_open" and re.fullmatch(rf"(?:open|launch|start)\s+{noun}[\s.!]*|{noun}\s*(?:open|kholo|"
                                                       rf"ఓపెన్ చేయి|తెరువు|खोलो)[\s.!]*", t, re.I):
                return Intent("tool", "open_app", {"app": "spotify"})
            q = _strip(t, noun, PLAY_V, r"\b(?:video|videos)\b|వీడియో|वीडियो")
            return Intent("tool", tool, {"query": q})

    # close an application
    if re.search(CLOSE_V, t, re.I):
        app = _app_in(t)
        if app:
            return Intent("tool", "close_app", {"app": app})

    # timers and alarms
    if re.search(TIMER_N, t, re.I) and not QUESTION.search(t):
        if _HALF.search(t):
            return Intent("tool", "set_timer", {"minutes": 30.0})
        m = re.search(UNIT, t, re.I)
        n = find_number(t, allow_article=True)
        if m and n:
            return Intent("tool", "set_timer", {"minutes": round(n * _unit_minutes(m.group("u")), 3)})
    if re.search(ALARM_N, t, re.I) and not QUESTION.search(t):
        at = _alarm_time(t)
        if at:
            return Intent("tool", "set_alarm", {"at": at})

    # local music
    if not QUESTION.search(t):
        m = re.match(EN_PLAY + r"\s*(?P<q>.*)$", t, re.I)
        if m or (re.search(MUSIC_N, t, re.I) and re.search(PLAY_V, t, re.I)):
            q = _strip(t, PLAY_V, MUSIC_N, EN_PLAY)
            if m and not q and not re.search(MUSIC_N, t, re.I) and m.group("q").strip():
                return None
            return Intent("tool", "media_play", {"query": q, "shuffle": not q})
    return None

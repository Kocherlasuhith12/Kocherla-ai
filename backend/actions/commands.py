"""Multilingual command rules for device actions.

Covers English, Telugu and Hindi in native script, romanised Telugu/Hindi, and mixed speech
("youtube lo arijit songs pettu", "volume యాభై పెట్టు"). Rules are deliberately explicit: a
missed command falls through to the LLM router or to conversation, but a wrong action is worse.
"""
from __future__ import annotations

import re

from ..voice.intents import Intent

# -- numbers -------------------------------------------------------------------------------
_NUM = {
    # English
    "zero": 0, "one": 1, "a": 1, "an": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20, "thirty": 30,
    "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90, "hundred": 100,
    "thirteen": 13, "fourteen": 14, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
    # Telugu (script)
    "సున్నా": 0, "ఒకటి": 1, "ఒక": 1, "రెండు": 2, "మూడు": 3, "నాలుగు": 4, "ఐదు": 5, "అయిదు": 5, "ఆరు": 6,
    "ఏడు": 7, "ఎనిమిది": 8, "తొమ్మిది": 9, "పది": 10, "పదకొండు": 11, "పన్నెండు": 12, "పదిహేను": 15,
    "ఇరవై": 20, "ముప్పై": 30, "నలభై": 40, "యాభై": 50, "అరవై": 60, "డెబ్బై": 70, "ఎనభై": 80, "తొంభై": 90,
    "వంద": 100, "పదమూడు": 13, "పద్నాలుగు": 14, "పదహారు": 16, "పదిహేడు": 17, "పద్దెనిమిది": 18, "పంతొమ్మిది": 19,
    "పందొమ్మిది": 19,
    # Telugu (romanised)
    "okati": 1, "oka": 1, "rendu": 2, "moodu": 3, "mudu": 3, "nalugu": 4, "aidu": 5, "ayidu": 5, "aaru": 6,
    "yedu": 7, "edu": 7, "enimidi": 8, "tommidi": 9, "padi": 10, "padihenu": 15, "iravai": 20, "muppai": 30,
    "nalabhai": 40, "yabhai": 50, "aravai": 60, "debbai": 70, "enabhai": 80, "tombhai": 90, "vanda": 100,
    "padakondu": 11, "pannendu": 12,
    # Hindi (script)
    "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाँच": 5, "छह": 6, "छः": 6, "सात": 7, "आठ": 8, "नौ": 9,
    "दस": 10, "बारह": 12, "पंद्रह": 15, "बीस": 20, "पच्चीस": 25, "तीस": 30, "चालीस": 40, "पैंतालीस": 45,
    "पचास": 50, "साठ": 60, "सत्तर": 70, "पचहत्तर": 75, "अस्सी": 80, "नब्बे": 90, "सौ": 100,
    "ग्यारह": 11, "तेरह": 13, "चौदह": 14, "सोलह": 16, "सत्रह": 17, "अठारह": 18, "उन्नीस": 19, "पैंतीस": 35, "पचपन": 55,
    # Hindi (romanised)
    "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5, "chhe": 6, "saat": 7,
    "aath": 8, "nau": 9, "das": 10, "pandrah": 15, "bees": 20, "pachees": 25, "tees": 30, "chalis": 40,
    "pachas": 50, "pachaas": 50, "saath": 60, "sattar": 70, "assi": 80, "nabbe": 90, "sau": 100,
    "gyarah": 11, "barah": 12, "baarah": 12, "paintees": 35, "paintalis": 45, "pachpan": 55,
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
    "whatsapp": ["whatsapp", "whats app", "వాట్సాప్", "వాట్సప్", "व्हाट्सएप", "व्हाट्सऐप"],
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
BRIGHT_N = (r"(?:screen brightness|brightness|brightnes|roshni|chamak|బ్రైట్‌నెస్|బ్రైట్నెస్|బ్రైట్ నెస్|"
            r"స్క్రీన్ కాంతి|ब्राइटनेस|ब्राइटनैस|स्क्रीन की रोशनी|चमक)")
SCREEN_N = r"(?:screen|display|స్క్రీన్|डिस्प्ले|स्क्रीन)"
DIM_W = r"(?:\bdim\b|\bdimmer\b|\bdarker\b|డిమ్|डिम)"
BRIGHTER_W = r"(?:\bbrighter\b|\bbright\b)"
_TO_WORD = r"\bto\b|\bki\b|\bku\b|\btak\b|కి|కు|तक|पर"
CONJ = (r"\band then\b|\band\b|\bthen\b|\baur phir\b|\baur\b|\btarvata\b|(?<!\w)ఆ\s*తర్వాత(?!\w)|(?<!\w)తర్వాత(?!\w)|"
        r"(?<!\w)और(?!\w)|(?<!\w)फिर(?!\w)")
YT_PLAY = rf"\b(?:play|watch|listen to|put on|vinali|sunna hai)\b|{PLAY_V}|ప్లే|प्ले"

# -- tasks (to-do list) --
TASK_N = (r"(?:to-?do(?: list)?|todo(?: list)?|task list|tasks?|pani list|panula list|టాస్క్\s*లిస్ట్|టాస్క్‌లు|"
          r"టాస్క్లు|టాస్కులు|టాస్క్|పనుల జాబితా|నా పనులు|टास्क लिस्ट|टास्क|काम की सूची|टू-?डू)")
TASK_ADD = [
    re.compile(r"^(?:please\s+)?(?:add|put)\s+(?P<x>.+?)\s+(?:to|on|in)\s+(?:my\s+|the\s+)?(?:tasks?|to-?do(?: list)?|"
               r"todo(?: list)?|task list)[\s.!]*$", re.I),
    re.compile(r"^(?:please\s+)?(?:add (?:a )?(?:new )?task|new task|create (?:a )?(?:new )?task|add to (?:my )?"
               r"(?:tasks|to-?do(?: list)?))\s*[:,-]?\s*(?:to\s+)?(?P<x>.+?)[\s.!]*$", re.I),
    re.compile(r"^(?P<x>.+?)\s+(?:ni\s+|ko\s+)?(?:task|tasks|to-?do|todo|task list)\s*(?:list\s*)?(?:lo|mein|me|ga)?\s*"
               r"(?:add cheyyi|add chey|add karo|add kar do|add|pettu|raasuko|rasuko|cheyyi|daalo|daal do|jodo|jod do|"
               r"likho|likh lo)[\s.!]*$", re.I),
    re.compile(r"^(?P<x>.+?)\s*(?:ని|ను)?\s*(?:టాస్క్\s*లిస్ట్‌?లో|టాస్క్‌?లో|టాస్క్‌గా|టాస్క్ గా|పనుల జాబితాలో)\s*"
               r"(?:యాడ్ చేయి|యాడ్ చెయ్యి|చేర్చు|పెట్టు|రాయి|రాసుకో)[\s.!।]*$"),
    re.compile(r"^(?:కొత్త టాస్క్|టాస్క్ యాడ్ చేయి|టాస్క్ చేర్చు)\s*[:,-]?\s*(?P<x>.+?)[\s.!।]*$"),
    re.compile(r"^(?P<x>.+?)\s*(?:को)?\s*(?:टास्क लिस्ट|टास्क|काम की सूची|टू-?डू(?: लिस्ट)?)\s*(?:में|मे)\s*"
               r"(?:जोड़ो|जोड़ दो|डालो|डाल दो|ऐड करो|ऐड कर दो|लिखो|लिख लो)[\s.!।]*$"),
    re.compile(r"^(?:नया टास्क|टास्क जोड़ो|टास्क ऐड करो)\s*[:,-]?\s*(?P<x>.+?)[\s.!।]*$"),
    # list first: "pani list lo milk add cheyyi", "task list mein doodh add karo"
    re.compile(r"^(?:na\s+|naa\s+|mere\s+|meri\s+)?(?:task|tasks|to-?do|todo|pani|panula)\s*(?:list\s*)?(?:lo|mein|me)\s+"
               r"(?P<x>.+?)\s+(?:add cheyyi|add chey|add karo|add kar do|add|pettu|raasuko|rasuko|daalo|daal do|jodo|"
               r"jod do|likho|likh lo)[\s.!]*$", re.I),
]
TASK_ADD_V = (r"\b(?:add|pettu|raasuko|rasuko|daalo|jodo|likho)\b|యాడ్|చేర్చు|రాసుకో|जोड़ो|जोड़ दो|डालो|ऐड|लिखो")
TASK_LIST_V = (r"\b(?:what are|what's on|what is on|show|read|tell me|list|enti|ento|emiti|chupinchu|cheppu|"
               r"batao|dikhao|sunao|kya hai|kya hain|kya kya)\b|ఏంటి|ఏమిటి|ఏమున్నాయి|చూపించు|చెప్పు|చదువు|"
               r"क्या हैं|क्या है|दिखाओ|बताओ|सुनाओ|पढ़ो")
TASK_DONE = [
    re.compile(r"^(?:please\s+)?(?:mark|tick off|check off)\s+(?:the\s+)?(?:task\s+)?(?P<x>.+?)\s+(?:as\s+)?"
               r"(?:done|complete|completed|finished)[\s.!]*$", re.I),
    re.compile(r"^(?:please\s+)?(?:complete|finish|tick off|check off)\s+(?:the\s+)?task\s+(?P<x>.+?)[\s.!]*$", re.I),
    re.compile(r"^(?:the\s+)?task\s+(?P<x>.+?)\s+(?:is\s+)?(?:done|complete|completed|finished)[\s.!]*$", re.I),
    re.compile(r"^(?P<x>.+?)\s+(?:wala\s+|ane\s+)?task\s+(?:is\s+)?(?:done|completed|finished|ayipoyindi|aipoyindi|"
               r"complete ayindi|purthi ayindi|poorthi ayindi|ho gaya|ho gayi|pura ho gaya|poora ho gaya)[\s.!]*$", re.I),
    re.compile(r"^(?P<x>.+?)\s*(?:అనే\s*)?టాస్క్\s*(?:అయిపోయింది|పూర్తయింది|పూర్తి అయింది|డన్)[\s.!।]*$"),
    re.compile(r"^(?P<x>.+?)\s*(?:वाला\s*)?(?:टास्क|काम)\s*(?:हो गया|पूरा हो गया|पूरा हुआ|डन)[\s.!।]*$"),
]
TASK_REMOVE = [
    re.compile(r"^(?:please\s+)?(?:delete|remove)\s+(?:the\s+)?task\s+(?P<x>.+?)[\s.!]*$", re.I),
    re.compile(r"^(?:please\s+)?(?:delete|remove)\s+(?P<x>.+?)\s+from\s+(?:my\s+|the\s+)?(?:tasks|to-?do(?: list)?|"
               r"task list)[\s.!]*$", re.I),
]
# "what is a to-do list app", "how do I manage tasks": talk about tasks, not a request for the list
TASK_TALK = re.compile(r"\b(?:what is a|what's a|what are (?:a|the best)|apps?|application|how|why|explain|meaning|"
                       r"build|code|python|software|manager|manage|best|ela|enduku|kaise|kyon)\b|ఎలా|ఎందుకు|कैसे|क्यों",
                       re.I)
_ORDINAL = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "modati": 1, "rendo": 2, "moodo": 3,
            "pehla": 1, "pehli": 1, "doosra": 2, "dusra": 2, "teesra": 3, "మొదటి": 1, "రెండో": 2, "రెండవ": 2,
            "మూడో": 3, "पहला": 1, "पहली": 1, "दूसरा": 2, "दूसरी": 2, "तीसरा": 3}

# -- web search (explicit requests only: ordinary questions stay offline with the local model) --
SEARCH = [
    re.compile(r"^(?:hey kocherla\s*,?\s*)?(?:please\s+)?(?:search|look up|google|check)\s+(?:the\s+)?"
               r"(?:web|internet|online|google)\s+(?:for|about|on)\s+(?P<q>.+?)[\s.!?]*$", re.I),
    re.compile(r"^(?:hey kocherla\s*,?\s*)?(?:please\s+)?(?:web search|search online|search the web|"
               r"google(?:\s+(?:lo|pe|par|mein))?|look up)\s+(?:for\s+|about\s+)?(?P<q>.+?)(?:\s+(?:on|in)\s+(?:the\s+)?(?:web|internet|google))?"
               r"[\s.!?]*$", re.I),
    re.compile(r"^(?:hey kocherla\s*,?\s*)?(?:please\s+)?search\s+(?:for\s+|about\s+)?(?P<q>.+?)\s+(?:on|in)\s+"
               r"(?:the\s+)?(?:web|internet|google|online)[\s.!?]*$", re.I),
    re.compile(r"^(?:hey kocherla\s*,?\s*)?(?:please\s+)?search\s+(?:for|about)\s+(?P<q>.+?)[\s.!?]*$", re.I),
    # "search crime rate in india" (no "for"), but not searches of the user's own things or apps
    re.compile(r"^(?:hey kocherla\s*,?\s*)?(?:please\s+)?search\s+(?!for\b|about\b|(?:my|the|in|on)\b|"
               r"(?:files?|folders?|documents?|notes?|music|songs?|contacts?|e?mails?|gmail|youtube|spotify|"
               r"downloads?|pc|computer|laptop|drive|desktop|photos?|videos?|playlists?)\b)(?P<q>\S.+?)[\s.!?]*$",
               re.I),
    re.compile(r"^(?P<q>.+?)\s+(?:gurinchi\s+)?(?:internet\s*lo|online\s*lo|google\s*lo|web\s*lo)\s+"
               r"(?:vetuku|vetiki cheppu|search cheyyi|search chey|chudu|chusi cheppu)[\s.!?]*$", re.I),
    re.compile(r"^(?P<q>.+?)\s+gurinchi\s+(?:vetuku|vetiki cheppu|search cheyyi|search chey)[\s.!?]*$", re.I),
    re.compile(r"^(?P<q>.+?)\s*(?:గురించి\s*(?:ఇంటర్నెట్‌?లో|ఆన్‌లైన్‌?లో|గూగుల్‌?లో)?|ఇంటర్నెట్‌?లో|ఆన్‌లైన్‌?లో|గూగుల్‌?లో)\s*"
               r"(?:వెతుకు|వెతికి చెప్పు|సెర్చ్ చేయి|సెర్చ్ చెయ్యి|చూసి చెప్పు)[\s.!?।]*$"),
    re.compile(r"^(?P<q>.+?)\s+(?:ke baare mein|ke bare me|ke bare mein|ke baare me)\s+(?:internet pe\s+|online\s+)?"
               r"(?:search karo|search kar do|khojo|dhundho|dhoondho)[\s.!?]*$", re.I),
    re.compile(r"^(?:internet pe|internet par|online|google pe|google par)\s+(?P<q>.+?)\s+"
               r"(?:search karo|search kar do|khojo|dhundho|dhoondho)[\s.!?]*$", re.I),
    re.compile(r"^(?P<q>.+?)\s*(?:के बारे में\s*(?:इंटरनेट पर|ऑनलाइन|गूगल पर)?|इंटरनेट पर|ऑनलाइन|गूगल पर)\s*"
               r"(?:खोजो|सर्च करो|सर्च कर दो|ढूंढो|ढूँढो)[\s.!?।]*$"),
]
_WHERE = (r"(?:(?:web|internet|online|google)\s*(?:lo|pe|par|mein|me)|(?:వెబ్|ఇంటర్నెట్‌?|ఆన్‌లైన్‌?|గూగుల్‌?)\s*లో"
          r"|(?:वेब|इंटरनेट|ऑनलाइन|गूगल)\s*(?:पर|में))")
SEARCH_WHERE_HEAD = r"^" + _WHERE + r"\s+"
SEARCH_WHERE_TAIL = (r"(?:\s+(?:gurinchi|గురించి|ke baare mein|ke bare me|ke bare mein|ke baare me|के बारे में))?"
                     r"(?:\s+" + _WHERE + r")?$")

# -- news headlines --
NEWS_N = (r"(?:\bnews\b|\bheadlines?\b|\bvarthalu\b|\bvaarthalu\b|\bvartalu\b|\bkhabar\b|\bkhabare?in\b|\bkhabren\b|"
          r"\bsamachar\b|\bsamaachaar\b|వార్తలు|వార్తల|వార్త|న్యూస్|హెడ్‌?లైన్స్|समाचार|ख़बरें|खबरें|ख़बर|खबर|न्यूज़|न्यूज|"
          r"हेडलाइंस|हेडलाइन)")
# talk about the news, not a request for it
NEWS_TALK = re.compile(r"\b(?:i|i'm|i've|my|we|your|saw|heard|watched|read about|felt|true|fake|real|channel|"
                       r"channels|paper|papers|newspaper|letter|anchor|reporter|app|website|site|how|why|explain|"
                       r"meaning|write|good news|bad news|great news|sad news|ela|enduku|kaise|kyon|maine|mujhe)\b|"
                       r"\bwhat (?:is|does) (?:a|an|fake)\b|ఎలా|ఎందుకు|శుభవార్త|నేను|कैसे|क्यों|खुशखबरी|ख़ुशख़बरी|मैंने|मुझे",
                       re.I)
NEWS_LANG = [("te", r"\btelugu\b|తెలుగు|तेलुगु"), ("hi", r"\bhindi\b|హిందీ|हिंदी|हिन्दी"),
             ("en", r"\benglish\b|ఇంగ్లీష్|इंग्लिश|अंग्रेज़ी|अंग्रेजी")]
# words around "news" that are not its topic; matched as whole words, longest first
NEWS_FILLER = sorted((
    "what's", "whats", "what is", "what are", "tell me", "give me", "read out", "read", "show me", "show", "any",
    "the", "today's", "todays", "today", "latest", "top", "breaking", "recent", "current", "some", "please", "now",
    "in", "on", "about", "for", "regarding", "from", "of", "me", "us", "can you", "could you", "you",
    "cheppu", "cheppandi", "chadhuvu", "chaduvu", "vinipinchu", "vinipinchandi", "enti", "emiti", "ivala", "ivvala",
    "eeroju", "ee roju", "taaja", "taza", "taaza", "gurinchi", "lo",
    "sunao", "batao", "dikhao", "padho", "suna do", "bata do", "aaj", "kya", "ki", "ke", "ka", "hai", "hain", "mein",
    "par", "pe", "ke baare mein", "ke bare me", "ke bare mein",
    "ఈరోజు", "ఈ రోజు", "ఇవాళ", "నేటి", "తాజా", "ముఖ్యమైన", "ముఖ్య", "చెప్పు", "చెప్పండి", "చదువు", "వినిపించు",
    "ఏంటి", "ఏమిటి", "గురించి", "లో",
    "आज", "ताज़ा", "ताजा", "मुख्य", "बड़ी", "सुनाओ", "बताओ", "दिखाओ", "पढ़ो", "क्या", "है", "हैं", "के बारे में", "की",
    "के", "का", "में", "पर",
), key=len, reverse=True)


def _news_intent(t: str) -> Intent | None:
    """'news', 'cricket news', 'telugu news cheppu', 'हैदराबाद की खबरें' -> news(topic, lang)."""
    if not re.search(NEWS_N, t, re.I) or len(t.split()) > 10 or NEWS_TALK.search(t):
        return None
    args: dict = {}
    for code, rx in NEWS_LANG:
        if re.search(rx, t, re.I):
            args["lang"] = code
            t = re.sub(rx, " ", t, flags=re.I)
            break
    else:  # the words themselves say which language the headlines should be in
        if re.search(r"[\u0C00-\u0C7F]|\b(?:varthalu|vaarthalu|vartalu|cheppu|chadhuvu|vinipinchu|eeroju|ivala|"
                     r"gurinchi|enti)\b", t, re.I):
            args["lang"] = "te"
        elif re.search(r"[\u0900-\u097F]|\b(?:khabar|khabrein|khabren|samachar|sunao|batao|aaj|kya)\b", t, re.I):
            args["lang"] = "hi"
    rest = re.sub(r"[?.!,।|]+", " ", re.sub(NEWS_N, " ", t, flags=re.I))
    # "హైదరాబాద్ లో" / "हैदराबाद की": Telugu/Hindi words are not \b-bounded, so check the neighbours
    # by hand. Longest first, so "ke baare mein" goes before "ke".
    for f in NEWS_FILLER:
        # vowel signs are not \w, so the whole Telugu / Devanagari blocks count as word characters
        rest = re.sub(rf"(?<![\w'\u0C00-\u0C7F\u0900-\u097F]){re.escape(f)}(?![\w'\u0C00-\u0C7F\u0900-\u097F])", " ",
                      rest, flags=re.I)
    topic = re.sub(r"\s+", " ", rest).strip(" -:'\"")
    if len(topic.split()) > 4:  # too much left over: probably a sentence, not a news request
        return None
    if topic:
        args["topic"] = topic
    return Intent("tool", "news", args)


TIMER_N = r"(?:timer|టైమర్|टाइमर)"
UNIT = (r"(?P<u>sec(?:ond)?s?|min(?:ute)?s?|hours?|hrs?|nimishalu|nimishala|nimisham|minute|ganta|gantalu|gantala|"
        r"ghante|ghanta|సెకన్లు|సెకన్ల|సెకండ్లు|నిమిషాలు|నిమిషాల|నిమిషం|గంటలు|గంటల|గంట|सेकंड|मिनट|घंटे|घंटा)")
ALARM_N = r"(?:alarm|wake me up|wake me|అలారం|అలారమ్|अलार्म)"
# (?<![a-z]) ... (?![a-z]): the "am" of "Amma" is not a time of day
AM_W = r"(?<![a-z])(?:am|a\.m\.|morning|udayam|subah|ఉదయం|తెల్లవారుజాము|सुबह)(?![a-z])"
PM_W = (r"(?<![a-z])(?:pm|p\.m\.|evening|night|tonight|afternoon|sayantram|ratri|shaam|raat|dopahar|సాయంత్రం|రాత్రి|"
        r"మధ్యాహ్నం|शाम|रात|दोपहर)(?![a-z])")


def _unit_minutes(u: str) -> float:
    u = u.lower()
    if u.startswith(("sec", "సెక", "सेक")):
        return 1 / 60
    if u.startswith(("h", "gant", "ghant", "గంట", "घंट")):
        return 60
    return 1


def _alarm_time(text: str) -> str | None:
    """"HH:MM" for the time a command names: "6", "half past six", "ఆరున్నరకి", "in 20 minutes" (times.py)."""
    from .times import clock_time

    got = clock_time(text)
    return got.at if got else None


def _app_in(text: str) -> str | None:
    low = text.lower()
    for app, names in APPS.items():
        if any(re.search(rf"(?<!\w){re.escape(n.lower())}(?!\w)", low) for n in names):
            return app
    return None


# -- Gmail: open the inbox in the browser (it never reads or sends mail) --
GMAIL_N = r"(?:\bg\s?-?\s?mail\b|జీ\s*మెయిల్|జీమెయిల్|जी\s*मेल|जीमेल)"
# "my email", "check email", "inbox": only with an open/show/check verb, and never another provider
MAIL_N = (r"(?:\b(?:e-?mails?|mails?|inbox)\b|ఈ-?మెయిల్స్?|ఈమెయిల్స్?|ఈ\s*మెయిల్స్?|మెయిల్స్?|మెయిల్|"
          r"ఇన్‌?బాక్స్|ईमेल|ई-मेल|मेल|इनबॉक्स)")
MAIL_OTHER = r"\b(?:proton|outlook|yahoo|hotmail|zoho|thunderbird)\b|ప్రోటాన్|औटलुक|आउटलुक"
GMAIL_V = (r"\b(?:open|launch|start|show|check|go to|take me to|bring up|pull up|kholo|khol do|kholiye|dikhao|"
           r"dikha do|chupinchu|choopinchu|chupinchandi|chudu|chuddam|open cheyyi|open chey|open karo|teruvu|"
           r"check cheyyi|check chey|check karo|dekho|dekhna)\b|ఓపెన్|తెరువు|తెరవు|చూపించు|చూపించండి|చూడు|చెక్|"
           r"खोलो|खोल दो|खोलिए|दिखाओ|दिखा दो|चेक करो|देखो|ओपन")
# talk about email, or another action that mentions it, is not a request to open the inbox
GMAIL_TALK = re.compile(r"\b(?:account|password|send|sent|write|wrote|compose|reply|replied|delete|deleted|forward|"
                        r"create|sign up|signup|got|received|address|read|draft|add|task|tasks|todo|to-do|remind|"
                        r"note|bhejo|bhej|pampu|pampinchu|rayi|raasi)\b|పాస్‌?వర్డ్|అకౌంట్|పంపు|పంపించు|రాయి|"
                        r"పంపాను|पासवर्ड|अकाउंट|भेजो|भेज|भेजा|लिखो|मिला", re.I)
_EDGE = r"\b(?:microsoft\s+)?edge\b|ఎడ్జ్|एज"


def gmail_intent(text: str) -> Intent | None:
    """'open gmail', 'check my email', 'chrome lo gmail open cheyyi', 'जीमेल खोलो' -> gmail_open(browser)."""
    t = text.strip().rstrip("?.!। ").strip()
    if not t or len(t.split()) > 12 or SITE_QUESTION.search(t) or GMAIL_TALK.search(t):
        return None
    gmail = re.search(GMAIL_N, t, re.I)
    if not gmail and not (re.search(MAIL_N, t, re.I) and not re.search(MAIL_OTHER, t, re.I)):
        return None
    if not re.search(GMAIL_V, t, re.I) and not (gmail and re.fullmatch(rf"\s*(?:my\s+)?{GMAIL_N}\s*", t, re.I)):
        return None
    app = _app_in(t)
    browser = "chrome" if app == "chrome" else "edge" if app == "edge" or re.search(_EDGE, t, re.I) else "default"
    return Intent("tool", "gmail_open", {"browser": browser})


# -- WhatsApp messages and contacts --
WA_N = (r"(?:whats\s?app|watsapp|whatsap|వాట్సాప్|వాట్సప్|వాట్స్ యాప్|व्हाट्सएप|व्हाट्सऐप|वॉट्सऐप|व्हाट्सअप|"
        r"वाट्सएप|वॉट्सएप)(?![a-z])")  # the lookahead: "whatsap" must not match inside "whatsapp"
_C = r"(?P<c>[^\s:,]+(?:\s+[^\s:,]+){0,2}?)"  # a contact name: one to three words
_C1 = r"(?P<c>[^\s:,]+)"  # one word: where nothing marks where the name ends and the message starts
_M = r"(?P<m>.+?)"
_END = r"[\s.।]*$"  # "!" and "?" stay in the message; the full stop STT adds does not
_ON = rf"(?:on|in|via|through|over|using)\s+{WA_N}"
_SEP = r"\s*(?::|,|-|\bsaying\b|\bthat\b)\s*"
_TE_SEND = r"(?:pampu|pampinchu|pampandi|send cheyyi|send chey|message cheyyi|message pettu|petti pampu)"
_HI_SEND = r"(?:bhejo|bhej do|karo|kar do|message karo|message bhejo|likho|likh do|send karo|send kar do)"
_TE_SEND_S = r"(?:పంపు|పంపించు|పంపండి|మెసేజ్ చేయి|మెసేజ్ చెయ్యి|మెసేజ్ పెట్టు|సెండ్ చేయి|సెండ్ చెయ్యి)"
WA_SEND = [
    # English
    re.compile(rf"^(?:please\s+)?(?:send|write)\s+(?:a\s+)?{WA_N}(?:\s+message)?\s+to\s+{_C}{_SEP}{_M}{_END}", re.I),
    re.compile(rf"^(?:please\s+)?(?:send|write)\s+(?:a\s+)?(?:message|msg|text)\s+to\s+{_C}\s+{_ON}\s*(?::|,|-|"
               rf"\bsaying\b|\bthat\b)?\s*{_M}{_END}", re.I),
    re.compile(rf"^(?:please\s+)?(?:{WA_N}|message|text|ping)\s+{_C}(?:\s+{_ON})?{_SEP}{_M}{_END}", re.I),
    re.compile(rf"^(?:please\s+)?(?:message|text|ping)\s+{_C1}\s+{_ON}\s+{_M}{_END}", re.I),
    re.compile(rf"^(?:please\s+)?tell\s+{_C}\s+{_ON}\s+(?:that\s+)?{_M}{_END}", re.I),
    re.compile(rf"^(?:please\s+)?send\s+{_M}\s+to\s+{_C}\s+{_ON}{_END}", re.I),
    re.compile(rf"^(?:please\s+)?{_ON}\s*,?\s+(?:send|write)\s+{_M}\s+to\s+{_C}{_END}", re.I),
    re.compile(rf"^(?:please\s+)?{_ON}\s*,?\s+(?:send\s+(?:a\s+)?)?(?:message|msg|text)\s+(?:to\s+)?{_C}{_SEP}{_M}"
               rf"{_END}", re.I),
    re.compile(rf"^(?:please\s+)?(?:send|write)\s+(?:a\s+)?{WA_N}(?:\s+message)?\s+to\s+{_C1}\s+{_M}{_END}", re.I),
    re.compile(rf"^(?:please\s+)?{_ON}\s*,?\s+(?:message|text|ping)\s+{_C1}\s+{_M}{_END}", re.I),
    # romanised Telugu: "amma ki whatsapp lo I'll be late ani pampu", "whatsapp lo ravi ki hello ani pampu"
    re.compile(rf"^{_C}\s*(?:ki|ku|garki|gariki)\s+{WA_N}\s*(?:lo)?\s+{_M}\s+ani\s+{_TE_SEND}{_END}", re.I),
    re.compile(rf"^{WA_N}\s*(?:lo)?\s+{_C}\s*(?:ki|ku|gariki)\s+{_M}\s+ani\s+{_TE_SEND}{_END}", re.I),
    re.compile(rf"^{_C}\s*(?:ki|ku|garki|gariki)\s+{WA_N}\s*(?:lo)?\s+(?:message|msg)\s+{_TE_SEND}\s+{_M}{_END}",
               re.I),
    # Telugu script: "అమ్మకి వాట్సాప్‌లో నేను లేట్ అవుతాను అని పంపు", "నాన్నకి వాట్సాప్ మెసేజ్ పంపు హాయ్"
    re.compile(rf"^(?P<c>\S+(?:\s+\S+)?)\s*(?:కి|కు|గారికి)\s*{WA_N}\u200c?\s*(?:లో)?\s+{_M}\s+అని\s+{_TE_SEND_S}{_END}"),
    re.compile(rf"^{WA_N}\u200c?\s*(?:లో)?\s+(?P<c>\S+?)\s*(?:కి|కు|గారికి)\s+{_M}\s+అని\s+{_TE_SEND_S}{_END}"),
    re.compile(rf"^(?P<c>\S+?)\s*(?:కి|కు|గారికి)\s*{WA_N}\u200c?\s*(?:లో)?\s*(?:మెసేజ్|మెసెజ్)\s+(?:పంపు|పంపించు|పంపండి|"
               rf"పెట్టు|చేయి|చెయ్యి)\s+{_M}{_END}"),
    # romanised Hindi: "papa ko whatsapp karo ki ghar aa raha hoon", "ravi ko whatsapp pe hello bhejo"
    re.compile(rf"^{_C}\s+ko\s+{WA_N}\s+(?:pe\s+|par\s+)?{_HI_SEND}\s+(?:ki\s+)?{_M}{_END}", re.I),
    re.compile(rf"^{_C}\s+ko\s+{WA_N}\s+(?:pe|par)\s+{_M}\s+{_HI_SEND}{_END}", re.I),
    # Hindi script: "मम्मी को व्हाट्सएप पर भेजो कि मैं लेट हो जाऊँगा", "राजू को व्हाट्सएप पर नमस्ते भेजो"
    re.compile(rf"^(?P<c>\S+(?:\s+\S+)?)\s+को\s+{WA_N}\s+(?:पर\s+|पे\s+)?(?:भेजो|भेज दो|करो|कर दो|मैसेज करो|"
               rf"मैसेज भेजो|लिखो|लिख दो)\s+(?:कि\s+)?{_M}{_END}"),
    re.compile(rf"^(?P<c>\S+(?:\s+\S+)?)\s+को\s+{WA_N}\s+(?:पर|पे)\s+{_M}\s+(?:भेजो|भेज दो|लिखो|लिख दो){_END}"),
]
# A WhatsApp to someone with no message said: KOCHERLA asks for the whole command again.
WA_NO_MSG = [
    re.compile(rf"^(?:please\s+)?(?:send|write)\s+(?:a\s+)?{WA_N}(?:\s+message)?\s+to\s+{_C}{_END}", re.I),
    re.compile(rf"^(?:please\s+)?(?:send|write)\s+(?:a\s+)?(?:message|msg|text)\s+to\s+{_C}\s+{_ON}{_END}", re.I),
    re.compile(rf"^(?:please\s+)?(?:message|text|ping)\s+{_C}\s+{_ON}{_END}", re.I),
    re.compile(rf"^(?:please\s+)?{_ON}\s*,?\s+(?:send\s+(?:a\s+)?)?(?:message|msg|text)\s+(?:to\s+)?{_C}{_END}", re.I),
    re.compile(rf"^{_C}\s*(?:ki|ku)\s+{WA_N}\s*(?:lo)?\s+(?:message|msg)\s+{_TE_SEND}{_END}", re.I),
    re.compile(rf"^(?P<c>\S+?)\s*(?:కి|కు|గారికి)\s*{WA_N}\u200c?\s*(?:లో)?\s*(?:మెసేజ్|మెసెజ్)\s+(?:పంపు|పంపించు|పంపండి|"
               rf"పెట్టు|చేయి|చెయ్యి){_END}"),
    re.compile(rf"^{_C}\s+ko\s+{WA_N}\s+(?:message\s+)?(?:karo|bhejo|kar do){_END}", re.I),
    re.compile(rf"^(?P<c>\S+(?:\s+\S+)?)\s+को\s+{WA_N}\s+(?:पर\s+)?(?:मैसेज\s+)?(?:करो|भेजो|कर दो){_END}"),
]
# "open whatsapp and send hi to amma": the opening is part of sending
_WA_OPEN_FIRST = re.compile(rf"^(?:please\s+)?(?:open|launch|start|go to)\s+{WA_N}\s*(?:,|and|and then|then)\s+"
                            rf"|^{WA_N}\s*(?:open\s+)?(?:chesi|chesi,|ఓపెన్ చేసి|తెరిచి)\s+"
                            rf"|^{WA_N}\s*(?:kholo|kholkar|खोलो|खोलकर)\s+(?:aur\s+|और\s+)?", re.I)
_PHONE = r"(?P<n>\+?\d[\d\s-]{6,18}\d)"
_SAVE_V = (r"(?:save cheyyi|save chey|save cheyyandi|save karo|save kar do|save kar lo|సేవ్ చేయి|సేవ్ చెయ్యి|"
           r"సేవ్ చేసుకో|సేవ్ చేయండి|सेव करो|सेव कर दो|सेव कर लो|सेव करें)")
CONTACT_SAVE = [
    re.compile(rf"^(?:please\s+)?(?:save|add|store)\s+(?P<c>.+?)(?:'s|’s|s)?\s+(?:phone\s+|mobile\s+|whatsapp\s+)?"
               rf"number\s*(?:as|is|:|-)?\s*{_PHONE}{_END}", re.I),
    re.compile(rf"^(?:please\s+)?(?:save|add)\s+(?:a\s+)?(?:new\s+)?contact\s*[:,-]?\s+(?P<c>.+?)\s*[:,-]?\s*{_PHONE}{_END}",
               re.I),
    re.compile(rf"^(?:please\s+)?(?:save|add)\s+{_PHONE}\s+as\s+(?P<c>.+?){_END}", re.I),
    re.compile(rf"^(?P<c>.+?)(?:'s|’s)?\s+(?:number|nambar|నంబర్|నెంబర్|నంబరు)\s*{_PHONE}\s*{_SAVE_V}{_END}", re.I),
    re.compile(rf"^(?P<c>.+?)\s+(?:ka|ki|का|की)\s+(?:number|नंबर|नम्बर)\s*{_PHONE}\s*{_SAVE_V}{_END}", re.I),
]


def whatsapp_intent(text: str) -> Intent | None:
    """'send a whatsapp to Amma: I'll be late', 'అమ్మకి వాట్సాప్‌లో … అని పంపు', 'मम्मी को व्हाट्सएप पर भेजो कि …'."""
    t = text.strip()
    if len(t) > 1100:
        return None
    for rx in CONTACT_SAVE:
        if m := rx.match(t):
            c = re.sub(r"^(?:my|naa|na|mera|meri|mere|నా|मेरा|मेरी|मेरे)\s+", "", m.group("c").strip(), flags=re.I)
            c = re.sub(r"\s+(?:ka|ki|का|की)$", "", c, flags=re.I).strip(" '\"")
            if c and len(c) <= 60:
                return Intent("tool", "contact_save", {"name": c, "phone": re.sub(r"[\s-]", "", m.group("n"))})
    if not re.search(WA_N, t, re.I):
        return None
    rest = _WA_OPEN_FIRST.sub("", t, count=1)
    if rest != t and not re.search(WA_N, rest, re.I):  # put back the "on WhatsApp" that the opening said
        rest = ("వాట్సాప్ లో " if re.search(r"[\u0C00-\u0C7F]", rest) else
                "whatsapp lo " if re.search(r"\bani\s+\w+$", rest, re.I) else "on whatsapp ") + rest
    for rx, needs_msg in [(r, True) for r in WA_SEND] + [(r, False) for r in WA_NO_MSG]:
        if m := rx.match(rest):
            c = m.group("c").strip(" '\"“”")
            msg = m.group("m").strip(" '\"“”") if needs_msg else ""
            if re.fullmatch(rf"(?:a\s+)?(?:{WA_N}\s+)?(?:message|msg|text|{WA_N})", msg, re.I):
                msg = ""  # "send a message to amma on whatsapp": no message said yet
            c = re.sub(r"^(?:my|naa|na|mera|meri|mere|నా|मेरा|मेरी|मेरे)\s+", "", c, flags=re.I)
            c = re.sub(r"\s*గారి$|\s+(?:gari|garu|ji)$|\s*जी$", "", c, flags=re.I)  # respect words: "రవి గారికి"
            if c and (msg or not needs_msg) and not re.fullmatch(WA_N, c, re.I) and \
                    c.casefold() not in {"a", "message", "msg", "him", "her", "them"}:
                return Intent("tool", "whatsapp_send", {"contact": c, "message": msg})
    # Asked to send a WhatsApp, but no contact could be made out ("send hi to my whatsapp", often a
    # misheard name): answer "who should get it?" here, never let the chat model pretend it was sent.
    if _WA_ASK.search(t) and not QUESTION.search(t) and not _WA_PAST.search(t):
        return Intent("tool", "whatsapp_send", {"contact": "", "message": ""})
    return None


_WA_ASK = re.compile(r"^(?:please\s+|hey\s+kocherla,?\s+)?(?:open\s+\S+\s+and\s+)?(?:send|message|text|ping|write)\b"
                     r"|\b(?:pampu|pampinchu|pampandi|bhejo|bhej do|message karo|message pettu)\b"
                     r"|పంపు|పంపించు|పంపండి|मैसेज करो|भेजो|भेज दो", re.I)
_WA_PAST = re.compile(r"\b(?:sent|got|received|yesterday|today)\b", re.I)


def _default_song_query(text: str) -> str:
    """'play a song on youtube' names no song: pick by the language the request was made in."""
    if re.search(r"[\u0C00-\u0C7F]", text) or re.search(
            r"\b(?:lo|pettu|vinipinchu|paata|pata|paatalu|patalu|cheyyi|chey|edaina|emaina)\b", text, re.I):
        return "latest telugu songs"
    if re.search(r"[\u0900-\u097F]", text) or re.search(
            r"\b(?:bajao|chalao|lagao|sunao|gaana|gaane|gana|gane|mein|karo|pe|par|koi)\b", text, re.I):
        return "latest hindi songs"
    return "trending songs"


def _task_ref(x: str) -> str:
    """'the second one' / 'task 2' / 'రెండో' -> '2'; anything else is the task's own words."""
    x = x.strip().strip("\"'“”‘’ ")
    low = re.sub(r"^(?:the|my|number|no\.?|task|#)\s*", "", x.lower()).strip()
    low = re.sub(r"\s+(?:one|task|item)$", "", low)
    if low in _ORDINAL:
        return str(_ORDINAL[low])
    if re.fullmatch(r"\d{1,3}", low):
        return low
    if low in _NUM and 0 < _NUM[low] <= 100 and low not in ("a", "an"):
        return str(_NUM[low])
    return x


def _level_intent(t: str, set_tool: str, change_tool: str, step: int) -> Intent | None:
    """'volume 50' / 'brightness 30 ki taggincu' -> set; 'volume up' / 'increase by 20' -> change."""
    up = re.search(rf"(?<!\w){UP_V}(?!\w)", t, re.I)
    down = re.search(rf"(?<!\w){DOWN_V}(?!\w)", t, re.I)
    n = find_number(t)
    by = re.search(r"\bby\b", t, re.I)
    if n is not None and 0 <= n <= 100 and not by and (not (up or down) or re.search(_TO_WORD, t, re.I)):
        return Intent("tool", set_tool, {"level": int(n)})
    if up or down:
        d = int(n) if by and n is not None and 0 < n <= 100 else step
        return Intent("tool", change_tool, {"delta": d if up and not down else -d})
    return None


_CLOSE_WORD = rf"(?<![\w-])(?:{CLOSE_V})(?![\w-])"
_CLOSE_REST = (r"(?<![\w-])(?:please|the|app|application|window|tab|video|it|now|kocherla|hey|ni|nu|ko|"
               r"cheyyandi|cheyandi|chey|cheyyi|karo|kar|do|ippudu|abhi)(?![\w-])|"
               r"(?<!\w)(?:ని|ను|యాప్|ట్యాబ్|ఇప్పుడు|చేయి|చేయండి|चेयि|को|ऐप|टैब|अभी|करो|कर|दो)(?!\w)")


def close_intent(text: str) -> Intent | None:
    """A whole command that closes one app: only the close verb, the app's name and small words, so
    "play closer on spotify" or "play band baaja on youtube" are not closes."""
    t = text.strip().rstrip("?.!। ")
    if not re.search(_CLOSE_WORD, t, re.I):
        return None
    yt = re.search(YT_N, t, re.I)
    app = None if yt else _app_in(t)
    if not yt and not app:
        return None
    rest = re.sub(_CLOSE_WORD, " ", t, flags=re.I)
    rest = re.sub(YT_N, " ", rest, flags=re.I)
    for name in APPS.get(app or "", []):
        rest = re.sub(rf"(?<!\w){re.escape(name)}(?!\w)", " ", rest, flags=re.I)
    rest = re.sub(_CLOSE_REST, " ", rest, flags=re.I)
    if re.sub(r"[\s,.!?।]+", "", rest):
        return None
    return Intent("tool", "youtube_close") if yt else Intent("tool", "close_app", {"app": app})


def parse_command(text: str, player_active: bool = False, player_paused: bool = False) -> Intent | None:
    t = text.strip()
    if not t or len(t) > 200:
        return None
    low = t.lower()
    from ..phone.intents import on_phone

    # "... on my phone": never this PC's music, alarms or timers, even when no phone rule understood it
    here = not on_phone(t)

    # Spotify, with a connected account: what's playing, shuffle, like
    if re.search(SP_N, t, re.I) and len(t.split()) <= 10:
        if re.search(r"\bwhat(?:'s| is)\s+(?:playing|this song|the song)\b|\bwhich song\b|\bcurrent song\b|"
                     r"ఏ\s*పాట|ఏం\s*ప్లే|कौन\s*सा\s*गाना|क्या\s*चल\s*रहा", t, re.I):
            return Intent("tool", "spotify_now_playing")
        if m := re.search(r"\bshuffle\b(?:\s+(on|off))?|షఫుల్\s*(ఆన్|ఆఫ్)?|शफ़?ल\s*(ऑन|ऑफ़?|चालू|बंद)?", t, re.I):
            word = next((g for g in m.groups() if g), "on")
            on = word.lower() not in ("off", "ఆఫ్", "ऑफ", "ऑफ़", "बंद") and not re.search(
                r"\b(?:turn|switch)\s+off\b|\bstop\s+shuffl|\bno\s+shuffle\b", t, re.I)
            return Intent("tool", "spotify_shuffle", {"on": on})
        if re.search(r"\b(?:like|save|heart)\s+(?:this|the|that)\s+(?:song|track)\b|\badd\s+(?:this|it)\s+to\s+"
                     r"(?:my\s+)?liked\b|ఈ\s*పాట\s*లైక్|इस\s*गाने\s*को\s*लाइक", t, re.I):
            return Intent("tool", "spotify_like")

    # "close youtube", "youtube close cheyyi", "notepad band karo": before the YouTube / Spotify search rules
    if it := close_intent(t):
        return it

    # Music Hub: favourites, playlists, downloads, shuffle/repeat, music volume (backend/music/intents.py)
    from ..music.intents import music_intent

    if here and (it := music_intent(t, player_active)):
        return it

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
    if (here and re.search(MUSIC_N, t, re.I) and STOP_MUSIC.search(t) and len(t.split()) <= 6
            and not re.search(PLAY_V, t, re.I)):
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
            # "volume 50", "increase volume to 70", "volume up", "increase volume by 20", "సౌండ్ తగ్గించు"
            it = _level_intent(t, "volume_set", "volume_change", 10)
            if it is not None:
                return it

    # screen brightness
    if not QUESTION.search(t):
        if re.search(BRIGHT_N, t, re.I):
            if re.search(r"\b(?:max(?:imum)?|full|poora|purti)\b|ఫుల్|पूरी|फुल", t, re.I):
                return Intent("tool", "brightness_set", {"level": 100})
            if re.search(r"\b(?:min(?:imum)?|lowest)\b", t, re.I):
                return Intent("tool", "brightness_set", {"level": 10})
            it = _level_intent(t, "brightness_set", "brightness_change", 20)
            if it is not None:
                return it
            if re.search(DIM_W, t, re.I) or re.search(BRIGHTER_W, t, re.I):
                return Intent("tool", "brightness_change", {"delta": -20 if re.search(DIM_W, t, re.I) else 20})
        elif re.search(SCREEN_N, t, re.I) and len(t.split()) <= 8 and (
                re.search(DIM_W, t, re.I) or re.search(BRIGHTER_W, t, re.I)):
            # "dim the screen", "screen dim cheyyi", "make the screen brighter"
            return Intent("tool", "brightness_change", {"delta": -20 if re.search(DIM_W, t, re.I) else 20})

    # tasks (to-do list)
    for rx in TASK_REMOVE:
        if m := rx.match(t):
            return Intent("tool", "task_remove", {"task": _task_ref(m.group("x"))})
    for rx in TASK_DONE:
        if m := rx.match(t):
            return Intent("tool", "task_done", {"task": _task_ref(m.group("x"))})
    for rx in TASK_ADD:
        if m := rx.match(t):
            x = m.group("x").strip(" :,-\"'“”")
            if x:
                return Intent("tool", "task_add", {"text": x})
    if re.search(TASK_N, t, re.I) and len(t.split()) <= 8 and not TASK_TALK.search(t) and not re.search(
            TASK_ADD_V, t, re.I) and (  # an add request we could not parse is not a request for the list
            re.search(TASK_LIST_V, t, re.I) or re.fullmatch(
                rf"(?:my|naa|na|mere|నా|मेरे)?\s*{TASK_N}[\s.!?।]*", t, re.I)):
        return Intent("tool", "task_list")

    # Gmail (also checked in parse_intent, before "open chrome" can take "open gmail in chrome")
    if it := gmail_intent(t):
        return it

    # YouTube / Spotify (before local music: "play X on youtube")
    for noun, tool in ((YT_N, "youtube_open"), (SP_N, "spotify_open")):
        if re.search(noun, t, re.I) and not SITE_QUESTION.search(t) and len(t.split()) <= 12 and (
                re.search(MEDIA_SITE_V, t, re.I) or re.fullmatch(rf"\s*{noun}[\s.!]*", t, re.I)):
            if tool == "spotify_open" and re.fullmatch(rf"(?:open|launch|start)\s+{noun}[\s.!]*|{noun}\s*(?:open|kholo|"
                                                       rf"ఓపెన్ చేయి|తెరువు|खोलो)[\s.!]*", t, re.I):
                return Intent("tool", "open_app", {"app": "spotify"})
            q = _strip(t, noun, PLAY_V, CONJ, r"\b(?:video|videos)\b|వీడియో|वीडियो",
                       r"\blisten(?:ing)?\s+to\b|\bput on\b|\bvinali\b|\bsunna hai\b")
            if tool == "youtube_open" and re.search(YT_PLAY, t, re.I):
                # "open youtube and play a song", "youtube lo arijit songs pettu": play, not just search
                if not q or re.fullmatch(rf"(?:{MUSIC_N}\s*)+", q, re.I):
                    q = _default_song_query(t)
                return Intent("tool", "youtube_play", {"query": q})
            return Intent("tool", tool, {"query": q})

    # web search (explicit requests only)
    for rx in SEARCH:
        if m := rx.match(t):
            q = re.sub(r"^(?:about|for|on)\s+", "", m.group("q").strip(" ,:-"), flags=re.I)
            # "web lo charminar gurinchi" -> "charminar": where-to-search words are not search words
            q = re.sub(SEARCH_WHERE_HEAD, "", q, flags=re.I)
            q = re.sub(SEARCH_WHERE_TAIL, "", q, flags=re.I).strip(" ,:-")
            if q and len(q) <= 200:
                return Intent("tool", "web_search", {"query": q})

    # news headlines (after YouTube: "youtube lo telugu news pettu" plays a video)
    if it := _news_intent(t):
        return it

    # close an application
    if re.search(CLOSE_V, t, re.I):
        app = _app_in(t)
        if app:
            return Intent("tool", "close_app", {"app": app})

    if not here:
        return None

    # timers and alarms
    if re.search(TIMER_N, t, re.I) and not QUESTION.search(t):
        from .times import length_minutes

        if (said := length_minutes(t)) and said[0] <= 24 * 60:  # "1 hour 30 minutes", "రెండున్నర గంటలు"
            return Intent("tool", "set_timer", {"minutes": round(said[0], 3)})
        if _HALF.search(t):
            return Intent("tool", "set_timer", {"minutes": 30.0})
        m = re.search(UNIT, t, re.I)
        n = find_number(t, allow_article=True)
        if m and n:
            return Intent("tool", "set_timer", {"minutes": round(n * _unit_minutes(m.group("u")), 3)})
    if re.search(ALARM_N, t, re.I) and not QUESTION.search(t):
        from .times import moment

        if (said := moment(t)) and said[2] and said[0].time().second == 0:  # "for tomorrow at 7"
            return Intent("tool", "set_alarm", {"at": f"{said[0]:%H:%M}", "date": said[0].date().isoformat()})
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

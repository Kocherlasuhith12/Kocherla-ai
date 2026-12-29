"""Voice commands for desktop control (backend/actions/desktop.py), in English, Telugu and Hindi.

Every pattern must match the whole utterance, so talk about these things ("how do I take a
screenshot?", "my laptop shut down yesterday") stays conversation. Window commands only name apps
from a fixed vocabulary, or "this window"; any title can be used through the API.

Checked early in parse_intent: text to type can hold any words ("type remind me at 5").
"""
from __future__ import annotations

import re

from ..voice.intents import Intent
from .commands import APPS as APP_WORDS
from .commands import find_number

_HEAD = r"^(?:hey kocherla\s*,?\s*)?(?:please\s+|can you\s+|could you\s+|kocherla\s*,?\s*)?"
_TAIL = r"(?:\s+(?:please|now|kocherla|ippudu|abhi|ఇప్పుడు|अभी))?[\s.!।]*$"


def _rx(body: str) -> re.Pattern:
    return re.compile(_HEAD + body + _TAIL, re.I)


# Apps that windows can be named by: KOCHERLA's app list plus common programs (matched by their name)
EXTRA_WINDOWS = {"word": ["microsoft word", "word", "వర్డ్", "वर्ड"], "excel": ["microsoft excel", "excel", "ఎక్సెల్", "एक्सेल"],
                 "powerpoint": ["powerpoint", "power point", "పవర్‌పాయింట్", "पावरपॉइंट"], "outlook": ["outlook"],
                 "teams": ["microsoft teams", "teams"], "zoom": ["zoom"], "telegram": ["telegram", "టెలిగ్రామ్", "टेलीग्राम"],
                 "discord": ["discord"], "firefox": ["firefox", "mozilla firefox"], "brave": ["brave browser", "brave"],
                 "vlc": ["vlc", "vlc player"], "photos": ["photos"], "antigravity": ["antigravity"],
                 "kocherla": ["kocherla", "కోచెర్ల", "कोचेरला"]}
_ALL_WINDOWS = {**APP_WORDS, **EXTRA_WINDOWS}
_APP_ALT = "|".join(sorted((re.escape(n) for names in _ALL_WINDOWS.values() for n in names), key=len, reverse=True))
APP = rf"(?:the\s+)?(?:{_APP_ALT})(?:\s+(?:window|app))?"
_THIS = (r"(?:this|it|that|this window|the window|current window|the current window|this one|ee window|"
         r"is window|ఈ విండో|ఇది|इस विंडो|इसे|यह)")


def app_key(words: str) -> str | None:
    """'chrome', 'the notepad window', 'వర్డ్' -> the app key; '' for "this window"; None otherwise."""
    w = re.sub(r"\s+", " ", words.strip(" .,!?।").lower())
    w = re.sub(r"^(?:the|my)\s+|\s+(?:window|app|ni|ను|ని|ko|को)$", "", w).strip()
    if re.fullmatch(_THIS, w, re.I):
        return ""
    for key, names in _ALL_WINDOWS.items():
        if w in (n.lower() for n in names):
            return key
    return None


# -- system --------------------------------------------------------------------------------------
PC = (r"(?:the\s+|my\s+|this\s+)?(?:pc|computer|laptop|system|machine|కంప్యూటర్|ల్యాప్‌?టాప్|పీసీ|సిస్టమ్|"
      r"कंप्यूटर|कम्प्यूटर|लैपटॉप|पीसी|सिस्टम)")
_TE_DO = r"(?:cheyyi|chey|cheyyandi|chesey|cheseyi|చేయి|చెయ్యి|చేయండి|చేసేయ్|చేసేయి)"
_HI_DO = r"(?:karo|kar do|kariye|kijiye|करो|कर दो|करें|कीजिए|करिए)"
_ACC = r"\s*(?:ni|nu|ko|ని|ను|को)?\s*"

LOCK = [_rx(rf"lock{_ACC}(?:{PC}|(?:the\s+|my\s+)?screen)"), _rx(rf"(?:{PC}|screen|స్క్రీన్|स्क्रीन){_ACC}lock\s+{_TE_DO}"),
        _rx(rf"(?:{PC}|screen|స్క్రీన్|स्क्रीन){_ACC}(?:lock|లాక్|लॉक)\s*(?:{_TE_DO}|{_HI_DO})")]
SS_N = r"(?:screen\s*shot|screen\s*grab|స్క్రీన్‌?\s*షాట్|स्क्रीन\s*शॉट|स्क्रीनशॉट)"
SCREENSHOT = [_rx(rf"(?:take|capture|grab|get|make)\s+(?:a\s+|one\s+)?{SS_N}(?:\s+of\s+(?:the\s+|my\s+)?screen)?"),
              _rx(rf"{SS_N}"), _rx(r"capture\s+(?:the\s+|my\s+)?screen"),
              _rx(rf"{SS_N}\s*(?:teeyi|teesuko|tiyyi|thiyyi|teesko|teeskondi|తీయి|తీసుకో|తీయండి|తియ్యి|తీసుకోండి)"),
              _rx(rf"(?:ek\s+|एक\s+)?{SS_N}\s*(?:lo|le lo|lelo|lijiye|kheencho|लो|ले लो|लीजिए|खींचो)")]

# Reading the screen (backend/actions/screen.py): "read this", "what's on my screen?"
_SCR = r"(?:the\s+|my\s+|this\s+)?(?:screen|page|window|text|document|article|message|email|mail)"
_SCR_TE = r"(?:స్క్రీన్|స్క్రీన్‌|పేజీ|విండో|మెసేజ్|ఈ\s*పేజీ|ఈ\s*స్క్రీన్)"
_SCR_HI = r"(?:स्क्रीन|पेज|विंडो|मैसेज|इस\s*पेज|इस\s*स्क्रीन)"
SCREEN_READ = [
    _rx(rf"read\s+(?:this|it|that|this\s+out|it\s+out|out\s+this|aloud|this\s+aloud|it\s+aloud|{_SCR})"
        rf"(?:\s+(?:aloud|out|out loud|for me|to me))?(?:\s+on\s+(?:the\s+|my\s+)?screen)?"),
    _rx(r"read\s+(?:me\s+)?(?:what(?:'s|\s+is)\s+(?:written\s+)?on\s+(?:the\s+|my\s+)?(?:screen|page))"),
    _rx(r"read\s+(?:the\s+|my\s+)?(?:whole\s+)?screen(?:\s+(?:aloud|out))?"),
    _rx(rf"(?:ఇది|ఇదీ|{_SCR_TE})\s*(?:చదువు|చదివి\s*వినిపించు|చదవు|చదివి\s*చెప్పు|చదువుతావా)"),
    _rx(r"(?:idi|ee\s+page|screen)\s+(?:chaduvu|chadivi\s+vinipinchu|chadivi\s+cheppu)"),
    _rx(rf"(?:इसे|ये|यह|{_SCR_HI})\s*(?:पढ़ो|पढ़कर\s*सुनाओ|पढ़\s*के\s*सुनाओ|पढ़िए|पढ़कर\s*सुनाइए)"),
    _rx(r"(?:ise|ye|screen)\s+(?:padho|padhkar\s+sunao|padh\s+ke\s+sunao)"),
]
SCREEN_DESCRIBE = [
    _rx(r"what(?:'s|\s+is)\s+(?:on|in)\s+(?:the\s+|my\s+|this\s+)?(?:screen|page|window)"),
    _rx(r"what\s+(?:am\s+i|i\s+am)\s+(?:looking\s+at|seeing)"),
    _rx(r"(?:describe|explain|summari[sz]e|summary\s+of)\s+(?:the\s+|my\s+|this\s+)?(?:screen|page|window|"
        r"text|document|article|email|mail|message)"),
    _rx(r"(?:what\s+does\s+(?:this|it)\s+say|what\s+is\s+this\s+about)(?:\s+on\s+(?:the\s+|my\s+)?screen)?"),
    _rx(rf"{_SCR_TE}\s*(?:మీద|లో|పైన)\s*(?:ఏముంది|ఏం\s*ఉంది|ఏమి\s*ఉంది)"),
    _rx(r"screen\s+(?:meeda|lo)\s+(?:emundi|em\s+undi)"),
    _rx(rf"{_SCR_HI}\s*(?:पर|में)\s*क्या\s*(?:है|लिखा\s*है)"),
    _rx(r"screen\s+(?:par|pe|mein)\s+kya\s+(?:hai|likha\s+hai)"),
]


_LATER = (r"(?:\s+(?:in|after)\s+(?P<n>[\w\u0C00-\u0C7F\u0900-\u097F]+(?:\s+[\w\u0C00-\u0C7F\u0900-\u097F]+)?)\s+"
          r"(?P<u>min(?:ute)?s?|hours?|hrs?))?")
_SHUT = r"(?:shut\s*down|turn off|switch off|power off|power down)"
SHUTDOWN = [_rx(rf"{_SHUT}\s+{PC}{_LATER}"), _rx(rf"(?:shut\s*down){_LATER}"),
            _rx(rf"{PC}{_ACC}(?:shut\s*down|off|ఆఫ్|షట్‌?\s*డౌన్)\s*{_TE_DO}"),
            _rx(rf"{PC}{_ACC}(?:shut\s*down|band|off|बंद|ऑफ़?|शट\s*डाउन)\s*{_HI_DO}")]
RESTART = [_rx(rf"(?:restart|reboot)\s+{PC}{_LATER}"), _rx(rf"reboot{_LATER}"),
           _rx(rf"{PC}{_ACC}(?:restart|reboot|రీస్టార్ట్)\s*{_TE_DO}"),
           _rx(rf"{PC}{_ACC}(?:restart|reboot|रीस्टार्ट|री-स्टार्ट)\s*{_HI_DO}")]
SLEEP = [_rx(rf"(?:put\s+)?{PC}\s+(?:to\s+|in\s+|into\s+)?sleep(?:\s+mode)?"), _rx(rf"sleep\s+{PC}"),
         _rx(r"(?:turn on\s+)?sleep mode(?:\s+on)?"),
         _rx(rf"{PC}{_ACC}(?:sleep|స్లీప్)\s*(?:mode\s*|మోడ్\s*)?(?:lo\s+|లో\s+)?(?:pettu|పెట్టు|{_TE_DO})"),
         _rx(rf"{PC}{_ACC}(?:sleep|स्लीप)\s*(?:mode\s*|मोड\s*)?(?:me\s+|mein\s+|में\s+)?(?:daalo|डालो|{_HI_DO})")]
_POWER_N = r"(?:shut\s*down|restart|reboot|sleep|షట్‌?\s*డౌన్|రీస్టార్ట్|స్లీప్|शट\s*डाउन|रीस्टार्ट|स्लीप)"
POWER_CANCEL = [_rx(rf"(?:cancel|abort|stop)\s+(?:the\s+)?{_POWER_N}"), _rx(rf"(?:don'?t|do not)\s+{_POWER_N}"),
                _rx(rf"{_POWER_N}\s*(?:cancel|ఆపు|క్యాన్సల్)\s*(?:{_TE_DO})?"),
                _rx(rf"{_POWER_N}\s*(?:cancel|रद्द|कैंसल|रोको)\s*(?:{_HI_DO})?")]

DARK_N = r"(?:dark\s*mode|dark\s*theme|డార్క్\s*మోడ్|डार्क\s*मोड|डार्क\s*थीम)"
LIGHT_N = r"(?:light\s*mode|light\s*theme|లైట్\s*మోడ్|लाइट\s*मोड|लाइट\s*थीम)"
_ON = (r"(?:turn on|switch on|enable|activate|switch to|change to|go to|use|put on|set|on|on cheyyi|on chey|pettu|"
       r"on karo|chalu karo|laga do|lagao|ఆన్\s*చేయి|ఆన్\s*చెయ్యి|పెట్టు|ఆన్|चालू करो|ऑन करो|लगाओ|ऑन)")
_OFF = (r"(?:turn off|switch off|disable|deactivate|off|off cheyyi|off chey|teeseyi|off karo|band karo|hatao|"
        r"ఆఫ్\s*చేయి|ఆఫ్\s*చెయ్యి|తీసేయి|ఆఫ్|बंद करो|ऑफ़ करो|ऑफ करो|हटाओ|बंद)")
DARK = [(_rx(rf"(?:{_ON}\s+)?(?:the\s+)?{DARK_N}(?:\s+{_ON})?"), True),
        (_rx(rf"(?:{_OFF}\s+)?(?:the\s+)?{DARK_N}\s*{_OFF}|{_OFF}\s+(?:the\s+)?{DARK_N}"), False),
        (_rx(rf"(?:{_ON}\s+)?(?:the\s+)?{LIGHT_N}(?:\s+{_ON})?"), False),
        (_rx(rf"(?:{_OFF}\s+)?(?:the\s+)?{LIGHT_N}\s*{_OFF}|{_OFF}\s+(?:the\s+)?{LIGHT_N}"), True)]

PAGES = {"wifi": r"wi-?\s?fi|వైఫై|వై-ఫై|वाई-?फ़?ाई|वाईफाई|वाईफ़ाई", "bluetooth": r"bluetooth|బ్లూటూత్|ब्लूटूथ",
         "display": r"display|screen|డిస్‌?ప్లే|डिस्प्ले", "sound": r"sound|audio|సౌండ్|साउंड",
         "battery": r"battery|power|బ్యాటరీ|बैटरी", "update": r"(?:windows\s+)?updates?|అప్‌?డేట్|अपडेट",
         "notifications": r"notifications?|నోటిఫికేషన్స్?|नोटिफ़िकेशन|नोटिफिकेशन", "night_light": r"night\s*light|నైట్\s*లైట్|नाइट\s*लाइट",
         "apps": r"apps?|applications?", "personalization": r"personali[sz]ation|wallpaper|background|themes?",
         "privacy": r"privacy", "network": r"network|internet|నెట్‌?వర్క్|नेटवर्क", "focus": r"focus|do not disturb|dnd",
         "storage": r"storage|disk", "mouse": r"mouse|touchpad", "keyboard": r"keyboard|typing"}
SETTINGS_N = r"(?:settings?|సెట్టింగ్స్|సెట్టింగ్|सेटिंग्स|सेटिंग)"
_OPEN = (r"(?:open|show|go to|take me to|launch|open cheyyi|open chey|chupinchu|teruvu|kholo|dikhao|ఓపెన్\s*చేయి|"
         r"ఓపెన్|చూపించు|తెరువు|खोलो|दिखाओ|ओपन करो)")
# Windows has no public switch for these, so "turn on wifi" opens the page and the reply says so
_TOGGLE_PAGES = {"wifi", "bluetooth", "focus", "night_light"}
_TOGGLE_V = (r"(?:turn on|turn off|switch on|switch off|enable|disable|connect|disconnect|on|off|on cheyyi|off cheyyi|"
             r"on karo|off karo|band karo|chalu karo|ఆన్\s*చేయి|ఆఫ్\s*చేయి|ఆన్|ఆఫ్|चालू करो|बंद करो|ऑन करो|ऑफ़? करो)")

BATTERY = [_rx(r"(?:what(?:'s| is)\s+(?:the\s+|my\s+)?)?battery(?:\s+(?:percentage|percent|level|status|life))?"),
           _rx(r"how much (?:battery|charge)(?:\s+(?:is left|do i have|is there|left))?"),
           _rx(r"(?:battery|charging)\s+(?:entha|enta|ento|enthundi|entha undi|kitni|kitna|kitni hai|kitna hai|"
               r"kitni bachi hai)(?:\s+(?:undi|hai))?"),
           _rx(r"బ్యాటరీ\s*(?:ఎంత|ఎంత\s*ఉంది|శాతం\s*ఎంత)"), _rx(r"बैटरी\s*(?:कितनी|कितना|कितनी\s*है|कितनी\s*बची\s*है)")]

# -- windows -------------------------------------------------------------------------------------
_W = r"(?P<a>.+?)"
FOCUS = [_rx(rf"(?:switch|go|change|jump|move)\s+(?:back\s+)?to\s+{_W}"),
         _rx(rf"(?:bring up|bring|show|show me|open up)\s+(?:the\s+)?{_W}\s+window"),
         _rx(rf"bring\s+{_W}\s+(?:to the front|to front|up|forward)"), _rx(rf"focus\s+(?:on\s+)?{_W}"),
         _rx(rf"{_W}\s*(?:ki|ku|కి|కు)\s*(?:switch\s+(?:avvu|cheyyi|chey)|maaru|maru|vellu|velu|మారు|వెళ్ళు|స్విచ్\s*అవ్వు|"
             rf"స్విచ్\s*చేయి)"),
         _rx(rf"{_W}\s*(?:pe|par|पर|पे)\s*(?:jao|chalo|switch karo|जाओ|चलो|स्विच\s*करो)")]
_MIN = r"minimi[sz]e|మినిమైజ్|मिनिमाइज़?|मिनिमाइज"
_MAX = r"maximi[sz]e|మ్యాక్సిమైజ్|మాక్సిమైజ్|मैक्सिमाइज़?|मैक्सिमाइज"
_RES = r"restore|రీస్టోర్|रिस्टोर"
WIN_VERB = [_rx(rf"(?P<v>minimi[sz]e|maximi[sz]e|restore)\s+{_W}"),
            _rx(rf"make\s+{_W}\s+(?P<v>full\s*screen|bigger|maximi[sz]ed|big)"),
            _rx(rf"{_W}{_ACC}(?P<v>{_MIN}|{_MAX}|{_RES})\s*(?:{_TE_DO}|{_HI_DO})")]
_LEFT = r"left|ఎడమ|లెఫ్ట్|बाएँ|बाएं|बायें|बाईं|लेफ्ट"
_RIGHT = r"right|కుడి|రైట్|दाएँ|दाएं|दायें|दाईं|राइट"
SNAP = [_rx(rf"(?:snap|move|put|send|dock|place)\s+{_W}\s+(?:to\s+|on\s+)?(?:the\s+)?(?P<s>left|right)"
            rf"(?:\s+(?:side|half))?(?:\s+of\s+the\s+screen)?"),
        _rx(r"snap\s+(?:it\s+|this\s+|this window\s+)?(?:to\s+)?(?:the\s+)?(?P<s>left|right)"),
        _rx(rf"{_W}{_ACC}(?P<s>{_LEFT}|{_RIGHT})\s*(?:ki|vaipu|kaddaki|కి|వైపు|వైపుకి)?\s*(?:pettu|jarupu|పెట్టు|జరుపు|మార్చు|"
            rf"move\s+{_TE_DO})"),
        _rx(rf"{_W}{_ACC}(?P<s>{_LEFT}|{_RIGHT})\s*(?:me|mein|में|side|साइड|तरफ़|तरफ)?\s*(?:karo|kar do|rakho|करो|कर दो|"
            rf"रखो|ले जाओ)")]
SHOW_DESKTOP = [_rx(r"(?:show|go to|take me to)\s+(?:the\s+|my\s+)?desktop"),
                _rx(r"(?:minimi[sz]e|hide)\s+(?:all|everything|all (?:the\s+)?windows|all apps|every window)"),
                _rx(r"(?:desktop|డెస్క్‌?టాప్)\s*(?:chupinchu|choopinchu|చూపించు|చూపించండి)"),
                _rx(r"(?:anni|అన్ని)\s*(?:windows|విండోస్)?\s*(?:minimi[sz]e|మినిమైజ్)\s*" + _TE_DO),
                _rx(r"(?:desktop|डेस्कटॉप)\s*(?:dikhao|दिखाओ|दिखा दो)"),
                _rx(r"(?:sab|सब|सारी विंडो|saari window)\s*(?:minimi[sz]e|मिनिमाइज़?)\s*" + _HI_DO)]
UNDO_DESKTOP = [_rx(r"(?:restore|bring back|show)\s+(?:all\s+)?(?:my\s+|the\s+)?windows(?:\s+again)?"),
                _rx(r"undo\s+minimi[sz]e(?:\s+all)?"), _rx(r"(?:windows|విండోస్)\s*(?:malli|మళ్ళీ)\s*(?:chupinchu|చూపించు)"),
                _rx(r"(?:windows|विंडो)\s*(?:wapas|वापस)\s*(?:lao|लाओ)")]
WIN_LIST = [_rx(r"(?:what|which)\s+(?:windows|apps|programs|applications)\s+(?:are\s+)?(?:open|running)"),
            _rx(r"(?:list|show)\s+(?:the\s+|all\s+)?(?:open\s+)?windows"), _rx(r"what(?:'s| is)\s+open"),
            _rx(r"(?:open\s+)?windows\s+(?:enti|emiti|list|ఏంటి)"), _rx(r"ఏ\s*(?:విండోస్|యాప్స్)\s*(?:ఓపెన్|తెరిచి)\s*ఉన్నాయి"),
            _rx(r"कौन\s*सी\s*(?:विंडो|ऐप्स?)\s*खुली\s*(?:हैं|है)"), _rx(r"kaun\s*si\s*(?:windows?|apps?)\s*(?:khuli|open)\s*(?:hain|hai)")]

# -- keyboard ------------------------------------------------------------------------------------
_TA = rf"(?P<a>{_APP_ALT})"
TYPE = [re.compile(rf"^(?:hey kocherla\s*,?\s*)?(?:please\s+)?type(?:\s+out)?\s+(?:in(?:to)?\s+(?:the\s+)?{_TA}"
                   rf"(?:\s+window)?\s*[:,]?\s+)?(?:this\s*:\s*|the following\s*:?\s*)?(?P<x>.+?)[\s.]*$", re.I),
        re.compile(rf"^(?:{_TA}\s*\u200c?(?:lo|లో)\s+)?(?P<x>.+?)\s+(?:ani\s+|అని\s+)?(?:type|టైప్)\s*{_TE_DO}[\s.!।]*$",
                   re.I),
        re.compile(rf"^(?:{_TA}\s*(?:mein|me|pe|में|पर)\s+)?(?P<x>.+?)\s+(?:type|टाइप)\s*{_HI_DO}[\s.!।]*$", re.I)]
_TYPE_TAIL = re.compile(rf"\s+(?:in|into|on)\s+(?:the\s+)?(?P<a>{_APP_ALT})(?:\s+window)?$", re.I)

KEY_NAMES = {
    "enter": r"enter|return|ఎంటర్|एंटर", "tab": r"tab|ట్యాబ్|टैब", "escape": r"escape|esc|ఎస్కేప్|एस्केप",
    "backspace": r"backspace|back space|బ్యాక్‌?స్పేస్|बैकस्पेस", "delete": r"delete|del|డిలీట్|डिलीट",
    "space": r"space|spacebar|space bar|స్పేస్|स्पेस", "up": r"up(?: arrow)?|arrow up", "down": r"down(?: arrow)?|arrow down",
    "left": r"left(?: arrow)?|arrow left", "right": r"right(?: arrow)?|arrow right", "home": r"home", "end": r"end",
    "page_up": r"page up", "page_down": r"page down", "f5": r"f5|f 5", "f11": r"f11|f 11",
}
_CTRL = r"(?:ctrl|control|కంట్రోల్|कंट्रोल)\s*\+?\s*"
COMBOS = {"copy": rf"{_CTRL}c", "paste": rf"{_CTRL}v", "cut": rf"{_CTRL}x", "select_all": rf"{_CTRL}a",
          "undo": rf"{_CTRL}z", "redo": rf"{_CTRL}y", "save": rf"{_CTRL}s", "find": rf"{_CTRL}f", "new": rf"{_CTRL}n",
          "reopen_tab": rf"{_CTRL}(?:shift\s*\+?\s*)t", "new_tab": rf"{_CTRL}t", "close_tab": rf"{_CTRL}w",
          "print": rf"{_CTRL}p", "bold": rf"{_CTRL}b", "italic": rf"{_CTRL}i", "underline": rf"{_CTRL}u",
          "zoom_in": rf"{_CTRL}(?:plus|\+)", "zoom_out": rf"{_CTRL}(?:minus|-)", "zoom_reset": rf"{_CTRL}(?:0|zero)",
          "previous_tab": rf"{_CTRL}shift\s*\+?\s*tab", "next_tab": rf"{_CTRL}tab", "switch_window": r"alt\s*\+?\s*tab"}
_TIMES = (r"(?:\s+(?P<n>\d{1,2}|once|twice|two|three|four|five|six|seven|eight|nine|ten|rendu|moodu|do|teen|"
          r"రెండు|మూడు|నాలుగు|ఐదు|दो|तीन|चार|पाँच)\s*(?:times?|saarlu|sarlu|sarlu|baar|bar|సార్లు|बार)?)?")
_KEY_ALT = "|".join(f"(?P<k_{k}>{v})" for k, v in {**COMBOS, **KEY_NAMES}.items())
_KA = rf"(?:\s+(?:in|on)\s+(?:the\s+)?{_TA}(?:\s+window)?)?"
PRESS = [_rx(rf"(?:press|hit|push|tap)\s+(?:the\s+)?(?:{_KEY_ALT})(?:\s+key)?{_TIMES}{_KA}"),
         _rx(rf"(?:{_KEY_ALT})(?:\s+key)?{_TIMES}\s*(?:nokku|nokkandi|press\s+{_TE_DO}|నొక్కు|నొక్కండి|ప్రెస్\s*{_TE_DO})"),
         _rx(rf"(?:{_KEY_ALT})(?:\s+key)?{_TIMES}\s*(?:dabao|daba do|press\s+{_HI_DO}|दबाओ|दबा दो|प्रेस\s*{_HI_DO})")]
_IT = r"(?:\s+(?:it|this|that|that text|the text|this text|here|everything|all))?"
SHORTCUTS = [
    ("copy", _rx(rf"copy{_IT}")), ("paste", _rx(rf"paste{_IT}")), ("cut", _rx(rf"cut{_IT}")),
    ("select_all", _rx(r"select (?:all|everything)(?: text)?")), ("undo", _rx(rf"undo{_IT}")),
    ("redo", _rx(rf"redo{_IT}")), ("save", _rx(r"save (?:it|this|that|the file|this file|my work)")),
    ("new_tab", _rx(r"(?:open\s+)?(?:a\s+)?new tab")), ("close_tab", _rx(r"close (?:this|the|that) tab")),
    ("reopen_tab", _rx(r"reopen (?:the\s+)?(?:last\s+|closed\s+)?tab")), ("next_tab", _rx(r"(?:go to\s+)?(?:the\s+)?next tab")),
    ("previous_tab", _rx(r"(?:go to\s+)?(?:the\s+)?previous tab")),
    ("refresh", _rx(r"(?:refresh|reload)(?:\s+(?:the|this)\s+page|\s+it|\s+this)?")),
    ("zoom_in", _rx(r"zoom in")), ("zoom_out", _rx(r"zoom out")), ("fullscreen", _rx(r"(?:go\s+)?full\s*screen")),
    ("page_down", _rx(r"scroll down")), ("page_up", _rx(r"scroll up")),
    ("find", _rx(r"find (?:on|in) (?:this|the) page")),
    # Telugu / Hindi (romanised and script)
    ("copy", _rx(rf"(?:copy|కాపీ|कॉपी|कोपी)\s*(?:{_TE_DO}|{_HI_DO})")), ("paste", _rx(rf"(?:paste|పేస్ట్|पेस्ट)\s*(?:{_TE_DO}|{_HI_DO})")),
    ("cut", _rx(rf"(?:cut|కట్|कट)\s*(?:{_TE_DO}|{_HI_DO})")), ("undo", _rx(rf"(?:undo|అన్‌?డూ|अनडू)\s*(?:{_TE_DO}|{_HI_DO})")),
    ("save", _rx(rf"(?:save|సేవ్|सेव)\s*(?:{_TE_DO}|{_HI_DO})")),
    ("select_all", _rx(rf"(?:anni|అన్నీ|అంతా|sab|सब)\s*(?:select|సెలెక్ట్|सेलेक्ट|सिलेक्ट)\s*(?:{_TE_DO}|{_HI_DO})")),
    ("new_tab", _rx(rf"(?:kotha|కొత్త|naya|नया)\s*(?:tab|ట్యాబ్|टैब)\s*(?:open\s+)?(?:{_TE_DO}|{_HI_DO}|teruvu|తెరువు|kholo|खोलो)")),
]
_TIME_WORDS = {"once": 1, "twice": 2}


def _minutes(m: re.Match) -> float:
    if not (m.groupdict().get("n")):
        return 1
    n = find_number(m.group("n"), allow_article=True)
    if n is None:
        return 1
    return float(n) * (60 if m.group("u").lower().startswith("h") else 1)


def _times(m: re.Match) -> int:
    n = (m.groupdict().get("n") or "").lower()
    if not n:
        return 1
    if n in _TIME_WORDS:
        return _TIME_WORDS[n]
    v = find_number(n, allow_article=True)
    return int(v) if v and 1 <= v <= 20 else 1


def _type_intent(t: str) -> Intent | None:
    for rx in TYPE:
        if m := rx.match(t):
            x, a = m.group("x").strip(" \"'“”‘’"), m.groupdict().get("a")
            if rx is TYPE[0] and not a and (tm := _TYPE_TAIL.search(x)):
                x, a = x[:tm.start()].strip(" \"'“”‘’"), tm.group("a")
            if not x or re.fullmatch(r"(?:it|this|that|something|anything|here)", x, re.I) or \
                    re.match(r"(?:of|is|are|was|for)\b", x, re.I):  # "type of music", "type is wrong"
                return None
            args = {"text": x}
            if a:
                key = app_key(a)
                if key:
                    args["app"] = key
            return Intent("tool", "type_text", args)
    return None


def _press_intent(t: str) -> Intent | None:
    for rx in PRESS:
        if m := rx.match(t):
            key = next(k[2:] for k, v in m.groupdict().items() if k.startswith("k_") and v)
            args: dict = {"key": key}
            if (n := _times(m)) > 1:
                args["times"] = n
            if m.groupdict().get("a") and (a := app_key(m.group("a"))):
                args["app"] = a
            return Intent("tool", "press_keys", args)
    for key, rx in SHORTCUTS:
        if rx.match(t):
            return Intent("tool", "press_keys", {"key": key})
    return None


def _window_intent(t: str) -> Intent | None:
    for rx in SHOW_DESKTOP:
        if rx.match(t):
            return Intent("tool", "show_desktop", {"show": True})
    for rx in UNDO_DESKTOP:
        if rx.match(t):
            return Intent("tool", "show_desktop", {"show": False})
    for rx in WIN_LIST:
        if rx.match(t):
            return Intent("tool", "window_list")
    for rx in SNAP:
        if m := rx.match(t):
            a = app_key(m.groupdict().get("a") or "")
            if a is None:
                continue
            side = "left" if re.fullmatch(_LEFT, m.group("s"), re.I) else "right"
            return Intent("tool", "window_action", {"action": side, **({"app": a} if a else {})})
    for rx in WIN_VERB:
        if m := rx.match(t):
            a = app_key(m.group("a"))
            if a is None:
                continue
            v = m.group("v").lower()
            action = ("minimize" if re.fullmatch(_MIN, v, re.I) else "restore" if re.fullmatch(_RES, v, re.I)
                      else "maximize")
            return Intent("tool", "window_action", {"action": action, **({"app": a} if a else {})})
    for rx in FOCUS:
        if m := rx.match(t):
            a = app_key(m.group("a"))
            if a:  # a named app only: "switch to it" has no meaning here
                return Intent("tool", "window_focus", {"app": a})
    return None


def _settings_intent(t: str) -> Intent | None:
    if len(t.split()) > 8:
        return None
    for page, words in PAGES.items():
        w = rf"(?:the\s+)?(?:{words})"
        if (re.fullmatch(rf"{_HEAD}(?:{_OPEN}\s+)?{w}\s+{SETTINGS_N}(?:\s+{_OPEN})?{_TAIL}", t, re.I)
                or re.fullmatch(rf"{_HEAD}{SETTINGS_N}\s+(?:for\s+|of\s+)?{w}(?:\s+{_OPEN})?{_TAIL}", t, re.I)):
            return Intent("tool", "open_settings", {"page": page})
        if page in _TOGGLE_PAGES and (
                re.fullmatch(rf"{_HEAD}{_TOGGLE_V}\s+{w}(?:\s+mode)?{_TAIL}", t, re.I)
                or re.fullmatch(rf"{_HEAD}{w}(?:\s+mode|\s+మోడ్|\s+मोड)?\s*{_TOGGLE_V}{_TAIL}", t, re.I)
                or re.fullmatch(rf"{_HEAD}(?:connect|disconnect)\s+(?:to\s+)?{w}{_TAIL}", t, re.I)):
            return Intent("tool", "open_settings", {"page": page})
    return None


def desktop_intent(text: str) -> Intent | None:
    t = text.strip()
    if not t or len(t) > 600:
        return None
    if it := _type_intent(t):
        return it
    if len(t) > 200:
        return None
    for rx in POWER_CANCEL:
        if rx.match(t):
            return Intent("tool", "power_cancel")
    for action, rules in (("shutdown", SHUTDOWN), ("restart", RESTART), ("sleep", SLEEP)):
        for rx in rules:
            if m := rx.match(t):
                args: dict = {"action": action}
                if action != "sleep":
                    args["minutes"] = _minutes(m)
                return Intent("tool", "power", args)
    if any(rx.match(t) for rx in LOCK):
        return Intent("tool", "lock_pc")
    if any(rx.match(t) for rx in SCREENSHOT):
        return Intent("tool", "screenshot")
    if any(rx.match(t.rstrip(" ?")) for rx in SCREEN_DESCRIBE):  # these are questions: "?" is fine
        # "my screen" usually means the window in front (not KOCHERLA's own); "whole screen": everything
        whole = bool(re.search(r"\b(?:whole|entire|all)\s+(?:the\s+)?screens?\b", t, re.I))
        return Intent("tool", "screen_read", {"scope": "screen" if whole else "window", "mode": "describe"})
    if any(rx.match(t) for rx in SCREEN_READ):
        whole = bool(re.search(r"\b(?:whole|entire)\s+screen\b", t, re.I))
        return Intent("tool", "screen_read", {"scope": "screen" if whole else "window", "mode": "read"})
    for rx, on in DARK:
        if rx.match(t):
            return Intent("tool", "dark_mode", {"on": on})
    if any(rx.match(t) for rx in BATTERY):
        return Intent("tool", "system_info")
    if it := _settings_intent(t):
        return it
    if it := _press_intent(t):
        return it
    return _window_intent(t)

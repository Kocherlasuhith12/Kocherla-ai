"""Music Hub voice commands in English, Telugu and Hindi (script and romanised, and mixed).

Checked at the start of ``parse_command``, before the older media rules, and kept narrow so
other commands keep their meaning: each rule needs a music word (song, playlist, favourite,
shuffle, repeat ...) and the whole utterance must fit the pattern.

    "Naa favourite song play chey"      -> media_play {favourites: true}
    "Play Telugu songs"                 -> media_play {language: te}
    "Play my offline music"             -> media_play {} (the local library, shuffled)
    "Create a gym playlist"             -> playlist_create {name: gym}
    "Play my gym playlist"              -> media_play {playlist: gym}
    "Add this song to the gym playlist" -> playlist_add {name: gym}
    "Add this song to favourites"       -> music_favourite {on: true}
    "Download this song if available"   -> music_download {query: ""}
    "Music pause chey"                  -> media_control {action: pause}
    "Music volume konchem tagginchu"    -> music_volume {delta: -10}
    "Shuffle on" / "Repeat this song"   -> music_mode
"""
from __future__ import annotations

import re

from ..actions.commands import DOWN_V, MUSIC_N, PLAY_V, UP_V, VOL_N, Intent, _level_intent
from .text import language_word

_W = r"[\s.!?।,]*"
HEY = r"^(?:hey\s+kocherla\s*,?\s*)?(?:please\s+|can you\s+|could you\s+)?"
END = r"(?:\s+(?:please|kocherla|if (?:it'?s |it is )?available|if available|if you can|if possible))*" + _W + "$"
SONG_N = rf"(?:{MUSIC_N}|tune|tunes)"
THIS = (r"(?:this|the|current|ee|is|iss|yeh|ye|ఈ|ఇ|इस|यह|ये)\s+(?:song|track|music|paata|pata|gaana|gaane|gane|"
        r"పాట(?:ను|ని)?|సాంగ్(?:ని)?|गाना|गाने|गाने को)")
FAV_N = (r"(?:favou?rites?|favs?|fevarate|favarite|ఫేవరెట్(?:స్)?|ఫేవరేట్(?:స్)?|ఇష్టమైన|పసందీదా|पसंदीदा|फ़ेवरेट|"
         r"फेवरेट|फेवरिट|पसंद के)")
PLAYLIST_N = r"(?:play\s*list|ప్లే\s*లిస్ట్|ప్లేలిస్ట్|प्ले\s*लिस्ट|प्लेलिस्ट)"
PLAY_ANY = rf"(?:play|put on|listen to|start|{PLAY_V}|ప్లే|प्ले|chey|cheyyi|karo)"
MY = r"(?:my|naa|na|naaku|mera|meri|mere|నా|నాకు|मेरा|मेरी|मेरे)"
ADD_V = (r"(?:add|put|save|keep|include|pettu|add cheyyi|add chey|add karo|daalo|dalo|daal do|jodo|"
         r"యాడ్ చేయి|యాడ్ చెయ్యి|చేర్చు|పెట్టు|జోడించు|जोड़ो|जोड़ दो|डालो|डाल दो|ऐड करो|सेव करो)")
CREATE_V = (r"(?:create|make|start|new|build|create cheyyi|create chey|create karo|banao|bana do|tayaru cheyyi|"
            r"క్రియేట్ చేయి|క్రియేట్ చెయ్యి|తయారు చేయి|సృష్టించు|చేయి|बनाओ|बना दो|क्रिएट करो)")
IN_P = r"(?:to|in|into|on|lo|mein|me|లో|కి|में)"
_IN_FILL = r"(?:\s+(?:my|the|naa|na|mere|meri|నా|मेरे|मेरी))?"
NAME = r"[\w\s'&\u0900-\u0D7F-]{1,40}?"  # \w alone misses Indic vowel signs


def _rx(p: str) -> re.Pattern:
    return re.compile(HEY + p + END, re.I)


FAV_PLAY = [
    _rx(rf"(?:{PLAY_ANY}\s+)?(?:{MY}\s+)?(?:most\s+)?{FAV_N}\s*(?:{SONG_N}\s*)?(?:{PLAY_ANY}(?:\s+(?:chey|cheyyi|karo|do))?)?"),
]
FAV_ADD = [
    _rx(rf"(?:{ADD_V}\s+)?(?:{THIS}|it|this)\s+(?:{IN_P}|as){_IN_FILL}\s+{FAV_N}(?:\s+{ADD_V})?"),
    _rx(rf"(?:{THIS}\s+)?{IN_P}?\s*{FAV_N}\s*(?:{IN_P}\s*)?{ADD_V}"),
    _rx(rf"(?:mark|make|set)\s+(?:{THIS}|it|this)\s+(?:as\s+)?(?:a\s+)?{FAV_N}"),
    _rx(rf"{FAV_N}\s+(?:{THIS}|it|this)"),
]
FAV_REMOVE = [
    _rx(rf"(?:remove|delete|take)\s+(?:{THIS}|it|this)\s+(?:out\s+)?(?:from|of){_IN_FILL}\s+{FAV_N}"),
    _rx(rf"(?:{THIS}\s+)?{FAV_N}\s*(?:nunchi|nundi|se|నుంచి|నుండి|से)\s*(?:teeseyi|tisey|hatao|hata do|remove cheyyi|"
        rf"remove karo|తీసేయి|తీసివేయి|हटाओ|हटा दो)"),
]
LIKE = _rx(rf"(?:i\s+)?(?:really\s+)?(?:like|love)\s+(?:{THIS}|it|this)")
PL_CREATE = [
    _rx(rf"{CREATE_V}\s+(?:a\s+|an\s+|new\s+|a new\s+)*(?P<name>{NAME})\s+{PLAYLIST_N}"),
    _rx(rf"{CREATE_V}\s+(?:a\s+|an\s+|new\s+|a new\s+)*{PLAYLIST_N}\s+(?:called|named|for|ani|naam ka|naam ki)\s+"
        rf"(?P<name>{NAME})"),
    _rx(rf"(?P<name>{NAME})\s+(?:(?:naam|name)\s+(?:ki|ka|tho|to)\s+|అనే\s+|नाम की\s+)?{PLAYLIST_N}\s+{CREATE_V}"),
]
PL_ADD = [
    _rx(rf"(?:{ADD_V}\s+)?(?:{THIS}|it|this)\s+{IN_P}{_IN_FILL}\s+(?P<name>{NAME})\s+{PLAYLIST_N}"
        rf"(?:\s*{IN_P})?(?:\s+{ADD_V})?"),
    _rx(rf"(?:{THIS}\s+)?(?P<name>{NAME})\s+{PLAYLIST_N}\s*{IN_P}\s*{ADD_V}"),
]
PL_PLAY = [
    _rx(rf"{PLAY_ANY}\s+(?:{MY}\s+|the\s+)?(?P<name>{NAME})\s+{PLAYLIST_N}"),
    _rx(rf"(?:{MY}\s+)?(?P<name>{NAME})\s+{PLAYLIST_N}\s+(?:{PLAY_ANY}|pettu)(?:\s+(?:chey|cheyyi|karo|do))?"),
]
OFFLINE = [
    _rx(rf"{PLAY_ANY}\s+(?:{MY}\s+)?(?:offline|downloaded|saved|local|own)\s+{SONG_N}"),
    _rx(rf"(?:{MY}\s+)?(?:offline|downloaded|saved|local)\s+{SONG_N}\s+{PLAY_ANY}(?:\s+(?:chey|cheyyi|karo|do))?"),
]
LANG_PLAY = [
    _rx(rf"{PLAY_ANY}\s+(?:some\s+|{MY}\s+)?(?P<lang>\S+)\s+{SONG_N}"),
    _rx(rf"(?:konni\s+|kuch\s+|కొన్ని\s+|कुछ\s+)?(?P<lang>\S+)\s+{SONG_N}\s+{PLAY_ANY}(?:\s+(?:chey|cheyyi|karo|do))?"),
]
DOWNLOAD_V = (r"(?:download|save offline|download cheyyi|download chey|download karo|download kar do|"
              r"డౌన్‌లోడ్ చేయి|డౌన్లోడ్ చేయి|డౌన్‌లోడ్ చెయ్యి|डाउनलोड करो|डाउनलोड कर दो)")
DOWNLOAD = [
    _rx(rf"{DOWNLOAD_V}\s+(?:{THIS}|it|this one)"),
    _rx(rf"(?:{THIS}|it)\s+(?:ni\s+|ko\s+)?{DOWNLOAD_V}"),
    _rx(rf"(?:download)\s+(?:the\s+)?(?:song|track)\s+(?P<q>.{{2,80}}?)"),
    _rx(rf"(?:download)\s+(?P<q>.{{2,80}}?)\s+(?:song|track|{MUSIC_N})"),
    _rx(rf"(?P<q>.{{2,80}}?)\s+(?:song|paata|pata|gaana|పాట|गाना)\s+{DOWNLOAD_V}"),
]
MUSIC_PAUSE = _rx(rf"(?:the\s+)?{SONG_N}\s+(?:pause|aapu|aapey|aapu|roko|ruko)\s*(?:chey|cheyyi|cheyyandi|karo|kar do|"
                  r"చేయి|చెయ్యి|करो|कर दो)?")
MUSIC_RESUME = _rx(rf"(?:the\s+)?{SONG_N}\s+(?:resume|continue|malli start)\s*(?:chey|cheyyi|karo|kar do|చేయి|करो)?")
SHUFFLE_ON = _rx(r"(?:turn\s+on\s+|enable\s+|start\s+)?(?:shuffle|shuffel|షఫుల్|शफ़ल|शफल)"
                 r"(?:\s+(?:on|songs|music|the queue|mode|the songs|chey|cheyyi|karo|kar do|on cheyyi|చేయి|करो))?")
SHUFFLE_OFF = _rx(r"(?:(?:turn|switch)\s+off\s+|disable\s+|stop\s+)(?:shuffle|shuffel)|(?:shuffle|shuffel|షఫుల్|शफ़ल|"
                  r"शफल)\s+(?:off|aapu|band karo|band chey|ఆపు|బంద్|बंद करो|हटाओ)(?:\s+cheyyi)?")
REPEAT_ONE = _rx(rf"(?:repeat|loop|రిపీట్|रिपीट)\s+(?:{THIS}|this one|one|the song|song|it|on)|"
                 rf"(?:{THIS}|it)\s+(?:ni\s+|ko\s+)?(?:repeat|loop|రిపీట్|रिपीट)\s*(?:lo pettu|chey|cheyyi|karo|kar do|"
                 r"చేయి|పెట్టు|करो|कर दो)?|put (?:this|it) on repeat")
REPEAT_ALL = _rx(rf"(?:repeat|loop|రిపీట్|रिपीट)\s+(?:all|everything|the (?:queue|playlist|songs)|(?:all\s+)?(?:the\s+)?"
                 rf"{SONG_N}|{PLAYLIST_N})|(?:anni|sab|antha|అన్ని|सब)\s+(?:{SONG_N}\s+)?(?:repeat|రిపీట్|रिपीट)"
                 r"\s*(?:chey|cheyyi|karo|చేయి|करो)?")
REPEAT_OFF = _rx(r"(?:(?:turn|switch)\s+off\s+|stop\s+|disable\s+|no\s+)(?:repeat|repeating|loop)|(?:repeat|loop|రిపీట్|"
                 r"रिपीट)\s+(?:off|aapu|band karo|band chey|ఆపు|बंद करो)")
QUEUE_ADD = [
    _rx(rf"(?:add|put)\s+(?P<q>.{{2,80}}?)\s+(?:to|in|on)\s+(?:the\s+|my\s+)?(?:queue|up next)"),
    _rx(rf"(?P<q>.{{2,80}}?)\s+(?:ni\s+|ko\s+)?(?:queue|క్యూ|क्यू)\s*(?:lo|mein|లో|में)\s*{ADD_V}"),
]
PLAY_NEXT = _rx(rf"(?:play|queue)\s+(?P<q>.{{2,80}}?)\s+(?:next|after this(?: song)?)")
MUSIC_VOL = re.compile(rf"(?:{SONG_N}|player)\s*(?:'s\s+|ki\s+|ka\s+|యొక్క\s+|की\s+|का\s+)?\s*{VOL_N}|"
                       rf"{VOL_N}\s+(?:of\s+)?(?:the\s+)?(?:{SONG_N}|player)", re.I)
_NOT_A_NAME = re.compile(rf"^(?:{THIS}|it|this|a|the|my|new|{MY})$", re.I)


def _name(m: re.Match) -> str | None:
    name = re.sub(r"\s+", " ", m.group("name")).strip(" '\"-")
    name = re.sub(rf"^(?:{MY}|the|a|an|new)\s+", "", name, flags=re.I).strip()
    if not name or _NOT_A_NAME.match(name) or len(name.split()) > 5 or re.search(FAV_N, name, re.I):
        return None
    return name


def music_intent(text: str, player_active: bool = False) -> Intent | None:
    t = text.strip()
    if not t or len(t) > 160:
        return None
    if MUSIC_PAUSE.match(t):
        return Intent("tool", "media_control", {"action": "pause"})
    if MUSIC_RESUME.match(t):
        return Intent("tool", "media_control", {"action": "resume"})
    if MUSIC_VOL.search(t) and len(t.split()) <= 10:
        it = _level_intent(t, "volume_set", "volume_change", 10)
        if it is not None:
            return Intent("tool", "music_volume", dict(it.args))
    if SHUFFLE_OFF.match(t):
        return Intent("tool", "music_mode", {"shuffle": False})
    if SHUFFLE_ON.match(t):
        return Intent("tool", "music_mode", {"shuffle": True})
    if REPEAT_OFF.match(t):
        return Intent("tool", "music_mode", {"repeat": "off"})
    if REPEAT_ALL.match(t):
        return Intent("tool", "music_mode", {"repeat": "all"})
    if REPEAT_ONE.match(t):
        return Intent("tool", "music_mode", {"repeat": "one"})
    for rx in FAV_REMOVE:
        if rx.match(t):
            return Intent("tool", "music_favourite", {"on": False})
    for rx in PL_ADD:
        if (m := rx.match(t)) and (name := _name(m)):
            return Intent("tool", "playlist_add", {"name": name})
    for rx in FAV_ADD + ([LIKE] if player_active else []):  # "I like this" means the song only while one plays
        if rx.match(t):
            return Intent("tool", "music_favourite", {"on": True})
    for rx in PL_CREATE:
        if (m := rx.match(t)) and (name := _name(m)):
            return Intent("tool", "playlist_create", {"name": name})
    for rx in DOWNLOAD:
        if m := rx.match(t):
            q = (m.groupdict().get("q") or "").strip(" ,'\"")
            if re.fullmatch(rf"(?:{THIS}|it|this)", q, re.I):
                q = ""
            return Intent("tool", "music_download", {"query": q})
    for rx in FAV_PLAY:
        if rx.match(t) and re.search(FAV_N, t, re.I):
            return Intent("tool", "media_play", {"favourites": True, "shuffle": True})
    for rx in PL_PLAY:
        if (m := rx.match(t)) and (name := _name(m)):
            return Intent("tool", "media_play", {"playlist": name})
    for rx in OFFLINE:
        if rx.match(t):
            return Intent("tool", "media_play", {"query": "", "shuffle": True})
    for rx in LANG_PLAY:
        if (m := rx.match(t)) and (lang := language_word(m.group("lang"))):
            return Intent("tool", "media_play", {"language": lang, "shuffle": True})
    for rx in QUEUE_ADD:
        if m := rx.match(t):
            return Intent("tool", "music_queue_add", {"query": m.group("q").strip()})
    if player_active and (m := PLAY_NEXT.match(t)) and not re.fullmatch(rf"(?:the\s+)?(?:{SONG_N}|one|track)", m.group("q"),
                                                                          re.I):
        return Intent("tool", "music_queue_add", {"query": m.group("q").strip(), "play_next": True})
    return None


__all__ = ["music_intent", "UP_V", "DOWN_V"]

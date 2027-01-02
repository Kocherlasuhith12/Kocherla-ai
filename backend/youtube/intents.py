"""Sentences about YouTube. ``where`` says whether YouTube is open (page.where()): short sentences such as "play the
second one" or "skip 30 seconds" mean YouTube only while it is the page in front of the user; with the word "video" it is
enough that it is open; with the word "YouTube" it may also be closed.

Telugu and Hindi sentences for searching and playing are also in actions/commands.py ("youtube lo ... pettu")."""
from __future__ import annotations

import re

_HEAD = r"(?:(?:hey\s+kocherla|ok(?:ay)?|please|now|so|and|then|can\s+you|could\s+you|would\s+you|will\s+you|i\s+want\s+to|i\s+wanna|let'?s|let\s+me)[\s,]+)*"
_END = r"(?:\s+(?:please|now|for\s+me|kocherla|sir))*[\s.!?।]*"
_YT = r"(?:you\s?tube|యూట్యూబ్|यूट्यूब|यू\s*ट्यूब)"
_ON_YT = rf"(?:\s+(?:on|in|inside|at|from|using|of)\s+(?:the\s+)?{_YT}(?:\s+(?:app|site|website|page|search(?:\s*(?:box|bar))?))?)"
_VID = r"(?:videos?|movie|film|clip|reel|short|song|one|result|thing)"
_NTH = {"first": 1, "1st": 1, "top": 1, "second": 2, "2nd": 2, "third": 3, "3rd": 3, "fourth": 4, "4th": 4, "fifth": 5, "5th": 5,
        "sixth": 6, "6th": 6, "seventh": 7, "7th": 7, "eighth": 8, "8th": 8, "ninth": 9, "9th": 9, "tenth": 10, "10th": 10, "last": -1}
_NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
_OPEN = r"(?:play|open|watch|start|click(?:\s+on)?|select|choose|pick|put\s+on|show(?:\s+me)?|go\s+(?:to|for))"


def _rx(pattern: str) -> re.Pattern:
    return re.compile(rf"{_HEAD}(?:{pattern}){_END}", re.I)


# -- with the word YouTube ----------------------------------------------------------------------------------------------------------
_BOX = r"(?:the\s+)?search\s*(?:box|bar|field)"
_SEARCH = [_rx(p) for p in (
    rf"(?:open\s+|go\s+to\s+)?{_YT}\s+(?:and\s+(?:then\s+)?)?search(?:\s+for)?\s+(?P<q>.+?)",
    rf"(?:open\s+|go\s+to\s+){_YT}\s+(?:and|then|and\s+then)\s+(?:find|look\s+for|look\s+up|type)\s+(?P<q>.+?)(?:\s+(?:in|into|on)\s+{_BOX})?",
    rf"(?:search|look|find|check)\s+(?:on\s+|in\s+|through\s+)?{_YT}\s+(?:for\s+)?(?P<q>.+?)",
    rf"(?:search|look|find|check)(?:\s+(?:for|up))?\s+(?P<q>.+?){_ON_YT}",
    rf"(?:type|write|enter|put)\s+(?P<q>.+?)\s+(?:in|into|on)\s+(?:(?:the\s+)?{_YT}(?:'s)?\s+search\s*(?:box|bar|field)|{_BOX}{_ON_YT})",
    rf"(?:show|get|give|teach|tell)(?:\s+me)?\s+(?P<q>.+?\s+videos?|how\s+to\s+.+?){_ON_YT}")]
_PLAY = [_rx(p) for p in (
    rf"(?:open\s+|go\s+to\s+){_YT}\s*(?:,|and|then|and\s+then)\s+(?:play|watch|put\s+on|start)\s+(?P<q>.+?)",
    rf"{_YT}\s+(?:play|watch)\s+(?P<q>.+?)",
    rf"(?:play|watch|put\s+on|start(?:\s+playing)?|listen\s+to|see)\s+(?P<q>.+?){_ON_YT}",
    rf"on\s+{_YT}\s*,?\s*(?:play|watch|put\s+on)\s+(?P<q>.+?)")]
# "play a funny cat video", "play the python tutorial video": videos are on YouTube, songs may also be the user's own
_PLAY_VIDEO = _rx(r"(?:play|watch|put\s+on)\s+(?:(?:a|an|the|some|any|me)\s+)*(?P<q>(?!(?:next|previous|last|first|second|third|this|that|same|a|an|the|video|current)\b)\S.*?\s+video(?:s|\s+songs?)?"
                  r"|videos?\s+(?:of|about|on|for|by|from)\s+.+?)")
_MY = r"(?:(?:my|the|your)\s+)?"
_SECTIONS = {"subscriptions": r"subscriptions?(?:\s+(?:feed|page|videos))?", "history": r"(?:watch(?:ed)?\s+)?history", "watch_later": r"watch\s*later(?:\s+(?:list|playlist|videos))?",
             "liked": r"(?:liked|favou?rite)\s+videos?", "playlists": r"playlists?", "library": r"(?:library|you\s+page)", "shorts": r"shorts",
             "gaming": r"gaming(?:\s+(?:page|videos))?", "home": r"home(?:\s*(?:page|screen|feed))?"}
_GO = r"(?:open|go(?:\s+back)?\s+to|go(?=\s+home)|show(?:\s+me)?|take\s+me\s+to|switch\s+to|play|watch|see)"
_GO_YT = [(k, _rx(rf"(?:{_GO}\s+)?(?:{_MY}{_YT}(?:'s)?\s+{w}|{_MY}{w}{_ON_YT})")) for k, w in _SECTIONS.items()]
_MY_CHANNEL = _rx(rf"{_GO}\s+my\s+(?:{_YT}\s+channel|channel{_ON_YT})")  # its link is on the page "You"
_START_YT = _rx(rf"(?:play|start|watch|run)\s+{_YT}")
_GO_HERE = [(k, _rx(rf"{_GO}\s+{_MY}{w}")) for k, w in _SECTIONS.items()]
_NO_NAME = r"(?!(?:you\s?tube|this|that|the|his|her|their|its|my|our|your|a|an|any|some)\b)"
_CHANNEL_YT = _rx(rf"{_GO}\s+(?:the\s+)?(?:{_YT}\s+channel\s+(?:of\s+|called\s+|named\s+)?(?P<a>.+?)|(?P<b>{_NO_NAME}.+?)(?:'s)?\s+{_YT}\s+channel|(?P<c>{_NO_NAME}.+?)(?:'s)?\s+channel{_ON_YT})")
# "search for X on youtube and play it / the third one"
_THEN = re.compile(r"(?P<a>.+?)\s*,?\s+(?:and(?:\s+then)?|then)\s+(?P<b>(?:play|open|watch|start|click|select|put\s+on)\b.+)", re.I)
_IT_THEN = _rx(r"(?:play|open|watch|start|put\s+on|click(?:\s+on)?|select)\s+(?:it|that|this|one|any(?:\s+one)?|the\s+(?:video|result))")

# -- YouTube is open: with the word video, or in front -----------------------------------------------------------------------
_CHANNEL = _rx(rf"{_GO}\s+(?:the\s+)?(?:channel\s+(?:of|called|named)\s+(?P<a>.+?)|(?P<b>{_NO_NAME}.+?)(?:'s)?\s+channel)")
_THIS_CHANNEL = _rx(rf"{_GO}\s+(?:this|that|the|his|her|their|its)(?:\s+(?:video|creator|youtuber)'?s)?\s+channel(?:\s+of\s+this\s+video)?")
_PICK = _rx(rf"(?:{_OPEN}\s+)?(?:the\s+)?(?P<n>{'|'.join(_NTH)})(?:\s+(?P<k>{_VID}))?(?:\s+(?:from|in|on|of)\s+(?:the\s+)?(?:list|page|top|results?|{_YT}))?")
_PICK_N = _rx(rf"(?:{_OPEN}\s+)?(?:the\s+)?(?:(?P<k>video|result|short)\s+)?number\s+(?P<n>\d{{1,2}}|{'|'.join(_NUM)})(?:\s+video)?|(?:{_OPEN}\s+)?(?:the\s+)?video\s+(?P<m>\d{{1,2}}|{'|'.join(_NUM)})")
_PICK_WORDS = _rx(rf"{_OPEN}\s+(?:the\s+)?(?:one|video|result)\s+(?:about|called|named|with|on|by|from|of|that\s+says|titled)\s+(?P<q>.+?)|click(?:\s+on)?\s+(?:the\s+)?(?P<c>.+?)(?:\s+video)?")
_TITLES = _rx(r"(?:what|which)\s+(?:videos?|results?)\s+(?:are|is)\s+(?:there|here|on\s+(?:the\s+|this\s+)?(?:page|screen|list|youtube))|what\s+(?:videos?|results?)\s+do\s+(?:you|we|i)\s+(?:see|have|get|find)|"
              r"(?:read|list|tell|say)(?:\s+(?:out|me))*\s+(?:the\s+|all\s+the\s+)?(?:video\s*)?(?:titles?|results?|videos?|video\s+names|list)(?:\s+(?:on|from|in)\s+(?:the\s+)?(?:page|youtube|screen))?|"
              r"what\s+(?:are\s+the\s+(?:results|videos|options)|did\s+(?:you|it|youtube)\s+find|does\s+youtube\s+show)|what(?:'s|\s+is)\s+on\s+youtube")
_NOW = _rx(r"(?:what|which)(?:'s|\s+is)?\s+(?:the\s+(?:name|title)\s+of\s+)?(?:this|the)\s+(?:youtube\s+)?video(?:\s+(?:is\s+(?:this|it)|called|about|name|title))?|(?:what|which)\s+video\s+(?:is\s+(?:this|it|playing|on)|am\s+i\s+watching)|"
           r"what(?:\s+am|'m)\s+i\s+watching|what(?:'s|\s+is)\s+playing\s+on\s+youtube|who\s+(?:made|uploaded)\s+(?:this|the)\s+video|(?:what|whose)\s+channel\s+is\s+(?:this|it)")
_NOW_HERE = _rx(r"what(?:'s|\s+is)\s+(?:this|playing(?:\s+now)?|on)|what\s+(?:song|movie|film)\s+is\s+(?:this|playing)|(?:which|what)\s+song\s+is\s+this")

_V = rf"(?:the\s+|this\s+|that\s+)?(?:{_YT}\s+)?(?:video|movie|film|clip|{_YT})"
_IT = rf"(?:\s+(?:it|this|{_V}))?"
_SECONDS = re.compile(r"(?P<n>\d+(?:\.\d+)?|a|an|one|two|three|four|five|six|ten|fifteen|twenty|thirty|forty|fifty|sixty|ninety|half\s+an?|couple\s+of)\s*[- ]?\s*(?P<u>hours?|hrs?|minutes?|mins?|seconds?|secs?|m|s|h)\b", re.I)
_TENS = {"a": 1, "an": 1, "one": 1, "two": 2, "couple of": 2, "three": 3, "four": 4, "five": 5, "six": 6, "ten": 10, "fifteen": 15, "twenty": 20,
         "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "ninety": 90, "half a": 0.5, "half an": 0.5}
_TIME = r"(?P<t>(?:(?:\d+(?:\.\d+)?|a|an|half\s+an?|couple\s+of|[a-z]+)\s*-?\s*(?:hours?|hrs?|minutes?|mins?|seconds?|secs?|m|s|h)\b(?:\s+and\s+|\s*,?\s*)?)+|\d{1,2}:\d{2}(?::\d{2})?)"

# (sentence with the word video: YouTube need only be open, action)
_NAMED = [(_rx(p), a) for p, a in (
    (rf"(?:pause|stop|hold)\s+{_V}|{_V}\s+(?:(?:pause|stop)(?:\s+(?:cheyyi|chey|karo))?|aapu|ruko|roko)|video\s+band\s+karo|वीडियो\s*(?:रोको|पॉज़\s*करो|बंद\s*करो)|వీడియో\s*(?:ఆపు|పాజ్\s*చేయి|ఆపేయి)", "pause"),
    (rf"(?:resume|continue|unpause|play)\s+{_V}(?:\s+again)?|{_V}\s+(?:resume|play|continue|chalao|pettu|play\s+(?:cheyyi|chey|karo))|वीडियो\s*(?:चलाओ|चालू\s*करो)|వీడియో\s*(?:ప్లే\s*చేయి|పెట్టు|కొనసాగించు)", "play"),
    (r"(?:(?:play|go\s+to|open|skip\s+to|show|watch)\s+)?(?:the\s+)?next\s+(?:video|short|movie|clip)|skip\s+(?:this|the)\s+(?:video|short)|(?:(?:play|show|open|watch)\s+)?(?:another|a\s+different|some\s+other)\s+(?:video|short)|change\s+(?:the\s+|this\s+)?video|next\s+video\s+(?:pettu|cheyyi|chalao|lagao)|agla\s+video(?:\s+(?:chalao|lagao))?|अगला\s*वीडियो(?:\s*(?:चलाओ|लगाओ))?|"
     r"(?:నెక్స్ట్|తర్వాతి|తర్వాత)\s*వీడియో(?:\s*(?:పెట్టు|ప్లే\s*చేయి))?", "next"),
    (r"(?:(?:play|go\s+(?:back\s+)?to|open|show|watch)\s+)?(?:the\s+)?(?:previous|last|earlier)\s+(?:video|short|movie|clip)|pichla\s+video(?:\s+(?:chalao|lagao))?|पिछला\s*वीडियो(?:\s*(?:चलाओ|लगाओ))?|ముందటి\s*వీడియో", "previous"),
    (rf"(?:restart|replay)\s+{_V}|(?:play|start)\s+{_V}\s+(?:from\s+(?:the\s+)?(?:beginning|start)|over(?:\s+again)?)|(?:start|play)\s+{_V}\s+again\s+from\s+the\s+(?:beginning|start)", "restart"),
    (rf"mute\s+{_V}|{_V}\s+mute(?:\s+(?:cheyyi|karo))?", "mute"), (rf"unmute\s+{_V}|{_V}\s+unmute(?:\s+(?:cheyyi|karo))?", "unmute"),
    (rf"(?:make|put|open|play|show)\s+{_V}\s+(?:in\s+|on\s+|to\s+|into\s+)?(?:full\s*screen|big(?:ger)?|large)|{_V}\s+full\s*screen(?:\s+(?:cheyyi|chey|karo))?|(?:full\s*screen|maximi[sz]e)\s+{_V}", "fullscreen"),
    (rf"(?:make\s+{_V}\s+small(?:er)?|minimi[sz]e\s+{_V}|(?:make|put|take)\s+{_V}\s+out\s+of\s+full\s*screen)", "exit_fullscreen"),
    (rf"(?:speed\s+up|fasten)\s+{_V}|(?:play|make)\s+{_V}\s+faster", "faster"), (rf"slow\s+(?:down\s+)?{_V}(?:\s+down)?|(?:play|make)\s+{_V}\s+slower", "slower"),
    (r"(?:skip|close|remove)\s+(?:the\s+|this\s+|that\s+)?(?:ads?|advert(?:isement)?s?|commercials?)|(?:ad|ads|advertisement)\s+skip\s+(?:cheyyi|chey|karo|kar\s+do)|(?:press|click)(?:\s+on)?\s+skip(?:\s+ads?)?|यह\s*ऐड\s*(?:स्किप|हटाओ)|యాడ్\s*స్కిప్\s*చేయి", "skip_ad"),
    (r"(?:show|find|see|load|get)(?:\s+me)?\s+(?:some\s+)?more\s+(?:videos?|shorts)|more\s+videos?", "more"))]
# (short sentence: only while YouTube is in front, action)
_BARE = [(_rx(p), a) for p, a in (
    (r"pause(?:\s+(?:it|this|that))?|stop\s+(?:it|this|playing)|hold\s+on", "pause"), (r"resume(?:\s+(?:it|this|playing|playback))?|continue(?:\s+playing)?|unpause|play(?:\s+it)?(?:\s+again)?", "play"),
    (r"(?:the\s+)?next(?:\s+one)?|play\s+(?:something\s+else|another(?:\s+(?:one|song))?)|change\s+(?:it|(?:the\s+|this\s+)?song)|play\s+(?:the\s+)?next(?:\s+one)?|next\s+song|play\s+(?:the\s+)?next\s+song|scroll\s+to\s+the\s+next\s+one", "next"),
    (r"previous(?:\s+(?:one|song))?|play\s+(?:the\s+)?previous(?:\s+(?:one|song))?|last\s+one\s+again", "previous"),
    (r"restart(?:\s+it)?|replay(?:\s+it)?|start\s+(?:over|again|from\s+the\s+(?:beginning|start))|(?:play|start)\s+(?:it\s+)?from\s+the\s+(?:beginning|start)|go\s+to\s+the\s+(?:beginning|start)", "restart"),
    (r"(?:go\s+|make\s+it\s+|put\s+it\s+(?:on|in)\s+|turn\s+on\s+)?full\s*screen(?:\s+(?:mode|cheyyi|chey|karo|kar\s+do))?|make\s+it\s+(?:big(?:ger)?|large)|फुल\s*स्क्रीन(?:\s*करो)?|ఫుల్\s*స్క్రీన్(?:\s*చేయి)?", "fullscreen"),
    (r"(?:exit|leave|close|get\s+out\s+of|come\s+out\s+of|turn\s+off|stop|quit)\s+(?:the\s+)?full\s*screen(?:\s+mode)?|(?:normal|small)\s+screen|make\s+it\s+small(?:er)?|minimi[sz]e\s+(?:the\s+)?(?:screen|player)", "exit_fullscreen"),
    (rf"(?:turn\s+on|switch\s+on|show|enable|put\s+on|start)\s+(?:the\s+)?(?:captions?|sub\s*titles?|cc)(?:\s+(?:on\s+|for\s+)?{_V})?|(?:captions?|sub\s*titles?|cc)(?:\s+on)?", "captions"),
    (rf"(?:turn\s+off|switch\s+off|hide|disable|remove|stop)\s+(?:the\s+)?(?:captions?|sub\s*titles?|cc)(?:\s+(?:on\s+|for\s+)?{_V})?|(?:captions?|sub\s*titles?|cc)\s+off|no\s+(?:captions?|sub\s*titles?)", "captions_off"),
    (r"(?:go\s+to\s+|turn\s+on\s+|turn\s+off\s+|exit\s+)?(?:theat(?:er|re)|cinema)(?:\s+mode)?|(?:make\s+it\s+)?wide(?:\s*screen)?", "theater"),
    (r"(?:play\s+(?:it\s+)?|go\s+|make\s+it\s+)?faster|speed\s+(?:it\s+)?up|increase\s+(?:the\s+)?(?:playback\s+)?speed", "faster"),
    (r"(?:play\s+(?:it\s+)?|go\s+|make\s+it\s+)?slower|slow\s+(?:it\s+)?down|(?:decrease|reduce|lower)\s+(?:the\s+)?(?:playback\s+)?speed", "slower"),
    (r"skip(?:\s+(?:it|this(?:\s+one)?))?", "skip"), (r"(?:show\s+(?:me\s+)?|see\s+)?more(?:\s+(?:results|of\s+(?:them|these)))?", "more"))]
_FORWARD = _rx(rf"(?:(?:skip|go|jump|move|fast)\s+(?:ahead|forwards?|on)|forward|fast\s+forward|skip){_IT}(?:\s+(?:by|for))?\s+{_TIME}(?:\s+(?:ahead|forwards?))?|(?:go|skip|move|jump)\s+{_TIME.replace('P<t>', 'P<t2>')}\s+(?:ahead|forwards?)|(?:(?:skip|go|jump|fast)\s+(?:ahead|forwards?)|forward|skip)\s+(?:by\s+)?(?P<s>\d{{1,3}})|(?P<plain>(?:fast\s+)?forward{_IT}|(?:skip|go|jump)\s+(?:ahead|forwards?)(?:\s+a\s+(?:bit|little))?)")
_BACK = _rx(rf"(?:(?:go|skip|jump|move)\s+(?:back(?:wards?)?)|rewind){_IT}(?:\s+(?:by|for))?\s+{_TIME}|(?:go|skip|move|jump)\s+{_TIME.replace('P<t>', 'P<t2>')}\s+back(?:wards?)?|(?:(?:go|skip|jump|move)\s+back|rewind)\s+(?:by\s+)?(?P<s>\d{{1,3}})|(?P<plain>rewind{_IT}|go\s+back\s+a\s+(?:bit|little)|repeat\s+that\s+(?:part|bit))")
_JUMP = _rx(rf"(?:go|jump|skip|move|seek|take\s+(?:it|me))\s+to\s+(?:the\s+)?{_TIME}(?:\s+mark)?|(?:play|start)\s+(?:it\s+|{_V}\s+)?(?:from|at)\s+(?:the\s+)?{_TIME.replace('P<t>', 'P<t2>')}(?:\s+mark)?")
_BACK_PAGE = _rx(r"(?:go\s+)?back(?:\s+(?:to\s+(?:the\s+)?(?:results?|list|videos|last\s+page|previous\s+page)|one\s+page|a\s+page))?|(?:go\s+to\s+the\s+)?previous\s+page")
_HERE_SEARCH = _rx(rf"(?:search(?:\s+for)?|look\s+(?:for|up))\s+(?P<q>.+?)(?:\s+(?:in|on)\s+{_BOX})?|find(?:\s+me)?\s+(?P<c>.+?\s+videos?)|(?:type|write|enter)\s+(?P<b>.+?)\s+(?:in|into|on)\s+{_BOX}(?:\s+and\s+search)?")
_HERE_PLAY = _rx(r"(?:play|watch|put\s+on)\s+(?:me\s+)?(?P<q>.+?)")
# these stay what they were, also while YouTube is in front
_ELSEWHERE = re.compile(r"\b(?:spotify|google|web|internet|online|github|wikipedia|my\s+(?:music|songs?|phone|mobile|files?|notes?|folders?|computer|pc|laptop|favou?rites?|liked|playlist)|liked\s+songs?|offline|downloaded|music\s+folder|"
                        r"swiggy|zomato|blinkit|instamart|zepto|amazon|flipkart|contacts?|e-?mails?|gmail|whatsapp|timer|alarm|weather|settings?|folders?|files?|documents?|"
                        r"my|word|meaning|dictionary|definition|calendar|reminders?|tasks?|expenses?|quiz|game|sounds?)\b", re.I)
_MUSIC_ONLY = re.compile(r"(?:some\s+|any\s+|the\s+|a\s+|my\s+)*(?:music|songs?|tracks?|playlist|something)", re.I)


def seconds_in(text: str) -> int:
    """"1 minute 30 seconds", "a minute", "2:30" -> seconds; 0 when no time is in it."""
    if m := re.search(r"\b(?:(\d{1,2}):)?(\d{1,2}):(\d{2})\b", text):
        h, mins, s = (int(x or 0) for x in m.groups())
        return h * 3600 + mins * 60 + s
    total = 0.0
    for m in _SECONDS.finditer(text):
        word = " ".join(m.group("n").lower().split())
        n = _TENS.get(word)
        u = m.group("u").lower()[0]
        total += (float(word) if n is None else n) * (3600 if u == "h" else 60 if u == "m" else 1)
    return int(total)


def _tool(name: str, /, **args):
    from ..voice.intents import Intent

    return Intent("tool", name, args)


def _query(q: str) -> str:
    q = q.strip(" ,.:;-\"'“”")
    return re.sub(r"^(?:for|about|me|a\s+video\s+(?:of|about|on|for|called)|videos?\s+(?:of|about|on|for|called)|the\s+video\s+(?:of|called))\s+", "", q, flags=re.I).strip()[:200]


def _play(q: str, text: str):
    from ..actions.commands import _default_song_query

    q = _query(q)
    if not q or _MUSIC_ONLY.fullmatch(q) or re.fullmatch(r"(?:(?:some|any|a|the|random|good|nice|new)\s+)*videos?", q, re.I):
        q = _default_song_query(text) if "video" not in q.lower() else "trending videos"
    return _tool("youtube_play", query=q)


def youtube_intent(text: str, where: str = ""):
    """An Intent for a sentence about YouTube, else None. ``where``: "front", "open" or "" (page.where())."""
    t = " ".join(text.replace("’", "'").split())
    if not t or len(t) > 260 or re.match(rf"{_HEAD}type\s+(?!.*\bsearch\s*(?:box|bar|field)\b)", t, re.I):
        return None
    from ..phone.intents import on_phone

    if on_phone(t):
        return None
    if re.search(_YT, t, re.I):
        if it := _named(t, bool(where)):
            return it
        here = re.sub(rf"{_ON_YT}(?={_END}$)", "", t, flags=re.I)  # "skip 30 seconds on youtube"
        return _open(t, True) or _open(here, True) or _bare(here) or (_tool("youtube_go", place="back") if here != t and _BACK_PAGE.fullmatch(here) else None)
    elif (m := _PLAY_VIDEO.fullmatch(t)) and not _ELSEWHERE.search(t) and not (where and (_PICK_WORDS.fullmatch(t) or _PICK_N.fullmatch(t))):
        return _play(m.group("q"), t)
    if not where:  # a film in another player, or YouTube behind another tab: the key for whatever plays
        a = next((a for rx, a in _NAMED if rx.fullmatch(t)), "")
        keys = {"pause": "pause", "next": "next", "previous": "previous", "play": "" if re.match(rf"{_HEAD}play\b", t, re.I) else "resume"}
        return _tool("media_control", action=keys[a]) if keys.get(a) else None
    return _open(t, where == "front") or (_front(t) if where == "front" else None)


def _searched(t: str) -> str:
    return next((q for rx in _SEARCH if (m := rx.fullmatch(t)) and (q := _query(m.group("q")))), "")


def _named(t: str, is_open: bool):
    if _START_YT.fullmatch(t) and not is_open:
        return _play("", t)
    if _MY_CHANNEL.fullmatch(t):
        return _tool("youtube_go", place="library")
    for place, rx in _GO_YT:
        if rx.fullmatch(t):
            return _tool("youtube_go", place=place)
    if (m := _CHANNEL_YT.fullmatch(t)) and not re.fullmatch(_YT, _query(m.group("a") or m.group("b") or m.group("c")), re.I):
        return _tool("youtube_channel", name=_query(m.group("a") or m.group("b") or m.group("c")))
    if (m := _THEN.fullmatch(t)) and (q := _searched(m.group("a"))):
        then = m.group("b")
        it = _open(then, True)
        if _IT_THEN.fullmatch(then) or it and it.tool == "youtube_pick" and it.args.get("number") == 1:
            return _tool("youtube_play", query=q)
        if it and it.tool == "youtube_pick":
            from ..voice.intents import Intent

            return Intent("multi", args={"steps": [{"tool": "youtube_open", "args": {"query": q}}, {"tool": it.tool, "args": it.args}]})
    if q := _searched(t):
        return _tool("youtube_open", query=q)
    for rx in _PLAY:
        if m := rx.fullmatch(t):
            if _PICK.fullmatch(m.group("q")) or _PICK_N.fullmatch(m.group("q")):
                return _open(f"play {m.group('q')}", True)  # "play the first video on youtube": of the page, or of its home page
            return _play(m.group("q"), t)
    return None


def _open(t: str, front: bool):
    """The word video (or channel) is in it, and YouTube is open."""
    for rx, action in _NAMED:
        if rx.fullmatch(t):
            return _tool("youtube_control", action=action)
    timed = re.search(rf"\b(?:video|{_YT})\b", t, re.I) or front
    if timed:
        for rx, action in ((_JUMP, "jump"), (_FORWARD, "forward"), (_BACK, "back")):
            if m := rx.fullmatch(t):
                g = m.groupdict()
                n = int(g.get("s") or 0) or seconds_in(g.get("t") or g.get("t2") or "")
                if n or g.get("plain"):
                    return _tool("youtube_control", action=action, amount=n or 10)
    if _THIS_CHANNEL.fullmatch(t):
        return _tool("youtube_channel", name="")
    if _TITLES.fullmatch(t):
        return _tool("youtube_titles")
    if _NOW.fullmatch(t):
        return _tool("youtube_now")
    video = re.search(rf"\b(?:videos?|shorts?|{_YT})\b", t, re.I)
    video = video or re.match(rf"{_HEAD}(?:play|watch)\s+(?:the\s+)?\w+\s+(?:one|result)\b", t, re.I)
    if (front or video) and (m := _PICK.fullmatch(t)) and (m.group("k") or re.match(rf"{_HEAD}{_OPEN}\b", t, re.I)):
        k = (m.group("k") or "").lower()
        return _tool("youtube_pick", number=_NTH[m.group("n").lower()], kind="short" if k in ("short", "reel") else "video" if k.startswith("video") else "")
    if (front or video) and (m := _PICK_N.fullmatch(t)):
        n = (m.group("n") or m.group("m")).lower()
        return _tool("youtube_pick", number=int(_NUM.get(n, n)), kind="short" if (m.group("k") or "").lower() == "short" else "")
    if (front or video) and (m := _PICK_WORDS.fullmatch(t)) and not _ELSEWHERE.search(t):
        return _tool("youtube_pick", words=_query(m.group("q") or m.group("c")))
    if (m := _CHANNEL.fullmatch(t)) and not re.search(r"\b(?:whatsapp|telegram|tv|news|slack|discord)\b", t, re.I):
        return _tool("youtube_channel", name=_query(m.group("a") or m.group("b")))
    return None


def _bare(t: str):
    for rx, action in _BARE:
        if rx.fullmatch(t):
            return _tool("youtube_control", action=action)
    return None


def _front(t: str):
    """YouTube is what the user is looking at."""
    if it := _bare(t):
        return it
    for place, rx in _GO_HERE:
        if rx.fullmatch(t) and not re.match(rf"{_HEAD}play\b.*\bplaylist", t, re.I):
            return _tool("youtube_go", place=place)
    if _BACK_PAGE.fullmatch(t):
        return _tool("youtube_go", place="back")
    if _NOW_HERE.fullmatch(t):
        return _tool("youtube_now")
    if _ELSEWHERE.search(t):
        return None
    if (m := _HERE_SEARCH.fullmatch(t)) and (q := _query(m.group("q") or m.group("b") or m.group("c"))):
        return _tool("youtube_open", query=q)
    if (m := _HERE_PLAY.fullmatch(t)) and (q := _query(m.group("q"))) and not _MUSIC_ONLY.fullmatch(q):
        return _tool("youtube_play", query=q)
    return None

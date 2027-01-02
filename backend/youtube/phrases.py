"""What KOCHERLA says after it did something on YouTube."""
from __future__ import annotations

YOUTUBE_TOOLS = {"youtube_open", "youtube_play", "youtube_pick", "youtube_control", "youtube_go", "youtube_channel", "youtube_titles", "youtube_now"}

P: dict[str, dict[str, str]] = {
    "playing": {"en": "Playing “{title}” on YouTube.", "te": "యూట్యూబ్‌లో “{title}” ప్లే అవుతోంది.", "hi": "यूट्यूब पर “{title}” चल रहा है।"},
    "opened": {"en": "Opened “{title}” on YouTube. It should start playing.", "te": "యూట్యూబ్‌లో “{title}” తెరిచాను. ప్లే మొదలవ్వాలి.",
               "hi": "यूट्यूब पर “{title}” खोल दिया। चलना शुरू होना चाहिए।"},
    "not_opened": {"en": "I clicked “{title}”, but YouTube didn't open it.", "te": "“{title}” నొక్కాను, కానీ యూట్యూబ్ తెరవలేదు.",
                   "hi": "“{title}” पर क्लिक किया, लेकिन यूट्यूब ने उसे नहीं खोला।"},
    "results": {"en": "I searched YouTube for {query}. The first one is “{title}”.", "te": "యూట్యూబ్‌లో {query} వెతికాను. మొదటిది “{title}”.",
                "hi": "यूट्यूब पर {query} खोजा। पहला है “{title}”।"},
    "nothing": {"en": "I searched YouTube for {query}, but it shows no videos.", "te": "యూట్యూబ్‌లో {query} వెతికాను, కానీ వీడియోలు కనిపించడం లేదు.",
                "hi": "यूट्यूब पर {query} खोजा, लेकिन कोई वीडियो नहीं दिख रहा।"},
    "play": {"en": "Playing.", "te": "ప్లే అవుతోంది.", "hi": "चल रहा है।"}, "pause": {"en": "Paused the video.", "te": "వీడియో ఆపాను.", "hi": "वीडियो रोक दिया।"},
    "play_already": {"en": "It's playing already.", "te": "ఇప్పటికే ప్లే అవుతోంది.", "hi": "यह पहले से चल रहा है।"},
    "pause_already": {"en": "The video is paused already.", "te": "వీడియో ఇప్పటికే ఆగి ఉంది.", "hi": "वीडियो पहले से रुका है।"},
    "at": {"en": "Now at {at}.", "te": "ఇప్పుడు {at} దగ్గర ఉంది.", "hi": "अब {at} पर है।"}, "restart": {"en": "From the beginning.", "te": "మొదటి నుంచి.", "hi": "शुरू से।"},
    "next": {"en": "Next: “{title}”.", "te": "తర్వాతిది: “{title}”.", "hi": "अगला: “{title}”।"}, "next_bare": {"en": "Next one.", "te": "తర్వాతిది.", "hi": "अगला।"},
    "previous": {"en": "Back to “{title}”.", "te": "మళ్ళీ “{title}”.", "hi": "वापस “{title}”।"}, "previous_bare": {"en": "The one before.", "te": "ముందటిది.", "hi": "पिछला।"},
    "mute": {"en": "Muted the video.", "te": "వీడియో సౌండ్ ఆపాను.", "hi": "वीडियो म्यूट कर दिया।"}, "unmute": {"en": "The video has sound again.", "te": "వీడియో సౌండ్ మళ్ళీ వచ్చింది.", "hi": "वीडियो की आवाज़ वापस आ गई।"},
    "fullscreen": {"en": "Full screen.", "te": "ఫుల్ స్క్రీన్.", "hi": "फुल स्क्रीन।"}, "exit_fullscreen": {"en": "Out of full screen.", "te": "ఫుల్ స్క్రీన్ నుంచి బయటకు వచ్చాను.", "hi": "फुल स्क्रीन से बाहर।"},
    "captions": {"en": "Captions are on.", "te": "క్యాప్షన్లు ఆన్ చేశాను.", "hi": "कैप्शन चालू हैं।"}, "captions_off": {"en": "Captions are off.", "te": "క్యాప్షన్లు ఆఫ్ చేశాను.", "hi": "कैप्शन बंद हैं।"},
    "theater": {"en": "Changed the size of the player.", "te": "ప్లేయర్ సైజ్ మార్చాను.", "hi": "प्लेयर का आकार बदल दिया।"}, "skip_ad": {"en": "Skipped the ad.", "te": "యాడ్ స్కిప్ చేశాను.", "hi": "ऐड स्किप कर दिया।"},
    "faster": {"en": "A bit faster.", "te": "కొంచెం వేగంగా.", "hi": "थोड़ा तेज़।"}, "slower": {"en": "A bit slower.", "te": "కొంచెం నెమ్మదిగా.", "hi": "थोड़ा धीरे।"},
    "more": {"en": "Here are more.", "te": "ఇంకొన్ని ఇవి.", "hi": "ये और हैं।"}, "no_change": {"en": "I pressed it, but YouTube didn't change.", "te": "నొక్కాను, కానీ యూట్యూబ్ మారలేదు.", "hi": "दबाया, लेकिन यूट्यूब में बदलाव नहीं हुआ।"},
    "back": {"en": "Back to the page before.", "te": "ముందటి పేజీకి వచ్చాను.", "hi": "पिछले पेज पर।"}, "no_back": {"en": "There is no page before this one.", "te": "దీనికి ముందు పేజీ లేదు.", "hi": "इससे पहले कोई पेज नहीं है।"},
    "place": {"en": "Opened {place} on YouTube.", "te": "యూట్యూబ్‌లో {place} తెరిచాను.", "hi": "यूट्यूब पर {place} खोल दिया।"},
    "place_failed": {"en": "YouTube didn't open that page.", "te": "యూట్యూబ్ ఆ పేజీ తెరవలేదు.", "hi": "यूट्यूब ने वह पेज नहीं खोला।"},
    "channel": {"en": "Opened the channel {name}.", "te": "{name} ఛానెల్ తెరిచాను.", "hi": "{name} चैनल खोल दिया।"},
    "titles": {"en": "On the page: {items}", "te": "పేజీలో ఉన్నవి: {items}", "hi": "पेज पर ये हैं: {items}"},
    "now": {"en": "This is “{title}”.", "te": "ఇది “{title}”.", "hi": "यह “{title}” है।"}, "now_by": {"en": "This is “{title}” from {channel}.", "te": "ఇది {channel} నుంచి “{title}”.", "hi": "यह {channel} का “{title}” है।"},
}
PLACES = {"home": ("the home page", "హోమ్ పేజీ", "होम पेज"), "subscriptions": ("your subscriptions", "మీ సబ్‌స్క్రిప్షన్లు", "आपके सब्सक्रिप्शन"), "history": ("your history", "మీ హిస్టరీ", "आपकी हिस्ट्री"),
          "watch_later": ("your Watch later list", "మీ వాచ్ లేటర్ లిస్ట్", "आपकी वॉच लेटर सूची"), "liked": ("your liked videos", "మీకు నచ్చిన వీడియోలు", "आपके पसंद किए वीडियो"),
          "playlists": ("your playlists", "మీ ప్లేలిస్ట్‌లు", "आपकी प्लेलिस्ट"), "library": ("your library", "మీ లైబ్రరీ", "आपकी लाइब्रेरी"), "shorts": ("Shorts", "షార్ట్స్", "शॉर्ट्स"), "gaming": ("gaming", "గేమింగ్", "गेमिंग")}


def _say(key: str, lang: str, **kw) -> str:
    return P[key].get(lang, P[key]["en"]).format(**kw)


def short_title(title: str, most: int = 70) -> str:
    """A title as one would say it: without hashtags and emoji, cut at a word."""
    import re

    t = re.sub(r"#\w+", "", title)
    t = " ".join("".join(c for c in t if c.isalnum() or c.isspace() or c in "-–'’&,.:!?()|/+%\u200c\u200d" or "\u0900" <= c <= "\u0c7f").split()).strip(" -–|,:")
    return t if len(t) <= most else t[:most].rsplit(" ", 1)[0].rstrip(" -–|,:(") or title[:most]


def _time(seconds: int, lang: str) -> str:
    m, s = divmod(int(seconds), 60)
    h, m = divmod(m, 60)
    unit = {"te": ("గంట", "నిమిషాలు", "సెకన్లు"), "hi": ("घंटा", "मिनट", "सेकंड")}.get(lang)
    parts = [(h, 0), (m, 1), (s, 2)]
    if unit:
        return " ".join(f"{n} {unit[i]}" for n, i in parts if n) or f"0 {unit[2]}"
    return " ".join(f"{n} {('hour', 'minute', 'second')[i]}{'' if n == 1 else 's'}" for n, i in parts if n) or "the beginning"


def youtube_phrase(tool: str, res: dict, lang: str) -> str | None:
    """None: an error, or an answer that actions/phrases.py has already."""
    r = res.get("result")
    if res.get("status") not in ("ok", "unverified") or not isinstance(r, dict):
        return None
    good = res["status"] == "ok" and r.get("verified", True)
    title = short_title(str(r.get("title") or ""))
    if tool in ("youtube_play", "youtube_pick") or tool == "youtube_control" and "opened" in r:
        if "opened" not in r:
            return None
        return _say("playing" if good else "opened" if r["opened"] else "not_opened", lang, title=title)
    if tool == "youtube_open":
        return (_say("results", lang, query=r["query"], title=title) if title else _say("nothing", lang, query=r["query"])) if r.get("mode") == "page" else None
    if tool == "youtube_go":
        if r["place"] == "back":
            return _say("back" if good else "no_back", lang)
        return _say("place", lang, place=PLACES[r["place"]][{"te": 1, "hi": 2}.get(lang, 0)]) if good else _say("place_failed", lang)
    if tool == "youtube_channel":
        return _say("channel", lang, name=r["channel"]) if good else _say("place_failed", lang)
    if tool == "youtube_titles":
        return _say("titles", lang, items=" ".join(f"{i}. {short_title(v['title'], 60).rstrip('.')}." for i, v in enumerate(r["videos"], 1)))
    if tool == "youtube_now":
        return _say("now_by" if r.get("channel") else "now", lang, title=title, channel=r.get("channel", ""))
    if tool == "youtube_control":
        a = r["action"]
        if not good and not r.get("sent"):
            return _say("no_change", lang)
        if r.get("already") and f"{a}_already" in P:
            return _say(f"{a}_already", lang)
        if a in ("forward", "back", "jump"):
            return _say("at", lang, at=_time(r.get("at", 0), lang))
        if a in ("next", "previous"):
            return _say(a, lang, title=title) if title else _say(f"{a}_bare", lang)
        return _say(a, lang)
    return None

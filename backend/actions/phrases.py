"""Localised spoken results for actions (not LLM output).

Rules: a reply never claims success unless the action engine reports it as verified; an
unverified result is worded as what was attempted. Telugu replies avoid digits and Latin
letters where possible, because the Telugu voice (SYSPIN VITS) cannot read them.
"""
from __future__ import annotations

import datetime as dt
import re

from ..tools.weather import te_number
from ..voice.templates import say
from ..youtube.phrases import YOUTUBE_TOOLS, youtube_phrase

APP_NAMES = {
    "notepad": ("Notepad", "నోట్‌ప్యాడ్", "नोटपैड"), "calculator": ("Calculator", "కాలిక్యులేటర్", "कैलकुलेटर"),
    "paint": ("Paint", "పెయింట్", "पेंट"), "explorer": ("File Explorer", "ఫైల్ ఎక్స్‌ప్లోరర్", "फ़ाइल एक्सप्लोरर"),
    "settings": ("Settings", "సెట్టింగ్స్", "सेटिंग्स"), "task_manager": ("Task Manager", "టాస్క్ మేనేజర్", "टास्क मैनेजर"),
    "vscode": ("VS Code", "వీఎస్ కోడ్", "वीएस कोड"), "chrome": ("Chrome", "క్రోమ్", "क्रोम"),
    "edge": ("Edge", "ఎడ్జ్", "एज"), "spotify": ("Spotify", "స్పాటిఫై", "स्पॉटिफ़ाई"),
    "camera": ("Camera", "కెమెరా", "कैमरा"),
}
_LANG_I = {"en": 0, "te": 1, "hi": 2}
LANG_NAMES = {"te": ("Telugu", "తెలుగు", "तेलुगु"), "hi": ("Hindi", "హిందీ", "हिंदी"),
              "en": ("English", "ఇంగ్లీష్", "अंग्रेज़ी"), "ta": ("Tamil", "తమిళ్", "तमिल")}
HI_DAYS = ["सोमवार", "मंगलवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार"]
TE_DAYS = ["సోమవారం", "మంగళవారం", "బుధవారం", "గురువారం", "శుక్రవారం", "శనివారం", "ఆదివారం"]
TE_MONTHS = ["జనవరి", "ఫిబ్రవరి", "మార్చి", "ఏప్రిల్", "మే", "జూన్", "జూలై", "ఆగస్టు", "సెప్టెంబర్", "అక్టోబర్",
             "నవంబర్", "డిసెంబర్"]


def app_name(app: str, lang: str) -> str:
    names = APP_NAMES.get(app)
    return names[_LANG_I.get(lang, 0)] if names else app


def te_clock(t: dt.datetime | dt.time) -> str:
    """6:30 -> 'ఉదయం ఆరు గంటల ముప్పై నిమిషాలు' (spoken Telugu clock time)."""
    h, m = t.hour, t.minute
    part = "తెల్లవారుజాము" if h < 5 else "ఉదయం" if h < 12 else "మధ్యాహ్నం" if h < 16 else "సాయంత్రం" if h < 19 \
        else "రాత్రి"
    h12 = h % 12 or 12
    return f"{part} {te_number(h12)} గంటల" + (f" {te_number(m)} నిమిషాలు" if m else "కి")


def te_at(t: dt.datetime | dt.time) -> str:
    """"ఉదయం ఆరు గంటలకి" / "... ముప్పై నిమిషాలకి": te_clock with the "at" ending on either form."""
    return re.sub(r"నిమిషాలు$", "నిమిషాలకి", te_clock(t))


def ago(at: float, lang: str) -> str:
    """"today at 9:40 AM", "yesterday at 9:40 AM", "Monday at 9:40 AM": when something saved is from."""
    from ..sounds.phrases import clock

    t = dt.datetime.fromtimestamp(at)
    days, i = (dt.date.today() - t.date()).days, {"te": 1, "hi": 2}.get(lang, 0)
    day = ("today", "ఈ రోజు", "आज")[i] if days == 0 else ("yesterday", "నిన్న", "बीते कल")[i] if days == 1 else (t.strftime("%A"), TE_DAYS[t.weekday()], HI_DAYS[t.weekday()])[i]
    return f"{day} at {clock(at, lang)}" if i == 0 else f"{day} {clock(at, lang)}"


def te_date(d: dt.date) -> str:
    return f"{TE_DAYS[d.weekday()]}, {TE_MONTHS[d.month - 1]} {te_number(d.day)}"


def duration(minutes: float, lang: str) -> str:
    secs = round(minutes * 60)
    if secs < 60:
        return {"en": f"{secs} seconds", "te": f"{te_number(secs)} సెకన్ల", "hi": f"{secs} सेकंड"}.get(lang, f"{secs} s")
    if secs % 3600 == 0:
        h = secs // 3600
        return {"en": f"{h} hour" + ("s" if h > 1 else ""), "te": f"{te_number(h)} గంటల", "hi": f"{h} घंटे"}[lang] \
            if lang in ("en", "te", "hi") else f"{h} h"
    if secs % 60 and secs < 600:  # "1 minute 30 seconds", not "2 minutes"
        m, s = divmod(secs, 60)
        return {"en": f"{m} minute{'s' if m > 1 else ''} {s} second{'s' if s > 1 else ''}",
                "te": f"{te_number(m)} నిమిషాల {te_number(s)} సెకన్ల", "hi": f"{m} मिनट {s} सेकंड"}.get(lang, f"{m} min {s} s")
    m = round(secs / 60)
    return {"en": f"{m} minute" + ("s" if m != 1 else ""), "te": f"{te_number(m)} నిమిషాల",
            "hi": f"{m} मिनट"}.get(lang, f"{m} min")


P: dict[str, dict[str, str]] = {
    "unverified": {"en": "I tried, but I couldn't confirm that it worked ({note}).",
                   "te": "ప్రయత్నించాను, కానీ అది పని చేసిందో లేదో నిర్ధారించలేకపోయాను.",
                   "hi": "मैंने कोशिश की, लेकिन पक्का नहीं कर पाया कि यह हुआ या नहीं।"},
    "media_key": {"en": "I sent the {key} command to your media player.",
                  "te": "మీడియా ప్లేయర్‌కి {key} కమాండ్ పంపాను.",
                  "hi": "मीडिया प्लेयर को {key} का कमांड भेज दिया।"},
    "playing": {"en": "Playing {track}.", "te": "పాట ప్లే చేస్తున్నాను: {track}.", "hi": "गाना चल रहा है: {track}।"},
    "playing_more": {"en": "Playing {track}, and {more} more.", "te": "పాటలు ప్లే చేస్తున్నాను: {track}.",
                     "hi": "गाने चल रहे हैं: {track}।"},
    "paused": {"en": "Paused.", "te": "పాజ్ చేశాను.", "hi": "रोक दिया।"},
    "resumed": {"en": "Resuming.", "te": "మళ్ళీ ప్లే చేస్తున్నాను.", "hi": "फिर से चला दिया।"},
    "next": {"en": "Next: {track}.", "te": "తర్వాతి పాట: {track}.", "hi": "अगला गाना: {track}।"},
    "previous": {"en": "Previous: {track}.", "te": "ముందటి పాట: {track}.", "hi": "पिछला गाना: {track}।"},
    "queue_end": {"en": "That was the last song.", "te": "అదే చివరి పాట.", "hi": "वह आख़िरी गाना था।"},
    # Music Hub
    "playing_lang": {"en": "Playing {language} songs, starting with {track}.",
                     "te": "{language} పాటలు ప్లే చేస్తున్నాను.", "hi": "{language} गाने चल रहे हैं।"},
    "playing_favs": {"en": "Playing your favourite songs, starting with {track}.", "te": "నీకు ఇష్టమైన పాటలు ప్లే చేస్తున్నాను.",
                     "hi": "आपके पसंदीदा गाने चल रहे हैं।"},
    "playing_playlist": {"en": "Playing the {playlist} playlist.", "te": "{playlist} ప్లేలిస్ట్ ప్లే చేస్తున్నాను.",
                         "hi": "{playlist} प्लेलिस्ट चल रही है।"},
    "playing_stream": {"en": "{track} wasn't in your music, so I'm playing it from the Internet Archive. Its licence is "
                             "{license}.", "te": "ఆ పాట నీ మ్యూజిక్‌లో లేదు. ఇంటర్నెట్ ఆర్కైవ్ నుంచి ప్లే చేస్తున్నాను.",
                       "hi": "वह गाना आपकी म्यूज़िक में नहीं था, इसलिए इंटरनेट आर्काइव से चला रहा हूँ।"},
    "playing_downloaded": {"en": "I downloaded {track} from the Internet Archive ({license}), saved it in your music and "
                                 "started it.", "te": "ఆ పాట ఇంటర్నెట్ ఆర్కైవ్ నుంచి డౌన్‌లోడ్ చేసి, నీ మ్యూజిక్‌లో సేవ్ చేసి, ప్లే చేస్తున్నాను.",
                           "hi": "वह गाना इंटरनेट आर्काइव से डाउनलोड करके आपकी म्यूज़िक में सेव किया और चला दिया।"},
    "music_volume": {"en": "Music volume is {level} percent.", "te": "పాట వాల్యూమ్ {level} శాతం.",
                     "hi": "गाने की आवाज़ {level} प्रतिशत है।"},
    "shuffle_on": {"en": "Shuffle is on.", "te": "షఫుల్ ఆన్ చేశాను.", "hi": "शफ़ल चालू कर दिया।"},
    "shuffle_off": {"en": "Shuffle is off.", "te": "షఫుల్ ఆపేశాను.", "hi": "शफ़ल बंद कर दिया।"},
    "repeat_one": {"en": "I'll repeat this song.", "te": "ఈ పాటను మళ్ళీ మళ్ళీ ప్లే చేస్తాను.", "hi": "यही गाना दोहराता रहूँगा।"},
    "repeat_all": {"en": "I'll repeat the whole queue.", "te": "అన్ని పాటలు మళ్ళీ మళ్ళీ ప్లే చేస్తాను.",
                   "hi": "सारे गाने दोहराता रहूँगा।"},
    "repeat_off": {"en": "Repeat is off.", "te": "రిపీట్ ఆపేశాను.", "hi": "रिपीट बंद कर दिया।"},
    "fav_added": {"en": "Added {track} to your favourites.", "te": "ఈ పాటను నీ ఫేవరెట్స్‌లో పెట్టాను.",
                  "hi": "यह गाना आपके पसंदीदा में जोड़ दिया।"},
    "fav_removed": {"en": "Removed {track} from your favourites.", "te": "ఈ పాటను ఫేవరెట్స్ నుంచి తీసేశాను.",
                    "hi": "यह गाना पसंदीदा से हटा दिया।"},
    "playlist_created": {"en": "Created the {playlist} playlist. Say: add this song to the {playlist} playlist.",
                         "te": "{playlist} ప్లేలిస్ట్ తయారు చేశాను.", "hi": "{playlist} प्लेलिस्ट बना दी।"},
    "playlist_exists": {"en": "You already have a playlist called {playlist}.", "te": "{playlist} ప్లేలిస్ట్ ఇప్పటికే ఉంది.",
                        "hi": "{playlist} प्लेलिस्ट पहले से है।"},
    "playlist_added": {"en": "Added {track} to the {playlist} playlist.", "te": "ఈ పాటను {playlist} ప్లేలిస్ట్‌లో పెట్టాను.",
                       "hi": "यह गाना {playlist} प्लेलिस्ट में जोड़ दिया।"},
    "queued": {"en": "Added {track} to the queue.", "te": "ఆ పాటను క్యూలో పెట్టాను.", "hi": "वह गाना क्यू में जोड़ दिया।"},
    "already_offline": {"en": "{track} is already saved on this computer.", "te": "ఈ పాట ఇప్పటికే ఈ కంప్యూటర్‌లో ఉంది.",
                        "hi": "यह गाना पहले से इस कंप्यूटर पर है।"},
    "downloaded": {"en": "Downloaded {track} and added it to your music. Its licence is {license}.",
                   "te": "ఆ పాట డౌన్‌లోడ్ చేసి నీ మ్యూజిక్‌లో పెట్టాను.", "hi": "गाना डाउनलोड करके आपकी म्यूज़िक में जोड़ दिया।"},
    "music_seek": {"en": "Moved to {pos}.", "te": "అక్కడికి జరిపాను.", "hi": "वहाँ पहुँचा दिया।"},
    "stopped": {"en": "Stopped the music.", "te": "పాట ఆపేశాను.", "hi": "गाना बंद कर दिया।"},
    "volume": {"en": "Volume is {level} percent.", "te": "వాల్యూమ్ {level} శాతం.", "hi": "वॉल्यूम {level} प्रतिशत है।"},
    "muted": {"en": "Muted.", "te": "మ్యూట్ చేశాను.", "hi": "म्यूट कर दिया।"},
    "unmuted": {"en": "Unmuted.", "te": "మ్యూట్ తీసేశాను.", "hi": "म्यूट हटा दिया।"},
    "closed": {"en": "Closed {app}.", "te": "{app} మూసేశాను.", "hi": "{app} बंद कर दिया।"},
    "yt_closed": {"en": "Closed YouTube.", "te": "యూట్యూబ్ మూసేశాను.", "hi": "यूट्यूब बंद कर दिया।"},
    "yt_close_unconfirmed": {"en": "I tried to close the YouTube tab, but I couldn't confirm it closed.",
                             "te": "యూట్యూబ్ ట్యాబ్ మూసేయడానికి ప్రయత్నించాను, కానీ మూసిందో లేదో తెలియలేదు.",
                             "hi": "मैंने यूट्यूब टैब बंद करने की कोशिश की, पर पक्का नहीं हो पाया कि बंद हुआ।"},
    "close_pending": {"en": "I asked {app} to close, but it is still open. It may be asking to save your work.",
                      "te": "{app} మూసేయమని చెప్పాను, కానీ ఇంకా తెరిచే ఉంది. సేవ్ చేయమని అడుగుతుందేమో చూడు.",
                      "hi": "{app} को बंद करने को कहा, लेकिन वह अभी भी खुला है। शायद सेव करने के लिए पूछ रहा है।"},
    "youtube": {"en": "Opened YouTube results for {query} in your browser.",
                "te": "యూట్యూబ్‌లో వెతికి బ్రౌజర్‌లో తెరిచాను: {query}.",
                "hi": "ब्राउज़र में यूट्यूब पर {query} खोल दिया।"},
    "youtube_home": {"en": "Opened YouTube in your browser.", "te": "బ్రౌజర్‌లో యూట్యూబ్ తెరిచాను.",
                     "hi": "ब्राउज़र में यूट्यूब खोल दिया।"},
    "spotify": {"en": "Opened Spotify search for {query}. Choose a result to play it.",
                "te": "స్పాటిఫైలో వెతికాను: {query}. ప్లే చేయడానికి ఒక పాట ఎంచుకో.",
                "hi": "स्पॉटिफ़ाई में {query} खोज दिया। चलाने के लिए कोई गाना चुनिए।"},
    "spotify_home": {"en": "Opened Spotify.", "te": "స్పాటిఫై తెరిచాను.", "hi": "स्पॉटिफ़ाई खोल दिया।"},
    "sp_track": {"en": "Playing {title} by {artist} on Spotify.", "te": "స్పాటిఫైలో {title} ప్లే చేస్తున్నాను.",
                 "hi": "स्पॉटिफ़ाई पर {title} चला रहा हूँ।"},
    "sp_list": {"en": "Playing {title} on Spotify.", "te": "స్పాటిఫైలో {title} ప్లే చేస్తున్నాను.",
                "hi": "स्पॉटिफ़ाई पर {title} चला रहा हूँ।"},
    "sp_liked": {"en": "Playing your Liked Songs on Spotify, shuffled.",
                 "te": "స్పాటిఫైలో నీ లైక్డ్ సాంగ్స్ షఫుల్‌లో ప్లే చేస్తున్నాను.",
                 "hi": "स्पॉटिफ़ाई पर आपके लाइक्ड सॉन्ग्स शफ़ल में चला रहा हूँ।"},
    "sp_resumed": {"en": "Resumed Spotify.", "te": "స్పాటిఫై మళ్ళీ మొదలుపెట్టాను.", "hi": "स्पॉटिफ़ाई फिर से चला दिया।"},
    "sp_unconfirmed": {"en": "I asked Spotify to play {title}, but Spotify did not confirm that it is playing.",
                       "te": "స్పాటిఫైకి {title} ప్లే చేయమని చెప్పాను, కానీ ప్లే అవుతున్నట్టు స్పాటిఫై చెప్పలేదు.",
                       "hi": "स्पॉटिफ़ाई से {title} चलाने को कहा, पर स्पॉटिफ़ाई ने पुष्टि नहीं की कि वह चल रहा है।"},
    "sp_search_fallback": {"en": "Spotify could not be reached, so I opened the search for {query} instead.",
                           "te": "స్పాటిఫై అందుబాటులో లేదు, అందుకే {query} కోసం సెర్చ్ తెరిచాను.",
                           "hi": "स्पॉटिफ़ाई से जुड़ नहीं पाया, इसलिए {query} की खोज खोल दी।"},
    "sp_now": {"en": "On Spotify: {title} by {artist}.", "te": "స్పాటిఫైలో ఇప్పుడు: {title}.",
               "hi": "स्पॉटिफ़ाई पर अभी: {title}।"},
    "sp_now_paused": {"en": "Spotify is paused on {title} by {artist}.", "te": "స్పాటిఫై {title} దగ్గర ఆగి ఉంది.",
                      "hi": "स्पॉटिफ़ाई {title} पर रुका हुआ है।"},
    "sp_nothing": {"en": "Nothing is playing on Spotify.", "te": "స్పాటిఫైలో ఏమీ ప్లే అవ్వడం లేదు.",
                   "hi": "स्पॉटिफ़ाई पर अभी कुछ नहीं चल रहा।"},
    "sp_shuffle_on": {"en": "Shuffle is on in Spotify.", "te": "స్పాటిఫైలో షఫుల్ ఆన్ చేశాను.",
                      "hi": "स्पॉटिफ़ाई में शफ़ल चालू कर दिया।"},
    "sp_shuffle_off": {"en": "Shuffle is off in Spotify.", "te": "స్పాటిఫైలో షఫుల్ ఆఫ్ చేశాను.",
                       "hi": "स्पॉटिफ़ाई में शफ़ल बंद कर दिया।"},
    "sp_liked_saved": {"en": "Added {title} to your Liked Songs.", "te": "{title} ని నీ లైక్డ్ సాంగ్స్‌లో చేర్చాను.",
                       "hi": "{title} को आपके लाइक्ड सॉन्ग्स में जोड़ दिया।"},
    "gmail": {"en": "Opened Gmail in {browser}.", "te": "{browser}\u200cలో జీమెయిల్ తెరిచాను.",
              "hi": "{browser} में जीमेल खोल दिया।"},
    "gmail_unseen": {"en": "I asked {browser} to open Gmail, but I couldn't see the page yet. Check your browser.",
                     "te": "{browser}\u200cలో జీమెయిల్ తెరవమని చెప్పాను, కానీ పేజీ ఇంకా కనిపించలేదు. బ్రౌజర్ చూడు.",
                     "hi": "{browser} में जीमेल खोलने को कहा, लेकिन पेज अभी दिखा नहीं। ब्राउज़र देखिए।"},
    "wa_sent": {"en": "Sent to {name} on WhatsApp.", "te": "{name}కి వాట్సాప్‌లో పంపాను.",
                "hi": "{name} को व्हाट्सएप पर भेज दिया।"},
    "wa_unsent": {"en": "I pressed Send, but the message is still in WhatsApp's typing box. Please check WhatsApp.",
                  "te": "సెండ్ నొక్కాను, కానీ మెసేజ్ ఇంకా వాట్సాప్‌లోనే ఉంది. ఒకసారి వాట్సాప్ చూడు.",
                  "hi": "सेंड दबाया, लेकिन मैसेज अभी भी व्हाट्सएप में लिखा हुआ है। एक बार व्हाट्सएप देखिए।"},
    "contact_added": {"en": "Saved {name}'s number.", "te": "{name} నంబర్ సేవ్ చేశాను.",
                      "hi": "{name} का नंबर सेव कर दिया।"},
    "contact_updated": {"en": "Updated {name}'s number.", "te": "{name} నంబర్ మార్చాను.",
                        "hi": "{name} का नंबर बदल दिया।"},
    "timer": {"en": "Timer set for {dur}.", "te": "{dur} టైమర్ పెట్టాను.", "hi": "{dur} का टाइमर लगा दिया।"},
    "alarm": {"en": "Alarm set for {time}.", "te": "{time} అలారం పెట్టాను.", "hi": "{time} का अलार्म लगा दिया।"},
    "now_playing": {"en": "Now playing: {track}.", "te": "ఇప్పుడు ప్లే అవుతున్న పాట: {track}.",
                    "hi": "अभी चल रहा है: {track}।"},
    "nothing_playing": {"en": "Nothing is playing right now.", "te": "ఇప్పుడు ఏ పాటా ప్లే అవ్వడం లేదు.",
                        "hi": "अभी कुछ नहीं चल रहा है।"},
    "rescanned": {"en": "Found {n} songs in your music folders.", "te": "మ్యూజిక్ ఫోల్డర్లలో {n} పాటలు ఉన్నాయి.",
                  "hi": "म्यूज़िक फ़ोल्डर में {n} गाने मिले।"},
    "routine_failed": {"en": "These steps didn't work: {steps}.", "te": "కొన్ని పనులు కుదరలేదు: {steps}.",
                       "hi": "ये काम नहीं हो पाए: {steps}।"},
    "reminder_in": {"en": "Okay, I'll remind you in {dur}.", "te": "సరే, {dur}లో గుర్తు చేస్తాను.",
                    "hi": "ठीक है, {dur} बाद याद दिला दूँगा।"},
    "reminder_at": {"en": "Okay, I'll remind you {when}.", "te": "సరే, {when} గుర్తు చేస్తాను.",
                    "hi": "ठीक है, {when} पर याद दिला दूँगा।"},
    "no_reminders": {"en": "You have no reminders or alarms coming up.",
                     "te": "రాబోయే రిమైండర్లు, అలారాలు ఏమీ లేవు.", "hi": "आगे कोई रिमाइंडर या अलार्म नहीं है।"},
    "reminders": {"en": "Coming up ({n}): {items}.", "te": "రాబోయేవి {n}: {items}.", "hi": "आगे {n} हैं: {items}।"},
    "and_more": {"en": "And {n} more.", "te": "ఇంకా {n} ఉన్నాయి.", "hi": "और {n} हैं।"},
    "no_notes": {"en": "You have no notes yet.", "te": "ఇంకా నోట్స్ ఏమీ లేవు.", "hi": "अभी कोई नोट नहीं है।"},
    "notes": {"en": "Notes saved: {n}. The latest: {titles}.", "te": "{n} నోట్స్ ఉన్నాయి. తాజావి: {titles}.",
              "hi": "{n} नोट हैं। सबसे नए: {titles}।"},
    "routines": {"en": "Your routines: {names}.", "te": "నీ రొటీన్లు: {names}.", "hi": "आपके रूटीन: {names}।"},
    "time_te": {"te": "ఇప్పుడు సమయం {clock}. ఈ రోజు {date}."},
    "brightness": {"en": "Brightness is {level} percent.", "te": "బ్రైట్‌నెస్ {level} శాతం.",
                   "hi": "ब्राइटनेस {level} प्रतिशत है।"},
    "youtube_video": {"en": "Opened “{title}” on YouTube. It should start playing.",
                      "te": "యూట్యూబ్‌లో వీడియో తెరిచాను, ఇప్పుడు ప్లే అవుతుంది.",
                      "hi": "यूट्यूब पर वीडियो खोल दिया, अब चलना चाहिए।"},
    "youtube_nokey": {"en": "Opened YouTube results for {query}. To play the first video automatically, add your "
                            "free YouTube API key in Tools and Permissions.",
                      "te": "యూట్యూబ్‌లో వెతికి ఫలితాలు తెరిచాను. నేరుగా ప్లే అవ్వాలంటే టూల్స్ పేజీలో యూట్యూబ్ కీ పెట్టు.",
                      "hi": "यूट्यूब पर नतीजे खोल दिए। सीधे चलाने के लिए टूल्स पेज में यूट्यूब API की डालिए।"},
    "youtube_keyfail": {"en": "Your YouTube API key didn't work ({why}), so I opened the search results for {query}.",
                        "te": "యూట్యూబ్ కీ పని చేయలేదు, అందుకే ఫలితాలు మాత్రమే తెరిచాను.",
                        "hi": "यूट्यूब API की काम नहीं आई, इसलिए सिर्फ़ नतीजे खोल दिए।"},
    "task_added": {"en": "Added to your tasks: {text}.", "te": "టాస్క్ చేర్చాను: {text}.",
                   "hi": "टास्क जोड़ दिया: {text}।"},
    "tasks": {"en": "You have {n} open tasks: {items}.", "te": "నీకు {n} టాస్క్‌లు ఉన్నాయి: {items}.",
              "hi": "आपके {n} टास्क बाकी हैं: {items}।"},
    "task_one": {"en": "You have one open task: {items}.", "te": "నీకు ఒక టాస్క్ ఉంది: {items}.",
                 "hi": "आपका एक टास्क बाकी है: {items}।"},
    "task_done": {"en": "Marked done: {text}.", "te": "{text}, పూర్తయినట్టు గుర్తు పెట్టాను.",
                  "hi": "{text}, पूरा कर दिया।"},
    "task_removed": {"en": "Deleted the task: {text}.", "te": "{text}, టాస్క్ తీసేశాను.", "hi": "{text}, टास्क हटा दिया।"},
    "search_from": {"en": "From {source}: {text}", "te": "వికీపీడియా ప్రకారం: {text}", "hi": "विकिपीडिया के अनुसार: {text}"},
    "search_from_web": {"en": "According to {source}: {text}", "te": "{source} ప్రకారం: {text}",
                        "hi": "{source} के अनुसार: {text}"},
    "search_see_chat": {"en": "I found results; they are in the chat.", "te": "ఫలితాలు దొరికాయి, చాట్‌లో చూడు.",
                        "hi": "नतीजे मिल गए, चैट में देखिए।"},
    "news": {"en": "Here are the latest headlines from {provider}. {items}",
             "te": "{provider} నుండి తాజా వార్తలు. {items}", "hi": "{provider} से ताज़ा खबरें। {items}"},
    "news_topic": {"en": "Here's the latest news about {topic}, from {provider}. {items}",
                   "te": "{topic} గురించి తాజా వార్తలు, {provider} నుండి. {items}",
                   "hi": "{topic} की ताज़ा खबरें, {provider} से। {items}"},
    # desktop control
    "win_focus": {"en": "Switched to {w}.", "te": "{w}కి మారాను.", "hi": "{w} पर आ गया।"},
    "win_minimize": {"en": "Minimised {w}.", "te": "{w} మినిమైజ్ చేశాను.", "hi": "{w} मिनिमाइज़ कर दिया।"},
    "win_maximize": {"en": "Maximised {w}.", "te": "{w} పెద్దగా చేశాను.", "hi": "{w} बड़ा कर दिया।"},
    "win_restore": {"en": "Restored {w}.", "te": "{w} మామూలు సైజుకి తెచ్చాను.", "hi": "{w} पहले जैसा कर दिया।"},
    "win_left": {"en": "Moved {w} to the left half of the screen.", "te": "{w} స్క్రీన్ ఎడమ వైపు పెట్టాను.",
                 "hi": "{w} को स्क्रीन की बाईं तरफ़ कर दिया।"},
    "win_right": {"en": "Moved {w} to the right half of the screen.", "te": "{w} స్క్రీన్ కుడి వైపు పెట్టాను.",
                  "hi": "{w} को स्क्रीन की दाईं तरफ़ कर दिया।"},
    "desktop_shown": {"en": "Here's your desktop. Say “bring back my windows” to undo.", "te": "డెస్క్‌టాప్ చూపిస్తున్నాను.",
                      "hi": "डेस्कटॉप दिखा दिया।"},
    "desktop_undone": {"en": "Your windows are back.", "te": "విండోస్ మళ్ళీ తెచ్చాను.", "hi": "विंडो वापस आ गईं।"},
    "win_list": {"en": "Open windows: {names}.", "te": "{n} విండోస్ తెరిచి ఉన్నాయి: {names}.",
                 "hi": "{n} विंडो खुली हैं: {names}।"},
    "win_list_none": {"en": "No other windows are open.", "te": "వేరే విండోస్ ఏవీ తెరిచి లేవు.",
                      "hi": "कोई और विंडो खुली नहीं है।"},
    "locked": {"en": "Locked.", "te": "కంప్యూటర్ లాక్ చేశాను.", "hi": "कंप्यूटर लॉक कर दिया।"},
    "screenshot": {"en": "Screenshot saved in KOCHERLA's screenshots folder, on this computer only.",
                   "te": "స్క్రీన్‌షాట్ తీసి ఈ కంప్యూటర్‌లోనే సేవ్ చేశాను.", "hi": "स्क्रीनशॉट लेकर इसी कंप्यूटर पर सेव कर लिया।"},
    "dark_on": {"en": "Dark mode is on.", "te": "డార్క్ మోడ్ ఆన్ చేశాను.", "hi": "डार्क मोड चालू कर दिया।"},
    "dark_off": {"en": "Light mode is on.", "te": "లైట్ మోడ్ పెట్టాను.", "hi": "लाइट मोड चालू कर दिया।"},
    "settings_page": {"en": "Opened {page} settings.", "te": "{page} సెట్టింగ్స్ తెరిచాను.", "hi": "{page} सेटिंग्स खोल दीं।"},
    "settings_toggle": {"en": "Opened {page} settings. Windows doesn't let apps switch it on or off, so use the switch "
                              "there.", "te": "{page} సెట్టింగ్స్ తెరిచాను. ఆన్ లేదా ఆఫ్ చేయడానికి అక్కడ స్విచ్ నొక్కు.",
                        "hi": "{page} सेटिंग्स खोल दीं। चालू या बंद करने के लिए वहाँ स्विच दबाइए।"},
    "power_shutdown": {"en": "The computer will shut down in {dur}. Say “cancel shutdown” to stop it.",
                       "te": "కంప్యూటర్ {dur}లో షట్‌డౌన్ అవుతుంది. ఆపాలంటే షట్‌డౌన్ క్యాన్సల్ అని చెప్పు.",
                       "hi": "कंप्यूटर {dur} में बंद हो जाएगा। रोकने के लिए शटडाउन कैंसल कहिए।"},
    "power_restart": {"en": "The computer will restart in {dur}. Say “cancel restart” to stop it.",
                      "te": "కంప్యూటర్ {dur}లో రీస్టార్ట్ అవుతుంది. ఆపాలంటే రీస్టార్ట్ క్యాన్సల్ అని చెప్పు.",
                      "hi": "कंप्यूटर {dur} में रीस्टार्ट होगा। रोकने के लिए रीस्टार्ट कैंसल कहिए।"},
    "power_sleep": {"en": "The computer will sleep in {secs} seconds.", "te": "కంప్యూటర్ {secs} సెకన్లలో స్లీప్ అవుతుంది.",
                    "hi": "कंप्यूटर {secs} सेकंड में स्लीप हो जाएगा।"},
    "power_cancelled": {"en": "Cancelled. The computer stays on.", "te": "రద్దు చేశాను. కంప్యూటర్ ఆన్‌లోనే ఉంటుంది.",
                        "hi": "रद्द कर दिया। कंप्यूटर चालू रहेगा।"},
    "typed": {"en": "Typed it into {w}.", "te": "{w}లో టైప్ చేశాను.", "hi": "{w} में टाइप कर दिया।"},
    "typed_unchecked": {"en": "I typed it into {w}, but that app doesn't let me read it back to check.",
                        "te": "{w}లో టైప్ చేశాను, కానీ సరిగ్గా పడిందో చూడలేకపోయాను.",
                        "hi": "{w} में टाइप किया, पर जाँच नहीं पाया कि ठीक से आया या नहीं।"},
    "key_sent": {"en": "I pressed {key} in {w}.", "te": "{w}లో {key} నొక్కాను.", "hi": "{w} में {key} दबाया।"},
    "copied": {"en": "Copied.", "te": "కాపీ చేశాను.", "hi": "कॉपी कर लिया।"},
    "cut_done": {"en": "Cut.", "te": "కట్ చేశాను.", "hi": "कट कर दिया।"},
    "copy_nothing": {"en": "I pressed {key}, but nothing was copied. Is anything selected?",
                     "te": "కాపీ నొక్కాను, కానీ ఏమీ కాపీ కాలేదు. ఏదైనా సెలెక్ట్ చేశావా?",
                     "hi": "कॉपी दबाया, पर कुछ कॉपी नहीं हुआ। क्या कुछ सेलेक्ट किया है?"},
    "battery": {"en": "The battery is at {pct} percent{charging}.", "te": "బ్యాటరీ {pct} శాతం ఉంది{charging}.",
                "hi": "बैटरी {pct} प्रतिशत है{charging}।"},
    "no_battery": {"en": "This computer has no battery. The processor is at {cpu} percent and memory at {ram} percent.",
                   "te": "ఈ కంప్యూటర్‌కి బ్యాటరీ లేదు.", "hi": "इस कंप्यूटर में बैटरी नहीं है।"},
}
# the Telugu / Hindi voices cannot read Latin script
_PROVIDER = {"te": {"Google News": "గూగుల్ న్యూస్", "BBC Telugu": "బీబీసీ తెలుగు", "BBC Hindi": "బీబీసీ హిందీ",
                    "BBC News": "బీబీసీ న్యూస్"},
             "hi": {"Google News": "गूगल न्यूज़", "BBC Hindi": "बीबीसी हिंदी", "BBC Telugu": "बीबीसी तेलुगु",
                    "BBC News": "बीबीसी न्यूज़"}}
# the Telugu / Hindi voices cannot read "Chrome" in Latin script
_BROWSER_NAME = {"Chrome": ("Chrome", "క్రోమ్", "क्रोम"), "Edge": ("Edge", "ఎడ్జ్", "एज"),
                 "Firefox": ("Firefox", "ఫైర్‌ఫాక్స్", "फ़ायरफ़ॉक्स"), "Brave": ("Brave", "బ్రేవ్", "ब्रेव"),
                 "your browser": ("your browser", "బ్రౌజర్", "ब्राउज़र")}
_HI_NUM = ["एक", "दो", "तीन", "चार", "पाँच", "छह", "सात", "आठ", "नौ", "दस"]
SETTINGS_NAMES = {"wifi": ("Wi-Fi", "వైఫై", "वाई-फ़ाई"), "bluetooth": ("Bluetooth", "బ్లూటూత్", "ब्लूटूथ"),
                  "display": ("display", "డిస్‌ప్లే", "डिस्प्ले"), "sound": ("sound", "సౌండ్", "साउंड"),
                  "battery": ("battery", "బ్యాటరీ", "बैटरी"), "update": ("Windows Update", "విండోస్ అప్‌డేట్", "विंडोज़ अपडेट"),
                  "notifications": ("notification", "నోటిఫికేషన్", "नोटिफ़िकेशन"),
                  "night_light": ("night light", "నైట్ లైట్", "नाइट लाइट"), "apps": ("apps", "యాప్స్", "ऐप्स"),
                  "personalization": ("personalisation", "పర్సనలైజేషన్", "पर्सनलाइज़ेशन"), "privacy": ("privacy", "ప్రైవసీ", "प्राइवेसी"),
                  "network": ("network", "నెట్‌వర్క్", "नेटवर्क"), "focus": ("Focus", "ఫోకస్", "फ़ोकस"),
                  "storage": ("storage", "స్టోరేజ్", "स्टोरेज"), "mouse": ("mouse", "మౌస్", "माउस"),
                  "keyboard": ("typing", "టైపింగ్", "टाइपिंग")}
# keys spoken in Telugu / Hindi (their voices cannot read "Ctrl+C")
KEY_SPOKEN = {"enter": ("ఎంటర్", "एंटर"), "tab": ("ట్యాబ్", "टैब"), "escape": ("ఎస్కేప్", "एस्केप"),
              "backspace": ("బ్యాక్‌స్పేస్", "बैकस्पेस"), "delete": ("డిలీట్", "डिलीट"), "space": ("స్పేస్", "स्पेस"),
              "copy": ("కాపీ", "कॉपी"), "paste": ("పేస్ట్", "पेस्ट"), "cut": ("కట్", "कट"), "select_all": ("సెలెక్ట్ ఆల్", "सेलेक्ट ऑल"),
              "undo": ("అన్‌డూ", "अनडू"), "redo": ("రీడూ", "रीडू"), "save": ("సేవ్", "सेव"), "new_tab": ("కొత్త ట్యాబ్", "नया टैब"),
              "close_tab": ("ట్యాబ్ క్లోజ్", "टैब बंद"), "refresh": ("రిఫ్రెష్", "रिफ़्रेश")}
KEY_WORDS = {"play_pause": ("play/pause", "ప్లే లేదా పాజ్", "प्ले/पॉज़"), "next": ("next", "నెక్స్ట్", "अगला"),
             "previous": ("previous", "ముందటి", "पिछला"), "stop": ("stop", "స్టాప్", "स्टॉप")}

ERROR_CODES = {"dictionary_missing", "music_empty", "music_no_match", "music_idle", "music_online_off", "music_online_offline",
               "music_downloads_off", "music_not_downloadable", "music_no_favourites", "music_playlist_missing",
               "music_playlist_empty", "music_not_local", "music_no_current", "music_queue_empty",
               "music_download_failed", "music_download_too_big", "music_download_corrupt", "music_download_unsafe", "app_missing", "app_disabled", "app_not_running",
               "youtube_off", "bad_args", "routine_unknown", "unsupported", "brightness_unsupported", "websearch_off",
               "websearch_offline", "websearch_empty", "no_internet", "music_no_internet", "youtube_not_found", "task_empty", "task_not_found",
               "news_off", "news_offline", "news_empty", "sites_off", "contact_not_found", "contact_ambiguous",
               "bad_phone", "whatsapp_missing", "whatsapp_not_ready", "wa_no_message", "wa_no_contact", "wa_no_phone",
               "window_not_found", "window_none", "window_focus_failed", "typing_blocked", "typing_password",
               "typing_self", "typing_refused", "typing_off", "power_off", "power_nothing", "power_scheduled",
               "power_cancel_failed", "lock_failed", "screenshot_failed", "bad_key", "spotify_premium",
               "spotify_no_device", "spotify_not_found", "spotify_not_connected", "spotify_nothing_playing",
               "spotify_offline", "spotify_error", "spotify_rate_limited", "spotify_login_failed",
               "screen_minimised", "screen_empty", "screen_failed", "screen_no_ocr", "youtube_not_open",
               "page_address", "page_offline", "page_refused", "page_missing", "page_failed", "page_kind", "page_empty", "page_no_link",
               "page_no_tab", "page_only_here", "page_no_list", "webtools_missing", "webtools_slow", "webtools_failed", "github_busy", "github_none",
               "youtube_not_on_page", "youtube_page_empty", "youtube_no_player", "youtube_too_far", "youtube_no_captions", "youtube_no_skip",
               "youtube_advert", "youtube_no_previous", "youtube_no_channel", "youtube_unreadable", "youtube_no_answer"}


def _win(res: dict, lang: str) -> str:
    """The window's spoken name: in the reply language for apps KOCHERLA knows."""
    a = (res.get("args") or {}).get("app", "")
    if a in APP_NAMES:
        return app_name(a, lang)
    w = (res.get("result") or {}).get("window", "")
    if not w:
        return {"en": "that window", "te": "ఆ విండో", "hi": "उस विंडो"}.get(lang, "that window")
    if lang != "en":  # a known app's English label ("Chrome") read in Telugu / Hindi script
        for key, names in APP_NAMES.items():
            if names[0].lower() == w.lower():
                return app_name(key, lang)
    return w


def _key_name(key: str, label: str, lang: str) -> str:
    if lang in ("te", "hi"):
        return KEY_SPOKEN.get(key, ("ఆ కీ", "वह की"))[0 if lang == "te" else 1]
    return label or key


_SCRIPT = {"te": r"[\u0C00-\u0C7F]", "hi": r"[\u0900-\u097F]", "en": r"[A-Za-z]"}


def _spoken_name(said: str, names: list[str], lang: str) -> str:
    """A contact's name in the reply language's script when one is saved ("Amma, అమ్మ, अम्मा"),
    because the Telugu and Hindi voices cannot read Latin letters; else the name as the user said it."""
    rx = _SCRIPT.get(lang, _SCRIPT["en"])
    for n in names:
        if re.search(rx, n):
            return n
    return said or (names[0] if names else "")
_YT_WHY = {"youtube_key_invalid": "it was not accepted", "youtube_quota": "today's free quota is used up",
           "youtube_offline": "YouTube could not be reached"}


def p(_key: str, lang: str, **kw) -> str:
    t = P[_key]
    text = t.get(lang) or t.get("en") or next(iter(t.values()))
    try:
        return text.format(**kw)
    except (KeyError, IndexError):
        return t.get("en", text).format(**kw)


# an action that the owner's security settings refused (SecurityCenter.refusal)
SECURITY_CODES = {"automation_stopped", "device_not_allowed", "permission_blocked"}


def phrase(tool: str, res: dict, lang: str) -> str:
    """The spoken reply for one action result."""
    if tool.startswith("security_") or res.get("code") in SECURITY_CODES:
        from ..security.phrases import security_phrase

        return security_phrase(tool, res)
    if tool.startswith("phone_"):
        from ..phone.phrases import phone_phrase

        return phone_phrase(tool, res, lang)
    if tool == "word_lookup" and res.get("status") == "ok":
        from ..dictionary import word_phrase

        return word_phrase(res, lang)
    if tool in ("word_of_day", "word_progress") and res.get("status") == "ok":
        from ..learning import learning_phrase

        return learning_phrase(tool, res)
    if tool.startswith("expense_"):
        from ..expenses import expense_phrase

        if (said := expense_phrase(tool, res, lang)) is not None:
            return said
    if tool.startswith("sound_"):
        from ..sounds.phrases import sound_phrase

        if (said := sound_phrase(tool, res, lang)) is not None:
            return said
    if tool in ("system_check", "apps_close", "apps_end"):
        from ..checkup import checkup_phrase

        if (said := checkup_phrase(tool, res, lang)) is not None:
            return said
    if tool in YOUTUBE_TOOLS and (said := youtube_phrase(tool, res, lang)) is not None:
        return said
    if tool == "internet_status" and res.get("status") == "ok":
        return say("net_alone" if res["result"]["about"] == "alone" else f"net_{res['result']['internet']}", lang)
    if tool == "alerts_set" and res.get("status") == "ok":
        return say("alerts_on" if res["result"]["on"] else "alerts_off", lang)
    if tool == "shop_search":
        from .shopping import shop_phrase

        if (said := shop_phrase(res, lang)) is not None:
            return said
    status = res.get("status")
    if status == "error":
        code = res.get("code", "")
        if code.startswith("weather_") or code in ERROR_CODES:
            return say(code, lang, error=res.get("error", ""),
                       app=app_name((res.get("args") or {}).get("app") or (res.get("args") or {}).get("browser", ""),
                                    lang))
        return say("tool_error", lang, error=res.get("error", ""))
    r = res.get("result") or {}
    if status == "unverified":
        if "key" in r and tool != "press_keys":
            return p("media_key", lang, key=KEY_WORDS.get(r["key"], (r["key"],) * 3)[_LANG_I.get(lang, 0)])
        if tool == "close_app":
            return p("close_pending", lang, app=app_name(r.get("closed", ""), lang))
        if tool == "youtube_close":
            return p("yt_closed" if r.get("closed_tabs") else "yt_close_unconfirmed", lang)
        if tool == "whatsapp_send":
            return p("wa_unsent", lang)
        if tool == "spotify_open" and r.get("mode") == "play":
            return p("sp_unconfirmed", lang, title=r.get("title") or "it")
        if tool == "press_keys":
            k = _key_name(r.get("key", ""), r.get("label", ""), lang)
            if r.get("key") in ("copy", "cut"):
                return p("copy_nothing", lang, key=k)
            return p("key_sent", lang, key=k, w=_win(res, lang))
        if tool == "type_text":
            return p("typed_unchecked", lang, w=_win(res, lang))
        return p("unverified", lang, note=res.get("verification", ""))
    n = te_number if lang == "te" else (lambda x: x)
    if tool == "get_time":
        if lang == "te":
            now = dt.datetime.fromisoformat(r["iso"])
            return p("time_te", "te", clock=te_clock(now), date=te_date(now.date()))
        return say("time", lang, **r)
    if tool == "get_weather":
        from ..tools.weather import describe

        return describe(r, lang)
    if tool in ("youtube_play", "spotify_open") and r.get("mode") == "own":  # no internet
        return say("own_music", lang, track=r.get("track", ""))
    if tool == "media_play":
        if r.get("source") == "youtube":
            return phrase("youtube_play", {**res, "result": r}, lang)
        if r.get("downloaded"):
            return p("playing_downloaded", lang, track=r.get("track", ""), license=r.get("license", ""))
        if r.get("streamed"):
            return p("playing_stream", lang, track=r.get("track", ""), license=r.get("license", ""))
        if r.get("playlist"):
            return p("playing_playlist", lang, playlist=r["playlist"])
        a = res.get("args") or {}
        if a.get("favourites"):
            return p("playing_favs", lang, track=r.get("track", ""))
        if a.get("language") and not a.get("query"):
            return p("playing_lang", lang, track=r.get("track", ""), language=LANG_NAMES.get(a["language"], ("",) * 3)[
                _LANG_I.get(lang, 0)])
        more = r.get("queue_length", 1) - 1
        return p("playing_more" if more > 0 else "playing", lang, track=r.get("track", ""), more=more)
    if tool == "music_volume":
        return p("music_volume", lang, level=n(r.get("level", 0)))
    if tool == "music_mode":
        a = res.get("args") or {}
        if "shuffle" in a:
            return p("shuffle_on" if r.get("shuffle") else "shuffle_off", lang)
        return p({"one": "repeat_one", "all": "repeat_all"}.get(r.get("repeat"), "repeat_off"), lang)
    if tool == "music_seek":
        pos = int(r.get("position_s", 0))
        return p("music_seek", lang, pos=f"{pos // 60}:{pos % 60:02d}")
    if tool == "music_favourite":
        return p("fav_added" if r.get("favourite") else "fav_removed", lang, track=r.get("track", ""))
    if tool == "playlist_create":
        return p("playlist_exists" if r.get("existed") else "playlist_created", lang, playlist=r.get("playlist", ""))
    if tool == "playlist_add":
        return p("playlist_added", lang, track=r.get("track", ""), playlist=r.get("playlist", ""))
    if tool == "music_queue_add":
        if not r.get("queued"):
            return p("playing", lang, track=r.get("track", ""))
        return p("queued", lang, track=r.get("track", ""))
    if tool == "music_download":
        if r.get("already_offline"):
            return p("already_offline", lang, track=r.get("track", ""))
        return p("downloaded", lang, track=r.get("track", ""), license=r.get("license", ""))
    if tool == "media_control":
        a = r.get("action")
        if a in ("next", "previous") and not r.get("track"):
            return p("queue_end", lang)
        return p({"pause": "paused", "resume": "resumed", "next": "next", "previous": "previous",
                  "stop": "stopped"}[a], lang, track=r.get("track", ""))
    if tool == "media_status":
        t = r.get("track")
        return p("now_playing", lang, track=f"{t['title']}" + (f" – {t['artist']}" if t.get("artist") else "")) \
            if t and r.get("state") in ("playing", "paused") else p("nothing_playing", lang)
    if tool == "music_rescan":
        return p("rescanned", lang, n=n(r.get("tracks", 0)))
    if tool in ("volume_set", "volume_change"):
        return p("volume", lang, level=n(r.get("level", 0)))
    if tool == "volume_mute":
        return p("muted" if r.get("muted") else "unmuted", lang)
    if tool == "open_app":
        return say("opened", lang, app=app_name(r.get("opened", ""), lang))
    if tool == "close_app":
        return p("closed", lang, app=app_name(r.get("closed", ""), lang))
    if tool == "youtube_close":
        return p("yt_closed", lang)
    if tool == "youtube_open":
        return p("youtube", lang, query=r["query"]) if r.get("query") else p("youtube_home", lang)
    if tool in ("brightness_set", "brightness_change"):
        return p("brightness", lang, level=n(r.get("level", 0)))
    if tool == "youtube_play":
        if r.get("mode") == "video":
            return p("youtube_video", lang, title=r.get("title", ""))
        if r.get("reason") == "no_key":
            return p("youtube_nokey", lang, query=r.get("query", ""))
        return p("youtube_keyfail", lang, why=_YT_WHY.get(r.get("reason", ""), r.get("reason", "")),
                 query=r.get("query", ""))
    if tool == "task_add":
        return p("task_added", lang, text=r["task"]["text"])
    if tool == "task_list":
        tasks = r.get("tasks", [])
        if not tasks:
            return say("task_empty", lang)
        items = ". ".join((f"{te_number(t['n'])}, " if lang == "te" else f"{t['n']}, ") + t["text"] for t in tasks[:10])
        return p("task_one" if len(tasks) == 1 else "tasks", lang, n=n(len(tasks)), items=items)
    if tool == "task_done":
        return p("task_done", lang, text=r["task"]["text"])
    if tool == "task_remove":
        return p("task_removed", lang, text=r["task"]["text"])
    if tool == "web_search":
        return search_phrase(r, lang)
    if tool == "web_list":
        return list_phrase(r, lang)[0]
    if tool == "github_search":
        stars = (lambda n: f", {n / 1000:.0f} thousand stars" if n >= 1000 else f", {n} stars" if n > 1 else "") if lang == "en" else lambda n: ""
        return say("github_found", lang, items=" ".join(
            f"{x['title'].split('/')[-1]}{stars(x['stars'])}: {x['snippet'].rstrip('. ')}." for x in r["results"][:3]))
    if tool == "web_read":  # in routines and multi-step commands; a voice turn answers from the page
        words = (r.get("text") or "").replace("# ", "").split()
        return f"{r['title']}. " + " ".join(words[:60]) + (" …" if len(words) > 60 else "")
    if tool == "news":
        return news_phrase(r, lang)
    if tool == "spotify_open":
        if r.get("mode") == "play":
            if r.get("kind") == "liked":
                return p("sp_liked", lang)
            if r.get("kind") == "resume":
                return p("sp_resumed", lang)
            if r.get("kind") == "track" and r.get("artist"):
                return p("sp_track", lang, title=r["title"], artist=r["artist"])
            return p("sp_list", lang, title=r.get("title", ""))
        if r.get("reason") and r.get("query"):
            return p("sp_search_fallback", lang, query=r["query"])
        return p("spotify", lang, query=r["query"]) if r.get("query") else p("spotify_home", lang)
    if tool == "screen_read":  # in routines and multi-step commands; a voice turn reads it itself
        words = (r.get("text") or "").split()
        return " ".join(words[:60]) + (" …" if len(words) > 60 else "") if words else say("screen_nothing", lang)
    if tool == "spotify_now_playing":
        if not r.get("title"):
            return p("sp_nothing", lang)
        return p("sp_now" if r.get("playing") else "sp_now_paused", lang, title=r["title"], artist=r.get("artist", ""))
    if tool == "spotify_shuffle":
        return p("sp_shuffle_on" if r.get("shuffle") else "sp_shuffle_off", lang)
    if tool == "spotify_like":
        return p("sp_liked_saved", lang, title=r.get("title", ""))
    if tool == "whatsapp_send":
        return p("wa_sent", lang, name=_spoken_name(r.get("contact", ""), r.get("names") or [r.get("name", "")], lang))
    if tool == "contact_save":
        c = r.get("contact") or {}
        return p("contact_added" if r.get("action") == "added" else "contact_updated", lang, name=c.get("name", ""))
    if tool == "gmail_open":
        b = _BROWSER_NAME.get(r.get("label", ""), (r.get("label", ""),) * 3)[_LANG_I.get(lang, 0)] or \
            ("your browser", "బ్రౌజర్", "ब्राउज़र")[_LANG_I.get(lang, 0)]
        return p("gmail" if r.get("page_seen") else "gmail_unseen", lang, browser=b)
    if tool == "set_timer":
        return p("timer", lang, dur=duration(r.get("minutes", 0), lang))
    if tool == "set_alarm":
        due = dt.datetime.fromtimestamp(r["due_at"])
        if r.get("day_said") and lang != "te":
            return p("alarm", lang, time=_spoken_when(due, lang))
        if r.get("day_said"):
            return p("alarm", lang, time=("రేపు " if (due.date() - dt.date.today()).days == 1 else te_date(due.date()) + " ") + te_at(due))
        return p("alarm", lang, time=te_at(due) if lang == "te" else due.strftime("%I:%M %p").lstrip("0"))
    if tool == "list_routines":
        return p("routines", lang, names=", ".join(x["name"] for x in r.get("routines", [])))
    if tool == "run_routine":
        return routine_phrase(r, lang)
    if tool == "window_focus":
        return p("win_focus", lang, w=_win(res, lang))
    if tool == "window_action":
        return p("win_" + r.get("action", "restore"), lang, w=_win(res, lang))
    if tool == "show_desktop":
        return p("desktop_shown" if r.get("show", True) else "desktop_undone", lang)
    if tool == "window_list":
        names = r.get("windows", [])
        return p("win_list", lang, names=", ".join(names), n=n(len(names))) if names else p("win_list_none", lang)
    if tool == "lock_pc":
        return p("locked", lang)
    if tool == "screenshot":
        return p("screenshot", lang)
    if tool == "dark_mode":
        return p("dark_on" if r.get("dark") else "dark_off", lang)
    if tool == "open_settings":
        page = r.get("page", "")
        name = SETTINGS_NAMES.get(page, (page,) * 3)[_LANG_I.get(lang, 0)]
        return p("settings_toggle" if page in ("wifi", "bluetooth", "focus", "night_light") else "settings_page", lang,
                 page=name)
    if tool == "power":
        if r.get("action") == "sleep":
            return p("power_sleep", lang, secs=n(r.get("seconds", 10)))
        return p("power_" + r.get("action", "shutdown"), lang, dur=duration(r.get("seconds", 60) / 60, lang))
    if tool == "power_cancel":
        return p("power_cancelled", lang)
    if tool == "type_text":
        return p("typed", lang, w=_win(res, lang))
    if tool == "press_keys":
        return p("copied" if r.get("key") == "copy" else "cut_done", lang)
    if tool == "system_info":
        pct = r.get("battery_percent")
        if pct is None:
            return p("no_battery", lang, cpu=n(round(r.get("cpu_percent") or 0)),
                     ram=n(round(r.get("ram_used_percent") or 0)))
        charging = {"en": ", and charging", "te": ", ఛార్జ్ అవుతోంది", "hi": ", और चार्ज हो रही है"}.get(lang, "") \
            if r.get("plugged_in") else ""
        return p("battery", lang, pct=n(round(pct)), charging=charging)
    if tool == "calculate":
        return say("calc", lang, **r)
    if tool == "create_note":
        return say("note", lang)
    if tool == "set_reminder":
        return reminder_set_phrase(r, lang)
    if tool == "list_reminders":
        return reminders_phrase(r.get("reminders", []) if isinstance(r, dict) else [], lang)
    if tool == "list_notes":
        return notes_phrase(r if isinstance(r, list) else r.get("notes", []), lang)
    return say("done", lang)


def _spoken_when(due: dt.datetime, lang: str) -> str:
    """'6:30 PM' / 'tomorrow 6:30 PM' / 'on 2 Jan, 6:30 PM' in the reply language (Telugu without digits)."""
    days = (due.date() - dt.date.today()).days
    if lang == "te":
        day = "" if days == 0 else "రేపు " if days == 1 else te_date(due.date()) + " "
        return day + te_clock(due)
    clock = due.strftime("%I:%M %p").lstrip("0")
    if lang == "hi":
        return clock if days == 0 else f"कल {clock}" if days == 1 else f"{due.day} {due.strftime('%b')}, {clock}"
    return f"at {clock}" if days == 0 else f"tomorrow at {clock}" if days == 1 else \
        f"on {due.day} {due.strftime('%b')} at {clock}"


def reminder_set_phrase(r: dict, lang: str) -> str:
    due = dt.datetime.fromtimestamp(r["due_at"])
    minutes = round((r["due_at"] - dt.datetime.now().timestamp()) / 60)
    if minutes <= 180:  # soon: "in 10 minutes" is easier to follow than a clock time
        dur = "ఒక గంట" if lang == "te" and minutes == 60 else duration(max(1, minutes), lang)
        return p("reminder_in", lang, dur=dur)
    when = _spoken_when(due, lang)
    if lang == "te":  # "... గంటల ముప్పై నిమిషాలు" -> "... నిమిషాలకి"; "... గంటలకి" already has it
        when = re.sub(r"నిమిషాలు$", "నిమిషాలకి", when)
    return p("reminder_at", lang, when=when)


_KIND_WORD = {"alarm": ("alarm", "అలారం", "अलार्म"), "timer": ("timer", "టైమర్", "टाइमर"),
              "reminder": ("reminder", "రిమైండర్", "रिमाइंडर")}


def reminders_phrase(items: list[dict], lang: str) -> str:
    if not items:
        return p("no_reminders", lang)
    i = _LANG_I.get(lang, 0)
    parts = []
    for x in items[:3]:
        when = _spoken_when(dt.datetime.fromtimestamp(x["due_at"]), lang)
        kind = x.get("kind") or "reminder"
        default = x.get("text", "") in ("", "Reminder", "Alarm", "Timer", "మీరు అడిగిన రిమైండర్", "आपका रिमाइंडर")
        label = _KIND_WORD.get(kind, _KIND_WORD["reminder"])[i] if default else x["text"]
        parts.append(f"{when} {label}" if lang in ("te", "hi") else f"{label} {when}")
    count = te_number(len(items)) if lang == "te" else len(items)
    more = len(items) - len(parts)
    text = p("reminders", lang, n=count, items="; ".join(parts))
    if more > 0:
        text += " " + p("and_more", lang, n=te_number(more) if lang == "te" else more)
    return text


def notes_phrase(notes: list[dict], lang: str) -> str:
    if not notes:
        return p("no_notes", lang)
    titles = "; ".join(n.get("title") or "" for n in notes[:3])
    return p("notes", lang, n=te_number(len(notes)) if lang == "te" else len(notes), titles=titles)


def confirm_summary(tool: str, args: dict, lang: str, routine_name: str = "") -> str:
    """The action part of the spoken question "Shall I ...? / ... చేయాలా? / क्या मैं ... करूँ?"."""
    app = args.get("app", "")
    if tool == "open_app":
        return {"en": f"open {app_name(app, 'en')}", "te": f"{app_name(app, 'te')} ఓపెన్",
                "hi": f"{app_name(app, 'hi')} को ओपन"}.get(lang, f"open {app}")
    if tool == "close_app":
        return {"en": f"close {app_name(app, 'en')}", "te": f"{app_name(app, 'te')} క్లోజ్",
                "hi": f"{app_name(app, 'hi')} को बंद"}.get(lang, f"close {app}")
    if tool in ("apps_close", "apps_end"):
        from ..checkup import question

        return question(tool, args, lang)
    if tool == "whatsapp_send":
        n, m = args.get("contact", ""), args.get("message", "")
        return {"en": f"send “{m}” to {n} on WhatsApp", "te": f"{n}కి వాట్సాప్‌లో “{m}” అని సెండ్",
                "hi": f"{n} को व्हाट्सएप पर “{m}” सेंड"}.get(lang, f"send {m} to {n}")
    if tool == "phone_call":
        n = args.get("contact", "")
        return {"en": f"call {n} on your phone", "te": f"మీ ఫోన్ నుండి {n}కి కాల్", "hi": f"फ़ोन से {n} को कॉल"
                }.get(lang, f"call {n}")
    if tool == "phone_find":
        return {"en": "make your phone ring", "te": "మీ ఫోన్‌ని రింగ్", "hi": "आपके फ़ोन को रिंग"}.get(lang, "make your phone ring")
    if tool == "contact_save":
        n = args.get("name", "")
        return {"en": f"change {n}'s number", "te": f"{n} నంబర్ మార్చడం", "hi": f"{n} का नंबर बदल"}.get(lang, n)
    if tool == "task_remove":
        x = args.get("task", "")
        return {"en": f"delete the task {x}", "te": f"{x} టాస్క్ డిలీట్", "hi": f"{x} टास्क को डिलीट"}.get(lang, x)
    if tool == "power":
        act = args.get("action", "shutdown")
        when = "" if act == "sleep" else f" in {duration(float(args.get('minutes', 1)), 'en')}"
        return {"en": {"shutdown": "shut down", "restart": "restart"}.get(act, "") + f" the computer{when}"
                if act != "sleep" else "put the computer to sleep",
                "te": {"shutdown": "కంప్యూటర్ షట్‌డౌన్", "restart": "కంప్యూటర్ రీస్టార్ట్", "sleep": "కంప్యూటర్ స్లీప్"}.get(act, ""),
                "hi": {"shutdown": "कंप्यूटर को बंद", "restart": "कंप्यूटर को रीस्टार्ट", "sleep": "कंप्यूटर को स्लीप"}.get(act, "")
                }.get(lang, act)
    if tool == "run_routine":
        return {"en": f"run the {routine_name or args.get('routine', '')} routine", "te": "ఈ రొటీన్ రన్",
                "hi": "यह रूटीन शुरू"}.get(lang, "run the routine")
    if tool == "multi":
        if lang == "en":
            return "do these: " + ", ".join(s["tool"].replace("_", " ") for s in args.get("steps", []))
        return {"te": "ఈ పనులు", "hi": "ये काम"}.get(lang, "do these")
    return {"en": tool.replace("_", " "), "te": "ఈ పని", "hi": "यह काम"}.get(lang, tool)


def routine_phrase(r: dict, lang: str) -> str:
    parts, failed = [], []
    for step in r.get("steps", []):
        if "say" in step:
            parts.append(step["say"].get(lang) or step["say"].get("en", ""))
            continue
        if step.get("skipped"):
            continue
        if step["status"] in ("ok", "unverified") and step["tool"] == "news":
            parts.append(news_phrase(step["result"] if "result" in step else step, lang, limit=3))  # briefing: top 3
        elif step["status"] in ("ok", "unverified"):
            parts.append(phrase(step["tool"], step, lang))
        else:
            failed.append(step["tool"].replace("_", " "))
    if failed:
        # Telugu voice cannot read the English step names
        parts.append(p("routine_failed", lang, steps=", ".join(failed)) if lang != "te"
                     else "కొన్ని పనులు కుదరలేదు.")
    return " ".join(x for x in parts if x)


def list_phrase(r: dict, lang: str) -> tuple[str, str]:
    """(what is shown, what is said) of a list from a web page: all of it, and its first entries."""
    items, n = r["items"], len(r["items"])
    head, cut = say("list_one" if n == 1 else "list_found", lang, n=n, site=r["site"]), " " + say("list_cut", lang) if r["cut"] else ""
    more = " " + say("list_more", lang, n=n - 5) if n > 6 else ""
    return "\n".join([head, *(f"• {x.replace(' | ', ', ')}" for x in items)]) + ("\n" + cut.strip() if cut else ""), \
        f"{head} " + " ".join(f"{x.replace(' | ', ', ').rstrip('.')}." for x in items[:5 if more else 6]) + more


def news_phrase(r: dict, lang: str, limit: int = 5) -> str:
    """Headlines read as published (never rewritten), numbered. English names each publisher;
    Telugu / Hindi do not, because publisher names are in Latin script. The words around the
    headlines follow the headlines' language ("english news" asked in Telugu is read in English)."""
    lang = r.get("lang") or lang
    parts = []
    for i, it in enumerate(r.get("items", [])[:limit]):
        title = it["title"].rstrip(" .।")
        if lang == "te":
            parts.append(f"{te_number(i + 1)}: {title}.")
        elif lang == "hi":
            parts.append(f"{_HI_NUM[i]}: {title}।")
        else:
            parts.append(f"{i + 1}. {title}" + (f", from {it['source']}." if it.get("source") else "."))
    provider = _PROVIDER.get(lang, {}).get(r.get("provider", ""), r.get("provider", ""))
    if r.get("saved_at"):  # no internet: the headlines of the last time
        return f"{say('news_saved', lang, when=ago(r['saved_at'], lang))} {' '.join(parts)}"
    key = "news_topic" if r.get("topic") else "news"
    return p(key, lang, provider=provider, topic=r.get("topic", ""), items=" ".join(parts))


def native_search_result(r: dict, lang: str) -> dict | None:
    """The first result written in Telugu / Hindi script, if any (None for English)."""
    script = {"te": r"[\u0C00-\u0C7F]", "hi": r"[\u0900-\u097F]"}.get(lang)
    if script is None:
        return None
    return next((res for res in r.get("results", []) if re.search(script, res["text"])), None)


def search_phrase(r: dict, lang: str) -> str:
    """Spoken answer read straight from the results: the first two sentences of the first result
    written in the reply's language. Used for Telugu / Hindi (the local model does not stick to
    Telugu / Hindi results reliably) and for routines and multi-step commands."""
    res = native_search_result(r, lang) if lang in ("te", "hi") else next(iter(r.get("results", [])), None)
    if res and res["source"].startswith("Wikipedia"):
        first = re.split(r"(?<=[.!?।])\s", res["text"], maxsplit=2)
        return p("search_from", lang, source=res["source"], text=" ".join(first[:2]))
    if res and res["source"] != "DuckDuckGo" and not res["source"].startswith("DuckDuckGo"):
        # Google (via SerpApi) / Brave Search: "according to Google: ..." in the reply language
        first = re.split(r"(?<=[.!?।])\s", res["text"], maxsplit=2)
        return p("search_from_web", lang, source=spoken_source(res["source"], lang), text=" ".join(first[:2]))
    if res:  # DuckDuckGo: name the source in English form for every language
        first = re.split(r"(?<=[.!?।])\s", res["text"], maxsplit=2)
        return f"{res['source']}: {' '.join(first[:2])}"
    return p("search_see_chat", lang)


_SOURCE_NAMES = {"Google": ("Google", "గూగుల్", "गूगल"), "Brave Search": ("Brave Search", "బ్రేవ్ సెర్చ్", "ब्रेव सर्च")}


def spoken_source(source: str, lang: str = "en") -> str:
    """How a result's source is said: "Google (via SerpApi)" is read as "Google"."""
    base = source.replace(" (via SerpApi)", "")
    names = _SOURCE_NAMES.get(base)
    return names[_LANG_I.get(lang, 0)] if names else base

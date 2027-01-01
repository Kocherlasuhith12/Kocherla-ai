"""Greetings, in English, Telugu and Hindi.

1. After the wake intro ("Hey Kocherla" alone): one greeting at random, in the conversation's language,
   sometimes matched to the time of day, never the same twice in a row. On New Year's Day, Republic Day,
   Independence Day and Christmas the first greeting of the day also wishes the day.
2. Small talk: when the whole utterance is a greeting ("hi", "how are you", "thank you", "bye", "I'm back",
   "good job", "sorry", "who are you", "happy Diwali", "ela unnav", "शुक्रिया"), KOCHERLA answers at once with
   a fixed line instead of waiting for the local model. Anything more ("hi, open notepad") is not small talk.
   "Good morning / afternoon / evening" and "good night" stay the daily routines (actions/routines.py).

These are fixed phrases (like templates.py), not generated answers.
Hindi lines avoid gendered verb forms (करूँ, not करता/करती हूँ), so they suit both voices.
"""
from __future__ import annotations

import random
import re
from datetime import date, datetime

from ..speech.wakeword import MIN_CLOSENESS, name_score

GENERAL = {
    "en": [
        "How may I assist you?",
        "How can I help you today?",
        "What can I do for you?",
        "I'm listening. What do you need?",
        "Yes? How can I help?",
        "Ready when you are. What's on your mind?",
        "Hi! What would you like me to do?",
        "At your service. What can I do?",
        "Go ahead, I'm all ears.",
        "Hello! What shall we do?",
        "What can I help you with?",
        "Tell me what you need.",
        "I'm here. How can I help?",
        "Hey there! What's up?",
        "What would you like to do?",
        "Need a hand? Just ask.",
        "Yes, I'm here. What can I do?",
        "Tell me, what's next?",
        "Ready to help. What do you need?",
        "Here and ready. What's the plan?",
        "How can I make your day easier?",
        "What can I take off your plate?",
        "Hi again! What can I do for you?",
        "I'm all set. What would you like?",
        "Your wish is my command. What's it going to be?",
        "Hello there! How can I be useful?",
        "Good to hear you! What do you need?",
        "Let's get things done. What's first?",
    ],
    "te": [
        "నమస్కారం! నేను మీకు ఎలా సహాయం చేయగలను?",
        "చెప్పండి, ఏం చేయమంటారు?",
        "హాయ్! ఈరోజు మీకు ఏం కావాలి?",
        "నేను సిద్ధంగా ఉన్నాను. ఏం చేద్దాం?",
        "మీ కోసం ఏం చేయగలను?",
        "చెప్పండి, వింటున్నాను.",
        "ఏం సహాయం కావాలో చెప్పండి.",
        "హలో! మీకు ఏ విధంగా సహాయపడగలను?",
        "చెప్పండి, మీ కోసం ఏం చేయాలి?",
        "నేను ఇక్కడే ఉన్నాను. ఏం కావాలి?",
        "అడగండి, చేసి పెడతాను.",
        "ఏం పని ఉంది చెప్పండి?",
        "చెప్పండి, నేను సిద్ధం.",
        "ఏం కావాలన్నా అడగండి.",
        "ఈరోజు ఏం చేద్దాం?",
        "మీ మాట కోసమే ఎదురుచూస్తున్నాను. చెప్పండి.",
        "హలో! ఏం చేయాలో చెప్పండి.",
        "నమస్తే! మీకు ఏ సహాయం కావాలి?",
        "వచ్చేశాను! ఏం చేద్దాం?",
        "చెప్పండి, ముందు ఏ పని చేద్దాం?",
    ],
    "hi": [
        "नमस्ते! मैं आपकी क्या मदद करूँ?",
        "जी, बताइए, क्या करना है?",
        "नमस्ते! आज आपके लिए क्या करूँ?",
        "मैं तैयार हूँ। बताइए, क्या करें?",
        "कहिए, आपकी क्या सेवा करूँ?",
        "हाँ जी, क्या मदद चाहिए?",
        "जी, बोलिए।",
        "बताइए, आपके लिए क्या कर सकते हैं?",
        "हैलो! क्या करना है?",
        "मैं यहीं हूँ। बताइए, क्या चाहिए?",
        "आदेश कीजिए, क्या करूँ?",
        "बताइए, आज क्या काम है?",
        "बताइए, आज क्या प्लान है?",
        "हुक्म कीजिए!",
        "बोलिए, क्या सेवा करूँ?",
        "जो चाहिए, बेझिझक कहिए।",
        "हाज़िर हूँ! बताइए।",
        "नमस्कार! कहिए, क्या करना है?",
        "जी, बताइए, पहले क्या करें?",
        "हैलो! आज किस काम में हाथ बँटाऊँ?",
    ],
}

# Hour ranges: morning 5-11, afternoon 12-16, evening 17-21, night 22-4.
BY_TIME = {
    "morning": {
        "en": ["Good morning! How can I help you today?", "Morning! What's first on the list?",
               "Good morning! What can I do for you?", "Good morning! Ready to start the day?",
               "Rise and shine! What's on today's list?", "Good morning! Hope you slept well. What do you need?"],
        "te": ["శుభోదయం! ఈరోజు మీకు ఎలా సహాయం చేయగలను?", "శుభోదయం! ముందుగా ఏం చేద్దాం?",
               "గుడ్ మార్నింగ్! బాగా నిద్రపోయారా? ఏం చేయాలి?", "శుభోదయం! ఈరోజు పనులు మొదలుపెడదామా?"],
        "hi": ["सुप्रभात! आज मैं आपकी क्या मदद करूँ?", "सुप्रभात! बताइए, पहले क्या करें?",
               "गुड मॉर्निंग! नींद अच्छी आई? बताइए, क्या करना है?", "सुप्रभात! आज का दिन शुरू करें?"],
    },
    "afternoon": {
        "en": ["Good afternoon! How may I assist you?", "Good afternoon! What do you need?",
               "Good afternoon! How's the day going?", "Afternoon! What can I do for you?"],
        "te": ["నమస్కారం! ఈ మధ్యాహ్నం మీకు ఏం కావాలి?", "శుభ మధ్యాహ్నం! మీ కోసం ఏం చేయాలి?",
               "భోజనం అయిందా? చెప్పండి, ఏం చేయాలి?"],
        "hi": ["नमस्ते! इस दोपहर आपके लिए क्या करूँ?", "शुभ दोपहर! बताइए, क्या करना है?",
               "खाना हो गया? बताइए, क्या करना है?"],
    },
    "evening": {
        "en": ["Good evening! How can I help?", "Good evening! What can I do for you?",
               "Good evening! How was your day?", "Evening! Time to relax, or more work to do?"],
        "te": ["శుభ సాయంత్రం! ఏం చేయమంటారు?", "శుభ సాయంత్రం! మీకు ఎలా సహాయం చేయగలను?",
               "గుడ్ ఈవినింగ్! ఈరోజు ఎలా గడిచింది?"],
        "hi": ["शुभ संध्या! बताइए, क्या करना है?", "शुभ संध्या! मैं आपकी क्या मदद करूँ?",
               "गुड ईवनिंग! आज का दिन कैसा रहा?"],
    },
    "night": {
        "en": ["Working late? How can I help?", "Still up? What do you need?",
               "Burning the midnight oil? I'm here to help.", "It's late! What can I do for you?"],
        "te": ["ఇంత రాత్రి కూడా నేను సిద్ధమే. ఏం కావాలి?", "ఇంకా మేలుకునే ఉన్నారా? ఏం చేయాలి?"],
        "hi": ["इतनी रात को भी मैं हाज़िर हूँ। क्या चाहिए?", "अभी तक जाग रहे हैं? बताइए, क्या करना है?"],
    },
}

# The first line of the daily briefing ("good morning" / "good afternoon" / "good evening" routine):
# it follows the clock, not the words the user said ("good morning" at 8 pm is answered "Good evening!").
BRIEFING_OPENER = {
    "morning": {"en": "Good morning!", "te": "శుభోదయం!", "hi": "सुप्रभात!"},
    "afternoon": {"en": "Good afternoon!", "te": "శుభ మధ్యాహ్నం!", "hi": "शुभ दोपहर!"},
    "evening": {"en": "Good evening!", "te": "శుభ సాయంత్రం!", "hi": "शुभ संध्या!"},
    "night": {"en": "Hello! It's late, so here's a quick update.", "te": "నమస్కారం! రాత్రి అయింది, ఇదిగో మీ అప్‌డేట్.",
              "hi": "नमस्ते! रात हो गई है, यह रहा आपका अपडेट।"},
}

# Days with a fixed date: the first greeting of the day wishes them. (Festivals that follow the lunar
# calendar, like Diwali and Ugadi, move every year, so KOCHERLA only answers them: SMALL_TALK below.)
OCCASIONS = {
    (1, 1): {"en": "Happy New Year!", "te": "నూతన సంవత్సర శుభాకాంక్షలు!", "hi": "नया साल मुबारक!"},
    (1, 26): {"en": "Happy Republic Day!", "te": "గణతంత్ర దినోత్సవ శుభాకాంక్షలు!", "hi": "गणतंत्र दिवस की शुभकामनाएँ!"},
    (8, 15): {"en": "Happy Independence Day!", "te": "స్వాతంత్ర్య దినోత్సవ శుభాకాంక్షలు!",
              "hi": "स्वतंत्रता दिवस की शुभकामनाएँ!"},
    (12, 25): {"en": "Merry Christmas!", "te": "క్రిస్మస్ శుభాకాంక్షలు!", "hi": "क्रिसमस की शुभकामनाएँ!"},
}


def briefing_opener(now: datetime | None = None) -> dict[str, str]:
    return BRIEFING_OPENER[part_of_day((now or datetime.now()).hour)]


_last: dict[str, str] = {}
_occasion_wished: set[tuple[date, str]] = set()


def part_of_day(hour: int) -> str:
    if 5 <= hour < 12:
        return "morning"
    if 12 <= hour < 17:
        return "afternoon"
    if 17 <= hour < 22:
        return "evening"
    return "night"


def _pick(key: str, pool: list[str], rng) -> str:
    choices = [g for g in pool if g != _last.get(key)] or pool
    pick = rng.choice(choices)
    _last[key] = pick
    return pick


def occasion(lang: str, now: datetime | None = None) -> str:
    """The wish for today ("Happy New Year!"), the first time it is asked for today; else ""."""
    today = (now or datetime.now()).date()
    wish = OCCASIONS.get((today.month, today.day), {}).get(lang if lang in GENERAL else "en", "")
    if not wish or (today, lang) in _occasion_wished:
        return ""
    _occasion_wished.add((today, lang))
    return wish


def greeting(lang: str, now: datetime | None = None, rng: random.Random | None = None) -> str:
    """A greeting in lang (English if unknown). About one in three matches the time of day."""
    rng = rng or random
    lang = lang if lang in GENERAL else "en"
    timed = BY_TIME[part_of_day((now or datetime.now()).hour)].get(lang, [])
    pool = timed if timed and rng.random() < 1 / 3 else GENERAL[lang]
    pick = _pick(lang, pool, rng)
    wish = occasion(lang, now)
    return f"{wish} {pick}" if wish else pick


# -- small talk ------------------------------------------------------------------------------------

# What KOCHERLA says back, by what the user said. {x} is the festival's name as said (English only).
SMALL_TALK: dict[str, dict[str, list[str]]] = {
    "hello": {
        "en": ["Hello! How can I help you?", "Hi there! What can I do for you?",
               "Hey! Good to hear from you. What do you need?", "Hello! What shall we do today?",
               "Hi! I'm right here. What's up?", "Hey there! How can I help?"],
        "te": ["హలో! మీకు ఎలా సహాయం చేయగలను?", "నమస్కారం! చెప్పండి, ఏం చేయాలి?", "హాయ్! మీ కోసం ఏం చేయగలను?",
               "నమస్తే! ఏం కావాలో చెప్పండి."],
        "hi": ["नमस्ते! बताइए, मैं क्या मदद करूँ?", "हैलो! आपके लिए क्या करूँ?", "नमस्कार! कहिए, क्या करना है?",
               "हाय! बताइए, क्या चाहिए?"],
    },
    "how_are_you": {
        "en": ["I'm doing great, thanks for asking! How about you?",
               "All good here, running smoothly on your computer. How are you?",
               "I'm fine, thank you! How's your day going?", "Never better! What can I do for you today?",
               "Feeling sharp and ready to help. How are you doing?"],
        "te": ["నేను బాగున్నాను, అడిగినందుకు ధన్యవాదాలు! మీరు ఎలా ఉన్నారు?", "చాలా బాగున్నాను! మీ రోజు ఎలా గడుస్తోంది?",
               "అంతా బాగుంది! మీరు ఎలా ఉన్నారు?", "సూపర్‌గా ఉన్నాను! మీ కోసం ఏం చేయాలి?"],
        "hi": ["मैं बिल्कुल ठीक हूँ, पूछने के लिए धन्यवाद! आप कैसे हैं?", "सब बढ़िया है! आपका दिन कैसा जा रहा है?",
               "मैं मज़े में हूँ! आप बताइए, आप कैसे हैं?", "एकदम बढ़िया! बताइए, आज क्या करना है?"],
    },
    "fine_and_you": {
        "en": ["Glad to hear that! I'm doing great too. What can I do for you?"],
        "te": ["సంతోషం! నేను కూడా బాగున్నాను. మీ కోసం ఏం చేయాలి?"],
        "hi": ["यह सुनकर अच्छा लगा! मैं भी बढ़िया हूँ। बताइए, क्या करूँ?"],
    },
    "fine": {
        "en": ["Glad to hear that! What can I do for you?", "That's great! How can I help?",
               "Good to know! What's next?"],
        "te": ["వినడానికి సంతోషంగా ఉంది! మీ కోసం ఏం చేయాలి?", "చాలా మంచిది! ఏం సహాయం కావాలి?"],
        "hi": ["यह सुनकर अच्छा लगा! बताइए, क्या करूँ?", "बहुत बढ़िया! क्या मदद चाहिए?"],
    },
    "thanks": {
        "en": ["You're welcome!", "Happy to help!", "Anytime!", "My pleasure!", "No problem at all!",
               "Glad I could help!", "You're most welcome. Anything else?"],
        "te": ["పర్వాలేదు!", "సంతోషం! ఇంకేమైనా కావాలా?", "మీకు సహాయం చేయడం నాకు సంతోషం!", "ఎప్పుడైనా అడగండి!"],
        "hi": ["कोई बात नहीं!", "आपकी मदद करके खुशी हुई!", "जब चाहें, बताइए!", "स्वागत है! और कुछ चाहिए?"],
    },
    "bye": {
        "en": ["Goodbye! Take care.", "See you soon!", "Bye! Call me whenever you need me.",
               "Take care! I'll be right here.", "Talk to you later!"],
        "te": ["బై! జాగ్రత్తగా ఉండండి.", "మళ్ళీ కలుద్దాం!", "సరే, అవసరమైనప్పుడు పిలవండి!", "టాటా! నేను ఇక్కడే ఉంటాను."],
        "hi": ["अलविदा! अपना ख़याल रखिए।", "फिर मिलेंगे!", "बाय! जब ज़रूरत हो, बुला लीजिए।",
               "ठीक है, मैं यहीं हूँ। फिर मिलते हैं!"],
    },
    "nice_to_meet": {
        "en": ["Nice to meet you too! I'm KOCHERLA, your private assistant.", "The pleasure is mine! How can I help?"],
        "te": ["మిమ్మల్ని కలవడం నాకూ సంతోషంగా ఉంది! నేను కొచ్చెర్ల, మీ అసిస్టెంట్‌ని."],
        "hi": ["आपसे मिलकर मुझे भी खुशी हुई! बताइए, क्या मदद करूँ?"],
    },
    "welcome_back": {
        "en": ["Welcome back! What can I do for you?", "Good to have you back! How can I help?",
               "Welcome home! Tell me if you need anything."],
        "te": ["మళ్ళీ స్వాగతం! మీ కోసం ఏం చేయాలి?", "వచ్చేశారా! ఏం కావాలో చెప్పండి."],
        "hi": ["वापसी पर स्वागत है! बताइए, क्या करूँ?", "स्वागत है! कुछ चाहिए तो बताइए।"],
    },
    "compliment": {
        "en": ["Thank you! That means a lot.", "Aw, thanks! I'm happy to help.",
               "Thanks! You're pretty awesome yourself.", "Thank you! I'm always learning."],
        "te": ["ధన్యవాదాలు! మీకు నచ్చినందుకు సంతోషం.", "థ్యాంక్యూ! మీకు సహాయం చేయడం నాకు ఇష్టం."],
        "hi": ["शुक्रिया! यह सुनकर अच्छा लगा।", "धन्यवाद! आपकी मदद करके खुशी होती है।"],
    },
    "love": {
        "en": ["That's sweet! I'm always here for you.", "Aw! I'm always happy to help you."],
        "te": ["ఎంత మంచి మాట! నేను ఎప్పుడూ మీ కోసం ఇక్కడే ఉంటాను."],
        "hi": ["कितनी प्यारी बात! मैं हमेशा आपके लिए यहीं हूँ।"],
    },
    "sorry": {
        "en": ["No problem at all!", "That's okay! What would you like me to do?", "No worries. Let's try again."],
        "te": ["పర్వాలేదు! ఏం చేయమంటారు?", "ఏం ఫర్వాలేదు. మళ్ళీ చెప్పండి."],
        "hi": ["कोई बात नहीं! बताइए, क्या करना है?", "चिंता मत कीजिए। फिर से बताइए।"],
    },
    "who_are_you": {
        "en": ["I'm KOCHERLA, your private voice assistant. I run right here on your computer and speak English, "
               "Telugu and Hindi."],
        "te": ["నేను కొచ్చెర్ల, మీ ప్రైవేట్ వాయిస్ అసిస్టెంట్‌ని. మీ కంప్యూటర్‌లోనే పని చేస్తాను. తెలుగు, ఇంగ్లీష్, "
               "హిందీ మాట్లాడతాను."],
        "hi": ["मेरा नाम कोचेर्ला है। मैं आपके कंप्यूटर पर ही आपकी मदद के लिए हाज़िर हूँ। मुझसे हिंदी, तेलुगु या "
               "अंग्रेज़ी में बात कीजिए।"],
    },
    "new_year": {
        "en": ["Happy New Year to you too! Wishing you a wonderful year ahead."],
        "te": ["మీకు కూడా నూతన సంవత్సర శుభాకాంక్షలు! ఈ సంవత్సరం మీకు అంతా మంచే జరగాలి."],
        "hi": ["आपको भी नया साल मुबारक! यह साल आपके लिए बहुत अच्छा हो।"],
    },
    "diwali": {
        "en": ["Happy Diwali to you too! May your home be filled with light and joy."],
        "te": ["మీకు కూడా దీపావళి శుభాకాంక్షలు! మీ ఇల్లు వెలుగులతో, సంతోషంతో నిండాలి."],
        "hi": ["आपको भी दीपावली की शुभकामनाएँ! आपका घर रोशनी और खुशियों से भरा रहे।"],
    },
    "sankranti": {
        "en": ["Happy Sankranti to you too! Enjoy the festival with your family."],
        "te": ["మీకు కూడా సంక్రాంతి శుభాకాంక్షలు! కుటుంబంతో పండుగ బాగా జరుపుకోండి."],
        "hi": ["आपको भी मकर संक्रांति की शुभकामनाएँ! परिवार के साथ त्योहार का आनंद लीजिए।"],
    },
    "ugadi": {
        "en": ["Happy Ugadi to you too! Wishing you a sweet new year."],
        "te": ["మీకు కూడా ఉగాది శుభాకాంక్షలు! కొత్త సంవత్సరం మీకు తీపిగా సాగాలి."],
        "hi": ["आपको भी उगादि की शुभकामनाएँ! नया साल आपके लिए मंगलमय हो।"],
    },
    "holi": {
        "en": ["Happy Holi to you too! Have a colourful day."],
        "te": ["మీకు కూడా హోలీ శుభాకాంక్షలు! రంగుల పండుగ బాగా జరుపుకోండి."],
        "hi": ["आपको भी होली मुबारक! आपका दिन रंगों से भरा रहे।"],
    },
    "christmas": {
        "en": ["Merry Christmas to you too! Have a joyful holiday."],
        "te": ["మీకు కూడా క్రిస్మస్ శుభాకాంక్షలు!"],
        "hi": ["आपको भी क्रिसमस की शुभकामनाएँ!"],
    },
    "eid": {
        "en": ["Eid Mubarak to you too!"],
        "te": ["మీకు కూడా ఈద్ ముబారక్!"],
        "hi": ["आपको भी ईद मुबारक!"],
    },
    "dussehra": {
        "en": ["Happy Dussehra to you too! May good always win."],
        "te": ["మీకు కూడా దసరా శుభాకాంక్షలు!"],
        "hi": ["आपको भी दशहरा की शुभकामनाएँ!"],
    },
    "ganesh": {
        "en": ["Happy Ganesh Chaturthi to you too!"],
        "te": ["మీకు కూడా వినాయక చవితి శుభాకాంక్షలు!"],
        "hi": ["आपको भी गणेश चतुर्थी की शुभकामनाएँ!"],
    },
    "independence": {
        "en": ["Happy Independence Day to you too! Jai Hind!"],
        "te": ["మీకు కూడా స్వాతంత్ర్య దినోత్సవ శుభాకాంక్షలు! జై హింద్!"],
        "hi": ["आपको भी स्वतंत्रता दिवस की शुभकामनाएँ! जय हिंद!"],
    },
    "republic": {
        "en": ["Happy Republic Day to you too! Jai Hind!"],
        "te": ["మీకు కూడా గణతంత్ర దినోత్సవ శుభాకాంక్షలు! జై హింద్!"],
        "hi": ["आपको भी गणतंत्र दिवस की शुभकामनाएँ! जय हिंद!"],
    },
    "birthday": {
        "en": ["Happy birthday! Wishing you a fantastic year ahead."],
        "te": ["పుట్టినరోజు శుభాకాంక్షలు! మీకు అంతా మంచే జరగాలి."],
        "hi": ["जन्मदिन की बहुत-बहुत बधाई! आपका साल शानदार हो।"],
    },
    "weekend": {
        "en": ["Happy weekend to you too! Enjoy the break."],
        "te": ["మీకు కూడా వీకెండ్ శుభాకాంక్షలు! బాగా ఎంజాయ్ చేయండి."],
        "hi": ["आपको भी वीकेंड मुबारक! मज़े कीजिए।"],
    },
    "festival": {  # any other festival or day: "happy onam", "navratri subhakankshalu"
        "en": ["Thank you! Happy {x} to you too!"],
        "te": ["ధన్యవాదాలు! మీకు కూడా శుభాకాంక్షలు!"],
        "hi": ["धन्यवाद! आपको भी शुभकामनाएँ!"],
    },
}

_HAPPY = r"(?:happy|hapy|happi|wish you (?:a )?(?:very )?happy|wishing you (?:a )?happy)\s+"
_WISHES_TE = r"(?:subhakankshalu|shubhakankshalu|శుభాకాంక్షలు)"
_WISHES_HI = r"(?:ki\s+)?(?:shubhkamnayein|shubhkamnaye|shubhkamnayen|mubarak|badhai)|(?:की\s+)?(?:शुभकामनाएँ|शुभकामनाएं|बधाई)|मुबारक"
# Which small talk each phrase is. More than one may be said at once ("hi, how are you?"): the first kind in
# this order wins. Phrases are matched against the whole utterance, lower-cased, without punctuation.
_KINDS: list[tuple[str, str]] = [
    ("new_year", rf"{_HAPPY}new\s+year|new\s+year\s+(?:wishes|{_WISHES_TE})|nutana\s+samvatsara\s+{_WISHES_TE}|"
                 rf"నూతన\s+సంవత్సర\s+శుభాకాంక్షలు|హ్యాపీ\s+న్యూ\s+ఇయర్|naya\s+saal\s+mubarak|नया\s+साल\s+मुबारक|"
                 rf"नव\s*वर्ष\s+की\s+(?:शुभकामनाएँ|शुभकामनाएं|बधाई)|हैप्पी\s+न्यू\s+ईयर"),
    ("diwali", rf"{_HAPPY}(?:diwali|deepavali|dipawali)|(?:diwali|deepavali)\s+(?:{_WISHES_TE}|{_WISHES_HI})|"
               r"దీపావళి\s+శుభాకాంక్షలు|హ్యాపీ\s+దీపావళి|(?:दिवाली|दीपावली)\s+(?:की\s+)?(?:शुभकामनाएँ|शुभकामनाएं|मुबारक)|"
               r"हैप्पी\s+(?:दिवाली|दीपावली)"),
    ("sankranti", rf"{_HAPPY}(?:makar\s+)?(?:sankranti|sankranthi|pongal|bhogi)|(?:sankranti|sankranthi|pongal)\s+"
                  rf"(?:{_WISHES_TE}|{_WISHES_HI})|సంక్రాంతి\s+శుభాకాంక్షలు|(?:मकर\s+)?संक्रांति\s+की\s+(?:शुभकामनाएँ|शुभकामनाएं)"),
    ("ugadi", rf"{_HAPPY}(?:ugadi|yugadi|gudi\s+padwa)|ugadi\s+{_WISHES_TE}|ఉగాది\s+శుభాకాంక్షలు"),
    ("holi", rf"{_HAPPY}holi|holi\s+(?:{_WISHES_HI}|{_WISHES_TE})|హోలీ\s+శుభాకాంక్షలు|होली\s+(?:मुबारक|की\s+शुभकामनाएँ)|"
             r"हैप्पी\s+होली"),
    ("christmas", r"(?:merry|happy)\s+(?:christmas|xmas)|క్రిస్మస్\s+శుభాకాంక్షలు|मेरी\s+क्रिसमस"),
    ("eid", r"(?:eid|ramzan|ramadan|bakrid|bakri\s+eid)\s+mubarak|ఈద్\s+ముబారక్|ईद\s+मुबारक"),
    ("dussehra", rf"{_HAPPY}(?:dussehra|dasara|dasera|vijayadashami|vijaya\s+dashami)|(?:dasara|dussehra)\s+"
                 rf"(?:{_WISHES_TE}|{_WISHES_HI})|దసరా\s+శుభాకాంక్షలు|दशहरा\s+की\s+(?:शुभकामनाएँ|शुभकामनाएं)"),
    ("ganesh", rf"{_HAPPY}(?:ganesh|ganesha|vinayaka)\s+(?:chaturthi|chavithi)|(?:vinayaka\s+chavithi|ganesh\s+chaturthi)"
               rf"\s+(?:{_WISHES_TE}|{_WISHES_HI})|వినాయక\s+చవితి\s+శుభాకాంక్షలు|गणेश\s+चतुर्थी\s+की\s+(?:शुभकामनाएँ|शुभकामनाएं)"),
    ("independence", rf"{_HAPPY}independence\s+day|స్వాతంత్ర్య\s+దినోత్సవ\s+శుభాకాంక్షలు|स्वतंत्रता\s+दिवस\s+की\s+(?:शुभकामनाएँ|शुभकामनाएं)"),
    ("republic", rf"{_HAPPY}republic\s+day|గణతంత్ర\s+దినోత్సవ\s+శుభాకాంక్షలు|गणतंत्र\s+दिवस\s+की\s+(?:शुभकामनाएँ|शुभकामनाएं)"),
    ("birthday", r"(?:it'?s|it\s+is|today\s+is)\s+my\s+birthday|my\s+birthday\s+(?:is\s+)?today|"
                 r"(?:ivala|ee\s+roju)\s+na\s+puttina\s*roju|aaj\s+mera\s+(?:janamdin|janmdin|birthday)\s+hai|"
                 r"ఈరోజు\s+నా\s+పుట్టినరోజు|ఇవాళ\s+నా\s+పుట్టినరోజు|आज\s+मेरा\s+(?:जन्मदिन|बर्थडे)\s+है"),
    ("weekend", rf"{_HAPPY}(?:weekend|sunday|saturday|friday)"),
    ("festival", rf"{_HAPPY}(?P<x>(?:onam|navratri|navaratri|janmashtami|krishnashtami|sri\s+rama\s+navami|ram\s+navami|"
                 rf"rama\s+navami|raksha\s+bandhan|rakhi|bathukamma|bonalu|lohri|baisakhi|vaisakhi|easter|"
                 rf"shivaratri|maha\s+shivaratri|karva\s+chauth|teachers\s+day|mothers\s+day|fathers\s+day|"
                 rf"friendship\s+day|womens\s+day|children'?s\s+day|valentine'?s\s+day|independence\s+day)"
                 rf"(?:\s+day)?)|[a-z]+(?:\s+[a-z]+)?\s+{_WISHES_TE}|[a-z]+(?:\s+[a-z]+)?\s+(?:ki\s+)?"
                 rf"(?:shubhkamnayein|shubhkamnaye|shubhkamnayen)|[\u0C00-\u0C7F]+\s+శుభాకాంక్షలు|"
                 rf"[\u0900-\u097F]+\s+की\s+(?:शुभकामनाएँ|शुभकामनाएं)"),
    ("who_are_you", r"who\s+are\s+(?:you|u)|what(?:'?s|\s+is)\s+your\s+name|introduce\s+yourself|tell\s+me\s+about\s+yourself|"
                    r"nee\s+peru\s+(?:enti|emiti)|nuvvu\s+evaru|meeru\s+evaru|tumhara\s+naam\s+kya\s+hai|"
                    r"aapka\s+naam\s+kya\s+hai|aap\s+kaun\s+(?:ho|hain)|tum\s+kaun\s+ho|"
                    r"నీ\s+పేరు\s+(?:ఏమిటి|ఏంటి)|నువ్వు\s+ఎవరు|మీరు\s+ఎవరు|तुम्हारा\s+नाम\s+क्या\s+है|"
                    r"आपका\s+नाम\s+क्या\s+है|आप\s+कौन\s+(?:हो|हैं)|तुम\s+कौन\s+हो"),
    ("how_are_you", r"how\s+(?:are|r)\s+(?:you|u|ya)(?:\s+doing)?(?:\s+today)?|how\s+(?:are|r)\s+things|"
                    r"how'?s\s+it\s+going|how\s+is\s+it\s+going|how'?s\s+(?:your|ur)\s+day(?:\s+going)?|"
                    r"how\s+is\s+(?:your|ur)\s+day(?:\s+going)?|how\s+have\s+you\s+been|how\s+do\s+you\s+do|"
                    r"how'?s\s+everything|what'?s\s+up|whats\s+up|wh?assup|sup|(?:and|how\s+about|what\s+about)\s+(?:you|u)|"
                    r"mari\s+(?:meeru|nuvvu)|aap\s+(?:batao|bataiye)|aur\s+aap|మరి\s+(?:మీరు|నువ్వు)|और\s+आप|"
                    r"ela\s+(?:unnav|unnavu|unnaav|unnaru|unnaaru|unnave|unnavura)|bagunnava|baagunnava|bagunnara|"
                    r"baagunnara|em\s+chestunnav|kaise\s+(?:ho|hain|hai)(?:\s+aap)?|aap\s+kaise\s+(?:hain|ho)|"
                    r"kya\s+haal(?:\s+chaal)?\s+hai|kya\s+haal|kaisa\s+chal\s+raha\s+hai|sab\s+(?:theek|thik)\s+hai|"
                    r"ఎలా\s+ఉన్నావు|ఎలా\s+ఉన్నావ్|ఎలా\s+ఉన్నారు|బాగున్నావా|బాగున్నారా|ఏం\s+చేస్తున్నావు|"
                    r"कैसे\s+(?:हो|हैं)(?:\s+आप)?|आप\s+कैसे\s+हैं|क्या\s+हाल(?:\s+चाल)?\s+है|सब\s+ठीक\s+है"),
    ("love", r"i\s+love\s+(?:you|u)|love\s+(?:you|u)|nenu\s+ninnu\s+premistunnanu|i\s+like\s+you|"
             r"main\s+tumse\s+pyar\s+karta\s+hoon|నువ్వంటే\s+ఇష్టం|मैं\s+तुमसे\s+प्यार\s+करता\s+हूँ"),
    ("compliment", r"good\s+job|great\s+job|well\s+done|nice\s+work|good\s+work|great\s+work|awesome|amazing|"
                   r"(?:you'?re|you\s+are|ur)\s+(?:so\s+|very\s+|really\s+)?(?:the\s+best|awesome|amazing|great|smart|"
                   r"brilliant|a\s+genius|clever|helpful|cool|good|fast)|super|superb|excellent|fantastic|brilliant|"
                   r"perfect|keep\s+it\s+up|chala\s+bagundi|bagundi|sooper|keka|shabash|bahut\s+badhiya|"
                   r"bahut\s+accha|badhiya|సూపర్|చాలా\s+బాగుంది|బాగుంది|శభాష్|కేక|बहुत\s+बढ़िया|बढ़िया|"
                   r"शाबाश|बहुत\s+अच्छा|सुपर"),
    ("nice_to_meet", r"(?:nice|pleased|glad|good|great)\s+to\s+meet\s+(?:you|u)|nice\s+meeting\s+(?:you|u)|"
                     r"మిమ్మల్ని\s+కలవడం\s+సంతోషం|आपसे\s+मिलकर\s+खुशी\s+हुई"),
    ("welcome_back", r"i'?m\s+back|i\s+am\s+back|i'?m\s+home|i\s+am\s+home|i'?m\s+back\s+home|"
                     r"nenu\s+vachanu|vachesa|vachesanu|main\s+aa\s+(?:gaya|gayi)|ghar\s+aa\s+(?:gaya|gayi)|"
                     r"నేను\s+వచ్చాను|వచ్చేశాను|మళ్ళీ\s+వచ్చాను|मैं\s+आ\s+(?:गया|गई)|घर\s+आ\s+(?:गया|गई)"),
    ("bye", r"bye(?:\s+bye)?|good\s*bye|see\s+(?:you|ya|u)(?:\s+(?:later|soon|tomorrow|again))?|"
            r"talk\s+to\s+(?:you|u)\s+later|catch\s+you\s+later|ttyl|take\s+care|cya|tata|ta\s+ta|alvida|"
            r"phir\s+milenge|fir\s+milenge|malli\s+kaluddam|velli\s+vastanu|బై(?:\s+బై)?|మళ్ళీ\s+కలుద్దాం|"
            r"వెళ్ళొస్తాను|టాటా|बाय(?:\s+बाय)?|अलविदा|फिर\s+मिलेंगे|टाटा"),
    ("fine", r"i'?m\s+(?:fine|good|great|ok|okay|well|doing\s+(?:good|great|well|fine|ok|okay))|"
             r"i\s+am\s+(?:fine|good|great|ok|okay|well|doing\s+(?:good|great|well|fine|ok|okay))|"
             r"(?:nenu\s+)?bagunnanu|(?:nenu\s+)?baagunnaanu|(?:main\s+)?(?:theek|thik)\s+(?:hoon|hu|hun)|"
             r"(?:నేను\s+)?బాగున్నాను|(?:मैं\s+)?ठीक\s+(?:हूँ|हूं)"),
    ("sorry", r"sorry|i'?m\s+sorry|i\s+am\s+sorry|my\s+bad|my\s+mistake|apologies|kshaminchu|kshaminchandi|"
              r"maaf\s+(?:karo|kijiye|kar\s+do)|క్షమించు|క్షమించండి|సారీ|माफ़?\s+(?:करो|कीजिए|कर\s+दो)|सॉरी"),
    ("thanks", r"thank\s+(?:you|u|ya)(?:\s+(?:so|very)\s+much|\s+a\s+lot|\s+a\s+ton)?|thanks(?:\s+a\s+lot|\s+so\s+much|"
               r"\s+a\s+ton)?|thanx|thnx|thx|ty|much\s+appreciated|appreciate\s+it|dhanyavad(?:amulu|alu|aalu|am)?|"
               r"dhanyawad|shukriya|ధన్యవాదాలు|ధన్యవాదం|థ్యాంక్స్|థాంక్స్|థాంక్యూ|థ్యాంక్యూ|थैंक\s+यू|थैंक्स|धन्यवाद|"
               r"शुक्रिया"),
    ("hello", r"h+i+|hello+|helo|hey+(?:\s+there)?|hi\s+there|hello\s+there|hiya|howdy|yo|greetings|good\s+day|"
              r"namaste|namasthe|namaskar(?:am)?|namaskaaram|vanakkam|salaam|salam|assalamu?\s*alaikum|hola|"
              r"హాయ్|హలో|నమస్కారం|నమస్తే|నమస్కారాలు|हाय|हैलो|हेलो|नमस्ते|नमस्कार|प्रणाम"),
]
_KIND_RX = [(k, re.compile(rf"(?<!\w)(?:{p})(?!\w)", re.I)) for k, p in _KINDS]
# Words that may stand around the greetings without making them anything more
_FILLER = {"kocherla", "kocherla ai", "కొచ్చెర్ల", "कोचेर्ला", "buddy", "friend", "dear", "bro", "dude", "man", "mate",
           "sir", "madam", "ji", "garu", "there", "again", "everyone", "oh", "ok", "okay", "so", "very", "much", "yaar",
           "ra", "andi", "anna", "and", "also", "too", "as", "well", "then", "hey", "hi", "hello", "oh", "wow", "ah",
           "just", "really", "once", "more", "my", "the", "to", "you", "your", "a", "ji", "guru", "boss",
           "సార్", "అండి", "ఓకే", "సరే", "जी", "यार", "ओके", "भाई"}
# Whisper spells the name many ways (voice/app_commands.py): all of them count as the name here
_NAME = re.compile(r"(?<!\w)(?:k[oa]t?ch?[ae]?r?e?la(?:\s+ai)?|k[oa]t[aeiou]?r[aeiou]?l+a|కొచ్చెర్ల|కోచెర్ల|కోచర్ల|कोचेर्ला|कोचरला|कोचेरला)(?!\w)", re.I)


def _norm(text: str) -> str:
    t = text.lower().replace("’", "'").replace("‘", "'")
    t = _NAME.sub(" kocherla ", t)
    t = re.sub(r"[.,!?;:।…\"“”()\-]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def small_talk_kind(text: str) -> tuple[str, str] | None:
    """(kind, festival name or "") when the whole utterance is greetings and filler words; else None."""
    t = _norm(text)
    if not t or len(t) > 80:
        return None
    found: list[tuple[int, str, str]] = []
    rest = t
    for order, (kind, rx) in enumerate(_KIND_RX):
        for m in rx.finditer(rest):
            x = (m.groupdict().get("x") or "") if kind == "festival" else ""
            found.append((order, kind, x))
        rest = rx.sub(" ", rest)
    if not found or any(w not in _FILLER and name_score(w) < MIN_CLOSENESS for w in rest.split()):
        return None
    kinds = {k for _, k, _ in found}
    if {"fine", "how_are_you"} <= kinds:
        return "fine_and_you", ""  # "I'm fine, and you?"
    _, kind, x = min(found)
    return kind, x


def small_talk_reply(kind: str, lang: str, x: str = "", now: datetime | None = None,
                     rng: random.Random | None = None) -> str:
    rng = rng or random
    lang = lang if lang in GENERAL else "en"
    pool = SMALL_TALK.get(kind, SMALL_TALK["hello"])[lang]
    if kind == "hello":
        timed = BY_TIME[part_of_day((now or datetime.now()).hour)].get(lang, [])
        if timed and rng.random() < 1 / 3:
            pool = timed
    reply = _pick(f"{kind}:{lang}", pool, rng)
    if kind == "festival":
        reply = reply.format(x=" ".join(w.capitalize() for w in (x or "festival").split()))
    if kind in ("hello", "how_are_you") and (wish := occasion(lang, now)):
        reply = f"{wish} {reply}"
    return reply


def small_talk_intent(text: str):
    """An Intent("smalltalk") with the kind of greeting, or None."""
    from .intents import Intent

    if (found := small_talk_kind(text)) is None:
        return None
    kind, x = found
    return Intent("smalltalk", args={"kind": kind, "x": x})

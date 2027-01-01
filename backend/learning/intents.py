"""Spoken requests for the word of the day, the vocabulary quiz and the pronunciation coach: English, Telugu and Hindi,
in their own script or in Latin letters."""
from __future__ import annotations

import re

_ASK = r"(?:(?:can|could|will|would)\s+you\s+)?(?:please\s+)?"
_END = r"(?:\s+(?:please|now|kocherla|for\s+me))*"
_W = r"(?P<w>[a-z][a-z'\-]*(?:\s+[a-z][a-z'\-]*){0,2}?)"
_THE = r"(?:the\s+)?(?:english\s+)?(?:word\s+|name\s+)?"
_WELL = r"(?:\s+(?:correctly|properly|right|well|the\s+right\s+way|in\s+english|clearly))?"


def _rx(*bodies: str) -> re.Pattern:
    return re.compile("^(?:" + "|".join(bodies) + ")$", re.I)


# "another word for big" is a question for the dictionary, so nothing may follow
TODAY = _rx(
    rf"{_ASK}(?:(?:what(?:'s|\s+is|\s+was)|tell\s+me|give\s+me|say)\s+)?(?:the\s+|a\s+|an\s+|today'?s\s+|my\s+)*(?:(?:new|english|vocabulary)\s+)*word\s+(?:of|for)\s+(?:the\s+day|today){_END}",
    rf"{_ASK}(?:(?:what(?:'s|\s+is)|tell\s+me|give\s+me)\s+)?today'?s\s+(?:(?:new|english|vocabulary)\s+)*word{_END}",
    r"(?:ee\s*roju|eeroju|ivala)\s+(?:(?:kotha|kotta|english)\s+)*(?:word|padam)(?:\s+(?:enti|emiti|cheppu|cheppandi|ento))?",
    r"(?:ఈ\s*రోజు|ఇవాళ|నేటి)\s*(?:(?:కొత్త|ఇంగ్లీష్|ఇంగ్లీషు|ఆంగ్ల)\s*)*(?:పదం|వర్డ్)\s*(?:ఏమిటి|ఏంటి|చెప్పు|చెప్పండి)?",
    r"aaj\s+k[aei]\s+(?:(?:naya|english|angrezi)\s+)*(?:word|shabd)(?:\s+(?:kya\s+hai|batao|bataiye|bolo))?",
    r"आज\s*का\s*(?:(?:नया|इंग्लिश|अंग्रेज़ी|अंग्रेजी)\s*)*(?:शब्द|वर्ड)\s*(?:क्या\s*है|बताओ|बताइए|बोलो)?")
ANOTHER = _rx(
    rf"{_ASK}(?:(?:teach|tell|give|show)\s+me|i\s+want(?:\s+to\s+(?:learn|know))?|let'?s\s+learn|learn)\s+(?:a|an|one|another|some)(?:\s+(?:more|new|english|vocabulary|useful))*\s+words?{_END}",
    rf"{_ASK}(?:another|one\s+more|next|a\s+new|new)\s+(?:(?:new|english)\s+)*word{_END}",
    r"(?:(?:oka|inko|inkoka|maro)\s+)?(?:(?:kotha|kotta|english)\s+)+(?:word|padam)\s+(?:cheppu|cheppandi|nerpu|nerpinchu)|(?:inko|inkoka|maro)\s+(?:word|padam)(?:\s+(?:cheppu|nerpu))?",
    r"(?:(?:ఒక|ఇంకో|మరో)\s*)?(?:(?:కొత్త|ఇంగ్లీష్|ఇంగ్లీషు|ఆంగ్ల)\s*)+(?:పదం|వర్డ్)\s*(?:చెప్పు|చెప్పండి|నేర్పు|నేర్పించు)|(?:ఇంకో|మరో)\s*(?:పదం|వర్డ్)\s*(?:చెప్పు|నేర్పు)?",
    r"(?:(?:ek|aur\s+ek)\s+)?(?:(?:naya|english|angrezi)\s+)+(?:word|shabd)\s+(?:batao|bataiye|sikhao|bolo)|(?:ek\s+aur|aur\s+ek)\s+(?:word|shabd)(?:\s+(?:batao|sikhao))?",
    r"(?:(?:एक|और\s*एक)\s*)?(?:(?:नया|इंग्लिश|अंग्रेज़ी|अंग्रेजी)\s*)+(?:शब्द|वर्ड)\s*(?:बताओ|बताइए|सिखाओ|बोलो)|(?:एक\s*और|और\s*एक)\s*(?:शब्द|वर्ड)\s*(?:बताओ|सिखाओ)?")
_KIND = r"(?:(?:new|another|more|english|vocabulary|vocab|words?|language|quick|short|little|my)\s+)*"
QUIZ = _rx(
    rf"{_ASK}(?:quiz|test)\s+me(?:\s+(?:again|on\s+(?:{_KIND}(?:words|vocabulary|english)|english|vocabulary)|in\s+english))?{_END}",
    rf"{_ASK}(?:test|check)\s+my\s+(?:english\s+)?(?:vocabulary|english|words|word\s+power){_END}",
    rf"{_ASK}ask\s+me\s+(?:a\s+(?:quiz|question)|(?:some|five|5)\s+(?:english\s+)?(?:words|questions)|(?:my|the)\s+(?:quiz|words)){_END}",
    rf"{_ASK}(?:(?:start|begin|play|do|open|take|have|give\s+me|let'?s\s+(?:do|play|start|have|take)|i\s+want(?:\s+to\s+(?:do|take|play))?)\s+)?(?:a\s+|an\s+|the\s+|one\s+)?{_KIND}quiz(?:\s+(?:time|game|again))?{_END}",
    r"(?:nannu\s+|naaku\s+)?(?:(?:oka|english|vocabulary)\s+)*quiz\s+(?:adugu|adugandi|pettu|start\s+(?:chey|cheyyi|cheyi)|modalu\s*pettu|cheyyi|chey)",
    r"(?:నన్ను\s*|నాకు\s*)?(?:(?:ఒక|ఇంగ్లీష్|ఇంగ్లీషు)\s*)*క్విజ్\s*(?:అడుగు|అడగండి|పెట్టు|పెట్టండి|మొదలుపెట్టు|మొదలు\s*పెట్టు|స్టార్ట్\s*(?:చేయి|చెయ్యి)|చేయి|చెయ్యి)?",
    r"(?:mera\s+|mujhse\s+)?(?:(?:ek|english)\s+)*quiz\s+(?:lo|karo|khelo|khelte\s+hain|shuru\s+karo|pucho|poocho)",
    r"(?:मेरा\s*|मुझसे\s*)?(?:(?:एक|इंग्लिश|अंग्रेज़ी|अंग्रेजी)\s*)*(?:क्विज़|क्विज)\s*(?:लो|करो|खेलो|शुरू\s*करो|पूछो)?")
PROGRESS = _rx(
    rf"(?:{_ASK}(?:what(?:'s|\s+is)|tell\s+me|show\s+me|show)\s+)?my\s+(?:quiz|vocabulary|english|words?)\s+(?:score|progress|results?){_END}",
    r"how\s+(?:am\s+i\s+doing|did\s+i\s+do)\s+(?:in|with|on)\s+(?:the|my)\s+(?:quiz(?:zes)?|vocabulary|words)",
    r"how\s+many\s+(?:english\s+|new\s+)*words\s+(?:have\s+i\s+(?:learn(?:ed|t)|got(?:ten)?\s+(?:right|wrong))|did\s+i\s+(?:learn|get\s+(?:right|wrong)))",
    r"(?:which|what)\s+words\s+(?:did\s+i\s+get\s+wrong|(?:do|should)\s+i\s+(?:need\s+to\s+)?(?:practi[cs]e|learn|repeat)|are\s+coming\s+back|have\s+i\s+got(?:ten)?\s+wrong)")
_HOW = r"how\s+(?:(?:do|should|would|can|must)\s+(?:i|you|we|people|they)|to|i\s+(?:can|should)|you)\s+(?:correctly\s+|properly\s+)?"
SAY = [_rx(x) for x in (
    rf"{_ASK}(?:(?:tell|show|teach)\s+me\s+)?{_HOW}pronounce\s+{_THE}{_W}{_WELL}{_END}",
    rf"how\s+is\s+{_THE}{_W}\s+(?:pronounced|said){_WELL}",
    rf"{_ASK}(?:(?:what(?:'s|\s+is)|(?:tell|teach|give)\s+me)\s+)?(?:the\s+)?(?:(?:right|correct|proper|english)\s+)*pron(?:un|oun)ciation\s+(?:of|for)\s+{_THE}{_W}{_END}",
    rf"{_THE}{_W}\s+pron(?:un|oun)ciation(?:\s+(?:enti|emiti|cheppu|kya\s+hai|batao|please))?",
    rf"{_ASK}(?:teach|help|show)\s+me\s+(?:how\s+)?(?:to\s+)?pronounce\s+{_THE}{_W}{_WELL}{_END}",
    rf"{_ASK}pronounce\s+{_THE}{_W}{_WELL}{_END}",
    rf"{_W}\s+(?:ni\s+|ki\s+)?(?:ela|yela|elaa)\s+(?:palakali|palakaali|palukutaru|palukutharu|pronounce\s+(?:cheyyali|cheyali|chestaru|chestharu))",
    rf"{_W}\s*(?:ని|ను|కి)?\s*ఎలా\s*(?:పలకాలి|పలుకుతారు|ఉచ్చరించాలి|ప్రొనౌన్స్\s*(?:చేయాలి|చేస్తారు))",
    rf"{_W}\s*(?:యొక్క\s*)?ఉచ్చారణ\s*(?:ఏమిటి|ఏంటి|చెప్పు|చెప్పండి)?",
    rf"{_W}\s+(?:ko\s+)?kaise\s+(?:bolte\s+hain|bolna\s+hai|bolen|pronounce\s+(?:karte\s+hain|karna\s+hai|kare[n]?))",
    rf"{_W}\s*(?:को\s*)?कैसे\s*(?:बोलते\s*हैं|बोलना\s*है|बोलें|पढ़ते\s*हैं|उच्चारण\s*करते\s*हैं)",
    rf"{_W}\s*का\s*उच्चारण\s*(?:क्या\s*है|बताओ|बताइए|कैसे\s*(?:करते\s*हैं|करें))?")]
# "how do I say X" is mostly this, but it can also ask for words ("how do I say no?") or for a translation
_NAMED = r"(?P<named>(?:the\s+)?(?:english\s+)?word\s+)?"
SAY_LOOSE = [_rx(x) for x in (
    rf"{_ASK}(?:tell\s+me\s+)?{_HOW}say\s+{_NAMED}{_W}{_WELL}{_END}",
    rf"{_ASK}(?:teach|help)\s+me\s+(?:how\s+)?(?:to\s+)?say\s+{_NAMED}{_W}{_WELL}{_END}",
    rf"{_W}\s+(?:ni\s+|ki\s+)?(?:ela|yela)\s+(?:cheppali|cheppaali|antaru|anali)(?P<named>\b\B)?",
    rf"{_W}\s*(?:ని|ను)?\s*ఎలా\s*(?:చెప్పాలి|అనాలి|అంటారు)(?P<named>\b\B)?")]
_NOT_WORDS = {"it", "that", "this", "these", "those", "them", "him", "her", "me", "you", "something", "anything", "my name", "your name",
              "a word", "words", "the word", "english", "in english", "english words", "this word", "that word"}
_NOT_SAY = {"no", "yes", "hello", "hi", "sorry", "thanks", "thank you", "goodbye", "good bye", "bye", "please", "welcome", "love you",
            "i love you", "good morning", "good night", "good evening", "happy birthday", "congratulations", "excuse me", "how are you"}
_LANGUAGE = re.compile(r"\b(?:telugu|hindi|tamil|kannada|malayalam|marathi|bengali|urdu|french|german|spanish|japanese|chinese|sanskrit|"
                       r"another language|my language)\b", re.I)


def _word(w: str) -> str | None:
    w = re.sub(r"^(?:a|an|the|word)\s+", "", " ".join(w.lower().split()))
    return None if not w or w in _NOT_WORDS or _LANGUAGE.search(w) else w


def learning_intent(text: str):
    """An Intent, or None. Kinds: "quiz", "pronounce" {"word"}, and the tools word_of_day and word_progress."""
    from ..voice.intents import Intent

    t = re.sub(r"[“”\"‘’]|(?<!\w)'|'(?!\w)", "", text.replace("’", "'")).strip().rstrip("?.!। ").strip()
    if not t or len(t) > 120:
        return None
    if TODAY.match(t):
        return Intent("tool", "word_of_day", {})
    if ANOTHER.match(t):
        return Intent("tool", "word_of_day", {"another": True})
    if QUIZ.match(t):
        return Intent("quiz")
    if PROGRESS.match(t):
        return Intent("tool", "word_progress", {})
    if m := _say(t):
        return Intent("pronounce", args={"word": m})
    return None


def _say(t: str) -> str | None:
    for rx in SAY:
        if m := rx.match(t):
            return _word(m.group("w"))
    for rx in SAY_LOOSE:
        if (m := rx.match(t)) and (w := _word(m.group("w"))) and (m.group("named") or w not in _NOT_SAY and len(w.split()) <= 2):
            return w
    return None

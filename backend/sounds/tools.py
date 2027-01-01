"""Sound Sense's actions and the sentences that start them, in English, Telugu and Hindi."""
from __future__ import annotations

import datetime as dt
import re
import time

from ..security.context import current_device
from ..tools.registry import OfferInstead, Tool, ToolError
from .phrases import text
from .service import MODEL, S_BELL, SoundSense

DOWNLOAD_S = 120


def register_sound_actions(reg, sounds: SoundSense, downloads) -> None:
    def need(hearing: bool = False) -> None:
        """Offer what is missing."""
        if not sounds.installed:
            raise OfferInstead("the sound model is not installed", "sound_offer_download", "sound_model_download", {},
                               text("offer_download", "en"))
        if not sounds.on:
            raise OfferInstead("Sound Sense is off", "sound_offer_on", "sound_sense", {"on": True}, text("offer_on", "en"))
        if hearing and not sounds.hearing:
            raise ToolError(text("no_mic", "en"), "sound_no_mic")

    def switch(on: bool) -> dict:
        if on and current_device.get() is not None:  # a tablet must not turn on the computer's microphone
            raise ToolError(text("only_here", "en"), "sound_only_here")
        if on and not sounds.installed:
            need()
        sounds.switch(on)
        ok = sounds.on is on
        key = "off" if not on else "on_again" if sounds.store.get_setting(S_BELL, None) else "on"
        return {"on": on, "say": [(key, {})], "verified": ok, "verification": f"Sound Sense is {'on' if on else 'off'}" if ok else "the setting was not saved"}

    def download() -> dict:
        job = downloads.start(MODEL)
        end = time.monotonic() + DOWNLOAD_S
        while job.status in ("queued", "downloading", "verifying") and time.monotonic() < end:
            time.sleep(0.1)
        if job.status != "done" or not sounds.installed:
            raise ToolError(job.error or "the download did not finish", "sound_download_failed")
        return switch(True)

    def doorbell(action: str) -> dict:
        if action == "forget":
            return {"say": [("forgot" if sounds.forget() else "none_known", {})]}
        if action == "cancel":
            with sounds.lock:
                sounds.lesson_until = 0.0
                if sounds.ear:
                    sounds.ear.lesson = None
            return {"say": [("cancelled", {})]}
        need(hearing=True)
        sounds.learn()
        return {"say": [("learn", {})]}

    def whistles(action: str, after: int = 0) -> dict:
        if action == "count":
            need()
            now = sounds.status()["whistles"]
            n = now["count"]
            return {"count": n, "say": [("count_0", {}) if not n else ("count_1" if n == 1 else "count", {"n": n, "at": now["at"]})]}
        need()
        sounds.whistles, sounds.whistle_at, sounds.target = 0, 0.0, after if action == "tell" else 0
        if action == "tell" and after:
            return {"after": after, "say": [("tell_1" if after == 1 else "tell", {"n": after})]}
        return {"say": [("reset", {})]}

    def fan(action: str) -> dict:
        if action == "temperature":  # from Windows: needs neither the microphone nor the model
            from .fan import temperature

            if (t := temperature()) is None:
                raise ToolError(text("no_degrees", "en"), "sound_no_degrees")
            return {"degrees": round(t), "say": [("degrees_laptop", {"t": t})]}
        need(hearing=action == "check")
        if action == "relearn":
            sounds.relearn_fan()
            return {"say": [("fan_again", {})]}
        sounds.ask_fan()
        return {"say": [("fan_listening", {})]}

    def heard(kind: str = "all") -> dict:
        need()
        today = dt.datetime.combine(dt.date.today(), dt.time()).timestamp()
        rows = sounds.store.list_sounds(today)
        bells, cooker = ([r["at"] for r in rows if r["kind"] == k] for k in ("doorbell", "whistle"))
        out = []
        if kind != "whistle" and bells:
            out.append(("heard_bells" if len(bells) > 1 else "heard_bell", {"n": len(bells), "at": bells[0]}))
        if kind != "doorbell" and cooker:
            out.append(("heard_whistles" if len(cooker) > 1 else "heard_whistle", {"n": len(cooker), "at": cooker[0]}))
        nothing = {"doorbell": "heard_no_bell", "whistle": "count_0"}.get(kind, "heard_none")
        return {"doorbell": len(bells), "whistle": len(cooker), "say": out or [(nothing, {})]}

    def choice(*values: str) -> dict:
        return {"type": "string", "enum": list(values)}

    for t in (
        Tool("sound_sense", "Listen for the doorbell, the cooker's whistles and the laptop's fan as long as KOCHERLA is open, or stop that",
             {"on": {"type": "boolean"}}, switch, verifies=True, category="productivity", routable=False),
        Tool("sound_model_download", "Download the sound model for Sound Sense (CED-tiny, 6 MB) from Hugging Face", {}, download,
             confirm=True, risk="sensitive", verifies=True, online=True, category="online", routable=False,
             summarize=lambda a: text("offer_download", "en")),
        Tool("sound_doorbell", "Learn or forget the sound of your doorbell", {"action": choice("learn", "forget", "cancel")}, doorbell,
             category="productivity", routable=False),
        Tool("sound_whistles", "How many whistles the cooker gave, or tell after some whistles",
             {"action": choice("count", "tell", "reset"), "after": {"type": "integer", "minimum": 0, "maximum": 30}}, whistles,
             category="productivity", routable=False),
        Tool("sound_fan", "Listen to the laptop's fan and read its temperature, or learn its usual sound again",
             {"action": choice("check", "relearn", "temperature")}, fan, category="productivity", routable=False),
        Tool("sound_heard", "When the doorbell rang and the cooker whistled today", {"kind": choice("all", "doorbell", "whistle")}, heard,
             category="productivity", routable=False),
    ):
        reg.register(t)


# -- sentences --------------------------------------------------------------------------------------------------------------
_NAME = r"sounds?\s*[- ]?\s*(?:sense|sends|cents|sins)"
_BELL = r"(?:door\s*-?\s*bells?|calling\s+bell)"
_COOK = r"(?:pressure\s+)?cooker(?:'?s)?"
_MY = r"(?:the\s+|my\s+|our\s+|your\s+|this\s+)?"
_FAN = rf"{_MY}(?:(?:laptop|computer|pc|system)(?:'?s)?\s+)?(?:cooling\s+)?fan"
_LAP = rf"{_MY}(?:laptop|computer|pc|system)"
_N = r"(?P<n>[\w\u0C00-\u0C7F\u0900-\u097F]+(?:\s+[\w\u0C00-\u0C7F\u0900-\u097F]+)?)"
# Telugu and Hindi, in their own script and in Latin letters
_TE_BELL, _HI_BELL = r"(?:door\s*bell|డోర్\s*-?\s*బెల్|కాలింగ్\s*బెల్)", r"(?:door\s*bell|(?:darwaze|darwaaze)\s+ki\s+ghanti|ghanti|दरवाज़े\s+की\s+घंटी|दरवाजे\s+की\s+घंटी|डोर\s*बेल|घंटी)"
_TE_SS, _HI_SS = r"(?:sound\s*sense|సౌండ్\s*సెన్స్)", r"(?:sound\s*sense|साउंड\s*सेंस|साउंड\s*सेन्स)"
_TE_W, _HI_W = r"(?:whistles?|విజిల్స్|విజిళ్లు|విజిల్లు|విజిల్)", r"(?:whistles?|seetiyan|seetiyaan|seeti|siti|सीटियाँ|सीटियां|सीटी|विसल)"
_TE_DO, _HI_DO = r"(?:\s*(?:chey|cheyi|cheyyi|cheyandi|చెయ్|చేయి|చెయ్యి|చేయండి))?", r"\s*(?:karo|kar\s+do|kijiye|करो|कर\s+दो|कीजिए)"

_RULES: list[tuple[str, dict, list[str]]] = [
    ("sound_sense", {"on": False}, [
        rf"(?:turn|switch)\s+off\s+{_MY}{_NAME}|(?:turn|switch)\s+{_MY}{_NAME}\s+off|(?:stop|disable)\s+{_MY}{_NAME}",
        rf"(?:stop|don'?t|do\s+not)\s+listen(?:ing)?\s+(?:for|to)\s+(?:the\s+|my\s+)?(?:{_BELL}|sounds|{_COOK}(?:\s+whistles?)?)",
        rf"{_TE_SS}\s*(?:ని\s*)?(?:off|aapu|ఆఫ్|ఆపు|ఆపండి){_TE_DO}", rf"{_HI_SS}\s*(?:ko\s+|को\s+)?(?:band|off|बंद|ऑफ){_HI_DO}"]),
    ("sound_sense", {"on": True}, [
        rf"(?:turn|switch)\s+on\s+{_MY}{_NAME}|(?:turn|switch)\s+{_MY}{_NAME}\s+on|(?:start|enable|activate)\s+{_MY}{_NAME}",
        rf"(?:start\s+)?listen(?:ing)?\s+(?:for|to)\s+(?:the\s+|my\s+)?(?:{_BELL}|sounds|{_COOK})(?:\s+whistles?)?(?:\s+and\s+(?:the\s+)?(?:{_BELL}|{_COOK}(?:\s+whistles?)?))?",
        rf"(?:tell|alert|inform|notify)\s+me\s+(?:when|if|whenever)\s+(?:the\s+|my\s+)?{_BELL}\s+(?:rings|is\s+ringing|rang)",
        rf"(?:tell|alert|inform|notify)\s+me\s+(?:when|if|whenever)\s+(?:someone|somebody|anyone)\s+(?:rings|is\s+ringing)\s+(?:the\s+|my\s+)?(?:{_BELL}|bell)",
        rf"(?:tell|alert|inform|notify)\s+me\s+(?:when|if|whenever)\s+(?:the\s+|my\s+)?{_COOK}\s+(?:whistles|is\s+whistling)",
        rf"{_TE_SS}\s*(?:ని\s*)?(?:on|start|ఆన్|స్టార్ట్){_TE_DO}", rf"{_HI_SS}\s*(?:ko\s+|को\s+)?(?:chalu|shuru|on|चालू|शुरू|ऑन){_HI_DO}",
        rf"{_TE_BELL}\s+(?:mogite|mogithe|vaste|మోగితే|మోగినప్పుడు|వస్తే)\s+(?:naaku\s+|naku\s+|నాకు\s+)?(?:cheppu|cheppandi|చెప్పు|చెప్పండి)",
        rf"{_HI_BELL}\s+(?:baje|bajne|bajega|बजे|बजने)\s*(?:to|par|तो|पर)\s+(?:mujhe\s+|मुझे\s+)?(?:batana|batao|बताना|बताओ)"]),
    ("sound_doorbell", {"action": "forget"}, [
        rf"(?:forget|delete|remove)\s+{_MY}(?:sound\s+of\s+{_MY})?{_BELL}(?:\s+sound)?",
        rf"(?:naa\s+|నా\s+|మా\s+)?{_TE_BELL}\s*(?:ని\s*)?(?:marchipo|marichipo|మర్చిపో|మరిచిపో|మర్చిపోండి)",
        rf"(?:meri\s+|मेरी\s+|हमारी\s+)?{_HI_BELL}\s*(?:ko\s+|को\s+)?(?:bhool\s+jao|bhul\s+jao|भूल\s+जाओ|भूल\s+जाइए)"]),
    ("sound_doorbell", {"action": "learn"}, [
        rf"(?:learn|remember|record|teach\s+(?:you|yourself)|memori[sz]e)\s+{_MY}(?:(?:sound|tone|tune)\s+of\s+{_MY})?{_BELL}(?:'?s)?(?:\s+(?:sound|tone|tune|ring))?(?:\s+again)?",
        rf"(?:i\s+(?:want\s+to|will|'?ll)\s+)teach\s+you\s+{_MY}(?:(?:sound|tone|tune)\s+of\s+{_MY})?{_BELL}(?:\s+sound)?",
        rf"(?:naa\s+|నా\s+|మా\s+)?{_TE_BELL}\s*(?:ని\s*|sound\s+|శబ్దం\s+)?(?:nerchuko|నేర్చుకో|నేర్చుకోండి)",
        rf"(?:meri\s+|मेरी\s+|हमारी\s+)?{_HI_BELL}\s*(?:ko\s+|को\s+|ki\s+awaaz\s+|की\s+आवाज़\s+)?(?:seekho|sikho|seekh\s+lo|सीखो|सीख\s+लो|सीखिए)"]),
    ("sound_whistles", {"action": "tell"}, [
        rf"(?:tell|alert|inform|remind|notify|call|let)\s+me(?:\s+know)?\s+(?:after|at|when\s+(?:there\s+are|it'?s))\s+(?:the\s+)?{_N}\s+(?:{_COOK}\s+)?whistles?(?:\s+(?:of|from|on)\s+(?:the\s+)?{_COOK})?",
        rf"(?:tell|alert|inform|remind|notify)\s+me\s+(?:when|after|once)\s+(?:the\s+|my\s+)?{_COOK}\s+(?:has\s+)?(?:whistles|whistled|gives|has\s+given|gave)\s+{_N}\s+(?:times|whistles?)",
        rf"(?:after|at)\s+{_N}\s+(?:{_COOK}\s+)?whistles?,?\s+(?:tell|alert|inform|remind|call)\s+me(?:\s+.{{0,40}})?",
        rf"(?:cooker\s+|కుక్కర్\s+)?{_N}\s+{_TE_W}\s+(?:ayyaka|ayithe|vachaka|vachchaka|taruvata|tarvata|అయ్యాక|అయితే|వచ్చాక|వచ్చిన\s+తర్వాత|తర్వాత|తరువాత)\s+(?:naaku\s+|naku\s+|నాకు\s+)?(?:cheppu|cheppandi|gurthu\s*cheyyi|చెప్పు|చెప్పండి|గుర్తు\s*చేయి)",
        rf"(?:cooker\s+ki\s+|कुकर\s+की\s+)?{_N}\s+{_HI_W}\s+(?:ke\s+baad|hone\s+par|के\s+बाद|होने\s+पर)\s+(?:mujhe\s+|मुझे\s+)?(?:batana|batao|bata\s+dena|बताना|बताओ|बता\s+देना)"]),
    ("sound_whistles", {"action": "reset"}, [
        rf"(?:reset|restart|clear)\s+(?:the\s+|my\s+)?(?:{_COOK}\s+)?(?:whistles?)(?:\s+count(?:er)?)?",
        rf"(?:start\s+|begin\s+)?count(?:ing)?\s+(?:the\s+)?(?:{_COOK}\s+)?whistles(?:\s+(?:of|from)\s+(?:the\s+)?{_COOK})?(?:\s+(?:again|from\s+(?:zero|now)))?",
        rf"(?:cooker\s+|కుక్కర్\s+)?{_TE_W}\s+(?:lekkapettu|lekka\s*pettu|లెక్కపెట్టు|లెక్క\s*పెట్టు|లెక్కపెట్టండి)",
        rf"(?:cooker\s+ki\s+|कुकर\s+की\s+)?{_HI_W}\s+(?:gino|ginna|गिनो|गिनना|गिनिए)"]),
    ("sound_whistles", {"action": "count"}, [
        rf"how\s+many\s+(?:times\s+(?:did|has)\s+(?:the\s+|my\s+)?{_COOK}\s+whistled?|(?:{_COOK}\s+)?whistles?(?:\s+.{{0,40}})?)",
        rf"(?:cooker\s+|కుక్కర్\s+)?(?:enni|ఎన్ని)\s+{_TE_W}(?:\s+(?:vachayi|vachchayi|ayyayi|vesindi|వచ్చాయి|అయ్యాయి|వేసింది))?",
        rf"(?:cooker\s+(?:ki|ne)\s+|कुकर\s+(?:की|ने)\s+)?(?:kitni|कितनी)\s+{_HI_W}(?:\s+(?:hui|huin|ho\s+gayi|aayi|di|हुई|हुईं|हो\s+गई|हो\s+गईं|आई|आईं|दी|दीं)(?:\s+(?:hai|hain|है|हैं))?)?"]),
    ("sound_fan", {"action": "relearn"}, [
        rf"learn\s+{_FAN}(?:'?s)?(?:\s+(?:usual\s+|normal\s+)?sound)?(?:\s+again)?|learn\s+the\s+(?:usual\s+|normal\s+)?sound\s+of\s+{_FAN}(?:\s+again)?",
        rf"(?:{_FAN}\s+(?:sound\s+|noise\s+)?is\s+(?:normal|fine|okay|ok)|(?:that|this)(?:'?s|\s+is)\s+(?:the\s+)?(?:normal|usual)\s+(?:fan\s+)?sound(?:\s+of\s+{_FAN})?)"]),
    ("sound_fan", {"action": "temperature"}, [
        rf"(?:how\s+hot\s+is|what(?:'?s|\s+is)\s+the\s+temperature\s+of)\s+{_LAP}|what(?:'?s|\s+is)\s+{_LAP}(?:'?s)?\s+temperature|is\s+{_LAP}\s+(?:over\s*heating|too\s+hot|hot)",
        r"(?:laptop|ల్యాప్\s*-?\s*టాప్|ల్యాప్టాప్)\s+(?:entha\s+vediga|temperature\s+entha|ఎంత\s+వేడిగా|టెంపరేచర్\s+ఎంత)(?:\s+(?:undi|ఉంది))?",
        r"(?:laptop|लैपटॉप)\s+(?:kitna\s+garam|ka\s+temperature\s+kitna|कितना\s+गर्म|का\s+(?:तापमान|टेम्परेचर)\s+कितना)(?:\s+(?:hai|है))?"]),
    ("sound_fan", {"action": "check"}, [
        rf"(?:check|test|listen\s+to|how\s+is|how'?s|what\s+about)\s+{_FAN}(?:'?s?\s+(?:sound|noise|condition|health))?(?:\s+(?:doing|working))?",
        rf"is\s+{_FAN}\s+(?:okay|ok|fine|alright|all\s+right|working(?:\s+(?:fine|well|properly|correctly))?|failing|broken|dying|normal)",
        r"(?:laptop|ల్యాప్\s*-?\s*టాప్|ల్యాప్టాప్)\s+(?:fan\s+|ఫ్యాన్\s+)(?:ela\s+undi|check\s+chey|check\s+cheyyi|ఎలా\s+ఉంది|చెక్\s+చేయి|చెక్\s+చెయ్యి|బాగుందా)",
        r"(?:laptop|लैपटॉप)\s+(?:ka\s+(?:fan|pankha)|का\s+(?:पंखा|फैन|फ़ैन))\s+(?:kaisa\s+hai|check\s+karo|theek\s+hai(?:\s+kya)?|कैसा\s+है|चेक\s+करो|ठीक\s+है(?:\s+क्या)?)"]),
    ("sound_heard", {"kind": "doorbell"}, [
        rf"(?:did|has)\s+(?:the\s+|my\s+)?{_BELL}\s+(?:ring|rung|rang)(?:\s+(?:today|while\s+.{{0,40}}))?",
        rf"(?:did|has)\s+(?:anyone|anybody|someone|somebody)\s+(?:ring|rung|rang)\s+(?:the\s+|my\s+)?(?:{_BELL}|bell)(?:\s+(?:today|while\s+.{{0,40}}))?",
        rf"when\s+did\s+(?:the\s+|my\s+)?{_BELL}\s+(?:last\s+)?ring",
        rf"{_TE_BELL}\s+(?:mogindaa?|మోగిందా)", rf"(?:kya\s+|क्या\s+)?{_HI_BELL}\s+(?:baji(?:\s+thi)?|बजी(?:\s+थी)?)(?:\s+(?:kya|क्या))?"]),
    ("sound_heard", {"kind": "whistle"}, [
        rf"(?:did|has)\s+(?:the\s+|my\s+)?{_COOK}\s+whistled?(?:\s+(?:yet|already|today))?"]),
    ("sound_heard", {"kind": "all"}, [
        r"(?:what|which)\s+sounds?\s+(?:did|have)\s+you\s+(?:hear|heard)(?:\s+(?:today|so\s+far|while\s+.{0,40}))?"]),
]
_COMPILED = [(tool, args, re.compile(rf"(?:please\s+|ok(?:ay)?,?\s+|(?:can|could|will)\s+you\s+(?:please\s+)?)?(?:{rx})(?:\s+(?:please|now|sir))?\s*[.!?।]*", re.I))
             for tool, args, rules in _RULES for rx in rules]


def sound_intent(said: str):
    from ..actions.commands import find_number
    from ..voice.intents import Intent

    t = re.sub(r"\s+", " ", said.strip().replace("\u200c", "").replace("’", "'"))
    for tool, args, rx in _COMPILED:
        if m := rx.fullmatch(t):
            if args.get("action") == "tell":
                n = 1 if m["n"].lower() == "first" else find_number(m["n"], allow_article=True)
                if not n or not 1 <= n <= 30 or n != int(n):
                    return None
                return Intent("tool", tool, {"action": "tell", "after": int(n)})
            return Intent("tool", tool, dict(args))
    return None

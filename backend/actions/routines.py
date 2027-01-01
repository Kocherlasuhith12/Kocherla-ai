"""Custom voice-triggered routines: named lists of action steps.

A routine is stored in the local settings table as JSON:

    {"id": "coding_mode", "name": "Coding Mode", "enabled": true,
     "triggers": ["coding mode", "కోడింగ్ మోడ్", "कोडिंग मोड"],
     "steps": [{"say": {"en": "Coding mode on.", "te": "...", "hi": "..."}},
               {"tool": "open_app", "args": {"app": "vscode"}, "optional": true},
               {"tool": "volume_set", "args": {"level": 30}}]}

* Every step goes through the action engine: the same argument validation, permissions,
  verification and audit log as a single command.
* If any step needs confirmation (opening or closing an app), the routine asks **once**,
  listing what it will do, before running anything.
* ``optional`` steps that fail are skipped silently (e.g. weather while it is turned off).
* Routines cannot run other routines.
"""
from __future__ import annotations

import re
import unicodedata

MAX_STEPS = 12
MAX_TRIGGERS = 20

DEFAULT_ROUTINES: list[dict] = [
    {"id": "good_morning", "name": "Good Morning", "enabled": True,
     "triggers": ["good morning", "గుడ్ మార్నింగ్", "శుభోదయం", "subhodayam", "सुप्रभात", "शुभ प्रभात",
                  "गुड मॉर्निंग", "suprabhat",
                  # the same briefing at other times of day; its first line follows the clock
                  "good afternoon", "good evening", "గుడ్ ఆఫ్టర్నూన్", "శుభ మధ్యాహ్నం", "గుడ్ ఈవినింగ్",
                  "శుభ సాయంత్రం", "गुड आफ्टरनून", "शुभ दोपहर", "गुड इवनिंग", "शुभ संध्या"],
     "steps": [{"say": {"en": "Good morning!", "te": "శుభోదయం!", "hi": "सुप्रभात!"}, "by_time": True},
               {"tool": "get_time", "args": {}},
               {"tool": "get_weather", "args": {"city": "", "day": "today"}, "optional": True},
               # the daily briefing: open tasks, then the top headlines (news is skipped while off)
               {"tool": "task_list", "args": {}, "optional": True},
               {"tool": "news", "args": {}, "optional": True},
               {"tool": "word_of_day", "args": {}, "optional": True},  # skipped without the offline dictionary
               {"tool": "volume_set", "args": {"level": 40}},
               {"tool": "media_play", "args": {"query": "", "shuffle": True}, "optional": True}]},
    {"id": "good_night", "name": "Good Night", "enabled": True,
     "triggers": ["good night", "గుడ్ నైట్", "శుభ రాత్రి", "शुभ रात्रि", "गुड नाइट", "shubh ratri"],
     "steps": [{"tool": "media_control", "args": {"action": "stop"}, "optional": True},
               {"tool": "volume_set", "args": {"level": 15}},
               {"say": {"en": "Good night. Sleep well.", "te": "గుడ్ నైట్, హాయిగా పడుకో.",
                        "hi": "शुभ रात्रि, आराम से सोइए।"}}]},
    {"id": "coding_mode", "name": "Coding Mode", "enabled": True,
     "triggers": ["coding mode", "code mode", "కోడింగ్ మోడ్", "कोडिंग मोड"],
     "steps": [{"say": {"en": "Coding mode on.", "te": "కోడింగ్ మోడ్ ఆన్.", "hi": "कोडिंग मोड चालू।"}},
               {"tool": "open_app", "args": {"app": "vscode"}, "optional": True},
               {"tool": "volume_set", "args": {"level": 30}},
               {"tool": "media_play", "args": {"query": "lofi", "shuffle": True}, "optional": True}]},
    {"id": "study_mode", "name": "Study Mode", "enabled": True,
     "triggers": ["study mode", "స్టడీ మోడ్", "చదువు మోడ్", "स्टडी मोड", "पढ़ाई मोड", "padhai mode"],
     "steps": [{"say": {"en": "Study mode on. Focus for twenty-five minutes.",
                        "te": "స్టడీ మోడ్ ఆన్. ఇరవై ఐదు నిమిషాలు దృష్టి పెట్టి చదువు.",
                        "hi": "स्टडी मोड चालू। पच्चीस मिनट ध्यान से पढ़िए।"}},
               {"tool": "media_control", "args": {"action": "stop"}, "optional": True},
               {"tool": "volume_set", "args": {"level": 25}},
               {"tool": "set_timer", "args": {"minutes": 25, "label": "Study break"}}]},
    {"id": "entertainment_mode", "name": "Entertainment Mode", "enabled": True,
     "triggers": ["entertainment mode", "fun mode", "ఎంటర్టైన్మెంట్ మోడ్", "ఎంటర్‌టైన్‌మెంట్ మోడ్",
                  "एंटरटेनमेंट मोड"],
     "steps": [{"say": {"en": "Entertainment mode on.", "te": "ఎంటర్‌టైన్‌మెంట్ మోడ్ ఆన్.",
                        "hi": "एंटरटेनमेंट मोड चालू।"}},
               {"tool": "volume_set", "args": {"level": 60}},
               {"tool": "youtube_open", "args": {"query": ""}}]},
]

# Words allowed around a trigger: "coding mode on", "start study mode", "కోడింగ్ మోడ్ ఆన్ చేయి"
_FILLER = {"start", "starts", "on", "activate", "enable", "turn", "switch", "to", "please", "routine", "mode",
           "hey", "kocherla", "now", "the", "my", "run", "begin", "chey", "cheyyi", "pettu", "karo", "kar", "do",
           "chalu", "shuru", "lo", "ki", "ఆన్", "చేయి", "చెయ్యి", "చేయ్", "పెట్టు", "స్టార్ట్", "మొదలుపెట్టు", "రొటీన్",
           "मोड", "चालू", "करो", "शुरू", "ऑन", "कर", "दो", "रूटीन"}


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFC", s).replace("\u200c", "").replace("\u200d", "").lower()
    # keep Telugu/Devanagari vowel signs and viramas (they are not \w)
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s\u0900-\u097F\u0C00-\u0C7F]", " ", s)).strip()


def match_routine(text: str, routines: list[dict]) -> dict | None:
    """The routine whose trigger the whole utterance is (allowing filler words around it)."""
    t = _norm(text)
    best = None
    for r in routines:
        if not r.get("enabled", True):
            continue
        for trig in sorted(r.get("triggers", []), key=len, reverse=True):
            tn = _norm(trig)
            if not tn or not re.search(rf"(?<!\w){re.escape(tn)}(?!\w)", t):
                continue
            rest = re.sub(rf"(?<!\w){re.escape(tn)}(?!\w)", " ", t, count=1).split()
            if all(w in _FILLER for w in rest) and (best is None or len(tn) > best[1]):
                best = (r, len(tn))
    return best[0] if best else None


def validate_routine(r: dict, tools: dict) -> dict:
    """Check a routine before saving; returns a cleaned copy or raises ValueError."""
    from .schema import SchemaError, validate

    rid = str(r.get("id", "")).strip().lower()
    if not re.fullmatch(r"[a-z0-9_]{1,40}", rid):
        raise ValueError("id must be 1-40 characters: a-z, 0-9 or _")
    name = str(r.get("name", "")).strip()
    if not 0 < len(name) <= 60:
        raise ValueError("name must be 1-60 characters")
    triggers = [str(x).strip() for x in r.get("triggers", []) if str(x).strip()]
    if not 0 < len(triggers) <= MAX_TRIGGERS or any(len(x) > 60 for x in triggers):
        raise ValueError(f"give 1-{MAX_TRIGGERS} trigger phrases of at most 60 characters")
    steps = r.get("steps") or []
    if not 0 < len(steps) <= MAX_STEPS:
        raise ValueError(f"a routine needs 1-{MAX_STEPS} steps")
    clean = []
    for i, st in enumerate(steps, 1):
        if "say" in st:
            say = {k: str(v)[:300] for k, v in (st["say"] or {}).items() if k in ("en", "te", "hi") and v}
            if not say:
                raise ValueError(f"step {i}: 'say' needs text in en, te or hi")
            # by_time: said as "Good morning!" / "Good afternoon!" / ... by the clock (the briefing)
            clean.append({"say": say, **({"by_time": True} if st.get("by_time") else {})})
            continue
        name_ = st.get("tool")
        tool = tools.get(name_)
        # a routine's answer is saved and logged; what other people wrote on the phone must not be
        if tool is None or name_ in ("run_routine", "list_routines", "phone_notifications", "phone_screen", "phone_reply"):
            raise ValueError(f"step {i}: unknown or not allowed tool '{name_}'")
        try:
            args = validate(st.get("args") or {}, tool.params, tool.required)
        except SchemaError as e:
            raise ValueError(f"step {i} ({name_}): {e}") from None
        clean.append({"tool": name_, "args": args, "optional": bool(st.get("optional", False))})
    return {"id": rid, "name": name, "enabled": bool(r.get("enabled", True)), "triggers": triggers, "steps": clean}

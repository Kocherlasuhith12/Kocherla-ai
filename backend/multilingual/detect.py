"""Offline language identification for English, Telugu and Hindi.

Approach (no model download required):
* Unicode script counting separates Telugu (U+0C00-0C7F), Devanagari
  (U+0900-097F) and Latin text.
* Romanised ("transliterated") Telugu / Hindi written in Latin letters is
  recognised with weighted lexicons of high-frequency function words and verb
  endings. Words shared by both languages carry low weight.
* Code-switching is reported when a native-script message contains Latin words,
  or when a romanised message also contains English content words.

The detector is intentionally transparent and testable; its accuracy is
measured by ``tests/multilingual`` and ``benchmarks/datasets/langid.jsonl``.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass

TE_RANGE = (0x0C00, 0x0C7F)
HI_RANGE = (0x0900, 0x097F)

# weight 2 = strongly indicative, 1 = indicative but shared/ambiguous
TE_WORDS = {
    **dict.fromkeys("""naaku naku nenu nuvvu nuvu meeru miru memu manam vaadu vaallu aame
        cheyyi cheyi cheyandi chey cheppu cheppandi chepu chesi chesanu chestanu chestunnanu
        emiti enti endi ela elaa enduku ekkada eppudu evaru entha
        undi unnadi unnaru unnanu unnav ledu levu kaadu kadu avunu ayindi aindi
        baagunnava bagunnava baagunnara bagundi baagundi chala chaala inka ippudu
        kavali kaavali telusa telusu teliyadu ardham artham ivvu ivvandi raa randi
        gaaru andi ammo abbo oka okka emaina emanna ante ayyanu ayyindi avtundi avutundi
        vastundi vastunnanu velthunna veltunnanu velta poyindi chudu chuddam cheddam
        cheyyali cheyali em emi""".split(), 2),
    **dict.fromkeys("naa mee lo ki ni tho kuda kooda ani ga gaa ra".split(), 1),
}
# Romanised Telugu and Hindi are written freely ("avtundi", "avthundi", "avutundi"), so
# whole-word lists miss most verbs. Their endings are very regular, though. Each suffix
# is >= 4 letters and only counted on words of >= 6 letters, to avoid English words.
TE_SUFFIXES = ("tundi", "thundi", "tunnadi", "tunnanu", "thunnanu", "tunnaru", "tunnav", "yyanu",
               "yyindi", "ayindi", "inchu", "inchandi", "taanu", "ddaam", "ddam", "kunna", "aledu")
HI_SUFFIXES = ("raha", "rahi", "rahe", "enge", "ungi", "unga", "jayega", "jaunga", "iyega")
HI_WORDS = {
    **dict.fromkeys("""mujhe mujhko mera mere meri tum tumhe tumhara tumhari aap aapka aapki
        hum humein hamara kya kaise kaisa kyun kyon kab kahan kaun kitna kitne
        nahi nahin nhi haan karo kariye kijiye karna karta karti karte kar
        batao bataiye samjhao samjhaiye chahiye chahta chahti hoga hogi
        accha acha achha theek thik bahut bohot kuch sab abhi yahan wahan
        aur lekin magar kyunki matlab bhai yaar dost""".split(), 2),
    **dict.fromkeys("hai hain ho tha thi the ka ke ki ko se mein main ek yeh woh ye wo".split(), 1),
}
EN_WORDS = set("""the a an is are was were be been am i you he she it we they my your
    what why how when where who which this that these those please can could would should
    will do does did have has had of in on at to for with from and or but not no yes
    explain program code tell me about time today weather open file note remind""".split())

EXPLICIT = [
    (re.compile(r"\b(in|into)\s+telugu\b|telugu\s*(lo|loo)\b|తెలుగులో", re.I), "te"),
    (re.compile(r"\b(in|into)\s+hindi\b|hindi\s*(me|mein|mai)\b|हिंदी\s*में|हिन्दी\s*में", re.I), "hi"),
    (re.compile(r"\b(in|into)\s+english\b|english\s*(lo|loo|me|mein)\b|ఇంగ్లీష్\s*లో|अंग्रेज़ी\s*में|अंग्रेजी\s*में", re.I), "en"),
]

_WORD = re.compile(r"[A-Za-z']+")


@dataclass
class LanguageResult:
    language: str  # en | te | hi
    script: str  # latin | telugu | devanagari | mixed | none
    transliterated: bool
    code_switched: bool
    confidence: float
    explicit_request: str | None
    scores: dict

    def to_dict(self) -> dict:
        return asdict(self)


def _script_counts(text: str) -> dict[str, int]:
    c = {"telugu": 0, "devanagari": 0, "latin": 0}
    for ch in text:
        o = ord(ch)
        if TE_RANGE[0] <= o <= TE_RANGE[1]:
            c["telugu"] += 1
        elif HI_RANGE[0] <= o <= HI_RANGE[1]:
            c["devanagari"] += 1
        elif ch.isascii() and ch.isalpha():
            c["latin"] += 1
    return c


def explicit_language_request(text: str) -> str | None:
    for rx, lang in EXPLICIT:
        if rx.search(text):
            return lang
    return None


# Romanised Hindi words (थे, मैं) that English has too. Alone they say nothing: "search the web for the best phone".
ALSO_ENGLISH = {"the", "main"}


def detect_language(text: str, previous: str | None = None) -> LanguageResult:
    counts = _script_counts(text)
    explicit = explicit_language_request(text)
    native_total = counts["telugu"] + counts["devanagari"]
    total = native_total + counts["latin"]
    words = [w.lower() for w in _WORD.findall(text)]
    def suffix_score(w: str, table: dict, suffixes: tuple[str, ...]) -> int:
        if w in table:
            return table[w]
        return 2 if len(w) >= 6 and w.endswith(suffixes) else 0

    te_score = sum(suffix_score(w, TE_WORDS, TE_SUFFIXES) for w in words)
    hi_score = sum(suffix_score(w, HI_WORDS, HI_SUFFIXES) for w in words)
    if hi_score == sum(HI_WORDS[w] for w in words if w in ALSO_ENGLISH):
        hi_score = 0
    en_score = sum(1 for w in words if w in EN_WORDS)
    scores = {**counts, "te_lex": te_score, "hi_lex": hi_score, "en_lex": en_score}

    if total == 0:
        return LanguageResult(previous or "en", "none", False, False, 0.0, explicit, scores)

    if native_total:
        lang = "te" if counts["telugu"] >= counts["devanagari"] else "hi"
        script = "telugu" if lang == "te" else "devanagari"
        latin_share = counts["latin"] / total
        if counts["telugu"] and counts["devanagari"]:
            script = "mixed"
        code_switched = len(words) > 0 and latin_share > 0.05
        conf = min(1.0, 0.6 + 0.4 * (max(counts["telugu"], counts["devanagari"]) / total))
        return LanguageResult(lang, script, False, code_switched, round(conf, 2), explicit, scores)

    # Latin-only text: English, or romanised Telugu / Hindi.
    n = max(len(words), 1)
    indic = max(te_score, hi_score)
    if indic >= 2 and indic / n >= 0.25:
        lang = "te" if te_score > hi_score else "hi" if hi_score > te_score else (previous if previous in ("te", "hi") else "hi")
        # English content words beyond the shared function words => code-switching
        en_content = [w for w in words if w not in TE_WORDS and w not in HI_WORDS and len(w) > 3
                      and not w.endswith(TE_SUFFIXES + HI_SUFFIXES)]
        code_switched = len(en_content) >= 1
        margin = abs(te_score - hi_score) / max(indic, 1)
        conf = round(min(0.95, 0.5 + 0.25 * margin + 0.05 * indic), 2)
        return LanguageResult(lang, "latin", True, code_switched, conf, explicit, scores)

    # Very short / ambiguous input ("ok", "yes", numbers) keeps the conversation language.
    if len(words) <= 2 and previous and en_score == 0:
        return LanguageResult(previous, "latin", previous != "en", False, 0.3, explicit, scores)
    conf = round(min(0.95, 0.55 + 0.1 * en_score), 2)
    return LanguageResult("en", "latin", False, indic > 0, conf, explicit, scores)

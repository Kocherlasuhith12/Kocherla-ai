"""Spoken expenses, in English, Telugu, Hindi and mixed speech:

    "Spent 250 on lunch", "పెట్రోల్‌కి 500", "auto ke 80 diye", "lunch 250 and auto 80"  -> expense_add
    "how much did I spend this week?", "ఈ నెల ఎంత ఖర్చు చేశాను", "petrol pe kitna kharch hua"  -> expense_total

A wrong entry is worse than a missed one. So a sentence counts only with an amount and a sign that it was spent: "spent",
"paid", "కట్టాను", "diye" ... or a well-known thing with nothing else around it ("lunch 250")."""
from __future__ import annotations

import datetime as dt
import re

from ..voice.intents import Intent
from .amounts import MONEY, Amount, clean, find_amounts, tokens, words
from .items import GROUPS, bare, find

# -- signs that money was spent. What may stand between the verb and the thing differs: "paid 1200 rent", but
#    "bought 12 eggs" tells no price
PAY = re.compile(r"spent|paid|ఖర్చ[\u0C00-\u0C7F]*|కట్ట(?:ాను|ా|ాం|ే[శస]ాను|ే[శస]ా)|k(?:h)?arch[a-z]*|katt?aa?n(?:u|nu)|खर्च[\u0900-\u097F]*|"
                 r"चुका(?:या|ए|ये|यी|ई)|chuka(?:ya|ye|yi)")
BUY = re.compile(r"bought|purchased|కొన్నా(?:ను|ం)?|konn?aa?nu|खरीद(?:ा|ी|े|ीं)|k(?:h)(?:a|u)r(?:ee|i)d[aie]")
GIVE = words("""gave sent transferred donated ఇచ్చాను ఇచ్చా ఇచ్చాం ఇచ్చేశాను ఇచ్చేసాను పంపాను పంపా పంపించాను ichanu ichaanu icchanu ichchanu
ichha iccha pampanu दिए दिये दिया दी भेजे भेजा diye diya dia dee bheje bheja""")
TOOK = words("""got ordered had ate drank took తీసుకున్నాను తీసుకున్నా తిన్నాను తిన్నా తాగాను తాగా teesukunnanu thisukunnanu tinnanu thinnanu taganu
लिया ली खाया खाई पिया पी liya khaya khaayi piya""")
FILL = words("""filled recharged refilled పోయించాను పోయించా కొట్టించాను కొట్టించా వేయించాను వేయించా చేయించాను చేయించా poyinchanu kottinchanu
veyinchanu cheyinchanu भरवाया भरवाई भराया भरा भरी भरे डलवाया डलवाई डलवाए करवाया करवाई कराया bharwaya bharvaya bharaya bhara bhari bhare
dalwaya dalvaya dalwaye karwaya karvaya karaya""")
COST = words("""cost costs costed was were came charged అయింది అయ్యింది అయ్యాయి అయినాయి అయ్యాయ్ చేశాను చేసాను చేశా చేసా పెట్టాను పెట్టా ayyindi ayindi
aindi ayyayi ayinayi chesanu chesaanu pettanu लगे लगा लगी हुए हुआ हुई गए गये किए किये किया आया आए lage laga lagi hue hua hui gaye gaya
kiye kiya kie aaya aaye""")
SPENDER = words("spent paid bought purchased gave sent transferred donated got ordered had ate drank took filled recharged refilled")

# What may stand around the thing and is not part of its name
EDGE = words("""on for at to in towards toward of the a an some by with from as and it this that worth using only just also
కి కు కోసం మీద లో లోకి తో లకి లకు ల ki ku kosam meeda meedha lo loki tho
के का की को में पर पे लिए से और ke ka ko mein me main par pe pay liye lie se aur""")
OWN = words("""i i've i'd we we've my our us have has had already about around approximately roughly total totally altogether amount sum
నేను మేము నా మా మొత్తం డబ్బులు డబ్బు nenu memu naa na maa mottam motham dabbulu dabbu
मैंने मैने मैं हमने हम मेरे मेरा मेरी कुल पैसे पैसा हैं है थे था कर दे तो maine mainey main humne hamne hum mere mera meri kul paise paisa hain hai tha thay kar
okay ok so then hey kocherla sir please yes well oh more another extra""")
# ... and these make it something else: a question, a plan, a refusal, somebody else's money, another command
NOT = words("""how what when where who why which whom whose should can could would will shall may might must need needs want wants wanted if than
under below above between price salary earn earned received credited refund refunded refunds cashback not don't didn't haven't never won't
wouldn't he she they you your his her their him them tomorrow next later remind reminder alarm timer divided multiplied plus minus times
equals is are am be been owe owes lend borrow borrowed save saved win won lost attention list cart basket playlist todo
ఎంత ఎన్ని ఎలా ఎందుకు ఎప్పుడు ఎవరు ఏమి ఏంటి ఎక్కడ కాదు లేదు వద్దు కావాలి రేపు గుర్తు జీతం వచ్చాయి వచ్చింది entha enta ela enduku eppudu evaru kaadu ledu vaddu kavali repu gurthu
कितना कितने कितनी क्या कब कैसे क्यों कौन कहां नहीं मत चाहिए होगा होंगे होगी याद दिलाना भेजो दो मिले मिला मिली कमाए तनख्वाह सैलरी उसने उन्होंने तुमने आपने
kitna kitne kitni kya kab kaise kyun kyon kaun kahan nahi nahin mat chahiye hoga honge yaad dilana bhejo mile mila kamaye usne unhone tumne aapne""")
_NOT_YET = re.compile(r"[\u0C00-\u0C7F]+(?:తుంది|తాయి|తాను|ాలి|చ్చు|తున్నాను|తున్నా)|[a-z]+(?:tundi|thundi|taanu|thaanu|aali)|[\u0900-\u097F]+(?:ूंगा|ूंगी|ेगा|ेंगे|ेगी)|"
                      r"(?:karna|karne|dena|dene|lagenge|lagega|करना|करने|देना|देने)")
START = words("""call play open close search find show tell order buy pay send transfer message text email type remind set turn increase
decrease raise lower reduce change delete remove cancel calculate convert book reply remember read let let's lets wake go stop pause resume
take lock unlock switch move make create start was were do does did watch navigate""")
ADD = re.compile(r"(?:add|log|record|track|enter|save|put|note|write)")
NOTED = words("add log record track enter save put note write down new entry రాయి రాయండి రాసుకో రాసుకోండి నోట్ చేయి చెయ్యి చేయండి జోడించు చేర్చు యాడ్ raayi rayi raasuko "
              "rasuko cheyi cheyyi chey लिखो लिख लो लिखिए नोट करो जोड़ो जोड़ दो ऐड likho likh jodo jod karo")
EXPENSE = re.compile(r"expen[sc]es?")
# These words are also commands or carry a number of their own ("watch 300", "bus 216"): not enough by themselves
NOT_ALONE = {"watch", "books", "blood test", "bus", "train", "flight", "metro", "car", "bike", "scooter", "course", "exam", "school", "college",
             "prime", "phone", "mess", "game", "movie", "gym"}
_HAVE = words("i we i've we've i'd have has had")
_LINK = re.compile(r"and|&|plus|aur|और|ఇంకా|మరియు|inka|[,.;!?।]")
_STOP_AT = words("because but so when while since after before which who then కాబట్టి ఎందుకంటే क्योंकि लेकिन kyunki lekin kyonki")
_FIX = {"launch": "lunch", "otto": "auto", "petroll": "petrol", "spend": "spent", "expence": "expense", "expences": "expenses"}

# -- when ---------------------------------------------------------------------------------------------------------
_DAY = [(tuple(clean(x).split()), n) for n, names in {
    2: "day before yesterday|మొన్న|monna|परसों|parson|parso", 1: "yesterday|last night|నిన్న|ninna|कल|kal",
    0: "today|tonight|just now|now|this morning|this afternoon|this evening|this night|ఈ రోజు|ఈరోజు|నేడు|ఇవాళ|ఇవ్వాళ|ఇప్పుడు|ఇప్పుడే|ee roju|eeroju|ivala|ivaala|ivvala|"
       "ippudu|ippude|आज|अभी|aaj|abhi"}.items() for x in names.split("|")]
_PART = words("morning afternoon evening night ఉదయం మధ్యాహ్నం సాయంత్రం రాత్రి పొద్దున udayam madhyahnam sayantram ratri सुबह दोपहर शाम रात subah dopahar shaam sham raat")
_WEEKDAY = {clean(x): i for i, names in enumerate((
    "monday సోమవారం सोमवार somavaram somvar", "tuesday మంగళవారం मंगलवार mangalavaram mangalvar", "wednesday బుధవారం बुधवार budhavaram budhvar",
    "thursday గురువారం गुरुवार guruvaram guruvar", "friday శుక్రవారం शुक्रवार shukravaram shukravar", "saturday శనివారం शनिवार shanivaram shanivar",
    "sunday ఆదివారం रविवार aadivaram adivaram ravivar")) for x in names.split()}
_MONTH = {m: i for i, m in enumerate("january february march april may june july august september october november december".split(), 1)}
_PERIOD = re.compile(r"\b(?:this|last) (?:week|month|year)\b|ఈ (?:వారం|నెల)|इस (?:हफ्ते|महीने)|\b(?:is hafte|is mahine|ee vaaram|ee nela)\b")
_AGO = {("days", "ago"), ("day", "ago"), ("days", "back"), ("day", "back"), ("రోజుల", "క్రితం"), ("दिन", "पहले"), ("din", "pehle"), ("rojula", "kritam")}


def _when(w: list[str], today: dt.date) -> tuple[int, set[int]]:
    """(how many days ago, the indices of the words that say so)"""
    ago, used = 0, set()
    for i in range(len(w)):
        for name, n in _DAY:
            if tuple(w[i:i + len(name)]) == name and not used & {i}:
                ago = max(ago, n)
                used.update(range(i, i + len(name)))
        if tuple(w[i:i + 2]) in _AGO and i and w[i - 1].isdigit():
            ago = int(w[i - 1])
            used.update((i - 1, i, i + 1))
        if (day := _WEEKDAY.get(w[i])) is not None:
            back = (today.weekday() - day) % 7
            last = i > 0 and w[i - 1] in ("last", "పోయిన", "గత", "पिछले", "pichle")
            ago = back or (7 if last else 0)
            used.update({i, i - 1} if last or i and w[i - 1] == "on" else {i})
    for i, t in enumerate(w):  # "on the 5th of January", "January 5"
        if t in _MONTH and (at := next((k for k in (i - 1, i - 2, i - 3, i + 1) if 0 <= k < len(w) and w[k].isdigit()
                                        and 1 <= int(w[k]) <= 31), None)) is not None:
            for year in (today.year, today.year - 1):
                try:
                    day = dt.date(year, _MONTH[t], int(w[at]))
                except ValueError:
                    continue
                if day <= today:
                    ago = (today - day).days
                    used.update(range(min(at, i), max(at, i) + 1 + (w[i + 2:i + 3] in (["st"], ["nd"], ["rd"], ["th"]))))
                    break
    return ago, used | {i for i, t in enumerate(w) if t in _PART}


# -- "spent 250 on lunch" --------------------------------------------------------------------------------------------

def _choose(found: list[Amount], w: list[str], buying: bool) -> Amount | None:
    """The price among several numbers: "2 shirts for 1500"."""
    if len(found) > 1 and len(big := [a for a in found if a.value >= 10]) < len(found):
        found = big
    if len(found) > 1:
        near = [a for a in found if MONEY.fullmatch(_get(w, a.end)) or MONEY.fullmatch(_get(w, a.start - 1))]
        found = near or [a for a in found if _get(w, a.start - 1) in (
            ("for", "at", "worth", "cost", "was", "were") if buying else ("spent", "paid", "gave", "of"))]
    return found[0] if len(found) == 1 else None


def _get(w: list[str], i: int) -> str:
    return w[i] if 0 <= i < len(w) else ""


def _verb(w: list[str]) -> str:
    """The clearest sign of spending in the sentence."""
    for name, rx in (("pay", PAY), ("buy", BUY)):
        if any(rx.fullmatch(t) for t in w):
            return name
    return next((name for name, names in (("give", GIVE), ("fill", FILL), ("took", TOOK), ("cost", COST)) if any(t in names for t in w)), "")


def _is_verb(t: str) -> bool:
    return bool(PAY.fullmatch(t) or BUY.fullmatch(t)) or any(t in s for s in (GIVE, FILL, TOOK, COST))


def _one(w: list[str], verb: str, noted: bool, when: tuple[int, set[int]], spelled: dict[str, str]) -> dict | None:
    """The expense in this part of the sentence; ``verb``: its own sign of spending, or that of the part before."""
    ago, used = when
    at = {i: t for i, t in enumerate(w) if i not in used}
    found, measures = find_amounts([at.get(i, ".") for i in range(len(w))])
    buying = verb in ("buy", "took")
    a = _choose(found, w, buying)
    if a is None or any(t in NOT or _NOT_YET.fullmatch(t) for t in at.values()):
        return None
    sums = {i for i in range(len(w)) if MONEY.fullmatch(w[i])} | set(range(a.start, a.end))
    rupees = any(MONEY.fullmatch(t) for t in w)
    before = a.start - 1 - bool(MONEY.fullmatch(_get(w, a.start - 1)))
    if _get(w, before) in EDGE:
        sums.add(before)  # "a book for 300 on Amazon"
    after = _get(w, a.end)
    named = any(EXPENSE.fullmatch(t) for t in w)
    straight = (bool(after) and not rupees and a.end not in used and after not in EDGE | OWN and not _is_verb(after) and not _LINK.fullmatch(after)
                and not any(bare(t) != t for t in w[a.end:a.end + 3]))
    if straight and verb not in ("pay", "fill") and not named:
        return None  # "bought 12 eggs", "10 టీలు తాగాను": how many, not how much
    spender = next((i for i, t in enumerate(w) if t in SPENDER), None)
    if spender is not None and any(t not in EDGE | OWN and not find([t])[2] for i, t in at.items() if i < spender and i not in sums | measures):
        return None  # "my brother spent 500"
    if any(t in ("ने", "ne") for t in w) or verb == "give" and any(t in ("me", "mujhe", "मुझे", "నాకు", "naaku", "naku") for t in w):
        return None  # "Ravi ne 500 diye", "gave me 500"
    if verb in ("took", "give") and spender is not None and w[spender] == "got" and "from" in w:
        return None
    rest = []
    for i, t in at.items():
        if t in _STOP_AT and rest:
            break
        if i in sums or i in measures or t in OWN or t == "dollars" or _is_verb(t) or noted and (t in NOTED or EXPENSE.fullmatch(t)):
            continue
        rest.append(t)
    while rest and (rest[0] in EDGE or _LINK.fullmatch(rest[0])):
        rest.pop(0)
    while rest and (rest[-1] in EDGE or _LINK.fullmatch(rest[-1]) or re.fullmatch(r"కి|కు", rest[-1])):
        rest.pop()
    rest = tokens(_PERIOD.sub(" ", " ".join(t for t in rest if t not in ("?", "!", "."))))  # "... on shopping this week"
    category, item, known = find(rest)
    if "recharged" in w:
        category, item = "bills", "recharge"
    loose = [t for i, t in enumerate(rest) if i not in known and t not in EDGE and not _LINK.fullmatch(t)]
    if verb in ("pay", "buy") or named:
        ok = len(rest) <= 9
    elif verb or noted:
        ok = len(rest) <= 7 and (bool(known) or rupees and verb != "cost" or verb == "give" and a.value >= 10 and 0 < len(rest) <= 3)
    else:  # no word for spending at all: a thing everybody buys, and nothing else
        sure = rupees or a.start and w[a.start - 1] in EDGE or after in EDGE or bool(rest) and bare(rest[-1]) != rest[-1]
        ok = (bool(known) and not loose and a.value >= 10 and (sure or not a.pair and item not in NOT_ALONE)
              and not any(t in _HAVE for t in w))  # "I have 500 rupees for lunch"
    if not ok:
        return None
    if rest:
        rest[-1] = bare(rest[-1])
    if "recharged" in w and rest and rest[-1] != "recharge":
        rest.append("recharge")  # "recharged my phone for 299"
    what = re.sub(r"\s+([,.])", r"\1", " ".join(spelled.get(t, t) for t in rest))[:80]
    return {"amount": a.value, **({"what": what} if what else {}), **({"category": category, "item": item} if category else {}),
            **({"days_ago": ago} if ago else {}), **({"currency": "other"} if "dollars" in w else {})}


def _add(text: str, w: list[str], today: dt.date) -> Intent | None:
    lead = list(w)
    while lead and lead[0] in ("please", "ok", "okay", "hey", "kocherla", "can", "could", "you", "also", "so", ","):
        lead.pop(0)
    noted = bool(lead) and bool(ADD.fullmatch(lead[0])) and not (lead[0] in ("note", "write", "save", "put") and not any(EXPENSE.fullmatch(t) for t in lead)) \
        or any(t in NOTED - {"new", "down", "entry"} for t in lead) and any(PAY.fullmatch(t) for t in lead) or any(EXPENSE.fullmatch(t) for t in lead)
    if not lead or lead[0] in START or "note" in lead and not any(EXPENSE.fullmatch(t) or PAY.fullmatch(t) for t in lead):
        return None  # "add a note lunch 250" is a note
    spelled = {clean(x): x for x in re.findall(r"[A-Za-z][A-Za-z'’]*", text) if not x.islower() and clean(x) not in _FIX}
    # "250 on lunch, 80 on auto and 500 on petrol": every part with an amount of its own is one expense
    inside = {i for a in find_amounts(lead)[0] for i in range(a.start, a.end)}  # "two hundred and fifty" is one amount
    parts, seps = [[]], []
    for i, t in enumerate(lead):
        if _LINK.fullmatch(t) and i not in inside:
            parts.append([])
            seps.append(t)
        else:
            parts[-1].append(t)
    joined: list[list[str]] = []
    for k, part in enumerate(parts):
        has = bool(find_amounts(part)[0])
        if joined and not has and part:
            if part[0] in START:
                return None  # "... and open YouTube": two commands, see router._multi
            joined[-1] += [seps[k - 1], *part]
        elif joined and has and not find_amounts(joined[-1])[0]:
            # "I went to the market and spent 250 on vegetables"
            if not (PAY.fullmatch(part[0]) or BUY.fullmatch(part[0]) or part[0] in OWN and _verb(part) in ("pay", "buy")):
                joined[-1] += [seps[k - 1], *part]
            elif joined[-1][0] in START or any(t in NOT for t in joined[-1]):
                return None
            else:
                joined[-1] = part
        elif part:
            joined.append(list(part))
    if not joined or len(joined) > 8:
        return None
    # "yesterday I spent 300 on petrol and 50 on tea": the day holds for the parts that name none
    when = [_when(part, today) for part in joined]
    days = [ago if any(part[i] not in _PART for i in used) else None for part, (ago, used) in zip(joined, when)]
    for order in (range(1, len(days)), range(len(days) - 2, -1, -1)):
        for k in order:
            days[k] = days[k - 1 if order.step > 0 else k + 1] if days[k] is None else days[k]
    steps, verb = [], ""
    for part, day, (_, used) in zip(joined, days, when):
        verb = _verb(part) or verb
        one = _one(part, verb, noted, (day or 0, used), spelled)
        if one is None:
            return None
        steps.append({"tool": "expense_add", "args": one})
    return Intent("tool", "expense_add", steps[0]["args"]) if len(steps) == 1 else Intent("multi", args={"steps": steps})


# -- "how much did I spend this week?" -----------------------------------------------------------------------------------

_PERIODS = [(re.compile(rf"(?<![\w\u0900-\u0D7F])(?:{x})(?![\w\u0900-\u0D7F])"), name) for name, x in {
    "yesterday": r"yesterday(?:'s)?|నిన్న(?:టి)?|ninna(?:ti)?|कल|kal",
    "today": r"today(?:'s)?|ఈ\s?రోజు(?:టి)?|ఇ(?:వా|వ్వా)ళ(?:్టి|టి)?|నేడు|ee\s?roju|iv+a+la|आज|aaj",
    "last_week": r"(?:last|previous|past) week(?:'s)?|(?:పోయిన|గత|క్రితం|లాస్ట్) వార[\u0C00-\u0C7F]*|(?:poyina|last|gata) v[a]+ram(?:lo)?|पिछले (?:हफ्ते|सप्ताह)|(?:pichh?le|last) haf?te",
    "this_week": r"this week(?:'s)?|ఈ\s?వార[\u0C00-\u0C7F]*|ee\s?v[a]+ram(?:lo)?|इस (?:हफ्ते|सप्ताह)|(?:is|iss) haf?te",
    "last_month": r"(?:last|previous) month(?:'s)?|(?:పోయిన|గత|క్రితం|లాస్ట్) నెల[\u0C00-\u0C7F]*|(?:poyina|last|gata) nela(?:lo)?|पिछले (?:महीने|माह)|(?:pichh?le|last) mahine",
    "this_month": r"(?:this|the) month(?:'s)?|ఈ\s?నెల[\u0C00-\u0C7F]*|ee\s?nela(?:lo)?|इस (?:महीने|माह)|(?:is|iss) mahine",
    "this_year": r"this year(?:'s)?|ఈ\s?(?:సంవత్సర|ఏడాది|యేడాది)[\u0C00-\u0C7F]*|ee\s?(?:samvatsaram|edadi)|इस साल|is saal"}.items()]
SPEND = re.compile(r"spend|spending|spendings|spent|expen[sc]es?|expenditures?|ఖర్చ[\u0C00-\u0C7F]*|k(?:h)?arch[a-z]*|खर्च[\u0900-\u097F]*")
_ASK = words("how what what's where tell show give read list total report summary breakdown ఎంత ఎన్ని చెప్పు చెప్పండి చూపించు చూపించండి మొత్తం entha enta cheppu cheppandi "
             "chupinchu mottam motham कितना कितने कितनी बताओ बताइए दिखाओ दिखाइए कुल kitna kitne kitni batao bataiye dikhao kul")
_AROUND = words("""i i've we my our me us the a all money much many did do have has so far till until up now in for of on during overall altogether rupees please by
category go went gone out is are was were add been at to and get see let
నేను నా నాకు డబ్బు డబ్బులు చేశాను చేసాను చేశా పెట్టాను పెట్టా అయింది అయ్యింది అయ్యాయి మీద కి కు లో కోసం వరకు ఇప్పటి ఇప్పటివరకు ఎక్కడ nenu naa na naaku dabbu dabbulu chesanu
chesaanu pettanu ayyindi ayindi ayyayi meeda ki ku lo kosam varaku
मैंने मैने मेरा मेरे मेरी मुझे पैसा पैसे का के की पर पे में किया किए किये हुआ हुए अब तक है हैं कहां maine mera mere meri mujhe paisa paise ka ke ko par pe mein me kiya kiye hua hue ab tak hai hain
kocherla hey ok okay sir what's""")
_LIST = re.compile(r"\b(?:list|show|read|details?|entries)\b|చూపించు|చూపించండి|వివరాలు|\b(?:chupinchu|vivaralu|dikhao)\b|दिखाओ|दिखाइए|विवरण|\bwhat\b.*\bspen[dt]\b.*\bon\W*$")
_DELETE = re.compile(r"\b(?:delete|remove|undo|cancel|erase|hatao|hata do|mitao|teesey\w*|tisey\w*|thisey\w*)\b|తీస[ెే]య[\u0C00-\u0C7F]*|తీసివేయి|తొలగించ[\u0C00-\u0C7F]*|డిలీట్|हटाओ|हटा दो|मिटाओ|डिलीट")
_CHANGE = re.compile(r"\b(?:change|correct|update|edit|fix|make|marchu|maarchu|badlo|badal do)\b|మార్చ[\u0C00-\u0C7F]*|बदलो|बदल दो|ठीक करो")
_LAST = words("""the my that this last latest previous recent one entry expense expenses of to as from for it is was be should please a an do does chey cheyi cheyyi karo kar
చివరి ఆఖరి ఆ నా ఖర్చు ఖర్చుని ఖర్చును చెయ్ చేయి చెయ్యి చేయండి కి గా ని chivari aakhari aa naa na kharchu kharchuni ki ga ni आखिरी पिछला मेरा खर्च खर्चा को कर दो करो आखरी aakhri akhri
pichla mera kharcha kharch ko""")


def _manage(t: str, w: list[str]) -> Intent | None:
    """"Delete the last expense", "change the lunch expense to 300"."""
    if not any(SPEND.fullmatch(x) for x in w) or len(w) > 12:
        return None
    gone, new = _DELETE.search(t), _CHANGE.search(t)
    if not gone and not new:
        return None
    found, _ = find_amounts(w)
    verbs = set(re.findall(r"[\w\u0900-\u0D7F]+", (gone or new)[0]))
    rest = [x for i, x in enumerate(w) if x not in _LAST | verbs and not SPEND.fullmatch(x) and not MONEY.fullmatch(x) and not _LINK.fullmatch(x)
            and not any(a.start <= i < a.end for a in found)]
    category, item, known = find(rest)
    if len(known) < len(rest) or len(found) > (1 if gone else 2):
        return None
    which = {"which": item} if item else {}
    if gone:
        return Intent("tool", "expense_delete", {**which, **({"amount": found[0].value} if found else {})})
    if not found:
        return None
    return Intent("tool", "expense_change", {**which, "amount": found[-1].value, **({"was": found[0].value} if len(found) == 2 else {})})


def _total(t: str, w: list[str]) -> Intent | None:
    period, rest = "", t
    for rx, name in _PERIODS:
        if rx.search(rest):
            period, rest = name, rx.sub(" ", rest, count=1)
            break
    left = tokens(rest)
    asked_pay = left[:2] == ["how", "much"] and any(x in ("pay", "paid") for x in left)  # "how much did I pay for petrol"
    went = bool(re.match(r"where (?:did|has|does) (?:all )?(?:of )?my money (?:go|gone)\b", rest.strip()))
    if not (any(SPEND.fullmatch(x) for x in left) or asked_pay or went) or find_amounts(left)[0]:
        return None
    if not (period or any(x in _ASK for x in left) or any(EXPENSE.fullmatch(x) for x in left)):
        return None
    words_left = [x for x in left if not SPEND.fullmatch(x) and not _LINK.fullmatch(x) and not (asked_pay and x in ("pay", "paid"))]
    thing = [x for x in words_left if x not in _ASK | _AROUND and x not in ("what's", "category")]
    name = " ".join(bare(x) for x in thing)
    args: dict = {"period": period or "this_month"}
    if name in GROUPS:
        args["category"] = GROUPS[name]
    elif thing:
        category, item, known = find(thing)
        if len(known) == len(thing):
            args["item"] = item
        elif re.match(r"how much (?:money )?(?:did|have) (?:i|we) (?:spend|spent) (?:\w+ )*?(?:on|for) ", " ".join(tokens(t))) and len(thing) <= 3:
            args["what"] = name
        else:
            return None
    listed = _LIST.search(rest) and not re.search(r"how much|ఎంత|entha|कितन|kitn|total|మొత్తం", t)
    return Intent("tool", "expense_list" if listed else "expense_total", args)


def expense_intent(text: str, today: dt.date | None = None) -> Intent | None:
    """The request about expenses in this sentence, or None."""
    if len(text) > 240:
        return None
    w = [_FIX.get(t, t) for t in tokens(text)]
    while w and _LINK.fullmatch(w[-1]):
        w.pop()
    if not w or w[0] == "type":
        return None
    t = " ".join(w)
    return _manage(t, w) or _total(t, w) or _add(text, w, today or dt.date.today())

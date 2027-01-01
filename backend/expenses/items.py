"""What money is spent on: the categories, and everyday things in English, Telugu and Hindi with the category they belong to."""
from __future__ import annotations

import re

from .amounts import clean

CATEGORIES = {  # as they are spoken in "500 on food": English, Telugu, Hindi
    "food": ("food", "తిండికి", "खाने पर"),
    "groceries": ("groceries", "సరుకులకి", "राशन पर"),
    "travel": ("travel", "ప్రయాణాలకి", "आने-जाने पर"),
    "bills": ("bills", "బిల్లులకి", "बिलों पर"),
    "home": ("the house", "ఇంటికి", "घर पर"),
    "shopping": ("shopping", "షాపింగ్‌కి", "शॉपिंग पर"),
    "health": ("health", "ఆరోగ్యానికి", "सेहत पर"),
    "personal": ("personal care", "పర్సనల్ కేర్‌కి", "पर्सनल केयर पर"),
    "education": ("education", "చదువుకి", "पढ़ाई पर"),
    "entertainment": ("entertainment", "వినోదానికి", "मनोरंजन पर"),
    "gifts": ("gifts and donations", "బహుమతులకి", "गिफ़्ट और दान पर"),
    "other": ("other things", "ఇతర వాటికి", "बाकी चीज़ों पर"),
}

# One thing per entry, its English name first. With a star: says little by itself ("hospital bill" is health, not bills)
_ITEMS = {
    "food": """
lunch, lanch, launch, లంచ్, लंच; dinner, డిన్నర్, डिनर; breakfast, బ్రేక్‌ఫాస్ట్, ब्रेकफास्ट, नाश्ता, nashta, naashta; brunch;
tiffin, tiffins, టిఫిన్, టిఫిన్లు, टिफिन; snacks, snack, స్నాక్స్, स्नैक्स; tea, chai, chaai, chaay, టీ, చాయ్, ఛాయ్, चाय; coffee, కాఫీ, कॉफी;
*food, meal, meals, తిండి, భోజనం, అన్నం, खाना, खाने, tindi, thindi, bhojanam, annam, khana, khaana, khaane; biryani, biriyani, biriani, బిర్యానీ,
బిరియానీ, बिरयानी; pizza, పిజ్జా, पिज्जा; burger, బర్గర్, बर्गर; ice cream, icecream, ఐస్ క్రీమ్, ఐస్‌క్రీమ్, आइसक्रीम, आइस क्रीम; juice, జ్యూస్, जूस;
sweets, స్వీట్స్, స్వీట్లు, मिठाई, mithai; cake, కేక్, केक; chocolate, చాక్లెట్, चॉकलेट; biscuits, biscuit, బిస్కెట్లు, बिस्कुट; restaurant,
రెస్టారెంట్, रेस्टोरेंट; hotel, హోటల్, होटल; canteen, క్యాంటీన్, कैंटीन; mess; swiggy, స్విగ్గీ, स्विगी; zomato, జొమాటో, ज़ोमैटो; dosa, దోశ, డోసా, डोसा;
idli, ఇడ్లీ, इडली; samosa, సమోసా, समोसा; puri, పూరీ, पूरी; noodles; sandwich; fried rice; cool drink, cooldrink, cold drink, కూల్ డ్రింక్;
water bottle, వాటర్ బాటిల్; paan, పాన్, पान""",
    "groceries": """
groceries, grocery, provisions, సరుకులు, కిరాణా, राशन, किराना, sarukulu, kirana, ration, rashan; vegetables, vegetable, veggies, కూరగాయలు,
सब्ज़ी, सब्ज़ियाँ, सब्जियां, kuragayalu, kooragayalu, koorgayalu, sabzi, sabji; fruits, fruit, పండ్లు, పళ్ళు, పళ్లు, फल, pandlu, phal; milk, పాలు, दूध,
paalu, doodh, dudh; rice, బియ్యం, चावल, biyyam, chawal; curd, yogurt, పెరుగు, दही, perugu, dahi; eggs, egg, గుడ్లు, अंडे, gudlu, ande; oil, నూనె, तेल,
noone, tel; chicken, చికెన్, चिकन; mutton, మటన్, मटन; fish, చేపలు, मछली, chepalu, machli; flour, పిండి, आटा, pindi, atta; sugar, పంచదార, చక్కెర, चीनी,
cheeni; bread, బ్రెడ్, ब्रेड; onions, ఉల్లిపాయలు, प्याज़; supermarket, సూపర్ మార్కెట్; dmart; blinkit; zepto; bigbasket; instamart""",
    "travel": """
petrol, పెట్రోల్, పెట్రోలు, पेट्रोल; diesel, డీజిల్, डीज़ल; fuel; auto, autos, rickshaw, riksha, ఆటో, రిక్షా, ऑटो, रिक्शा; cab, taxi, క్యాబ్, టాక్సీ, టాక్సి, कैब,
टैक्सी; uber, ఊబర్, उबर; ola, ఓలా, ओला; rapido, ర్యాపిడో, रैपिडो; bus, బస్, బస్సు, बस; train, ట్రైన్, రైలు, ट्रेन; metro, మెట్రో, मेट्रो; flight, ఫ్లైట్, फ्लाइट;
*ticket, tickets, టికెట్, టికెట్లు, टिकट; toll, టోల్, टोल; parking, పార్కింగ్, पार्किंग; *travel, trip, journey, fare, ప్రయాణం, చార్జీలు, सफर; puncture,
పంక్చర్, पंचर; bike, బైక్, बाइक; car, కారు, कार; scooter, స్కూటర్, स्कूटर""",
    "bills": """
electricity, current, కరెంట్, కరెంటు, బిజిలీ, बिजली, bijli, bijlee; recharge, రీఛార్జ్, రీచార్జ్, रिचार्ज; internet, wifi, broadband, ఇంటర్నెట్, వైఫై,
इंटरनेट, वाईफाई; gas, cylinder, గ్యాస్, సిలిండర్, गैस, सिलेंडर; *bill, bills, బిల్లు, బిల్, బిల్లులు, बिल; phone bill, mobile bill, ఫోన్ బిల్లు, ఫోన్ బిల్, फोन का बिल;
water bill, వాటర్ బిల్లు, నీటి బిల్లు, पानी का बिल; emi, ఈఎంఐ, ईएमआई; loan, లోన్, लोन; insurance, ఇన్సూరెన్స్, बीमा; tax, పన్ను, टैक्स; dth; subscription""",
    "home": """
rent, అద్దె, *किराया, adde, *kiraya; maid, పనిమనిషి, कामवाली; plumber, ప్లంబర్, प्लंबर; electrician, ఎలక్ట్రీషియన్; carpenter; *repair, repairs, రిపేర్, मरम्मत,
रिपेयर; furniture, ఫర్నిచర్, फर्नीचर; cleaning; laundry, లాండ్రీ, लॉन्ड्री; ironing, ఇస్త్రీ, इस्त्री; *house, home, ఇల్లు, ఇంటి, घर""",
    "shopping": """
clothes, బట్టలు, కపడే, कपड़े, battalu, kapde; dress, డ్రెస్, ड्रेस; shirt, tshirt, t shirt, షర్ట్, చొక్కా, शर्ट; jeans, జీన్స్, जीन्स; pants; saree, sari, చీర, साड़ी, cheera;
kurta, కుర్తా, कुर्ता; shoes, shoe, షూస్, షూ, जूते, joote; slippers, sandals, చెప్పులు, चप्पल, cheppulu, chappal; *shopping, షాపింగ్, शॉपिंग; amazon, అమెజాన్,
अमेज़न; flipkart, ఫ్లిప్‌కార్ట్, फ्लिपकार्ट; myntra; meesho; ajio; watch, వాచ్, घड़ी; bag, బ్యాగ్, बैग; headphones, earphones, earbuds; charger, ఛార్జర్, चार्जर;
mobile cover, phone cover; *phone, mobile, ఫోన్, मोबाइल, फोन; laptop, ల్యాప్‌టాప్, लैपटॉप; toys, toy, బొమ్మలు, खिलौने; cosmetics, makeup; perfume""",
    "health": """
medicine, medicines, tablets, tablet, మందులు, మాత్రలు, दवा, दवाई, दवाइयाँ, दवाइयां, mandulu, maatralu, dawai, dava, dawa, davai; doctor, consultation,
డాక్టర్, डॉक्टर; hospital, clinic, హాస్పిటల్, ఆసుపత్రి, अस्पताल, हॉस्पिटल, aspatal; medical, pharmacy, మెడికల్, मेडिकल; gym, జిమ్, जिम; dentist; blood test, scan""",
    "personal": """
haircut, hair cut, హెయిర్ కట్, హెయిర్‌కట్, కటింగ్, हेयरकट; salon, saloon, సెలూన్, सैलून; parlour, parlor, పార్లర్, पार्लर; barber, नाई; soap, సబ్బు, साबुन; shampoo, షాంపూ, शैम्पू""",
    "education": """
books, book, notebook, notebooks, పుస్తకాలు, పుస్తకం, బుక్స్, బుక్, किताब, किताबें, pustakalu, pustakam, kitab, kitaben; *fees, fee, ఫీజు, ఫీజులు, फीस; course, class,
classes, కోర్సు, कोर्स; tuition, ట్యూషన్, ट्यूशन; coaching, కోచింగ్, कोचिंग; school, స్కూల్, स्कूल; college, కాలేజ్, కాలేజీ, कॉलेज; exam, పరీక్ష, परीक्षा; pen,
pens, పెన్, पेन; stationery, స్టేషనరీ, स्टेशनरी; xerox, printout, printouts, జిరాక్స్, ज़ेरॉक्स""",
    "entertainment": """
movie, movies, film, cinema, sinima, sinema, సినిమా, మూవీ, फिल्म, मूवी, सिनेमा; netflix, నెట్‌ఫ్లిక్స్, नेटफ्लिक्स; hotstar; prime; spotify; game, games, గేమ్, गेम; concert; *party, పార్టీ,
पार्टी; picnic; outing""",
    "gifts": """
gift, gifts, present, గిఫ్ట్, బహుమతి, गिफ्ट, तोहफा; donation, donations, charity, విరాళం, दान; temple, గుడి, मंदिर, gudi, mandir; flowers, పూలు, फूल""",
}
_CASE = ("కోసం", "కి", "కు", "కే", "లో", "తో", "ని", "ను")


def bare(word: str) -> str:
    """Telugu: without the ending that means "for", "on" or "in": "పెట్రోల్కి" -> "పెట్రోల్", "అన్నానికి" -> "అన్నం"."""
    if re.match(r"[\u0C00-\u0C7F]{3}", word):
        if re.search(r"ాని(?:కి|కు)$", word) and len(word) > 7:
            return word[:-5] + "ం"
        for end in _CASE:
            root = word[:-len(end)]
            # "బ్యాంకు" and "ట్రక్కు" end like that by themselves
            if word.endswith(end) and len(root) > 1 and not root.endswith(("ం", "క్")):
                return root + ("ు" if end in ("కి", "కు") and root.endswith(("ల", "ళ")) else "")  # several: "పళ్ళకి", "బట్టలకి"
    return word


NAMES: dict[str, tuple[str, str, bool]] = {}  # a name -> (category, the thing in English, says little by itself)
SPOKEN: dict[str, dict[str, str]] = {}  # the thing in English -> what it is called in each language
for _cat, _text in _ITEMS.items():
    for _entry in _text.replace("\n", " ").split(";"):
        _raw = [x.strip().lstrip("*") for x in _entry.split(",") if x.strip()]
        SPOKEN[_raw[0]] = {"en": _raw[0], **{k: n for k, rx in (("te", "[\u0C00-\u0C7F]"), ("hi", "[\u0900-\u097F]"))
                                            if (n := next((x for x in _raw if re.match(rx, x)), None))}}
        _names = [clean(x).strip() for x in _entry.split(",") if x.strip()]
        for _n in _names:
            NAMES.setdefault(_n.lstrip("*"), (_cat, _names[0].lstrip("*"), _n.startswith("*") or _names[0].startswith("*")))
_LONGEST = max(len(n.split()) for n in NAMES)
# "how much on food?" asks for the category; "on petrol?" for the thing
GROUPS = {clean(n): cat for cat, names in {
    "food": "food|eating|eating out|తిండి|భోజనం|खाना|खाने|tindi|khana|khaane", "groceries": "groceries|grocery|సరుకులు|కిరాణా|राशन|kirana|ration",
    "travel": "travel|travelling|traveling|transport|transportation|commute|commuting|ప్రయాణం|ప్రయాణాలు|सफर|यात्रा",
    "bills": "bill|bills|బిల్లులు|బిల్లు|बिल", "home": "home|house|household|ఇల్లు|ఇంటి|घर", "shopping": "shopping|షాపింగ్|शॉपिंग",
    "health": "health|medical|ఆరోగ్యం|सेहत", "education": "education|studies|study|చదువు|पढाई", "personal": "personal care",
    "entertainment": "entertainment|fun|వినోదం|मनोरंजन", "gifts": "gifts|donations|gifts and donations"}.items() for n in names.split("|")}


def _forms(word: str) -> list[str]:
    """The word, and the forms it may stand for: "shirts", "పెట్రోల్కి", "नाश्ते", "कपडों"."""
    out = [word, bare(word)]
    if word.endswith("s") and len(word) > 3:
        out += [word[:-1], word[:-2] if word.endswith("es") else word[:-1]]
    if word.endswith("े"):
        out.append(word[:-1] + "ा")
    if word.endswith("ों"):
        out += [word[:-2] + "े", word[:-2] + "ा", word[:-2]]
    return out


def _named(words: list[str], i: int) -> tuple[tuple[str, str, bool], int] | None:
    for n in range(min(_LONGEST, len(words) - i), 0, -1):
        part = words[i:i + n]
        for name in (" ".join([*part[:-1], last]) for last in _forms(part[-1])):
            if name in NAMES:
                return NAMES[name], i + n
    return None


def find(words: list[str]) -> tuple[str, str, set[int]]:
    """(category, the thing in English, the indices of the words that name things); ("", "", set()) when nothing is known."""
    hits, seen, i = [], set(), 0
    while i < len(words):
        got = _named(words, i)
        if got is None:
            i += 1
            continue
        hits.append(got[0])
        seen.update(range(i, got[1]))
        i = got[1]
    best = next((h for h in hits if not h[2]), hits[0] if hits else ("", "", False))
    return best[0], best[1], seen

"""Search a food-delivery or grocery app by voice: "order biryani on Swiggy", "blinkit lo milk".

KOCHERLA opens the store's own public search page and stops there. It never adds to a cart,
places an order or pays: the user picks, adds to the cart and pays in the app. A UPI app such as
PhonePe opens from the store's own checkout, and the user's fingerprint or UPI PIN approves the
payment there. KOCHERLA never sees or types a PIN.

Where it opens: on the paired phone when it is connected (the store apps and the UPI apps live
there), otherwise in the laptop's browser. "On my phone" / "on my laptop" choose. The phone app
builds the search link itself from the store name and the words (apps/android/.../Shop.kt), so
the PC never sends it a link to open.

Zomato has no public search link, so it opens Zomato and the user types the dish there.
Ordering by voice is not built in: Swiggy's ordering service for assistants (Swiggy Builders
Club) needs Swiggy's approval, Zomato's allows only listed apps, and Blinkit and Zepto have none.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import quote_plus

from ..tools.registry import Tool, ToolError, ToolRegistry
from ..voice.intents import Intent
from . import system


@dataclass(frozen=True)
class Store:
    label: str
    te: str  # the name in Telugu and Hindi script: those voices cannot read Latin letters
    hi: str
    search: str | None  # the store's public search page; {q} = the search words
    home: str


STORES = {
    "swiggy": Store("Swiggy", "స్విగ్గీ", "स्विगी", "https://www.swiggy.com/search?query={q}", "https://www.swiggy.com/"),
    "instamart": Store("Swiggy Instamart", "స్విగ్గీ ఇన్‌స్టామార్ట్", "स्विगी इंस्टामार्ट",
                       "https://www.swiggy.com/instamart/search?custom_back=true&query={q}",
                       "https://www.swiggy.com/instamart"),
    "zomato": Store("Zomato", "జొమాటో", "ज़ोमैटो", None, "https://www.zomato.com/"),
    "blinkit": Store("Blinkit", "బ్లింకిట్", "ब्लिंकिट", "https://blinkit.com/s/?q={q}", "https://blinkit.com/"),
    # Zepto's app opens www.zeptonow.com links itself, on its search (checked on a phone, 2026-12-31)
    "zepto": Store("Zepto", "జెప్టో", "ज़ेप्टो", "https://www.zeptonow.com/search?query={q}",
                   "https://www.zeptonow.com/"),
}
DEVICES = ["auto", "phone", "pc"]
QUERY_MAX = 80
_CTRL = re.compile(r"[\x00-\x1f\x7f]")


def clean_query(q: str) -> str:
    q = re.sub(r"\s+", " ", _CTRL.sub(" ", q or "")).strip(" ,.!?।\"'“”")
    return q[:QUERY_MAX].strip()


# "biryani from Paradise": Swiggy's search lists the restaurant first for "Paradise biryani", but
# not for "biryani from Paradise" (checked in Swiggy's app, 2026-12-31). Telugu and Hindi already
# say the restaurant first ("Paradise nundi biryani", "Paradise ki biryani"); only the word goes.
_DISH_FROM = re.compile(r"^(?P<dish>.+?)\s+(?:from|at)\s+(?:the\s+)?(?P<place>.+)$", re.I)
_PLACE_OF = re.compile(r"^(?P<place>.+?)(?:\s+(?:nundi|nunchi|lo(?!\s+mein\b)|se|ki|ka|ke|wali|wala|वाली|वाला|से|की|का|के)|"
                       r"[\s\u200c]*(?:నుండి|నుంచి|లో))\s+(?P<dish>.+)$", re.I)
_PLACE_TAIL = re.compile(r"\s+(?:restaurant|hotel|outlet|branch)$", re.I)


def restaurant_first(query: str) -> str:
    """'biryani from Paradise restaurant' -> 'Paradise biryani'."""
    m = _DISH_FROM.match(query) or _PLACE_OF.match(query)
    if not m:
        return query
    return f"{_PLACE_TAIL.sub('', m.group('place').strip())} {m.group('dish').strip()}".strip()


def search_url(store: str, query: str) -> str:
    """The store's search page for the words (its home page when it has no search link)."""
    s = STORES[store]
    q = clean_query(query)
    return s.search.format(q=quote_plus(q)) if s.search and q else s.home


def store_name(store: str, lang: str) -> str:
    s = STORES[store]
    return {"te": s.te, "hi": s.hi}.get(lang, s.label)


# -- the action --------------------------------------------------------------------------------

SEEN_NOTES = {
    "app": "the phone reports the store's app is on its screen (the search results cannot be checked)",
    "browser": "the phone reports its browser is on its screen (the page itself cannot be checked)",
}


class ShopActions:
    def __init__(self, reg: ToolRegistry, hub=None) -> None:
        self.reg = reg
        self.hub = hub  # backend/phone/hub.PhoneHub, or None

    def _phone_connected(self) -> bool:
        from ..phone.hub import PhoneError

        if self.hub is None:
            return False
        try:
            self.hub.phone()
        except PhoneError:
            return False
        return True

    def search(self, store: str, query: str = "", device: str = "auto") -> dict:
        if store not in STORES:
            raise ToolError(f"unknown store '{store}'", "bad_args")
        q = restaurant_first(clean_query(query))
        if device == "phone" or (device == "auto" and self._phone_connected()):
            return self._on_phone(store, q)
        return self._on_pc(store, q)

    def _on_phone(self, store: str, q: str) -> dict:
        from ..phone.hub import UNLOCK_TIMEOUT_S, PhoneError

        if self.hub is None:
            raise ToolError("Your phone is not connected.", "phone_offline")
        try:
            r = self.hub.call_sync("shop", {"store": store, **({"query": q} if q else {})}, timeout=UNLOCK_TIMEOUT_S)
        except PhoneError as e:
            # a Companion app older than 0.5.0 does not know "shop"
            code = "phone_needs_update" if e.code == "phone_bad_command" else e.code
            raise ToolError(str(e), code) from None
        state = r.get("state") if r.get("state") in ("started", "waiting_for_unlock") else "unknown"
        where = r.get("where") if r.get("where") in ("app", "browser") else ""
        front = r.get("in_front") if isinstance(r.get("in_front"), bool) else None  # None: no Usage access
        ok = state == "started" and front is True and bool(where)
        if ok:
            note = SEEN_NOTES[where]
        elif state == "waiting_for_unlock":
            note = "the phone is locked; it opens once the lock screen is dismissed"
        elif state == "started" and front is False:
            note = "the phone opened it, but it was not seen on the screen"
        elif state == "started":
            note = "the phone opened it; without Usage access it cannot check the screen"
        else:
            note = "the phone did not say what happened"
        return {"store": store, "label": STORES[store].label, "query": q, "device": "phone", "state": state,
                "where": where, "searched": r.get("searched") is True, "in_front": front, "verified": ok,
                "verification": note}

    def _on_pc(self, store: str, q: str) -> dict:
        # the same "open websites in my browser, only when asked" permission as YouTube and Gmail
        if not self.reg.youtube_enabled:
            raise ToolError("Opening websites in your browser is turned off.", "sites_off")
        url = search_url(store, q)
        res = system.open_url(url)
        return {"store": store, "label": STORES[store].label, "query": q, "device": "pc", "state": "started",
                "where": "browser", "searched": url != STORES[store].home, **res}


def register_shop_actions(reg: ToolRegistry, hub=None) -> ShopActions:
    a = ShopActions(reg, hub)
    reg.register(Tool(
        "shop_search", "Open Swiggy, Swiggy Instamart, Zomato, Blinkit or Zepto on a search for food or groceries, "
        "on the user's paired phone when it is connected, otherwise in the browser (device phone or pc chooses). It "
        "only opens the search: the user adds to the cart and pays in the app; KOCHERLA never orders or pays",
        {"store": {"type": "string", "enum": list(STORES)}, "query": {"type": "string", "maxLength": QUERY_MAX},
         "device": {"type": "string", "enum": DEVICES}}, a.search, verifies=True, online=True, category="shopping"))
    return a


# -- voice commands ----------------------------------------------------------------------------

_STORE_WORDS = {
    "instamart": r"(?:swiggy\s+|స్విగ్గీ\s+|स्विगी\s+)?(?:insta\s*mart|ఇన్‌?\s*స్టా\s*మార్ట్|ఇన్‌స్టామార్ట్|ఇన్స్టామార్ట్|इंस्टामार्ट|इंस्टा\s*मार्ट)",
    "swiggy": r"(?:swiggy|swiggi|swigy|swiggie|స్విగ్గీ|స్విగ్గి|स्विगी|स्विग्गी)",
    "zomato": r"(?:zomato|zomatto|jomato|జొమాటో|జోమాటో|జొమాటొ|ज़ोमैटो|जोमैटो|ज़ोमाटो|जोमाटो)",
    "blinkit": r"(?:blink\s*it|blinket|blinkitt|బ్లింకిట్|బ్లింక్‌?\s*ఇట్|ब्लिंकिट|ब्लिंक\s*इट)",
    "zepto": r"(?:zepto\s*now|zepto|zeptto|jepto|జెప్టో|జెప్టొ|జేప్టో|ज़ेप्टो|जेप्टो)",
}
STORE = "(?P<store>" + "|".join(_STORE_WORDS.values()) + ")"
_PH = r"(?:phone|mobile|cell\s*phone|smart\s*phone|ఫోన్|ఫోను|మొబైల్|फ़ोन|फोन|मोबाइल)"
_PC = r"(?:laptop|computer|pc|desktop|browser|ల్యాప్‌?\s*టాప్|కంప్యూటర్|బ్రౌజర్|लैपटॉप|कंप्यूटर|ब्राउज़र|ब्राउजर)"
# "... on my phone" anywhere, "phone lo ..." / "फ़ोन पर ..." in front
_DEV_EN = re.compile(rf"(?:\s*,)?\s+(?:on|in|using|from|with)\s+(?:my\s+|the\s+|this\s+)?(?P<d>{_PH}|{_PC})(?!\w)", re.I)
_DEV_PRE = re.compile(rf"^(?:(?:my|the)\s+)?(?P<d>{_PH}|{_PC})[\s\u200c]*(?:lo|లో|pe|par|mein|पर|पे|में)\s+", re.I)
_Q = r"(?P<q>[^,.!?।]{1,80}?)"
_EN_V = (r"(?:order|search(?:\s+for)?|find(?:\s+me)?|look\s+(?:for|up)|get(?:\s+me)?|buy(?:\s+me)?|show(?:\s+me)?|"
         r"bring(?:\s+me)?|i\s+want(?:\s+to\s+(?:order|eat|buy|have))?|i\s+need|i'?d\s+like)")
_TE_V = (r"(?:(?:order|ఆర్డర్|search|సెర్చ్)\s*(?:cheyyi|chey|cheyyandi|chesey|cheseyi|cheyu|pettu|చేయి|చెయ్యి|చేయండి|"
         r"చేసేయ్|చేసేయి|పెట్టు)|vetuku|vethuku|vetaku|వెతుకు|వెతకు|chupinchu|choopinchu|చూపించు|kavali|kaavali|కావాలి|"
         r"teppinchu|తెప్పించు)")
_HI_V = (r"(?:(?:order|ऑर्डर|search|सर्च)\s*(?:karo|kar\s+do|kariye|kijiye|करो|कर\s+दो|करें|कीजिए|करिए)|mangao|mangwao|"
         r"manga\s+do|mangwa\s+do|mangwaiye|मंगाओ|मँगाओ|मंगवाओ|मँगवाओ|मंगा\s+दो|मंगवा\s+दो|मँगा\s+दो|मँगवा\s+दो|"
         r"dhoondo|dhundo|dhoondho|ढूँढो|ढूंढो|dikhao|दिखाओ|chahiye|चाहिए)")
_HEAD = r"^(?:hey\s+)?(?:kocherla\s*,?\s*)?(?:please\s+|can\s+you\s+|could\s+you\s+|will\s+you\s+)?"
_TAIL = r"(?:\s+(?:please|now|kocherla|ippudu|abhi|ఇప్పుడు|अभी))?[\s.!?।]*$"
_TE_AT = r"[\s\u200c]*(?:lo|లో|nundi|nunchi|నుండి|నుంచి)"
_HI_AT = r"\s*(?:se|pe|par|mein|me|से|पे|पर|में)"
# "biryani ni order cheyyi": only as a word of its own ("biryani" and "బిర్యాని" end in ni themselves)
_OBJ = r"(?:\s+(?:ni|nu|ను|ని|ko|को))?"


def _rx(body: str) -> re.Pattern:
    return re.compile(_HEAD + body + _TAIL, re.I)


SHOP = [
    _rx(rf"{_EN_V}\s+{_Q}\s+(?:on|from|in|using|via|through)\s+{STORE}"),       # order biryani on swiggy
    _rx(rf"(?:open|go\s+to|launch)\s+{STORE},?\s+(?:and\s+)?{_EN_V}\s+{_Q}"),  # open swiggy and search biryani
    _rx(rf"(?:on|in)\s+{STORE},?\s+{_EN_V}\s+{_Q}"),                            # on blinkit, find milk
    _rx(rf"{STORE}{_TE_AT}\s+{_Q}{_OBJ}\s+{_TE_V}"),                             # swiggy lo biryani order cheyyi
    _rx(rf"{_Q}{_OBJ}\s+{STORE}{_TE_AT}\s+{_TE_V}"),                             # biryani swiggy lo teppinchu
    _rx(rf"{STORE}{_HI_AT}\s+{_Q}\s+{_HI_V}"),                                   # swiggy se biryani mangao
    _rx(rf"{_Q}\s+{STORE}{_HI_AT}\s+{_HI_V}"),                                   # biryani swiggy se mangao
]
# "order from swiggy", "open zomato", "swiggy open cheyyi": the store, with nothing to search
SHOP_OPEN = [
    _rx(rf"(?:{_EN_V}\s+(?:something\s+|food\s+|groceries\s+)?(?:on|from)|open|launch|go\s+to)\s+{STORE}"),
    _rx(rf"{STORE}{_OBJ}\s+(?:open\s*(?:cheyyi|chey|చేయి)|ఓపెన్\s*(?:చేయి|చెయ్యి)|తెరువు|kholo|खोलो|ओपन\s+करो)"),
]
# what was said is not something to search for
_NOT_Q = re.compile(rf"^(?:it|that|this|them|something|anything|stuff|food|order|an?\s+order|{_PH}|{_PC})$", re.I)
_LEAD = re.compile(r"^(?:(?:a|an|some|the|me|one|my)\s+)+", re.I)


def _store_key(said: str) -> str:
    for key, words in _STORE_WORDS.items():
        if re.fullmatch(words, said.strip(), re.I):
            return key
    return "swiggy"


def shop_intent(text: str) -> Intent | None:
    t = text.strip()
    if not t or len(t) > 160 or not re.search(STORE, t, re.I):
        return None
    device = "auto"
    if m := _DEV_PRE.match(t):
        device, t = ("phone" if re.fullmatch(_PH, m.group("d"), re.I) else "pc"), t[m.end():]
    elif m := _DEV_EN.search(t):
        device = "phone" if re.fullmatch(_PH, m.group("d"), re.I) else "pc"
        t = (t[:m.start()] + t[m.end():]).strip()
    for rx in SHOP:
        if m := rx.match(t):
            q = clean_query(_LEAD.sub("", m.group("q").strip()))
            if not q or _NOT_Q.match(q) or re.search(STORE, q, re.I) or len(q.split()) > 10:
                return None
            return Intent("tool", "shop_search", {"store": _store_key(m.group("store")), "query": q,
                                                  **({"device": device} if device != "auto" else {})})
    for rx in SHOP_OPEN:
        if m := rx.match(t):
            return Intent("tool", "shop_search", {"store": _store_key(m.group("store")), "query": "",
                                                  **({"device": device} if device != "auto" else {})})
    return None


# -- spoken replies ----------------------------------------------------------------------------

P = {
    "phone_search": ("Opened {store} on your phone with a search for {query}. Add what you want to the cart and "
                     "pay there.",
                     "మీ ఫోన్‌లో {store} తెరిచి {query} కోసం వెతికాను. కావాల్సింది కార్ట్‌లో వేసి అక్కడే పే చేయండి.",
                     "आपके फ़ोन पर {store} खोलकर {query} ढूँढा। जो चाहिए कार्ट में डालें और वहीं पेमेंट करें।"),
    "phone_app": ("Opened {store} on your phone. Search for {query} there.",
                  "మీ ఫోన్‌లో {store} తెరిచాను. అక్కడ {query} కోసం వెతకండి.",
                  "आपके फ़ोन पर {store} खोल दिया। वहाँ {query} ढूँढिए।"),
    "phone_open": ("Opened {store} on your phone.", "మీ ఫోన్‌లో {store} తెరిచాను.", "आपके फ़ोन पर {store} खोल दिया।"),
    "phone_web_search": ("The {store} app isn't on your phone, so I opened its website with a search for {query}.",
                         "మీ ఫోన్‌లో {store} యాప్ లేదు, అందుకే దాని వెబ్‌సైట్‌లో {query} కోసం వెతికాను.",
                         "आपके फ़ोन में {store} ऐप नहीं है, इसलिए उसकी वेबसाइट पर {query} ढूँढा।"),
    "phone_web": ("The {store} app isn't on your phone, so I opened its website.",
                  "మీ ఫోన్‌లో {store} యాప్ లేదు, అందుకే దాని వెబ్‌సైట్ తెరిచాను.",
                  "आपके फ़ोन में {store} ऐप नहीं है, इसलिए उसकी वेबसाइट खोल दी।"),
    "phone_unlock": ("Your phone is locked. Unlock it and {store} opens.",
                     "మీ ఫోన్ లాక్‌లో ఉంది. అన్‌లాక్ చేస్తే {store} తెరుచుకుంటుంది.",
                     "आपका फ़ोन लॉक है। अनलॉक करते ही {store} खुल जाएगा।"),
    "phone_unseen": ("I asked your phone to open {store}, but I couldn't see it on the screen.",
                     "మీ ఫోన్‌లో {store} తెరవమన్నాను, కానీ స్క్రీన్ మీద కనిపించలేదు.",
                     "मैंने फ़ोन पर {store} खोलने को कहा, पर स्क्रीन पर नहीं दिखा।"),
    "pc_search": ("Opened {store} in your browser with a search for {query}. Add what you want to the cart and "
                  "pay there.",
                  "బ్రౌజర్‌లో {store} తెరిచి {query} కోసం వెతికాను. కావాల్సింది కార్ట్‌లో వేసి అక్కడే పే చేయండి.",
                  "ब्राउज़र में {store} खोलकर {query} ढूँढा। जो चाहिए कार्ट में डालें और वहीं पेमेंट करें।"),
    "pc_home": ("Opened {store} in your browser. Search for {query} there.",
                "బ్రౌజర్‌లో {store} తెరిచాను. అక్కడ {query} కోసం వెతకండి.",
                "ब्राउज़र में {store} खोल दिया। वहाँ {query} ढूँढिए।"),
    "pc_open": ("Opened {store} in your browser.", "బ్రౌజర్‌లో {store} తెరిచాను.", "ब्राउज़र में {store} खोल दिया।"),
    "pc_unseen": ("I asked your browser to open {store}, but I couldn't see it start.",
                  "బ్రౌజర్‌లో {store} తెరవమన్నాను, కానీ బ్రౌజర్ మొదలైనట్టు కనిపించలేదు.",
                  "मैंने ब्राउज़र में {store} खोलने को कहा, पर ब्राउज़र शुरू होता नहीं दिखा।"),
    "phone_needs_update": ("Update the KOCHERLA Companion app on your phone to search shopping apps.",
                           "షాపింగ్ యాప్‌లలో వెతకడానికి మీ ఫోన్‌లో KOCHERLA Companion యాప్‌ని అప్‌డేట్ చేయండి.",
                           "शॉपिंग ऐप्स में ढूँढने के लिए फ़ोन पर KOCHERLA Companion ऐप अपडेट करें।"),
}
_I = {"en": 0, "te": 1, "hi": 2}


def _p(key: str, lang: str, **kw) -> str:
    return P[key][_I.get(lang, 0)].format(**kw)


def shop_phrase(res: dict, lang: str) -> str | None:
    """The reply for shop_search; None for errors the shared error replies cover (sites_off, bad_args)."""
    if res.get("status") == "error":
        code = res.get("code", "")
        if code in P:
            return _p(code, lang)
        if code.startswith("phone_"):
            from ..phone.phrases import phone_phrase

            return phone_phrase("phone_shop", res, lang)
        return None
    r = res.get("result") or {}
    store = r.get("store") if r.get("store") in STORES else "swiggy"
    kw = {"store": store_name(store, lang), "query": r.get("query", "")}
    q = bool(kw["query"])
    if r.get("device") == "phone":
        if r.get("state") == "waiting_for_unlock":
            return _p("phone_unlock", lang, **kw)
        if r.get("state") != "started" or r.get("in_front") is False:
            return _p("phone_unseen", lang, **kw)
        if r.get("where") == "browser":
            return _p("phone_web_search" if q and r.get("searched") else "phone_web", lang, **kw)
        if not q:
            return _p("phone_open", lang, **kw)
        return _p("phone_search" if r.get("searched") else "phone_app", lang, **kw)
    if not r.get("verified"):
        return _p("pc_unseen", lang, **kw)
    if not q:
        return _p("pc_open", lang, **kw)
    return _p("pc_search" if r.get("searched") else "pc_home", lang, **kw)

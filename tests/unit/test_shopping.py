"""Shopping-app search ("order biryani on Swiggy"): voice commands, links, where it opens, replies.

Nothing here reaches a store, a browser or a phone: the browser is a fake, and the phone is a fake
hub that checks each command like the real one (backend/phone/hub.check_command).
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from backend.actions import system
from backend.actions.phrases import phrase
from backend.actions.router import RouteContext, route_rules
from backend.actions.shopping import STORES, register_shop_actions, restaurant_first, search_url, shop_intent
from backend.memory.store import Store
from backend.phone.hub import STORE_RX, PhoneError, check_command
from backend.tools.registry import ToolRegistry


# -- voice commands --------------------------------------------------------------------------

@pytest.mark.parametrize("text,args", [
    ("Order biryani on Swiggy.", {"store": "swiggy", "query": "biryani"}),
    ("order chicken biryani from paradise on swiggy", {"store": "swiggy", "query": "chicken biryani from paradise"}),
    ("Can you get me some milk from Blinkit?", {"store": "blinkit", "query": "milk"}),
    ("search for paneer in swiggy", {"store": "swiggy", "query": "paneer"}),
    ("i want to order pizza from zomato", {"store": "zomato", "query": "pizza"}),
    ("open swiggy and search biryani", {"store": "swiggy", "query": "biryani"}),
    ("on instamart, find eggs", {"store": "instamart", "query": "eggs"}),
    ("order milk on swiggy instamart", {"store": "instamart", "query": "milk"}),
    ("order bread and milk on blinkit", {"store": "blinkit", "query": "bread and milk"}),
    ("search milk on blinkit on my phone", {"store": "blinkit", "query": "milk", "device": "phone"}),
    ("order pizza on zomato on my laptop", {"store": "zomato", "query": "pizza", "device": "pc"}),
    ("swiggy lo biryani order cheyyi", {"store": "swiggy", "query": "biryani"}),
    ("swiggy lo biryani ni order cheyyi", {"store": "swiggy", "query": "biryani"}),
    ("biryani swiggy lo teppinchu", {"store": "swiggy", "query": "biryani"}),
    ("blinkit lo milk kavali", {"store": "blinkit", "query": "milk"}),
    ("phone lo swiggy lo biryani order cheyyi", {"store": "swiggy", "query": "biryani", "device": "phone"}),
    ("స్విగ్గీలో బిర్యానీ ఆర్డర్ చేయి", {"store": "swiggy", "query": "బిర్యానీ"}),
    ("జొమాటోలో బిర్యాని ఆర్డర్ చేయి", {"store": "zomato", "query": "బిర్యాని"}),
    ("బ్లింకిట్ లో పాలు కావాలి", {"store": "blinkit", "query": "పాలు"}),
    ("swiggy se biryani mangao", {"store": "swiggy", "query": "biryani"}),
    ("biryani zomato se mangao", {"store": "zomato", "query": "biryani"}),
    ("zomato pe pizza order karo", {"store": "zomato", "query": "pizza"}),
    ("स्विगी से बिरयानी मंगाओ", {"store": "swiggy", "query": "बिरयानी"}),
    ("Order brown bread on Zepto.", {"store": "zepto", "query": "brown bread"}),
    ("zepto lo eggs kavali", {"store": "zepto", "query": "eggs"}),
    ("జెప్టోలో పాలు ఆర్డర్ చేయి", {"store": "zepto", "query": "పాలు"}),
    ("zepto se doodh mangao", {"store": "zepto", "query": "doodh"}),
    ("ज़ेप्टो से दूध मंगाओ", {"store": "zepto", "query": "दूध"}),
    # the store with nothing to search: it opens
    ("Open Swiggy.", {"store": "swiggy", "query": ""}),
    ("order from swiggy", {"store": "swiggy", "query": ""}),
    ("open zomato on my phone", {"store": "zomato", "query": "", "device": "phone"}),
    ("swiggy open cheyyi", {"store": "swiggy", "query": ""}),
    ("open zepto", {"store": "zepto", "query": ""}),
])
def test_shop_commands(text, args):
    it = route_rules(text, RouteContext())
    assert it is not None and (it.tool, it.args) == ("shop_search", args)


@pytest.mark.parametrize("text", [
    "I ordered biryani on swiggy yesterday", "is swiggy better than zomato", "how do I order on swiggy?",
    "what is swiggy", "order it on swiggy", "should I order biryani from swiggy or zomato",
])
def test_talk_about_stores_is_not_a_search(text):
    assert shop_intent(text) is None
    it = route_rules(text, RouteContext())
    assert it is None or it.tool != "shop_search"


def test_other_commands_are_unchanged():
    assert route_rules("close swiggy on my phone", RouteContext()).tool == "phone_close_app"
    assert route_rules("search biryani recipe", RouteContext()).tool == "web_search"
    assert route_rules("type order biryani on swiggy", RouteContext()).tool == "type_text"
    multi = route_rules("set volume to 30 and order biryani on swiggy", RouteContext())
    assert [s["tool"] for s in multi.args["steps"]] == ["volume_set", "shop_search"]


# -- links -----------------------------------------------------------------------------------

def test_search_links_come_from_the_fixed_list():
    assert search_url("swiggy", "chicken biryani") == "https://www.swiggy.com/search?query=chicken+biryani"
    assert search_url("blinkit", "milk") == "https://blinkit.com/s/?q=milk"
    assert search_url("zepto", "brown bread") == "https://www.zeptonow.com/search?query=brown+bread"
    assert search_url("instamart", "eggs").startswith("https://www.swiggy.com/instamart/search?")
    assert search_url("zomato", "pizza") == "https://www.zomato.com/"  # no public search link
    assert search_url("swiggy", "") == "https://www.swiggy.com/"
    evil = search_url("swiggy", "x&query=y#/../evil?z=1\nsecond")
    assert evil.startswith("https://www.swiggy.com/search?query=")
    assert not any(c in evil.split("query=", 1)[1] for c in "&#/?=\n")


@pytest.mark.parametrize("said,searched", [
    ("biriyani from paradise", "paradise biriyani"),
    ("biryani from Paradise restaurant", "Paradise biryani"),
    ("chicken biryani at the paradise", "paradise chicken biryani"),
    ("milk from amul", "amul milk"),
    ("paradise nundi biryani", "paradise biryani"),
    ("paradise lo biryani", "paradise biryani"),
    ("పారడైజ్ నుండి బిర్యానీ", "పారడైజ్ బిర్యానీ"),
    ("పారడైజ్\u200cలో బిర్యానీ", "పారడైజ్ బిర్యానీ"),
    ("paradise ki biryani", "paradise biryani"),
    ("पैराडाइज़ की बिरयानी", "पैराडाइज़ बिरयानी"),
    # nothing to move
    ("biryani", "biryani"), ("chicken biryani", "chicken biryani"), ("bread and milk", "bread and milk"),
    ("chicken lo mein", "chicken lo mein"),
])
def test_the_restaurant_goes_first(said, searched):
    # Swiggy's search lists the restaurant first for "paradise biryani", not "biryani from paradise"
    assert restaurant_first(said) == searched


def test_the_phone_app_lists_the_same_stores_and_links():
    # the PC checks the store name (hub.STORE_RX); the phone builds the link from its own list (Shop.kt)
    shop_kt = Path(__file__).resolve().parents[2] / "apps/android/app/src/main/java/ai/kocherla/companion/Shop.kt"
    phone = {key: (None if search == "null" else search.strip('"'), web) for key, search, web in re.findall(
        r'"(\w+)" to Store\(\s*"[\w.]+",\s*(null|"[^"]*"),\s*"([^"]*)"', shop_kt.read_text(encoding="utf-8"))}
    assert phone == {key: (s.search, s.home) for key, s in STORES.items()}
    assert all(STORE_RX.match(key) for key in STORES) and not STORE_RX.match("amazon")


def test_the_phone_gets_only_a_store_and_words():
    assert check_command("shop", {"store": "swiggy", "query": "biryani"})
    assert check_command("shop", {"store": "zepto", "query": "milk"})
    assert check_command("shop", {"store": "zomato"}) == {"store": "zomato"}
    for args in [{}, {"store": "amazon", "query": "x"}, {"store": "swiggy", "query": ""},
                 {"store": "swiggy", "query": "   "}, {"store": "swiggy", "query": "a\nb"},
                 {"store": "swiggy\n"}, {"store": "swiggy", "query": "x" * 81},
                 {"store": "swiggy", "url": "https://evil.example"}]:
        with pytest.raises(PhoneError):
            check_command("shop", args)


# -- where it opens --------------------------------------------------------------------------

class FakeHub:
    """Stands in for backend/phone/hub.PhoneHub; checks commands like the real one."""

    def __init__(self, connected=True, answer=None, error=None) -> None:
        self.connected, self.answer, self.error, self.sent = connected, answer or {}, error, []

    def phone(self):
        if not self.connected:
            raise PhoneError("Your phone is not connected.", "phone_offline")
        return object()

    def call_sync(self, cmd, args=None, timeout=None):
        args = check_command(cmd, args)
        self.phone()
        self.sent.append((cmd, args))
        if self.error:
            raise PhoneError("the phone said no", self.error)
        return self.answer


@pytest.fixture
def opened(monkeypatch):
    urls = []
    monkeypatch.setattr(system, "open_url", lambda url: urls.append(url) or {
        "url": url, "verified": True, "verification": "msedge is running; the page itself cannot be checked"})
    return urls


def _reg(tmp_path, hub=None):
    reg = ToolRegistry(Store(tmp_path / "t.db"))
    register_shop_actions(reg, hub)
    return reg


def test_without_a_phone_it_opens_in_the_browser(tmp_path, opened):
    reg = _reg(tmp_path, FakeHub(connected=False))
    r = reg.request("shop_search", {"store": "swiggy", "query": "biryani"})
    assert r["status"] == "ok" and r["result"]["device"] == "pc" and r["result"]["searched"] is True
    assert opened == ["https://www.swiggy.com/search?query=biryani"]
    assert phrase("shop_search", r, "en") == ("Opened Swiggy in your browser with a search for biryani. "
                                              "Add what you want to the cart and pay there.")
    r = reg.request("shop_search", {"store": "zomato", "query": "pizza"})
    assert opened[-1] == "https://www.zomato.com/" and r["result"]["searched"] is False
    assert phrase("shop_search", r, "en") == "Opened Zomato in your browser. Search for pizza there."
    # the same "open websites in my browser" switch as YouTube and Gmail
    reg.store.set_setting("youtube_enabled", False)
    r = reg.request("shop_search", {"store": "blinkit", "query": "milk"})
    assert r["status"] == "error" and r["code"] == "sites_off" and len(opened) == 2
    assert reg.request("shop_search", {"store": "amazon", "query": "x"})["code"] == "bad_args"


def test_a_connected_phone_is_used_first(tmp_path, opened):
    hub = FakeHub(answer={"state": "started", "where": "app", "searched": True, "in_front": True})
    reg = _reg(tmp_path, hub)
    r = reg.request("shop_search", {"store": "swiggy", "query": "chicken biryani"})
    assert r["status"] == "ok" and r["result"]["device"] == "phone" and not opened
    assert hub.sent == [("shop", {"store": "swiggy", "query": "chicken biryani"})]
    assert phrase("shop_search", r, "en") == ("Opened Swiggy on your phone with a search for chicken biryani. "
                                              "Add what you want to the cart and pay there.")
    assert phrase("shop_search", r, "te").startswith("మీ ఫోన్‌లో స్విగ్గీ తెరిచి")
    assert phrase("shop_search", r, "hi").startswith("आपके फ़ोन पर स्विगी खोलकर")
    # "on my laptop" still opens the browser
    r = reg.request("shop_search", {"store": "swiggy", "query": "dosa", "device": "pc"})
    assert r["result"]["device"] == "pc" and opened and len(hub.sent) == 1
    # "open swiggy and order biriyani from paradise": the restaurant first, as Swiggy's search wants
    it = route_rules("open swiggy and order biriyani from paradise", RouteContext())
    r = reg.request(it.tool, it.args)
    assert hub.sent[-1] == ("shop", {"store": "swiggy", "query": "paradise biriyani"})
    assert phrase("shop_search", r, "en").startswith("Opened Swiggy on your phone with a search for paradise biriyani.")


def test_the_reply_says_only_what_the_phone_reported(tmp_path):
    def say(answer, store="swiggy", query="biryani"):
        reg = _reg(tmp_path, FakeHub(answer=answer))
        return reg.request("shop_search", {"store": store, "query": query})

    r = say({"state": "started", "where": "app", "searched": True})  # no Usage access: not checked
    assert r["status"] == "unverified" and "without Usage access" in r["verification"]
    r = say({"state": "started", "where": "app", "searched": True, "in_front": False})
    assert phrase("shop_search", r, "en") == "I asked your phone to open Swiggy, but I couldn't see it on the screen."
    r = say({"state": "waiting_for_unlock", "where": "app", "searched": True})
    assert phrase("shop_search", r, "en") == "Your phone is locked. Unlock it and Swiggy opens."
    r = say({"state": "started", "where": "app", "searched": False, "in_front": True}, store="zomato", query="pizza")
    assert phrase("shop_search", r, "en") == "Opened Zomato on your phone. Search for pizza there."
    r = say({"state": "started", "where": "browser", "searched": True, "in_front": True}, store="blinkit", query="milk")
    assert r["status"] == "ok"
    assert phrase("shop_search", r, "en") == ("The Blinkit app isn't on your phone, so I opened its website with a "
                                              "search for milk.")
    r = say({"state": "started", "where": "app", "searched": False, "in_front": True}, query="")
    assert phrase("shop_search", r, "en") == "Opened Swiggy on your phone."
    r = say({"state": "done", "where": "app"})  # an answer it does not know
    assert r["status"] == "unverified" and phrase("shop_search", r, "en").startswith("I asked your phone")


def test_phone_errors_are_explained(tmp_path):
    r = _reg(tmp_path, FakeHub(error="phone_bad_command")).request("shop_search", {"store": "swiggy", "query": "x",
                                                                                   "device": "phone"})
    assert r["code"] == "phone_needs_update"
    assert phrase("shop_search", r, "en") == "Update the KOCHERLA Companion app on your phone to search shopping apps."
    r = _reg(tmp_path, FakeHub(connected=False)).request("shop_search", {"store": "swiggy", "query": "x",
                                                                         "device": "phone"})
    assert r["code"] == "phone_offline" and "not connected" in phrase("shop_search", r, "en")
    r = _reg(tmp_path, FakeHub(error="phone_needs_overlay")).request("shop_search", {"store": "swiggy"})
    assert "Display over other apps" in phrase("shop_search", r, "en")
    r = _reg(tmp_path, None).request("shop_search", {"store": "swiggy", "device": "phone"})
    assert r["code"] == "phone_offline"


def test_every_store_has_names_for_each_voice():
    for key, s in STORES.items():
        assert s.label and s.home.startswith("https://")
        assert any("\u0C00" <= c <= "\u0C7F" for c in s.te) and any("\u0900" <= c <= "\u097F" for c in s.hi)
        assert s.search is None or (s.search.startswith("https://") and "{q}" in s.search)

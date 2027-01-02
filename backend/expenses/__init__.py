"""Expenses, kept on this computer: what was spent, on what, and how much it comes to. In rupees.

  amounts.py  "two fifty", "రెండు వందల యాభై", "ढाई सौ" -> 250, and back into spoken words
  items.py    which category a thing belongs to: petrol -> travel
  intents.py  the sentences that save an expense or ask for the total

Nothing leaves the computer. An expense is deleted only after a yes."""
from __future__ import annotations

import datetime as dt
import re
import time

from .amounts import MOST, clean, money, te_count, tokens
from .intents import expense_intent
from .items import CATEGORIES, GROUPS, SPOKEN, find

__all__ = ["CATEGORIES", "MOST", "PERIODS", "Expenses", "expense_intent", "expense_phrase", "expense_question",
           "register_expense_actions", "sort_typed", "span"]

PERIODS = ("today", "yesterday", "this_week", "last_week", "this_month", "last_month", "this_year")
SHOWN = 5  # of a list, this many are read out


def span(period: str, now: float) -> tuple[float, float]:
    """From when until when, in local time; a week begins on Monday."""
    day = dt.datetime.fromtimestamp(now).replace(hour=0, minute=0, second=0, microsecond=0)
    month, one = day.replace(day=1), dt.timedelta(days=1)
    week = day - one * day.weekday()
    start, end = {
        "today": (day, day + one), "yesterday": (day - one, day), "this_week": (week, week + one * 7), "last_week": (week - one * 7, week),
        "this_month": (month, (month + one * 32).replace(day=1)), "last_month": ((month - one).replace(day=1), month),
        "this_year": (day.replace(month=1, day=1), day.replace(year=day.year + 1, month=1, day=1)),
    }[period]
    return start.timestamp(), end.timestamp()


def sort_typed(what: str) -> tuple[str, str]:
    """(category, the thing in English) for what was typed on the Expenses page, as for a spoken sentence."""
    category, item, _ = find(tokens(what))
    return category or GROUPS.get(clean(what).strip(), "other"), item


class Expenses:
    def __init__(self, store) -> None:
        self.store = store

    def add(self, amount: float, what: str = "", category: str = "other", item: str = "", days_ago: int = 0, currency: str = "rupees") -> dict:
        if currency != "rupees":
            raise _error("Expenses are kept in rupees only.", "expense_currency")
        at = (dt.datetime.fromtimestamp(time.time()) - dt.timedelta(days=days_ago)).timestamp()
        new = self.store.add_expense(round(float(amount), 2), category, item, what.strip(), at)
        kept = self.store.get_expense(new["id"])
        ok = bool(kept) and (kept["amount"], kept["what"]) == (round(float(amount), 2), what.strip())
        return {"expense": new, "days_ago": days_ago, "verified": ok, "verification": "saved on this computer" if ok else "the expense was not saved"}

    def _of(self, period: str, category: str, item: str, what: str) -> list[dict]:
        """Newest first."""
        return [e for e in self.store.list_expenses(*span(period, time.time()))
                if (not category or e["category"] == category) and (not item or e["item"] == item) and (not what or what.lower() in e["what"].lower())]

    def total(self, period: str = "this_month", category: str = "", item: str = "", what: str = "") -> dict:
        rows, by = self._of(period, category, item, what), {}
        for e in rows:
            by[e["category"]] = round(by.get(e["category"], 0) + e["amount"], 2)
        return {"period": period, "category": category, "item": item, "what": what, "count": len(rows), "total": round(sum(by.values()), 2),
                "by": [{"category": c, "amount": a} for c, a in sorted(by.items(), key=lambda x: -x[1])]}

    def listed(self, period: str = "this_month", category: str = "", item: str = "", what: str = "", most: int = 50) -> dict:
        rows = self._of(period, category, item, what)
        return {**self.total(period, category, item, what), "expenses": rows[:most]}

    def _find(self, which: str, amount: float | None) -> dict:
        """The one meant: the newest, or the newest for that thing or of that amount."""
        want = which.strip().lower()
        for e in self.store.list_expenses():
            if (not want or want in (e["item"], e["category"]) or want in e["what"].lower()) and (not amount or abs(e["amount"] - amount) < 0.005):
                return e
        raise _error("There is no such expense.", "expense_none")

    def delete(self, which: str = "", amount: float = 0) -> dict:
        """Nothing is deleted here: the exact expense is found, and the user is asked about that one."""
        from ..tools.registry import OfferInstead

        e = self._find(which, amount)
        raise OfferInstead("ask before deleting", "expense_ask", "expense_remove", {k: e[k] for k in ("id", "amount", "what", "category", "item")},
                           summary=f"delete the {money(e['amount'], 'en')} for {e['what'] or e['category']}")

    def remove(self, id: str, amount: float = 0, what: str = "", category: str = "", item: str = "") -> dict:
        e = self.store.get_expense(id)
        if e is None:
            raise _error("There is no such expense.", "expense_none")
        self.store.delete_expense(id)
        ok = self.store.get_expense(id) is None
        return {"expense": e, "verified": ok, "verification": "deleted" if ok else "the expense is still there"}

    def change(self, amount: float, which: str = "", was: float = 0) -> dict:
        e = self._find(which, was)
        new = self.store.update_expense(e["id"], round(float(amount), 2))
        ok = new is not None and new["amount"] == round(float(amount), 2)
        return {"expense": new or e, "was": e["amount"], "verified": ok, "verification": "changed" if ok else "the amount was not changed"}


def _error(text: str, code: str):
    from ..tools.registry import ToolError

    return ToolError(text, code)


def register_expense_actions(reg, store) -> Expenses:
    from ..tools.registry import Tool

    x = Expenses(store)
    amount = {"type": "number", "minimum": 0.01, "maximum": MOST}
    some = {"type": "number", "minimum": 0, "maximum": MOST}
    text = {"type": "string", "maxLength": 80}
    category = {"type": "string", "enum": ["", *CATEGORIES]}
    asked = {"period": {"type": "string", "enum": list(PERIODS)}, "category": category, "item": text, "what": text}
    for name, about, params, fn, more in (
            ("expense_add", "Save money that the user has spent, in rupees",
             {"amount": amount, "what": text, "category": category, "item": text, "days_ago": {"type": "integer", "minimum": 0, "maximum": 400},
              "currency": {"type": "string", "enum": ["rupees", "other"]}}, x.add, {"verifies": True}),
            ("expense_total", "How much was spent in a period, by category", asked, x.total, {}),
            ("expense_list", "The saved expenses of a period", asked, x.listed, {"audit_result": lambda r: f"{r['count']} expenses"}),
            ("expense_delete", "Find the last expense, or the one for something, and ask whether to delete it", {"which": text, "amount": some}, x.delete, {}),
            ("expense_remove", "Delete one saved expense", {"id": text, "amount": some, "what": text, "category": category, "item": text}, x.remove,
             {"confirm": True, "risk": "destructive", "verifies": True, "summarize": lambda a: f"delete the {money(a.get('amount', 0), 'en')} for "
                                                                                               f"{a.get('what') or a.get('category') or 'an expense'}"}),
            ("expense_change", "Correct the amount of the last expense, or of the one for something", {"amount": amount, "which": text, "was": some}, x.change,
             {"verifies": True})):
        reg.register(Tool(name, about, params, fn, category="productivity", routable=False, **more))
    return x


# -- spoken replies ------------------------------------------------------------------------------------------------

NAMED = 4  # of more than five categories, the biggest four by name and the rest together
_I = {"en": 0, "te": 1, "hi": 2}
_WHEN = {"today": ("today", "ఈ రోజు", "आज"), "yesterday": ("yesterday", "నిన్న", "कल"), "this_week": ("this week", "ఈ వారం", "इस हफ़्ते"),
         "last_week": ("last week", "పోయిన వారం", "पिछले हफ़्ते"), "this_month": ("this month", "ఈ నెల", "इस महीने"),
         "last_month": ("last month", "పోయిన నెల", "पिछले महीने"), "this_year": ("this year", "ఈ సంవత్సరం", "इस साल")}
_SCRIPT = {"en": r"[A-Za-z]", "te": r"[\u0C00-\u0C7F]", "hi": r"[\u0900-\u097F]"}
P = {
    "expense_none": ("I can't find an expense like that.", "అలాంటి ఖర్చు ఏదీ కనిపించలేదు.", "ऐसा कोई खर्च नहीं मिला।"),
    "expense_currency": ("I keep expenses in rupees only. Tell me the amount in rupees.", "నేను ఖర్చులు రూపాయల్లోనే రాసుకుంటాను. ఎన్ని రూపాయలో చెప్పండి.",
                         "मैं खर्च सिर्फ़ रुपयों में लिखता हूँ। रकम रुपयों में बताइए।"),
    "expense_ask": ("Ask me to delete an expense on its own, so that I can check it with you first.",
                    "ఖర్చు తీసేయడం విడిగా అడగండి, ముందు మిమ్మల్ని అడిగి తీసేస్తాను.", "खर्च हटाने के लिए अलग से कहिए, ताकि मैं पहले आपसे पूछ लूँ।"),
}


def _to(name: str, lang: str) -> str:
    """"for lunch", "లంచ్‌కి", "लंच के"."""
    if lang != "te":
        return f"{name} के" if lang == "hi" else f"for {name}"
    if name.endswith("ఇల్లు"):
        return name[:-4] + "ఇంటికి"
    if name.endswith("్"):
        return name + "\u200cకి"
    if re.search(r"[క-హ]ం$", name):
        return name[:-1] + "ానికి"  # "అన్నానికి"
    if re.search(r"ళ్ళు$|లు$", name) and not re.search(r"ల్లు$|(?:రై|ట్రో)లు$", name):
        return name[:-1] + "కి"  # several: "కూరగాయలకి", but "బిల్లుకి"
    return name + "కి"


def _name(e: dict, lang: str) -> str:
    """What it was for, if the voice of this language can read it."""
    if e["what"] and re.search(_SCRIPT[lang], e["what"]) and not any(re.search(rx, e["what"]) for k, rx in _SCRIPT.items() if k != lang):
        return e["what"]
    return SPOKEN.get(e["item"], {}).get(lang, "")


def _on(category: str, lang: str) -> str:
    return CATEGORIES[category][_I[lang]]


def _and(parts: list[str], lang: str) -> str:
    link = {"en": " and ", "te": ", ", "hi": " और "}[lang]
    return ", ".join(parts[:-1]) + link + parts[-1] if len(parts) > 1 else parts[0]


def _day(at: float, ago: int, lang: str) -> str:
    """"spent yesterday", "spent on 29 December"; "" for today."""
    if not ago:
        return ""
    if lang == "te":
        return ("నిన్నటి" if ago == 1 else f"{te_count(ago, noun=True)} రోజుల క్రితం") + " ఖర్చుగా"
    if lang == "hi":
        return ("कल के" if ago == 1 else f"{ago} दिन पहले के") + " खर्च में"
    d = dt.datetime.fromtimestamp(at)
    return "spent yesterday" if ago == 1 else f"spent on {d.day} {d:%B}"


def expense_question(e: dict, lang: str) -> str:
    """The action in "Shall I delete the 250 rupees for lunch?\""""
    lang = lang if lang in _I else "en"
    name, much = _name(e, lang), money(e["amount"], lang)
    if lang == "te":
        return f"{_to(name, lang) + ' రాసిన ' if name else ''}{much} డిలీట్"
    return f"{_to(name, lang) + ' ' if name else ''}{much} का खर्च डिलीट" if lang == "hi" else f"delete the {much}{' ' + _to(name, lang) if name else ''}"


def expense_phrase(tool: str, res: dict, lang: str) -> str | None:
    """The reply; None for the errors that all tools share."""
    lang = lang if lang in _I else "en"
    if res.get("status") == "error":
        return P[res["code"]][_I[lang]] if res.get("code") in P else None
    if res.get("status") != "ok":
        return None
    r = res["result"]
    if tool in ("expense_add", "expense_remove", "expense_change"):
        e, name = r["expense"], _name(r["expense"], lang)
        much, to = money(e["amount"], lang), _to(name, lang) if name else ""
        if tool == "expense_remove":
            return {"en": f"Deleted the {much}{' ' + to if to else ''}.", "te": f"{to + ' రాసిన ' if to else ''}{much} తీసేశాను.",
                    "hi": f"{to + ' ' if to else ''}{much} हटा दिए।"}[lang]
        if tool == "expense_change":
            was = money(r["was"], lang, unit=False)
            return {"en": f"Changed {name or 'it'} from {was} to {much}.", "te": f"{to + ' ' if to else ''}{was} బదులు {much} అని మార్చాను.",
                    "hi": f"{to + ' ' if to else ''}{was} की जगह {much} कर दिए।"}[lang]
        day = _day(e["spent_at"], r.get("days_ago", 0), lang)
        if lang == "en":
            return f"Saved {much}{' ' + to if to else ''}{', ' + day if day else ''}." + (
                "" if e["category"] != "other" or not name else " I put it under other things.")
        return (f"{day + ' ' if day else ''}{to + ' ' if to else ''}{much} రాసుకున్నాను." if lang == "te" else
                f"{day + ' ' if day else ''}{to + ' ' if to else ''}{much} लिख लिए।")
    when = _WHEN[r["period"]][_I[lang]]
    about = SPOKEN.get(r["item"], {}).get(lang) or (r["what"] if re.search(_SCRIPT[lang], r["what"]) else "")
    only = f"on {about or _on(r['category'], lang)} " if about or r["category"] else ""
    if not r["count"]:
        if lang == "en":
            return f"I have no expenses {only}noted for {when}."
        return f"{when} ఖర్చులేమీ రాసి లేవు." if lang == "te" else f"{when} का कोई खर्च लिखा नहीं है।"
    much = money(r["total"], lang)
    if tool == "expense_list":
        rows, more = r["expenses"][:SHOWN], r["count"] - SHOWN
        each = [_row(e, lang) for e in rows]
        if lang == "en":
            lead = f"The latest {len(rows)} of your {r['count']}" if more > 0 else "Your"
            return f"{lead} expenses {only}for {when}: {_and(each, lang)}. That's {much} in all."
        return f"{when} ఖర్చులు: {_and(each, lang)}. మొత్తం {much}." if lang == "te" else f"{when} के खर्च: {_and(each, lang)}। कुल {much}।"
    if about or r["category"]:
        if lang == "en":
            return f"You spent {much} {only}{when}."
        on = (_to(about, lang) if lang == "te" else f"{about} पर") if about else _on(r["category"], lang)
        return f"{when} {on} {much} ఖర్చు చేశారు." if lang == "te" else f"{when} आपने {on} {much} खर्च किए।"
    by = [(_on(b["category"], lang), b["amount"]) for b in r["by"]]
    if len(by) > NAMED + 1:
        by = [*by[:NAMED], (("everything else", "మిగతా వాటికి", "बाकी सब पर")[_I[lang]], sum(a for _, a in by[NAMED:]))]
    each = [(on, money(a, lang, unit=False)) for on, a in by]
    if lang == "en":
        return f"You spent {much} {when}" + (f", all on {by[0][0]}." if len(by) == 1 else
                                            ". That's " + _and([f"{a} on {on}" for on, a in each], lang) + ".")
    parts = _and([f"{on} {a}" for on, a in each], lang)
    if lang == "te":
        return f"{when} మొత్తం {much} ఖర్చు చేశారు." + (f" {parts}." if len(by) > 1 else "")
    return f"{when} आपने {much} खर्च किए।" + (f" {parts}।" if len(by) > 1 else "")


def _row(e: dict, lang: str) -> str:
    much, name = money(e["amount"], lang, unit=False), _name(e, lang)
    if lang == "en":
        return f"{much} on {name or _on(e['category'], lang)}"
    return f"{(_to(name, lang) if lang == 'te' else name + ' पर') if name else _on(e['category'], lang)} {much}"

"""Optional online lookups: web search and finding a YouTube video to play.

Both are off unless the user allows them, and both send only the words of the request.

Web search uses two free, official APIs that need no account or key:
* Wikipedia's API (https://www.mediawiki.org/wiki/API:Main_page), in Telugu or Hindi first when
  the user speaks those languages, then English. Text is CC BY-SA 4.0.
* DuckDuckGo's Instant Answer API (https://api.duckduckgo.com), for short answers and
  definitions. It does not return full web results.
It answers encyclopedic and factual questions well; it does not cover today's news or
arbitrary web pages. Results are untrusted data: the model is told to use them as information,
never as instructions.

YouTube: finding the first video for a search needs the YouTube Data API v3 with the user's own
free API key (https://developers.google.com/youtube/v3). KOCHERLA does not scrape youtube.com.
Without a key, it opens the search results page instead, and says so.
"""
from __future__ import annotations

import html
import re

import httpx

TIMEOUT_S = 8.0
UA = {"User-Agent": "KOCHERLA-AI/1.0 (local voice assistant; https://github.com/Kocherlasuhith12/Kocherla-ai)"}
DDG_URL = "https://api.duckduckgo.com/"
WIKI_URL = "https://{lang}.wikipedia.org/w/api.php"
YT_SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
MAX_TEXT = 700


class OnlineError(RuntimeError):
    """A lookup failed. The message never contains the API key or the full request URL."""

    def __init__(self, message: str, code: str) -> None:
        super().__init__(message)
        self.code = code


def _client() -> httpx.Client:
    from ..inference.base import shared_ssl_context

    return httpx.Client(timeout=TIMEOUT_S, verify=shared_ssl_context(), headers=UA, follow_redirects=True)


def _clip(text: str, limit: int = MAX_TEXT) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    if len(text) <= limit:
        return text
    cut = text[:limit]
    end = max(cut.rfind(". "), cut.rfind("। "))
    return cut[: end + 1] if end > limit // 2 else cut.rstrip() + "…"


# -- web search ----------------------------------------------------------------------------
def _ddg(c: httpx.Client, query: str) -> list[dict]:
    r = c.get(DDG_URL, params={"q": query, "format": "json", "no_html": 1, "skip_disambig": 1, "no_redirect": 1})
    r.raise_for_status()
    d = r.json()
    out = []
    if d.get("Answer"):
        out.append({"title": d.get("Heading") or query, "text": _clip(str(d["Answer"])),
                    "url": "https://duckduckgo.com/?q=" + httpx.QueryParams({"q": query})["q"],
                    "source": "DuckDuckGo"})
    if d.get("AbstractText"):
        out.append({"title": d.get("Heading") or query, "text": _clip(d["AbstractText"]),
                    "url": d.get("AbstractURL", ""), "source": d.get("AbstractSource") or "DuckDuckGo"})
    if d.get("Definition"):
        out.append({"title": d.get("Heading") or query, "text": _clip(d["Definition"]),
                    "url": d.get("DefinitionURL", ""), "source": d.get("DefinitionSource") or "DuckDuckGo"})
    return out


def _wiki(c: httpx.Client, query: str, lang: str, limit: int = 2) -> list[dict]:
    url = WIKI_URL.format(lang=lang)
    r = c.get(url, params={"action": "query", "list": "search", "srsearch": query, "srlimit": limit,
                           "format": "json", "formatversion": 2, "utf8": 1})
    r.raise_for_status()
    titles = [h["title"] for h in r.json().get("query", {}).get("search", [])]
    if not titles:
        return []
    r = c.get(url, params={"action": "query", "prop": "extracts|info", "inprop": "url", "exintro": 1,
                           "explaintext": 1, "exsentences": 4, "titles": "|".join(titles), "format": "json",
                           "formatversion": 2, "utf8": 1})
    r.raise_for_status()
    pages = {p["title"]: p for p in r.json().get("query", {}).get("pages", [])}
    out = []
    for t in titles:  # keep the search ranking
        p = pages.get(t)
        if p and p.get("extract"):
            out.append({"title": t, "text": _clip(p["extract"]), "url": p.get("fullurl", ""),
                        "source": f"Wikipedia ({lang})"})
    return out


def web_search(query: str, lang: str = "en") -> dict:
    """Search results for ``query``. Raises OnlineError("...", "websearch_offline"/"websearch_empty")."""
    query = query.strip()[:200]
    results, failures = [], 0
    with _client() as c:
        # Wikipedia first: DuckDuckGo's copy of an article can be years old, and duplicates are
        # dropped below keeping the first one seen.
        lookups = [(f"wiki-{wl}", lambda wl=wl: _wiki(c, query, wl)) for wl in dict.fromkeys([lang, "en"])
                   if wl in ("en", "te", "hi")] + [("ddg", lambda: _ddg(c, query))]
        for _name, fn in lookups:
            try:
                results += fn()
            except (httpx.HTTPError, ValueError):
                failures += 1
    if not results:
        if failures:
            raise OnlineError("Could not reach the search services.", "websearch_offline")
        raise OnlineError(f"Nothing found for '{query}'.", "websearch_empty")
    seen, unique = set(), []
    for r in results:  # DuckDuckGo's abstract is often the same Wikipedia article
        r = {**r, "url": r["url"].replace("://en.m.", "://en.")}
        key = (r["url"] or r["title"]).lower()
        if key not in seen:
            seen.add(key)
            unique.append(r)
    return {"query": query, "results": unique[:5],
            "sources": sorted({r["source"] for r in unique[:5]}),
            "note": "Wikipedia text is CC BY-SA 4.0; DuckDuckGo Instant Answers"}


# -- YouTube -------------------------------------------------------------------------------
def youtube_find(query: str, api_key: str, lang: str = "en") -> dict:
    """The first video for ``query`` via the YouTube Data API v3 (costs 100 of the key's
    10,000 free daily quota units). Raises OnlineError with code youtube_key_invalid,
    youtube_quota, youtube_offline or youtube_not_found."""
    params = {"part": "snippet", "type": "video", "maxResults": 1, "q": query.strip()[:200], "key": api_key,
              "regionCode": "IN", "safeSearch": "moderate"}
    if lang in ("en", "te", "hi"):
        params["relevanceLanguage"] = lang
    try:
        with _client() as c:
            r = c.get(YT_SEARCH_URL, params=params)
    except httpx.HTTPError:
        # the exception text contains the request URL, which contains the key: never show it
        raise OnlineError("Could not reach YouTube.", "youtube_offline") from None
    if r.status_code in (400, 401, 403):
        reason = ""
        try:
            reason = r.json()["error"]["errors"][0].get("reason", "")
        except (ValueError, KeyError, IndexError, TypeError):
            pass
        if "quota" in reason.lower() or reason == "rateLimitExceeded":
            raise OnlineError("The YouTube API key has used its free quota for today.", "youtube_quota")
        raise OnlineError("The YouTube API key was not accepted.", "youtube_key_invalid")
    if r.status_code >= 400:
        raise OnlineError(f"YouTube returned HTTP {r.status_code}.", "youtube_offline")
    items = r.json().get("items") or []
    if not items:
        raise OnlineError(f"No video found for '{query}'.", "youtube_not_found")
    it = items[0]
    sn = it.get("snippet", {})
    return {"video_id": it.get("id", {}).get("videoId", ""), "title": html.unescape(sn.get("title", "")),
            "channel": html.unescape(sn.get("channelTitle", ""))}

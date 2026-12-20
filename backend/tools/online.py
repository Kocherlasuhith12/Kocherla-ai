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

News headlines come from public RSS feeds, free and without a key, for personal non-commercial
use: Google News (top stories, or a topic search, in English, Telugu or Hindi for India), and
BBC News (English India / BBC Telugu / BBC Hindi) when Google News cannot be reached. Headlines
are read out as published, with their publisher; the model does not rewrite them.
"""
from __future__ import annotations

import email.utils
import html
import re
import time
import xml.etree.ElementTree as ET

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


# -- news headlines ------------------------------------------------------------------------
GN_URL = "https://news.google.com/rss"
GN_SEARCH_URL = "https://news.google.com/rss/search"
GN_LOCALE = {"en": {"hl": "en-IN", "gl": "IN", "ceid": "IN:en"}, "te": {"hl": "te", "gl": "IN", "ceid": "IN:te"},
             "hi": {"hl": "hi", "gl": "IN", "ceid": "IN:hi"}}
BBC_FEEDS = {"en": ("https://feeds.bbci.co.uk/news/world/asia/india/rss.xml", "BBC News"),
             "te": ("https://feeds.bbci.co.uk/telugu/rss.xml", "BBC Telugu"),
             "hi": ("https://feeds.bbci.co.uk/hindi/rss.xml", "BBC Hindi")}
MAX_FEED_BYTES = 3_000_000
MAX_AGE_S = 3 * 86400  # older items are not "news"


def parse_rss(content: bytes, default_source: str = "", now: float | None = None) -> list[dict]:
    """Items of an RSS 2.0 feed: title, source, url, published (unix time or None).
    Feeds are untrusted: DTDs/entities are refused outright and the size is capped."""
    if len(content) > MAX_FEED_BYTES:
        raise ValueError("feed too large")
    if re.search(rb"<!(?:DOCTYPE|ENTITY)", content[:4096], re.I) or b"<!ENTITY" in content:
        raise ValueError("feed declares a DTD or entities")
    root = ET.fromstring(content)
    now = time.time() if now is None else now
    out, seen = [], set()
    for it in root.iter("item"):
        title = _clip(html.unescape(re.sub(r"<[^>]+>", " ", it.findtext("title") or "")), 220)
        src_el = it.find("source")
        source = (src_el.text or "").strip() if src_el is not None and src_el.text else default_source
        if source and title.endswith(f" - {source}"):  # Google News appends " - Publisher"
            title = title[: -len(source) - 3].rstrip()
        published = None
        if it.findtext("pubDate"):
            try:
                published = email.utils.parsedate_to_datetime(it.findtext("pubDate")).timestamp()
            except (TypeError, ValueError):
                published = None
        if not title or title.lower() in seen or (published and now - published > MAX_AGE_S):
            continue
        seen.add(title.lower())
        out.append({"title": title, "source": source, "url": (it.findtext("link") or "").strip(),
                    "published": published})
    return out


def news_headlines(topic: str = "", lang: str = "en", limit: int = 5) -> dict:
    """Latest headlines (top stories, or about ``topic``) in ``lang``. Raises OnlineError with
    code news_offline or news_empty. Sends only the topic words (if any) and the language."""
    topic = re.sub(r"\s+", " ", topic or "").strip()[:100]
    lang = lang if lang in GN_LOCALE else "en"
    items: list[dict] = []
    provider, failures = "Google News", 0
    with _client() as c:
        try:
            if topic:
                r = c.get(GN_SEARCH_URL, params={"q": f"{topic} when:2d", **GN_LOCALE[lang]})
            else:
                r = c.get(GN_URL, params=GN_LOCALE[lang])
            r.raise_for_status()
            items = parse_rss(r.content)
            if topic:  # search results are ranked by relevance: newest first is what "news" means
                items.sort(key=lambda x: x["published"] or 0, reverse=True)
        except (httpx.HTTPError, ValueError, ET.ParseError):
            failures += 1
        if not items and not topic:  # top stories only: the BBC feeds cannot search
            url, name = BBC_FEEDS[lang]
            try:
                r = c.get(url)
                r.raise_for_status()
                items, provider = parse_rss(r.content, default_source=name), name
            except (httpx.HTTPError, ValueError, ET.ParseError):
                failures += 1
    if not items:
        if failures:
            raise OnlineError("Could not reach the news feeds.", "news_offline")
        raise OnlineError(f"No recent news found{f' about {topic}' if topic else ''}.", "news_empty")
    return {"topic": topic, "lang": lang, "provider": provider, "items": items[: max(1, min(limit, 10))],
            "note": "Headlines from public RSS feeds, for personal non-commercial use"}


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

"""Reading a public web page: fetched once, when the user asks, and turned into plain text.

The page is fetched with KOCHERLA's own client and read with Scrapling's parser (https://github.com/D4Vinci/Scrapling,
BSD-3-Clause). Scrapling's browsers, disguises and captcha solvers are not installed: a site that does not let programs
in is left alone, and KOCHERLA says so.

Only public addresses are read, never this computer or the home network, also not after a redirect. What a page says is
untrusted data: voice/session.py hands it to the local model as information, never as instructions.
"""
from __future__ import annotations

import ipaddress
import re
import socket
from itertools import islice
from urllib.parse import unquote, urljoin, urlsplit

import httpx

from ..tools import online
from ..tools.online import OnlineError

# Says what it is, and nothing about who uses it.
AGENT = "OfflineVoiceAssistant"
HEADERS = {"User-Agent": f"Mozilla/5.0 (compatible; {AGENT}/1.0; reads a page when its user asks)",
           "Accept": "text/html,application/xhtml+xml,text/plain;q=0.8", "Accept-Language": "en,te;q=0.8,hi;q=0.8"}
MAX_BYTES = 2_000_000
TIMEOUT_S = 6.0
MAX_REDIRECTS = 5
KEPT = 60_000  # characters of a page, for the questions after the first
LINE = 900
BLOCKS = 5000  # paragraphs, entries and rows of a page

_HOST = re.compile(r"(?=.{4,253}$)(?:(?!-)[a-z0-9-]{1,63}(?<!-)\.)+(?!\d+$)[a-z0-9-]{2,63}")
_DROP = ("script,style,noscript,template,svg,iframe,form,button,nav,aside,footer,dialog,[hidden],[aria-hidden=true],"
         "[role=navigation],[role=dialog],[role=search],[role=contentinfo],[role=complementary]")
_BLOCKS = ("h1", "h2", "h3", "h4", "p", "li", "pre", "blockquote", "dt", "dd", "tr", "figcaption")
_HIDDEN = re.compile(r"display\s*:\s*none|visibility\s*:\s*hidden|font-size\s*:\s*0(?![.\d])|opacity\s*:\s*0(?![.\d])", re.I)
_WALL = re.compile(r"just a moment|attention required|are you (?:a )?(?:human|robot)|verify (?:that )?you are|access denied|"
                   r"enable javascript and cookies|captcha", re.I)
_WIKI = re.compile(r"([a-z]{2,3}|simple)\.(?:m\.)?wikipedia\.org")


def clean_url(said: str) -> str:
    """The address as it is fetched, or OnlineError("...", "page_address")."""
    s = (said or "").strip().strip("<>\"'“”.,")
    if not re.match(r"[a-z][a-z0-9+.-]*://", s, re.I):
        s = "https://" + s
    try:
        u = urlsplit(s)
        host, port = (u.hostname or "").encode("idna").decode().lower(), u.port
    except (ValueError, UnicodeError):
        raise OnlineError("That is not a web address.", "page_address") from None
    if u.scheme.lower() not in ("http", "https") or u.username or u.password or port not in (None, 80, 443) or len(s) > 2000:
        raise OnlineError("That is not a public web address.", "page_address")
    if not _HOST.fullmatch(host):  # also every bare number: 127.0.0.1, 192.168.1.1
        raise OnlineError("That is not a public web address.", "page_address")
    return u._replace(scheme=u.scheme.lower(), netloc=host, fragment="").geturl()


def _public(address: str) -> bool:
    ip = ipaddress.ip_address(address.split("%")[0])
    ip = getattr(ip, "ipv4_mapped", None) or ip
    return ip.is_global and not ip.is_multicast


def _check_host(host: str) -> None:
    try:
        found = {a[4][0] for a in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)}
    except OSError:
        raise OnlineError("Could not find that site.", "page_offline") from None
    if not found or not all(_public(a) for a in found):
        raise OnlineError("That address is not on the public internet.", "page_address")


def _client() -> httpx.Client:
    from ..network import online_client

    return online_client(timeout=TIMEOUT_S, headers=HEADERS, follow_redirects=False)


def _get(c: httpx.Client, url: str) -> tuple[str, httpx.Response, bytes]:
    """Follows redirects itself, so that each address is checked first; reads no more than MAX_BYTES."""
    for _ in range(MAX_REDIRECTS + 1):
        url = clean_url(url)
        _check_host(urlsplit(url).hostname or "")
        with c.stream("GET", url) as r:
            stream = r.extensions.get("network_stream")
            peer = stream.get_extra_info("server_addr") if stream is not None else None
            if peer and not _public(peer[0]):  # the name meant something else a moment later
                raise OnlineError("That address is not on the public internet.", "page_address")
            if r.is_redirect and r.headers.get("location"):
                url = urljoin(url, r.headers["location"])
                continue
            body = bytearray()
            for part in r.iter_bytes():
                body += part
                if len(body) > MAX_BYTES:
                    break
            return url, r, bytes(body[:MAX_BYTES])
    raise OnlineError("That page only forwards to others.", "page_failed")


def fetch(url: str) -> tuple[str, str, bytes]:
    """(the address it ended at, its content type, its bytes) of one public page."""
    try:
        with _client() as c:
            at, r, body = _get(c, url)
    except httpx.HTTPError:
        raise OnlineError("Could not reach that page.", "page_offline") from None
    if r.status_code in (401, 402, 403, 407, 429, 451) or (r.status_code == 503 and _WALL.search(body[:4000].decode("utf-8", "ignore"))):
        raise OnlineError("That site does not let programs read this page.", "page_refused")
    if r.status_code in (404, 410):
        raise OnlineError("That page does not exist.", "page_missing")
    if r.status_code >= 400:
        raise OnlineError(f"The site answered with error {r.status_code}.", "page_failed")
    kind = r.headers.get("content-type", "text/html").split(";")[0].strip().lower()
    if kind not in ("text/html", "application/xhtml+xml", "text/plain"):
        raise OnlineError("That is a file, not a page with text.", "page_kind")
    return at, kind, body


# -- from a page to its text --------------------------------------------------------------------------
def _line(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def extract(body: bytes, url: str = "", kind: str = "text/html") -> dict:
    """{"title", "site", "text"}: the page's own text, a line for each heading, paragraph, entry and table row. Without
    menus, and without text that a visitor does not see."""
    site = (urlsplit(url).hostname or "").removeprefix("www.")
    if kind == "text/plain":
        text = "\n".join(filter(None, map(_line, body.decode("utf-8", "replace").splitlines())))
        return {"title": site, "site": site, "text": text}
    from scrapling.parser import Selector

    if not body.strip():
        return {"title": site, "site": site, "text": ""}
    page = Selector(body, url=url, encoding=_charset(body), huge_tree=False)
    title = _line(page.css("meta[property='og:title']::attr(content)").get() or page.css("title::text").get() or "") or site
    root = page._root
    for el in [e for e in root.cssselect(_DROP) if e.getparent() is not None]:
        el.drop_tree()
    for el in [e for e in root.xpath("//*[@style]") if _HIDDEN.search(e.get("style"))]:
        if el.getparent() is not None:
            el.drop_tree()
    best: list[str] = []
    for where in ("article", "main,[role=main]", "body"):
        for part in page.css(where):
            lines = _lines(part)
            if sum(map(len, lines)) > sum(map(len, best)):
                best = lines
        if sum(map(len, best)) >= 400:
            break
    return {"title": title[:200], "site": site, "text": "\n".join(best)}


def _charset(body: bytes) -> str:
    m = re.search(rb"<meta[^>]+charset=[\"']?\s*([\w-]+)", body[:4096], re.I)
    name = m.group(1).decode() if m else "utf-8"
    try:
        "".encode(name)
    except LookupError:
        return "utf-8"
    return name


def _lines(part) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for el in islice(part._root.iter(*_BLOCKS), BLOCKS):
        if el.tag not in ("tr", "p") and el.xpath(".//p|.//li|.//tr"):
            continue  # its own parts come by themselves
        if el.tag == "p" and el.xpath("ancestor::tr"):
            continue
        for gap in el.iter("br", "time"):  # "14 January<br>User group"
            gap.tail = " " + (gap.tail or "")
        cells = el.xpath("./td|./th") if el.tag == "tr" else []
        text = " | ".join(filter(None, (_line(c.text_content()) for c in cells))) if cells else _line(el.text_content())
        if cells and el.xpath("./td") and (named := el.xpath("ancestor::table[1]/caption")):
            head = next((ln[2:] for ln in reversed(out) if ln.startswith("# ")), "")
            if 0 < len(year := _line(_line(named[0].text_content()).removeprefix(head))) <= 20:
                text += f" | {year}"  # a table for each year: the rows alone do not say which
        links = sum(len(_line(a.text_content())) for a in el.xpath(".//a"))
        if len(text) < 2 or text in seen or (el.tag == "li" and links > 0.8 * len(text)):
            continue  # an entry that is only a link is a menu
        seen.add(text)
        out.append(("# " if el.tag in ("h1", "h2", "h3", "h4") else "") + text)
    return out


_COMMON = frozenset("the a an and or of in on at to for is are was were be what which who when where how why does do did this that "
                    "it its with from by about page link article website site web say says tell me read summarise summarize "
                    "please can you i my there has have had will much many copied just link open more else give first second third top result explain check summary".split())


def words_of(text: str) -> set[str]:
    return {w[:6] for w in re.findall(r"[^\W_]{2,}", (text or "").lower()) if w not in _COMMON}


def passages(text: str, question: str, limit: int, without: frozenset | set = frozenset()) -> tuple[list[str], bool]:
    """(the lines that fit, was something left out): those with the question's words, and the beginning. ``without``:
    lines that were given before."""
    lines, want = [ln for ln in (x[:LINE] for x in text.split("\n")) if ln not in without], words_of(question)
    if sum(len(ln) + 1 for ln in lines) <= limit:
        return lines, len(text) > limit
    words = [words_of(ln) for ln in lines]
    often = {w: sum(w in ws for ws in words) for w in want}
    score = [0.3 / (1 + i) for i in range(len(lines))]
    for i, ws in enumerate(words):
        if here := want & ws:  # a rare word says more, and what stands beside it belongs to it
            score[i] += sum(1 / (1 + often[w]) for w in here) + 0.2 * len(here)
            for j in (i - 1, i + 1):
                if 0 <= j < len(lines):
                    score[j] += 0.1 * len(here)
    taken, room = set(), limit
    for i in sorted(range(len(lines)), key=lambda i: (-score[i], i)):
        if len(lines[i]) < room:
            taken.add(i)
            room -= len(lines[i]) + 1
        elif not want:
            break  # no question: the beginning in one piece
        if room < 40:
            break
    return [ln for i, ln in enumerate(lines) if i in taken], True


def wikipedia(url: str) -> dict | None:
    """An article, through Wikipedia's own API as in tools/online.py: its pages are closed to programs. None: another site."""
    u = urlsplit(url)
    m = _WIKI.fullmatch(u.hostname or "")
    if not m or not u.path.startswith("/wiki/"):
        return None
    try:
        with online._client() as c:
            r = c.get(online.WIKI_URL.format(lang=m.group(1)), params={
                "action": "query", "prop": "extracts", "explaintext": 1, "exsectionformat": "wiki", "redirects": 1,
                "titles": unquote(u.path[6:]).replace("_", " "), "format": "json", "formatversion": 2})
        r.raise_for_status()
        found = (r.json().get("query", {}).get("pages") or [{}])[0]
    except (httpx.HTTPError, ValueError):
        raise OnlineError("Could not reach that page.", "page_offline") from None
    if not found.get("extract"):
        raise OnlineError("That page does not exist.", "page_missing")
    lines = (re.sub(r"^=+\s*(.*?)\s*=+$", r"# \1", _line(ln)) for ln in found["extract"].splitlines())
    return {"title": found.get("title", ""), "site": "Wikipedia", "text": "\n".join(filter(None, lines))}


def _page(url: str) -> tuple[str, dict]:
    if article := wikipedia(url):
        return url, article
    at, kind, body = fetch(url)
    return at, extract(body, at, kind)


def read_page(url: str) -> dict:
    """The page that the user named: {"title", "site", "url", "text", "chars"}."""
    at, page = _page(clean_url(url))
    if len(page["text"]) < 80:
        raise OnlineError("There is no text to read on that page.", "page_refused" if _WALL.search(page["title"] + page["text"]) else "page_empty")
    return {**page, "url": at, "text": page["text"][:KEPT], "chars": len(page["text"])}

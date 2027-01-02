"""ScrapeGraphAI (lists from a page) and Agent-Reach (projects on GitHub), each asked for one thing at a time.

They need a newer Python and a hundred packages, so they live in an environment of their own, made by
scripts/setup_webtools.py, and run only while they work (worker.py). KOCHERLA fetches the page itself and gives them its
text; the AI is the one on this computer. Without them KOCHERLA reads pages as before.
"""
from __future__ import annotations

import html
import json
import os
import re
import subprocess
import threading
from pathlib import Path

from ..tools.online import OnlineError
from .reader import passages, words_of

WORKER = Path(__file__).with_name("worker.py")
PIECE = 3200  # characters of a page that the AI reads at once (about 1,000 tokens)
PIECES = 2
MOST = 30  # entries of a list
LIST_S, GITHUB_S = 75.0, 20.0
_running: set[subprocess.Popen] = set()
_lock = threading.Lock()


def folder() -> Path:
    from ..config import get_settings

    return get_settings().data_dir.parent / "webtools"


def python() -> Path | None:
    """The Python of that environment, None if it is not installed."""
    exe = folder() / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    return exe if exe.is_file() else None


def _environment() -> dict[str, str]:
    """What the program sees of this computer: no keys, no sign-ins, its own home folder, and no reporting."""
    keep = ("SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "TEMP", "TMP", "PATH", "PATHEXT", "COMSPEC", "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE")
    home = folder() / "home"
    home.mkdir(parents=True, exist_ok=True)
    return {k: v for k, v in os.environ.items() if k.upper() in keep} | {
        "USERPROFILE": str(home), "HOME": str(home), "APPDATA": str(home), "LOCALAPPDATA": str(home), "PYTHONUTF8": "1",
        "SCRAPEGRAPHAI_TELEMETRY_ENABLED": "false", "LANGCHAIN_TRACING_V2": "false", "LANGSMITH_TRACING": "false",
        "AGENT_REACH_NO_CLOUD_HINT": "1", "GH_TELEMETRY": "false", "DO_NOT_TRACK": "1", "HF_HUB_OFFLINE": "1"}


def start(kind: str) -> subprocess.Popen:
    """The program for a "list" or for "github". It loads already, and waits for its job."""
    exe = python()
    if exe is None:
        raise OnlineError("The web tools are not installed (scripts/setup_webtools.py).", "webtools_missing")
    p = subprocess.Popen([str(exe), "-I", str(WORKER), kind], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                         cwd=folder(), env=_environment(), creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    with _lock:
        _running.add(p)
    return p


def end(p: subprocess.Popen) -> None:
    with _lock:
        _running.discard(p)
    if p.poll() is None:
        p.kill()
        p.communicate()


def run(p: subprocess.Popen, job: dict, timeout: float) -> dict:
    try:
        out, _ = p.communicate(json.dumps(job).encode("utf-8"), timeout=timeout)
        return json.loads(out or b"{}")
    except subprocess.TimeoutExpired:
        raise OnlineError("That took too long.", "webtools_slow") from None
    except ValueError:
        raise OnlineError("The web tools gave no answer.", "webtools_failed") from None
    finally:
        end(p)


def stop() -> None:
    """The user interrupted: nothing goes on working for an answer that nobody waits for."""
    with _lock:
        for p in _running:
            p.kill()


# -- lists from a page (ScrapeGraphAI) ------------------------------------------------------------------------------
_WORD = re.compile(r"[^\W_]+")


def _words(text: str) -> list[str]:
    return _WORD.findall(text.lower())


def on_page(item: str, page: set[str]) -> bool:
    """Is this entry really from the page? Every number in it, and nearly every word. What a small model makes up, it
    makes up from other words or numbers."""
    words = _words(item)
    known = [w in page for w in words]
    return bool(words) and all(k for w, k in zip(words, known) if any(c.isdigit() for c in w)) and sum(known) >= 0.8 * len(words)


def section(text: str, wanted: str) -> str:
    """"The bank holidays in Scotland": only what stands under the headings that name Scotland, if some do and others do not.
    The AI would take the rows under another heading for Scotland's."""
    parts: list[list[str]] = [[]]
    for ln in text.split("\n"):
        if ln.startswith("# "):
            parts.append([])
        parts[-1].append(ln)
    heads = [words_of(p[0]) if p and p[0].startswith("# ") else set() for p in parts]
    rare = {w for w in words_of(wanted) if 0 < sum(w in h for h in heads) <= len(parts) / 2}
    score = [len(rare & h) for h in heads]
    return "\n".join(ln for p, s in zip(parts, score) if s == max(score) for ln in p) if rare else text


def pieces(text: str, wanted: str) -> tuple[list[str], bool]:
    """(what the AI reads, one after the other, was something left out). Each begins with the heading that it stands under."""
    lines, cut = passages(section(text, wanted), wanted, PIECE * PIECES)
    out, size, head = [[]], 0, ""
    for ln in lines:
        if size + len(ln) > PIECE and out[-1]:
            out.append([head] if head and not ln.startswith("# ") else [])
            size = 0
        head = ln if ln.startswith("# ") else head
        out[-1].append(ln)
        size += len(ln) + 1
    return ["\n".join(t) for t in out[:PIECES]], cut or len(out) > PIECES


def page_list(p: subprocess.Popen, page: dict, wanted: str, base_url: str, model: str) -> dict:
    """{"items", "cut"}: what the user wants listed, each entry checked against the page's own words."""
    texts, cut = pieces(page["text"], wanted)
    r = run(p, {"wanted": wanted, "texts": texts, "base_url": base_url, "model": model, "most": MOST, "tokens": 500, "timeout": 60}, LIST_S)
    if "items" not in r:
        raise OnlineError(f"The list could not be made ({r.get('error')}).", "webtools_failed")
    known, seen, items = set(_words(page["text"])), set(), []
    for item in (re.sub(r"\s+", " ", x).strip(" -•*|") for x in r["items"]):
        if item and " ".join(_words(item)) not in seen and on_page(item, known):
            seen.add(" ".join(_words(item)))
            items.append(item[:300])
    return {"items": items[:MOST], "cut": cut or len(items) > MOST}


# -- projects on GitHub (Agent-Reach) -------------------------------------------------------------------------------
_REPO = re.compile(r"https?://(?:www\.)?github\.com/([\w.-]+)/([\w.-]+?)(?:\.git)?(?:/(?:issues|pull)/\d+)?/?(?:[?#].*)?", re.I)
_NOT_A_PERSON = {"features", "topics", "orgs", "search", "marketplace", "sponsors", "settings", "about", "explore", "collections", "trending", "login", "apps"}
_CODES = {"NOT_FOUND": "page_missing", "RATE_LIMITED": "github_busy", "BAD_INPUT": "page_address"}


def is_project(url: str) -> bool:
    m = _REPO.fullmatch(url)
    return bool(m) and m.group(1).lower() not in _NOT_A_PERSON


def _github(job: dict) -> list[dict]:
    r = run(start("github"), {**job, "timeout": GITHUB_S - 6}, GITHUB_S)
    if "items" not in r:
        raise OnlineError("GitHub could not be asked.", _CODES.get(r.get("error", ""), "page_offline"))
    return [x for x in r["items"] if str(x.get("url") or "").startswith("https://github.com/")]


def github_search(query: str, limit: int = 5) -> list[dict]:
    out = []
    for x in _github({"do": "github_search", "query": query, "limit": limit}):
        raw = x.get("raw") or {}
        out.append({"title": x["title"] or "", "url": x["url"], "snippet": re.sub(r"\s+", " ", re.sub(r"https?://\S+|[^\w\s.,;:!?&()'\"/+#%-]", "", raw.get("description") or "")).strip()[:200],
                    "stars": int(raw.get("stargazers_count") or 0), "language": raw.get("language") or "", "license": raw.get("license") or ""})
    return out


def github_page(url: str) -> dict:
    """A project (what it is, and its README) or an issue, as a page for the AI to answer from."""
    found = _github({"do": "github_read", "target": url})
    if not found:
        raise OnlineError("That page does not exist.", "page_missing")
    x, raw = found[0], found[0].get("raw") or {}
    lines = [readable(raw.get("description") or "")]
    if "stargazers_count" in raw:
        facts = {"Language": raw.get("language"), "Licence": raw.get("license"), "Stars": raw.get("stargazers_count"), "Open issues": raw.get("open_issues_count"),
                 "Last change": (raw.get("pushed_at") or "")[:10], "Topics": ", ".join(raw.get("topics") or [])}
        lines.append(". ".join(f"{k}: {v}" for k, v in facts.items() if v not in (None, "")) + ("." if any(facts.values()) else ""))
    return {"title": x["title"] or "", "site": "GitHub", "url": x["url"], "text": "\n".join(filter(None, [*lines, readable(x.get("text") or "")]))}


def readable(markdown: str) -> str:
    """Markdown without pictures, badges, HTML and link addresses, a line for each of its lines."""
    t = re.sub(r"<!--.*?-->", "", markdown, flags=re.S)
    t = re.sub(r"!\[[^\]]*\](?:\([^)]*\)|\[[^\]]*\])", "", t)
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)
    t = re.sub(r"</?[a-zA-Z][^>]*>", " ", t)
    out = []
    for ln in t.splitlines():
        ln = re.sub(r"\s+", " ", ln).strip()
        head = re.match(r"#{1,6}\s+(.+)", ln)
        ln = "# " + head.group(1).strip("# ") if head else re.sub(r"\*\*|__|`{3}\w*", "", ln)
        if re.search(r"[^\W_]{2}", ln) and not re.fullmatch(r"\[[^\]]*\]:.*", ln):
            out.append(ln)
    return html.unescape("\n".join(out))

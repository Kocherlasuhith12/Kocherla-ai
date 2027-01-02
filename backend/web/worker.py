"""One job for ScrapeGraphAI or Agent-Reach, in a process of its own (see helpers.py). Runs in the environment that
scripts/setup_webtools.py makes, not in KOCHERLA's, so it imports nothing of KOCHERLA.

Is started with the kind of its job ("list" or "github"), gets the job as JSON on its standard input and writes the result
as JSON. ScrapeGraphAI takes eight seconds to load, so it does that while KOCHERLA still fetches the page. Before anything else is loaded, its network is
closed except for the one place that the job needs: the AI model on this computer, or GitHub's public API. So neither
project can report anything to anybody, whatever its settings say.
"""
from __future__ import annotations

import html
import ipaddress
import json
import os
import socket
import sys

GITHUB = "api.github.com"


class Closed(OSError):
    pass


def close_network(allowed: str) -> None:
    """Only ``allowed`` can be looked up and reached: a host name, or "this computer"."""
    lookup, connect, connect_ex = socket.getaddrinfo, socket.socket.connect, socket.socket.connect_ex
    known: set[str] = set()

    def local(host) -> bool:
        try:
            return ipaddress.ip_address(str(host).split("%")[0]).is_loopback
        except ValueError:
            return host == "localhost"

    def getaddrinfo(host, *args, **kw):
        name = host.decode() if isinstance(host, bytes) else host
        if not (local(name) if allowed == "this computer" else name == allowed or name in known):
            raise Closed(f"closed: {name}")
        found = lookup(host, *args, **kw)
        known.update(a[4][0] for a in found)
        return found

    def check(address) -> None:
        if isinstance(address, tuple) and not (address[0] in known or local(address[0])):
            raise Closed(f"closed: {address[0]}")

    def checked(real):
        def call(self, address):
            check(address)
            return real(self, address)
        return call

    socket.getaddrinfo = getaddrinfo
    socket.socket.connect, socket.socket.connect_ex = checked(connect), checked(connect_ex)


def page_html(text: str) -> str:
    """ScrapeGraphAI turns HTML into text itself, and would lose the line breaks of plain text."""
    return "".join(f"<h2>{html.escape(ln[2:])}</h2>" if ln.startswith("# ") else f"<p>{html.escape(ln)}</p>" for ln in text.split("\n") if ln.strip())


def entries(found) -> list[str]:
    """The answer of a small model comes in many shapes: a list, lines of text, or a name and a date for each entry."""
    if isinstance(found, dict):
        if len(found) == 1:
            return entries(next(iter(found.values())))
        return [", ".join([str(k), *entries(v)]) for k, v in found.items()]
    if isinstance(found, list):
        return [", ".join(str(v) for v in x.values() if v) if isinstance(x, dict) else str(x) for x in found]
    return [ln for ln in str(found or "").split("\n") if ln.strip() not in ("", "NA")]


def page_list(job: dict) -> dict:
    """What the user wants listed from a page's text, found by the AI model on this computer. A long page comes in pieces:
    each is asked by itself, because the model cannot read all of it at once."""
    from langchain_openai import ChatOpenAI
    from scrapegraphai.graphs import SmartScraperGraph

    # No "response_format": llama-server with gemma3 refuses it (400, "empty grammar stack", tried 2027-01-02)
    model = ChatOpenAI(model=job["model"], base_url=job["base_url"], api_key="none", temperature=0, max_tokens=job["tokens"], timeout=job["timeout"], max_retries=0)
    items: list[str] = []
    for text in job["texts"]:
        graph = SmartScraperGraph(
            prompt=f"List {job['wanted']}. Copy the whole line of the page for each one. Answer in this form, and nothing else: "
                   '{"content": ["first line", "second line", "third line"]}',
            source=page_html(text), config={"llm": {"model_instance": model, "model_tokens": 4096}, "html_mode": True, "verbose": False, "headless": True})
        items += entries(graph.run())
        if len(items) >= job["most"]:
            break
    return {"items": items}


def github(job: dict) -> dict:
    """Public projects on GitHub, without anybody's account."""
    from agent_reach.channels.github import GitHubChannel
    from agent_reach.runtime.result import ReachError

    try:
        if job["do"] == "github_search":
            found = GitHubChannel()._api_search(query=job["query"], limit=job["limit"], timeout=job["timeout"])
        else:
            found = GitHubChannel()._api_read(target=job["target"], timeout=job["timeout"])
    except ReachError as e:
        return {"error": str(e.code)}
    return {"items": found}


def main() -> None:
    lists = sys.argv[1:] == ["list"]
    out, sys.stdout = sys.stdout, sys.stderr  # what the projects print is not the result
    close_network("this computer" if lists else GITHUB)
    for name in ("GH_TOKEN", "GITHUB_TOKEN", "GITHUB_ENTERPRISE_TOKEN"):
        os.environ.pop(name, None)
    try:
        if lists:
            import langchain_openai  # noqa: F401
            import scrapegraphai.graphs  # noqa: F401
        job = json.load(sys.stdin)
        result = page_list(job) if lists else github(job)
    except Exception as e:  # noqa: BLE001 - told to KOCHERLA, which tells the user
        result = {"error": type(e).__name__, "about": str(e)[:300]}
    out.write(json.dumps(result))
    out.flush()


if __name__ == "__main__":
    main()

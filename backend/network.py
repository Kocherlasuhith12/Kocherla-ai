"""Is there internet? Windows is asked, which knows it without KOCHERLA sending anything.

The voice, the AI and the commands run on this computer and never need the internet. Search, news, live weather, YouTube,
Spotify and free music do. Without it they give up at once, instead of after long timeouts, and the next best thing is
done: see docs/offline.md."""
from __future__ import annotations

import ctypes
import math
import re
import socket
import sys
import threading
import time

import httpx

# Windows' NL_NETWORK_CONNECTIVITY_LEVEL_HINT: no network; a network without internet; internet; a page to sign in on first
NONE, LOCAL, INTERNET, SIGN_IN = 1, 2, 3, 4
TRY_S = 2.5  # one attempt, when Windows says that there is no internet ...
AGAIN_S = 10.0  # ... and after a failed one, no other for this long
LOOPBACK = {"127.0.0.1", "localhost", "::1"}


class _Hint(ctypes.Structure):
    _fields_ = [("level", ctypes.c_int), ("cost", ctypes.c_int), ("near_limit", ctypes.c_ubyte),
                ("over_limit", ctypes.c_ubyte), ("roaming", ctypes.c_ubyte)]


def windows_level() -> int:
    """What Windows says now. INTERNET too if it cannot say (an older Windows, another system)."""
    if sys.platform != "win32":
        return INTERNET
    hint = _Hint()
    try:
        failed = ctypes.WinDLL("iphlpapi").GetNetworkConnectivityHint(ctypes.byref(hint))
    except (AttributeError, OSError):
        return INTERNET
    return hint.level if not failed and hint.level in (NONE, LOCAL, SIGN_IN) else INTERNET


def connects(host: str) -> bool:
    """A secure connection to this site can be made (nothing is sent over it). In a thread of its own: looking up the
    name can take far longer than any timeout."""
    done: list[bool] = []

    def go() -> None:
        from .inference.base import shared_ssl_context

        try:
            with socket.create_connection((host, 443), TRY_S) as s, shared_ssl_context().wrap_socket(s, server_hostname=host):
                done.append(True)  # its certificate is right, so it is not a hotspot's sign-in page
        except (OSError, ValueError):
            pass

    t = threading.Thread(target=go, name="internet-check", daemon=True)
    t.start()
    t.join(TRY_S)
    return bool(done)


class Network:
    def __init__(self) -> None:
        self.look = windows_level
        self.connects = connects
        self._seen, self._proved, self._failed_at = INTERNET, False, -math.inf

    def level(self) -> int:
        now = self.look()
        if now != self._seen:
            self._seen, self._proved, self._failed_at = now, False, -math.inf
        return INTERNET if self._proved else now

    @property
    def gone(self) -> bool:
        return self.level() != INTERNET

    def reach(self, host: str) -> bool:
        """Is it worth asking this site? Windows can be wrong (a filter that blocks its own check), so when it says
        that there is no internet, one connection is tried."""
        if not self.gone:
            return True
        if time.monotonic() - self._failed_at < AGAIN_S:
            return False
        if self.connects(host):
            self._proved = True
            return True
        self._failed_at = time.monotonic()
        return False

    def before_request(self, request: httpx.Request) -> None:
        """httpx: called before every request of a client that goes online."""
        host = request.url.host
        if host not in LOOPBACK and not self.reach(host):
            raise httpx.ConnectError("there is no internet connection", request=request)


NET = Network()


def online_client(**options) -> httpx.Client:
    """The client for everything that goes online."""
    from .inference.base import shared_ssl_context

    return httpx.Client(verify=shared_ssl_context(), event_hooks={"request": [NET.before_request]}, **options)


# -- "is the internet working?" ---------------------------------------------------------------------------------------

_NET_EN = r"(?:the\s+|my\s+|our\s+|any\s+|an\s+)?(?:internet|wi-?fi|network)(?:\s+(?:connection|access))?"
_NET_TE = r"(?:internet|net|wifi|ఇంటర్నెట్|నెట్|వైఫై)"
_NET_HI = r"(?:internet|net|wifi|इंटरनेट|नेट|वाईफाई)"
_STATUS = [rf"(?:is|has)\s+{_NET_EN}\s+(?:working|on|off|down|up|back|gone|connected|available|ok(?:ay)?|there|come\s+back)(?:\s+(?:now|again))?",
           rf"is\s+there\s+{_NET_EN}(?:\s+(?:now|here))?", rf"(?:do|have)\s+(?:we|i|you)\s+(?:have|got)\s+{_NET_EN}(?:\s+now)?",
           r"(?:am\s+i|are\s+(?:we|you))\s+(?:online|offline|connected(?:\s+to\s+the\s+internet)?)(?:\s+now)?",
           rf"check\s+{_NET_EN}", rf"(?:what(?:'s|\s+is)\s+{_NET_EN}\s+status|how(?:'s|\s+is)\s+{_NET_EN}|{_NET_EN}\s+status)",
           rf"{_NET_TE}\s+(?:unda|undha|undi|vachinda|vacchinda|panichestunda|pani\s+chest(?:unda|undi|ondi)|ఉందా|వచ్చిందా|పని\s*చేస్తు(?:ందా|న్నదా)|పనిచేస్తోందా)",
           rf"(?:kya\s+|क्या\s+)?{_NET_HI}\s+(?:chal\s+raha(?:\s+hai)?|hai|aa\s+gaya|aaya|चल\s+रहा(?:\s+है)?|है|आ\s+गया|आया)(?:\s+(?:kya|क्या))?"]
_ALONE = [rf"(?:do|can|will|would)\s+you\s+(?:still\s+)?(?:work|run|help(?:\s+me)?|function|answer|talk)\s+(?:offline|(?:without|with\s+no|if\s+there\s+is\s+no)\s+{_NET_EN})",
          rf"do\s+you\s+(?:need|use|require)\s+{_NET_EN}(?:\s+to\s+work)?", rf"(?:what|which\s+things)\s+can\s+you\s+do\s+(?:offline|without\s+{_NET_EN})",
          rf"what\s+(?:happens|if)\s+(?:if\s+|when\s+)?{_NET_EN}\s+(?:is|goes)\s+(?:gone|off|down|away|out)",
          rf"{_NET_TE}\s+(?:lekunda|lekapoyina|lekapothe|లేకుండా|లేకపోయినా|లేకపోతే)\s+(?:(?:nuvvu|నువ్వు)\s+)?(?:pani\s*chest?ha?va|panichestava|పని\s*చేస్తావా|పనిచేస్తావా|పని\s*చేయగలవా)",
          rf"(?:kya\s+|क्या\s+)?(?:(?:tum|aap|तुम|आप)\s+)?(?:(?:bina|बिना)\s+{_NET_HI}\s+(?:ke|के)|{_NET_HI}\s+(?:ke\s+bina|के\s+बिना))(?:\s+(?:bhi|भी))?\s+(?:kaam|काम)\s+(?:karte|kar\s+sakte|करते|कर\s+सकते)\s+(?:ho|hain?|हो|हैं)(?:\s+(?:kya|क्या))?"]
_SAID = [(re.compile(rf"(?:hey\s+kocherla,?\s+)?(?:please\s+|so\s+)?(?:{'|'.join(rx)})(?:\s+please)?\s*[.!?।]*", re.I), about)
         for rx, about in ((_ALONE, "alone"), (_STATUS, "now"))]


def network_intent(text: str):
    from .voice.intents import Intent

    t = text.strip().replace("\u200c", "").replace("\u200d", "").replace("’", "'")
    about = next((a for rx, a in _SAID if rx.fullmatch(t)), None)
    return None if about is None else Intent("tool", "internet_status", {"about": about})


def register_network_actions(reg) -> None:
    from .tools.registry import Tool

    def status(about: str = "now") -> dict:
        return {"about": about, "internet": {NONE: "none", LOCAL: "local", SIGN_IN: "sign_in"}.get(NET.level(), "yes")}

    reg.register(Tool("internet_status", "Is this computer connected to the internet, and what works without it",
                      {"about": {"type": "string", "enum": ["now", "alone"]}}, status, category="info", routable=False, required=[]))

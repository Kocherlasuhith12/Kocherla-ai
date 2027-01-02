"""What KOCHERLA does on YouTube. Each function gets the open page (page.py, or a stand-in in the tests), does one thing
and looks whether it happened: ``verified`` is True only for what the page itself shows afterwards."""
from __future__ import annotations

import re
import time

from ..actions import system
from ..actions.system import ActionError
from . import page as pages
from .page import Page, Video, video_id, wait

LISTED = 5  # titles that are read out
CONTROLS = ("play", "pause", "next", "previous", "forward", "back", "restart", "jump", "mute", "unmute", "fullscreen",
            "exit_fullscreen", "captions", "captions_off", "theater", "skip", "skip_ad", "faster", "slower", "more")
PLACES = {"home": "", "subscriptions": "feed/subscriptions", "history": "feed/history", "watch_later": "playlist?list=WL",
          "liked": "playlist?list=LL", "playlists": "feed/playlists", "library": "feed/you", "shorts": "shorts/", "gaming": "gaming"}
# need the user's own sign-in on YouTube; without it YouTube shows its own "sign in" page there
SMALL = {"the", "a", "an", "of", "in", "on", "by", "for", "and", "to", "video", "videos", "song", "songs", "music", "full", "official",
         "latest", "new", "please", "from", "with", "about", "youtube", "watch", "play"}
_AD = ("ytp-skip-ad-button", "ytp-ad-skip-button-modern", "ytp-ad-skip-button")


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"\w+", (text or "").lower()) if w not in SMALL}


def best(videos: list[Video], query: str) -> Video | None:
    """YouTube's own first video, unless only one further down the top five has every word that was said."""
    plain = [v for v in videos if v.kind == "video"] or videos
    want = _words(query)
    top = plain[:5]
    if want and top and not want <= _words(top[0].title):
        return next((v for v in top if want <= _words(v.title)), top[0])
    return top[0] if top else None


_left: tuple[float, list[str]] = (0.0, [])  # when KOCHERLA last went to another page, and the videos of the page before


def _leaving(p: Page) -> None:
    global _left
    _left = (time.monotonic(), [v.id for v in p.videos()])


def _here(p: Page) -> list[Video]:
    """The videos of this page; just after going there ("open my history and play the first one") not the old ones."""
    if time.monotonic() - _left[0] < 6:
        return p.settled(_left[1], seconds=3)
    return p.videos() or p.settled()


def on_screen(videos: list[Video]) -> list[Video]:
    """From the first title that can be seen downwards: "the second one" after scrolling is the second from there."""
    first = next((i for i, v in enumerate(videos) if v.visible), 0)
    return videos[first:]


def search(p: Page, query: str) -> list[Video]:
    before = [v.id for v in p.videos()]
    if not p.search(query):
        raise ActionError("YouTube did not show the results", "youtube_no_answer")
    found = p.settled(before, " ".join(query.split()))
    want = _words(query)
    if found and query.isascii() and want and not any(want & _words(v.title) for v in found[:5]):
        found = p.settled([v.id for v in found], seconds=2) or found  # none of the words in any title: were those still the old ones?
    return found


def watch(p: Page, v: Video) -> dict:
    """Opens this video with a click on its title and sees to it that it plays."""
    was, same = p.title(), video_id(p.address()) == v.id
    v.open()
    there = wait(lambda: video_id(p.address()) == v.id, 4)
    if there and not same:  # the address comes first; the player still shows the video before
        wait(lambda: p.title() != was, 3)
    if not there:  # YouTube moved its list at that moment, so the click went elsewhere: the video's own address
        url = system.youtube_watch_url(v.id)
        there = p.go(url, lambda a: video_id(a) == v.id)
    plays = None
    if there and v.kind != "short":
        wait(lambda: p.label("ytp-play-button"), 5)
        if not wait(lambda: p.playing() is not False, 2):
            p.button("ytp-play-button")  # the browser did not let it begin by itself
        plays = p.playing()
    elif there:
        plays = True  # Shorts begin by themselves and have no play button to look at
    return {"title": v.title, "kind": v.kind, "opened": there, "playing": bool(plays), "verified": bool(there and plays),
            "verification": "the video is open and playing" if there and plays else
            "the video is open; whether it plays could not be read" if there else "the page did not open the video"}


def play(p: Page, query: str) -> dict:
    v = best(search(p, query), query)
    if v is None:
        raise ActionError(f"no video for '{query}'", "youtube_not_found")
    return {"query": query, "mode": "video", **watch(p, v)}


def pick(p: Page, number: int = 0, words: str = "", kind: str = "") -> dict:
    """A video from the page that is open: the third one (-1: the last one seen), or the one with these words in its title."""
    found = _here(p)
    if kind:
        found = [v for v in found if v.kind == kind]
    here = on_screen(found)
    if words:
        want = _words(words) or set(re.findall(r"\w+", words.lower()))
        score = [(len(want & _words(v.title)), -i, v) for i, v in enumerate(here + [v for v in found if v not in here])]
        most = max(score, default=None, key=lambda s: s[:2])
        v = most[2] if most and most[0] * 2 > len(want) else None  # more than half of the words
    elif number < 0:
        v = next((v for v in reversed(here) if v.visible), None)
    else:
        v = here[number - 1] if 0 < number <= len(here) else None
    if v is None:
        raise ActionError("that video is not on the page", "youtube_not_on_page")
    return {"number": number, **watch(p, v)}


def titles(p: Page) -> dict:
    found = _here(p)
    found = on_screen([v for v in found if v.kind != "short"]) or on_screen(found)
    if not found:
        raise ActionError("no videos on this page", "youtube_page_empty")
    return {"videos": [{"title": v.title, "length": v.length} for v in found[:LISTED]], "count": len(found)}


def now(p: Page) -> dict:
    if not video_id(p.address()) or not wait(p.title, 2):
        raise ActionError("no video is open on YouTube", "youtube_no_player")
    if "/shorts/" not in p.address():
        wait(p.channel, 2)  # the line below the video comes a little after it
    return {"title": p.title(), "channel": p.channel()}


# -- the player ------------------------------------------------------------------------------------------------------------------
def _changed(p: Page, cls: str) -> bool:
    """Presses this button; True when its label says something else afterwards ("Mute" -> "Unmute")."""
    was = p.label(cls)
    return p.button(cls) and wait(lambda: (now := p.label(cls)) and _plain(now) != _plain(was), 2)


def _plain(label: str) -> str:
    return re.sub(r"\s*(?:\(\w\)|keyboard shortcut \w)\s*$", "", label)


def _result(action: str, ok: bool, yes: str, no: str, **more) -> dict:
    return {"action": action, **more, "verified": ok, "verification": yes if ok else no}


def _seek(p: Page, seconds: int) -> None:
    """YouTube's keys: L and J move ten seconds, the arrows five."""
    tens, rest = divmod(abs(seconds), 10)
    if tens:
        p.key("l" if seconds > 0 else "j", tens)
    if rest >= 3:
        p.key("right" if seconds > 0 else "left")


def _jump(p: Page, to: int) -> None:
    length = (p.time() or (0, 0))[1]
    if to <= 0 or not length:
        p.key("0")
        return
    if to >= length:
        raise ActionError("the video is not that long", "youtube_too_far")
    tenth = min(9, int(to * 10 / length))  # the keys 0 to 9 go to that tenth of the video
    p.key(str(tenth))
    time.sleep(0.3)
    _seek(p, round(to - tenth * length / 10))


def control(p: Page, action: str, amount: int = 0) -> dict:
    """One press in YouTube's player. ``amount``: seconds for forward / back / jump, steps for faster / slower."""
    if action == "more":
        ok = p.scroll()
        return _result(action, ok, "the page moved down", "the page did not move")
    shorts = "/shorts/" in p.address()
    if action == "skip":  # the advert, if one is playing, else the video
        action = "skip_ad" if _skip_button(p) or p.advert() else "next"
    if action in ("next", "previous"):
        return _step(p, action, shorts)
    if action in ("fullscreen", "exit_fullscreen") and not p.label("ytp-fullscreen-button"):  # no video: the browser's own full screen
        want = action == "fullscreen"
        if p.full_screen() is not want:
            p.window_key("fullscreen")
        return _result(action, wait(lambda: p.full_screen() is want, 3), "the window has that size now", "the window did not change")
    if not p.label("ytp-play-button") and not shorts:
        raise ActionError("no video is open on YouTube", "youtube_no_player")
    if action in ("play", "pause"):
        want = action == "play"
        if (is_ := p.playing()) is want:
            return _result(action, True, "it was so already", "", already=True)
        ok = (p.button("ytp-play-button") if not shorts else (p.key("k") or True)) and wait(lambda: p.playing() is want, 2)
        return _result(action, ok, f"the player shows that it {'plays' if want else 'is paused'}", "pressed; the player does not show it" if is_ is None else "the player did not react")
    if action in ("forward", "back", "restart", "jump"):
        if p.advert():
            raise ActionError("an advert is playing", "youtube_advert")
        if action in ("forward", "back"):
            _seek(p, (amount or 10) * (1 if action == "forward" else -1))
        else:
            _jump(p, amount if action == "jump" else 0)
        at = p.settled_time()
        far = action in ("restart", "jump") and at is not None and abs(at[0] - (amount if action == "jump" else 0)) > 8
        return _result(action, at is not None and not far, "the player's time was read afterwards", "the player's time could not be read",
                       amount=amount, at=round(at[0]) if at else 0)
    if action in ("mute", "unmute"):
        silent = bool(re.search(r"unmute|अनम्यूट|అన్‌?మ్యూట్", p.label("ytp-volume-icon") or p.label("ytp-mute-button"), re.I))
        if silent is (action == "mute"):
            return _result(action, True, "it was so already", "", already=True)
        return _result(action, _changed(p, "ytp-volume-icon") or _changed(p, "ytp-mute-button"), "the player's button changed", "the player's button did not change")
    if action in ("fullscreen", "exit_fullscreen"):
        want = action == "fullscreen"
        if p.full_screen() is want:
            return _result(action, True, "it was so already", "", already=True)
        ok = p.button("ytp-fullscreen-button") and wait(lambda: p.full_screen() is want, 3)
        return _result(action, ok, "the window has that size now", "the window did not change")
    if action in ("captions", "captions_off"):
        # the button says "unavailable" and cannot be pressed when a video has none
        if not p.label("ytp-subtitles-button") or not p.pressable("ytp-subtitles-button"):
            raise ActionError("this video has no captions", "youtube_no_captions")
        want = action == "captions"
        if p.is_on("ytp-subtitles-button") is want:
            return _result(action, True, "it was so already", "", already=True)
        ok = p.button("ytp-subtitles-button") and wait(lambda: p.is_on("ytp-subtitles-button") is not (not want), 2)
        return _result(action, ok, "pressed", "the player did not react")
    if action == "theater":
        was = p.width()
        ok = p.button("ytp-size-button") and wait(lambda: abs(p.width() - was) > 20, 2)
        return _result(action, ok, "the player has another width", "the player kept its width")
    if action == "skip_ad":
        # only the button that YouTube itself offers, when it offers it
        cls = _skip_button(p)
        if not cls:
            raise ActionError("YouTube offers no Skip button now", "youtube_no_skip")
        ok = p.button(cls) and wait(lambda: not p.pressable(cls), 2)
        return _result(action, ok, "the Skip button is gone", "the Skip button is still there")
    if action in ("faster", "slower"):
        p.speed_key(action == "faster", max(1, min(8, amount or 1)))
        return _result(action, False, "", "the key was sent; the page does not show the speed", sent=True)
    raise ActionError(f"unknown player action '{action}'", "bad_args")


def _skip_button(p: Page) -> str:
    return next((c for c in _AD if p.pressable(c)), "")


def _step(p: Page, action: str, shorts: bool) -> dict:
    was, title = p.address(), ""
    if shorts:
        p.key("down" if action == "next" else "up")
    elif not p.button("ytp-next-button" if action == "next" else "ytp-prev-button"):  # the second is there in playlists only
        if action == "next":  # what YouTube plays next by itself: its first suggestion beside the video
            v = next((v for v in p.videos() if v.kind == "video" and v.id != video_id(was)), None)
            if not video_id(was) or v is None:
                raise ActionError("no video is open on YouTube", "youtube_no_player")
            return {"action": action, **watch(p, v)}
        if not p.back():
            raise ActionError("there is no earlier video", "youtube_no_previous")
    ok = wait(lambda: p.address() != was, 4)
    if ok and not shorts:
        old = p.title()
        wait(lambda: p.title() != old, 1.5)
        title = p.title()
    return _result(action, ok, "another video is open", "the page stayed where it was", title=title)


# -- pages ----------------------------------------------------------------------------------------------------------------------------------
def go(p: Page, place: str) -> dict:
    """Back, or one of YouTube's own sections."""
    _leaving(p)
    if place == "back":
        ok = p.back()
        return {"place": place, "verified": ok, "verification": "the page before is open" if ok else "there is no page before this one"}
    path = PLACES[place]
    want = f"{pages.HOME}{path}"
    ok = p.address().rstrip("/") == want.rstrip("/") or p.go(want, lambda a: a.startswith(want) if path else a.split("?")[0] == pages.HOME)
    return {"place": place, "verified": ok, "verification": "the page is open" if ok else "the page did not open"}


def _channel_name(name: str) -> str:
    return re.split(r"\s+(?:Verified\s+)?@", re.sub(r"^Go to channel\s+", "", name))[0].strip()


def channel(p: Page, name: str = "") -> dict:
    """The channel of the video that is open, or one by its name: searched for, and opened only when a channel is called that."""
    if not name:
        if not video_id(p.address()) or not wait(p.channel, 2):
            raise ActionError("no video is open on YouTube", "youtube_no_player")
        name = p.channel()
        hit = next((c for c in p.channels() if _channel_name(c[0]) == name), None)
    else:
        search(p, f"{name} channel" if "channel" not in name.lower() else name)
        key = re.sub(r"\W+", "", name.lower())
        all_ = [(re.sub(r"\W+", "", _channel_name(c[0]).lower()), c) for c in p.channels()]
        hit = next((c for k, c in all_ if k == key), None) or next((c for k, c in all_ if k and (k.startswith(key) or key.startswith(k) and len(k) > 3)), None)
        if hit is None:
            raise ActionError(f"no channel called '{name}'", "youtube_no_channel")
    was = p.address()
    _leaving(p)
    hit[1]()
    ok = wait(lambda: p.address() != was, 6)
    return {"channel": _channel_name(hit[0]), "verified": ok, "verification": "the channel's page is open" if ok else "the page did not change"}

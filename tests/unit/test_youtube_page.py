"""YouTube in the browser: the sentences, what is done on the page, the answers, and who may use it.

No browser is touched: the page is a stand-in with the same methods as backend.youtube.page.Page (that class itself was
tried on the real YouTube page by hand; see docs/actions.md)."""
import contextlib

import pytest

from backend.actions import desktop, phrases, system
from backend.actions.catalog import register_device_actions
from backend.actions.media import LocalPlayer, MediaActions, MusicLibrary
from backend.actions.router import RouteContext, route_rules
from backend.actions.system import ActionError
from backend.memory.store import Store
from backend.security.context import current_device
from backend.tools.registry import ToolRegistry
from backend.youtube import actions, page, register_youtube_actions
from backend.youtube.intents import seconds_in
from backend.youtube.page import Video, clean_title, searched, video_id
from backend.youtube.phrases import PLACES, short_title

_real_where = page.where  # before the conftest guard replaces it


def vid(n: int) -> str:
    return f"sample{n:05d}"


def videos(*titles: str, start: int = 1, kind: str = "video") -> list[Video]:
    return [Video(t, vid(i), kind, length="5 minutes") for i, t in enumerate(titles, start)]


class FakePage:
    """A YouTube that answers like the real one: search changes the list, a click opens the video and starts it."""

    def __init__(self):
        self.at, self.head, self.shown, self.found = "https://www.youtube.com/", "", videos("Home one", "Home two", start=50), {}
        self.before: list[str] = []
        self.plays, self.now_at, self.length, self.ad, self.full, self.wide = False, 0.0, 600.0, False, False, 800
        self.labels = {"ytp-play-button": "Pause (k)", "ytp-volume-icon": "Mute", "ytp-subtitles-button": "Subtitles/closed captions unavailable",
                       "ytp-size-button": "Theater mode (t)", "ytp-fullscreen-button": "Full screen (f)"}
        self.on, self.pressed, self.keys = {}, [], []
        self.starts = True

    def _open(self, v):
        self.before.append(self.at)
        self.at = f"https://www.youtube.com/{'shorts/' if v.kind == 'short' else 'watch?v='}{v.id}"
        self.head, self.plays, self.now_at = v.title, self.starts, 0.0

    def _with_clicks(self, found):
        for v in found:
            v.open = lambda v=v: self._open(v)
        return found

    def address(self):
        return self.at

    def title(self):
        return self.head

    def search(self, query):
        self.before.append(self.at)
        self.at, self.head = system.youtube_url(query), query
        self.shown = self.found.get(query, [])
        return True

    def videos(self):
        return self._with_clicks(self.shown)

    def settled(self, before=(), query="", seconds=6):
        return self.videos()

    def channel(self):
        return "Sample Channel" if video_id(self.at) else ""

    def channels(self):
        def to(path):
            return lambda: setattr(self, "at", f"https://www.youtube.com/@{path}")
        return [("T-Series Verified @tseries•317M subscribers", to("tseries")), ("Sample Channel", to("sample"))]

    def go(self, url, there):
        self.before.append(self.at)
        self.at = url
        if video_id(url):
            self.plays = self.starts
        return there(url)

    def back(self):
        if not self.before:
            return False
        self.at = self.before.pop()
        return True

    def scroll(self):
        return True

    def label(self, cls):
        if not video_id(self.at):
            return ""
        return ("Pause (k)" if self.plays else "Play (k)") if cls == "ytp-play-button" else self.labels.get(cls, "")

    def pressable(self, cls):
        return cls in self.labels and "unavailable" not in self.labels[cls]

    def button(self, cls):
        if cls not in self.labels:
            return False
        self.pressed.append(cls)
        if cls == "ytp-play-button":
            self.plays = not self.plays
        elif cls == "ytp-volume-icon":
            self.labels[cls] = "Unmute" if self.labels[cls] == "Mute" else "Mute"
        elif cls == "ytp-subtitles-button":
            self.on[cls] = not self.on.get(cls)
        elif cls == "ytp-size-button":
            self.wide = 1200 if self.wide == 800 else 800
        elif cls == "ytp-fullscreen-button":
            self.full = not self.full
        elif cls == "ytp-skip-ad-button":
            self.ad = False
            del self.labels[cls]
        elif cls == "ytp-next-button":
            self._open(Video("Next in the playlist", vid(90)))
        return True

    def is_on(self, cls):
        return self.on.get(cls, False)

    def playing(self):
        return self.plays

    def time(self):
        return self.now_at, self.length

    settled_time = time

    def advert(self):
        return self.ad

    def width(self):
        return self.wide

    def full_screen(self):
        return self.full

    def key(self, name, times=1, on_page=True):
        self.keys.append((name, times))
        if name.isdigit():
            self.now_at = self.length * int(name) / 10
        self.now_at += {"l": 10, "j": -10, "right": 5, "left": -5}.get(name, 0) * times
        if name in ("up", "down"):
            self._open(Video("Another short", vid(70 + len(self.keys)), "short"))

    def window_key(self, key):
        self.keys.append((key, 1))
        self.full = not self.full

    def speed_key(self, faster, times=1):
        self.keys.append(("faster" if faster else "slower", times))


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    """What the stand-in does is done at once: nothing is waited for."""
    monkeypatch.setattr(actions, "wait", lambda pred, seconds, step=0.1: bool(pred()))
    monkeypatch.setattr(actions.time, "sleep", lambda s: None)
    monkeypatch.setattr(actions, "_left", (-100.0, []))


@pytest.fixture
def p():
    return FakePage()


@pytest.fixture
def reg(tmp_path):
    r = ToolRegistry(Store(tmp_path / "t.db"))
    register_device_actions(r, MediaActions(MusicLibrary(lambda: []), LocalPlayer()))
    register_youtube_actions(r)
    return r


@pytest.fixture
def browser(monkeypatch, p):
    """The registry's actions get the stand-in, as if YouTube were the page in front."""
    asked = []

    @contextlib.contextmanager
    def opened(start=""):
        asked.append(start)
        yield p

    monkeypatch.setattr(page, "open_page", opened)
    monkeypatch.setattr(page, "where", lambda: "front")
    p.asked = asked
    return p


# -- sentences ---------------------------------------------------------------------------------------------------------------------
def said(text, where="", **ctx):
    it = route_rules(text, RouteContext(youtube=where, **ctx))
    return (it.tool, it.args) if it and it.kind == "tool" else (it.kind, it.args) if it else None


@pytest.mark.parametrize("text,query", [
    ("search youtube for python tutorial", "python tutorial"), ("Search for Believer on YouTube.", "Believer"), ("youtube search arijit singh", "arijit singh"),
    ("open youtube and search for how to cook biryani", "how to cook biryani"), ("find on youtube how to tie a tie", "how to tie a tie"),
    ("type lofi beats in the youtube search box", "lofi beats"), ("type lofi beats in the search box of youtube", "lofi beats"),
    ("show me how to make tea on youtube", "how to make tea"), ("show me cricket videos on youtube", "cricket videos"),
    ("hey kocherla can you search naatu naatu in youtube please", "naatu naatu"), ("search youtube for tom and jerry", "tom and jerry")])
def test_search_sentences(text, query):
    assert said(text) == ("youtube_open", {"query": query})


@pytest.mark.parametrize("text,query", [
    ("play tom and jerry on youtube", "tom and jerry"), ("open youtube and play shape of you", "shape of you"), ("play a funny cat video", "funny cat video"),
    ("watch the avengers trailer video", "avengers trailer video"), ("play telugu video songs", "telugu video songs"), ("on youtube play believer", "believer"),
    ("search for believer on youtube and play it", "believer"), ("search youtube for believer and play the first video", "believer"),
    ("play youtube", "trending songs"), ("play a random video", "trending videos"), ("youtube lo arijit songs pettu", "arijit songs")])
def test_play_sentences(text, query):
    assert said(text) == ("youtube_play", {"query": query})


@pytest.mark.parametrize("text,tool,args", [
    # the word YouTube is in it
    ("open youtube history", "youtube_go", {"place": "history"}), ("open my subscriptions on youtube", "youtube_go", {"place": "subscriptions"}),
    ("play youtube shorts", "youtube_go", {"place": "shorts"}), ("go to youtube home", "youtube_go", {"place": "home"}), ("go back on youtube", "youtube_go", {"place": "back"}),
    ("open youtube and go to history", "youtube_go", {"place": "history"}), ("open my youtube channel", "youtube_go", {"place": "library"}),
    ("open the T-Series channel on youtube", "youtube_channel", {"name": "T-Series"}), ("open the T-Series youtube channel", "youtube_channel", {"name": "T-Series"}),
    ("play the first video on youtube", "youtube_pick", {"number": 1, "kind": "video"}), ("open youtube and play the first video", "youtube_pick", {"number": 1, "kind": "video"}),
    ("pause youtube", "youtube_control", {"action": "pause"}), ("skip 30 seconds on youtube", "youtube_control", {"action": "forward", "amount": 30}),
    ("turn on subtitles on youtube", "youtube_control", {"action": "captions"}), ("what's playing on youtube", "youtube_now", {}), ("close youtube", "youtube_close", {}),
    ("youtube band karo", "youtube_close", {}), ("open youtube", "youtube_open", {"query": ""}),
    # it is not open: the media key, for whatever plays
    ("pause the video", "media_control", {"action": "pause"}), ("next video", "media_control", {"action": "next"})])
def test_sentences_while_youtube_is_not_open(text, tool, args):
    assert said(text) == (tool, args)


@pytest.mark.parametrize("text,tool,args", [
    ("pause the video", "youtube_control", {"action": "pause"}), ("resume the video", "youtube_control", {"action": "play"}), ("next video", "youtube_control", {"action": "next"}),
    ("skip the ad", "youtube_control", {"action": "skip_ad"}), ("make the video full screen", "youtube_control", {"action": "fullscreen"}),
    ("play the second video", "youtube_pick", {"number": 2, "kind": "video"}), ("play the first one", "youtube_pick", {"number": 1, "kind": ""}),
    ("play the video about rice", "youtube_pick", {"words": "rice"}), ("what videos are there", "youtube_titles", {}), ("what video is this", "youtube_now", {}),
    ("open this channel", "youtube_channel", {"name": ""}), ("play the video from the beginning", "youtube_control", {"action": "restart"}),
    # without a word that means YouTube: as before
    ("pause", "media_control", {"action": "pause"}), ("full screen", "press_keys", {"key": "fullscreen"}), ("search for best phones", "web_search", {"query": "best phones"})])
def test_sentences_while_it_is_open_behind_another_window(text, tool, args):
    assert said(text, "open") == (tool, args)


@pytest.mark.parametrize("text,tool,args", [
    ("pause", "youtube_control", {"action": "pause"}), ("play", "youtube_control", {"action": "play"}), ("next", "youtube_control", {"action": "next"}),
    ("skip", "youtube_control", {"action": "skip"}), ("skip 30 seconds", "youtube_control", {"action": "forward", "amount": 30}),
    ("go back 10 seconds", "youtube_control", {"action": "back", "amount": 10}), ("go back 10", "youtube_control", {"action": "back", "amount": 10}),
    ("rewind 1 minute 30 seconds", "youtube_control", {"action": "back", "amount": 90}), ("fast forward", "youtube_control", {"action": "forward", "amount": 10}),
    ("jump to 5:20", "youtube_control", {"action": "jump", "amount": 320}), ("go to 2 minutes 30 seconds", "youtube_control", {"action": "jump", "amount": 150}),
    ("full screen", "youtube_control", {"action": "fullscreen"}), ("exit full screen", "youtube_control", {"action": "exit_fullscreen"}),
    ("turn off captions", "youtube_control", {"action": "captions_off"}), ("faster", "youtube_control", {"action": "faster"}), ("show more", "youtube_control", {"action": "more"}),
    ("play something else", "youtube_control", {"action": "next"}), ("play the second one", "youtube_pick", {"number": 2, "kind": ""}), ("number 3", "youtube_pick", {"number": 3, "kind": ""}),
    ("click the last one", "youtube_pick", {"number": -1, "kind": ""}), ("play the one about cooking", "youtube_pick", {"words": "cooking"}), ("click on wing it", "youtube_pick", {"words": "wing it"}),
    ("go back", "youtube_go", {"place": "back"}), ("go home", "youtube_go", {"place": "home"}), ("show my subscriptions", "youtube_go", {"place": "subscriptions"}),
    ("open T-Series channel", "youtube_channel", {"name": "T-Series"}), ("search for best phones", "youtube_open", {"query": "best phones"}),
    ("play believer", "youtube_play", {"query": "believer"}), ("play tom and jerry", "youtube_play", {"query": "tom and jerry"}), ("what am I watching", "youtube_now", {})])
def test_short_sentences_while_it_is_in_front(text, tool, args):
    assert said(text, "front") == (tool, args)


@pytest.mark.parametrize("text,expected", [
    ("play my liked songs", "media_play"), ("play some music", "media_play"), ("play believer on spotify", "spotify_open"), ("search google for shoes", "web_search"), ("volume up", "volume_change"),
    ("mute", "volume_mute"), ("stop", "stop"), ("yes", "confirm"), ("no", "deny"), ("set a timer for 5 minutes", "set_timer"), ("open notepad", "open_app"), ("find my phone", "phone_find"),
    ("look up the word serendipity", "web_search"), ("scroll down", "press_keys"), ("play a quiz", "quiz"), ("take a screenshot", "screenshot"), ("what's on my screen", "screen_read"),
    ("i spent 200 on food", "expense_add"), ("close this tab", "press_keys"), ("play believer on youtube on my phone", "phone_media"), ("type search for cats", "type_text")])
def test_other_commands_stay_what_they_are(text, expected):
    assert said(text, "front")[0] == expected


@pytest.mark.parametrize("text", ["what is youtube", "how do I download youtube videos", "I watched a youtube video yesterday", "what is the capital of France", "good morning", "is youtube working"])
def test_questions_are_not_commands(text):
    for where in ("", "open", "front"):
        assert (said(text, where) or ("smalltalk",))[0] == "smalltalk"


def test_several_things_in_one_sentence():
    assert said("open youtube, search for lofi and play the third one") == ("multi", {"steps": [
        {"tool": "youtube_open", "args": {"query": "lofi"}}, {"tool": "youtube_pick", "args": {"number": 3, "kind": ""}}]})
    assert said("open youtube and play arijit songs and set volume to 40") == ("multi", {"steps": [
        {"tool": "youtube_play", "args": {"query": "arijit songs"}}, {"tool": "volume_set", "args": {"level": 40}}]})


def test_kocherlas_own_music_comes_first_while_it_plays():
    assert said("pause", "front", player_active=True)[0] == "media_control"
    assert said("pause the video", "front", player_active=True) == ("youtube_control", {"action": "pause"})


def test_times():
    assert [seconds_in(t) for t in ("30 seconds", "a minute", "1 minute 30 seconds", "2:05", "1:02:03", "half an hour", "two minutes", "now")] == [30, 60, 90, 125, 3723, 1800, 120, 0]


# -- the page's addresses and titles -----------------------------------------------------------------------------------------
def test_only_youtubes_own_addresses_count():
    assert video_id("https://www.youtube.com/watch?v=JGwWNGJdvx8&list=x") == "JGwWNGJdvx8" == video_id("https://www.youtube.com/shorts/JGwWNGJdvx8")
    for bad in ("https://evil.example/watch?v=JGwWNGJdvx8", "https://www.youtube.com/watch?v=short", "https://www.youtube.com/feed/history", ""):
        assert video_id(bad) == ""
    assert searched("https://www.youtube.com/results?search_query=best+rice") == "best rice" and searched("https://www.youtube.com/") is None
    assert clean_title("(2) Some song - YouTube - Google Chrome") == "Some song" and clean_title("YouTube - Google Chrome") == ""


@pytest.mark.parametrize("titles,expected", [
    ([("Song - YouTube - Google Chrome", "chrome.exe"), ("notes", "notepad.exe")], "front"), ([("notes", "notepad.exe"), ("Song - YouTube - Google Chrome", "chrome.exe")], "open"),
    ([("youtube - Google Search - Google Chrome", "chrome.exe")], ""), ([("My playlist - YouTube Music", "chrome.exe")], ""), ([("How YouTube works.docx - Word", "winword.exe")], ""),
    ([("Song - YouTube — Mozilla Firefox", "firefox.exe")], ""), ([], "")])
def test_which_window_shows_youtube(monkeypatch, titles, expected):
    wins = [{"hwnd": i, "title": t, "process": exe, "pid": i, "minimized": False, "self": False} for i, (t, exe) in enumerate(titles)]
    monkeypatch.setattr(system, "_top_windows", lambda: [(w["hwnd"], w["pid"], w["title"], w["process"]) for w in wins])
    monkeypatch.setattr(desktop, "windows", lambda: [{"hwnd": 99, "title": "Kocherla AI", "process": "kocherla-desktop.exe", "pid": 99, "minimized": False, "self": True}, *wins])
    monkeypatch.setattr(page, "IS_WINDOWS", True)
    assert _real_where() == expected


class _Bar:
    """An address bar that completes what is written, as Chrome does; Delete removes what it added."""

    def __init__(self, adds):
        self.CurrentValue, self.adds, self.sent = "", adds, []

    def SetFocus(self):
        pass

    CurrentAcceleratorKey = "Ctrl+L"

    def SetValue(self, text):
        self.CurrentValue = text + self.adds


@pytest.mark.parametrize("adds,stubborn,keys", [("", False, ["enter"]), ("shorts/", False, ["delete", "enter"]), ("shorts/", True, ["delete"])])
def test_enter_is_pressed_only_on_the_address_that_was_meant(monkeypatch, adds, stubborn, keys):
    bar, sent = _Bar(adds), []

    class P(page.Page):
        def __init__(self):
            self.root, self.auto = type("R", (), {"FindFirst": lambda s, a, b: bar})(), type("A", (), {"CreateAndCondition": lambda s, a, b: None, "CreatePropertyCondition": lambda s, a, b: None})()

        def _focus(self):
            return bar

        def address(self):
            return bar.CurrentValue

        def key(self, name, times=1, on_page=True):
            sent.append(name)
            if name == "delete" and not stubborn:
                bar.CurrentValue = page.HOME

    monkeypatch.setattr(page, "_pattern", lambda el, number, interface: el)
    monkeypatch.setattr(page, "wait", lambda pred, seconds, step=0.1: bool(pred()))
    assert P().go(page.HOME, lambda a: a == page.HOME) is not stubborn and sent == keys
    with pytest.raises(ActionError):
        P().go("https://evil.example/", lambda a: True)


def test_the_emergency_stop_ends_a_wait():
    desktop.HALT.set()
    try:
        with pytest.raises(ActionError) as e:
            page.wait(lambda: False, 5)
        assert e.value.code == "automation_stopped"
    finally:
        desktop.HALT.clear()


# -- finding and playing -----------------------------------------------------------------------------------------------------------------
def test_play_opens_the_video_that_was_named(p):
    p.found["tears of steel"] = videos("Best trailers of the year", "Tears of Steel - Open Movie", "Steel tears")
    r = actions.play(p, "tears of steel")
    assert r["title"] == "Tears of Steel - Open Movie" and r["verified"] and r["playing"] and video_id(p.at) == vid(2)


def test_play_takes_youtubes_first_when_no_title_has_all_the_words(p):
    p.found["arijit singh songs"] = videos("Arijit Singh Jukebox", "Top hits")
    assert actions.play(p, "arijit singh songs")["title"] == "Arijit Singh Jukebox"
    p.found["నాటు నాటు పాట"] = [*videos("Short one", kind="short"), *videos("Naatu Naatu Full Video", start=7)]
    assert actions.play(p, "నాటు నాటు పాట")["title"] == "Naatu Naatu Full Video"  # a video before a Short
    with pytest.raises(ActionError) as e:
        actions.play(p, "nothing at all")
    assert e.value.code == "youtube_not_found"


def test_a_video_that_does_not_begin_by_itself_is_started(p):
    p.found["rice"], p.starts = videos("Rice"), False
    r = actions.play(p, "rice")
    assert r["playing"] and p.pressed == ["ytp-play-button"]


def test_a_click_that_goes_elsewhere_is_corrected_with_the_videos_address(p):
    v = Video("Rice", vid(3), open=lambda: setattr(p, "at", f"https://www.youtube.com/watch?v={vid(44)}"))
    assert actions.watch(p, v)["opened"] and video_id(p.at) == vid(3)


def test_play_says_only_what_the_page_shows(p):
    p.found["rice"], p.starts = videos("Rice"), False
    p.button = lambda cls: True  # the button does nothing
    r = actions.play(p, "rice")
    assert r["opened"] and not r["playing"] and not r["verified"]


def test_picking_from_the_page(p):
    p.shown = [*videos("One", "Two", "Three about rice"), *videos("Tiny", start=8, kind="short")]
    assert actions.pick(p, 2)["title"] == "Two" and actions.pick(p, words="rice")["title"] == "Three about rice"
    assert actions.pick(p, 1, kind="short")["title"] == "Tiny" and actions.pick(p, -1)["title"] == "Tiny"
    p.shown[0].visible = False  # scrolled past it: counted from the first one that can be seen
    assert actions.pick(p, 1)["title"] == "Two"
    for kw in ({"number": 9}, {"words": "submarine"}):
        with pytest.raises(ActionError) as e:
            actions.pick(p, **kw)
        assert e.value.code == "youtube_not_on_page"


def test_just_after_going_to_a_page_the_old_list_does_not_count(p, monkeypatch):
    asked = []
    monkeypatch.setattr(p, "settled", lambda before=(), query="", seconds=6: asked.append(list(before)) or p.videos())
    actions.go(p, "history")
    actions.pick(p, 1)
    assert asked == [[vid(50), vid(51)]]


# -- the player --------------------------------------------------------------------------------------------------------------------------------
@pytest.fixture
def watching(p):
    p.found["rice"] = videos("Rice", "Dal")
    actions.play(p, "rice")
    p.pressed.clear()
    return p


def test_play_and_pause_are_read_from_the_page(watching):
    assert actions.control(watching, "pause")["verified"] and not watching.plays
    assert actions.control(watching, "pause")["already"] and watching.pressed == ["ytp-play-button"]  # pressed once
    assert actions.control(watching, "play")["verified"] and watching.plays


def test_moving_inside_the_video(watching):
    assert actions.control(watching, "forward", 45)["at"] == 45 and watching.keys == [("l", 4), ("right", 1)]
    assert actions.control(watching, "back", 20)["at"] == 25
    assert abs(actions.control(watching, "jump", 150)["at"] - 150) <= 3
    assert actions.control(watching, "restart")["at"] == 0 and actions.control(watching, "forward")["at"] == 10
    with pytest.raises(ActionError) as e:
        actions.control(watching, "jump", 3600)
    assert e.value.code == "youtube_too_far"


def test_an_advert_is_not_moved_and_skipped_only_with_youtubes_button(watching):
    watching.ad = True
    for action, code in (("forward", "youtube_advert"), ("jump", "youtube_advert"), ("skip", "youtube_no_skip"), ("skip_ad", "youtube_no_skip")):
        with pytest.raises(ActionError) as e:
            actions.control(watching, action, 30)
        assert e.value.code == code
    assert not watching.keys
    watching.labels["ytp-skip-ad-button"] = "Skip"
    assert actions.control(watching, "skip") == {"action": "skip_ad", "verified": True, "verification": "the Skip button is gone"}


def test_next_and_previous(watching):
    assert actions.control(watching, "skip")["title"] == "Dal"  # no advert: the next video, beside this one
    assert actions.control(watching, "previous")["verified"] and video_id(watching.at) == vid(1)
    watching.labels["ytp-next-button"] = "Next"  # in a playlist YouTube has its own button
    r = actions.control(watching, "next")
    assert r["verified"] and "ytp-next-button" in watching.pressed and video_id(watching.at) == vid(90)


def test_the_players_other_buttons(watching):
    with pytest.raises(ActionError) as e:
        actions.control(watching, "captions")
    assert e.value.code == "youtube_no_captions"
    watching.labels["ytp-subtitles-button"] = "Subtitles/closed captions (c)"
    for action, state in (("captions", lambda: watching.on["ytp-subtitles-button"]), ("captions_off", lambda: not watching.on["ytp-subtitles-button"]),
                          ("mute", lambda: watching.labels["ytp-volume-icon"] == "Unmute"), ("unmute", lambda: watching.labels["ytp-volume-icon"] == "Mute"),
                          ("theater", lambda: watching.wide == 1200), ("fullscreen", lambda: watching.full), ("exit_fullscreen", lambda: not watching.full)):
        assert actions.control(watching, action)["verified"] and state(), action
    r = actions.control(watching, "faster", 2)
    assert r["sent"] and not r["verified"] and watching.keys[-1] == ("faster", 2)


def test_shorts_go_on_with_the_arrow_keys(p):
    p.at = f"https://www.youtube.com/shorts/{vid(1)}"
    assert actions.control(p, "next")["verified"] and p.keys == [("down", 1)]


def test_without_a_video(p):
    for action in ("pause", "forward", "captions", "mute", "theater"):
        with pytest.raises(ActionError) as e:
            actions.control(p, action)
        assert e.value.code == "youtube_no_player"
    assert actions.control(p, "fullscreen")["verified"] and p.keys == [("fullscreen", 1)]  # the browser's own
    assert actions.control(p, "more")["verified"]
    with pytest.raises(ActionError):
        actions.now(p)


def test_sections_channels_and_titles(p):
    for place, path in actions.PLACES.items():
        assert actions.go(p, place)["verified"] and p.at == page.HOME + path
    assert actions.go(p, "back")["verified"]
    assert actions.channel(p, "T Series")["channel"] == "T-Series" and p.at.endswith("@tseries")
    with pytest.raises(ActionError) as e:
        actions.channel(p, "Nobody at all")
    assert e.value.code == "youtube_no_channel"
    p.shown = videos(*(f"Video {i}" for i in range(9)))
    r = actions.titles(p)
    assert len(r["videos"]) == 5 and r["count"] == 9
    actions.pick(p, 1)
    assert actions.now(p) == {"title": "Video 0", "channel": "Sample Channel"} and actions.channel(p)["channel"] == "Sample Channel"


# -- as KOCHERLA's actions ------------------------------------------------------------------------------------------------------------------
def test_play_and_search_use_the_page(reg, browser):
    browser.found["rice"] = videos("Rice for beginners")
    r = reg.request("youtube_play", {"query": "rice"})
    assert r["status"] == "ok" and phrases.phrase("youtube_play", r, "en") == "Playing “Rice for beginners” on YouTube."
    r = reg.request("youtube_open", {"query": "rice"})
    assert r["status"] == "ok" and r["result"]["mode"] == "page" and browser.asked == [page.HOME, page.HOME]
    assert phrases.phrase("youtube_open", r, "en") == "I searched YouTube for rice. The first one is “Rice for beginners”."


def test_a_browser_that_shows_no_page_opens_the_address_as_before(reg, monkeypatch):
    opened = []
    monkeypatch.setattr(system, "open_url", lambda url: opened.append(url) or {"url": url, "verified": True, "verification": "x"})
    assert reg.request("youtube_open", {"query": "rice"})["status"] == "ok" and reg.request("youtube_play", {"query": "rice"})["status"] == "ok"
    assert opened == ["https://www.youtube.com/results?search_query=rice"] * 2
    r = reg.request("youtube_pick", {"number": 1})
    assert r["status"] == "error" and r["code"] == "youtube_unreadable" and "Chrome" in phrases.phrase("youtube_pick", r, "en")


def test_the_log_does_not_keep_what_is_watched(reg, browser):
    browser.shown = videos("A private title")
    assert reg.request("youtube_titles", {})["result"]["videos"][0]["title"] == "A private title"
    reg.request("youtube_pick", {"number": 1})
    assert reg.request("youtube_now", {})["result"]["title"] == "A private title"
    log = [str(e) for e in reg.store.audit_entries() if e["tool"] in ("youtube_titles", "youtube_now")]
    assert len(log) == 2 and not any("private" in e for e in log)


def test_a_tablet_may_control_but_not_read_the_page(reg, browser):
    browser.shown = videos("A private title")
    mark = current_device.set({"id": "d1", "name": "Sample tablet", "permissions": {"actions": True, "voice": True}})
    try:
        for tool in ("youtube_titles", "youtube_now"):
            r = reg.request(tool, {})
            assert r["status"] == "error" and r["code"] == "page_only_here"
        assert reg.request("youtube_control", {"action": "more"})["status"] == "ok"
    finally:
        current_device.reset(mark)


def test_the_switch_and_wrong_words_are_respected(reg, browser):
    for tool, args in (("youtube_control", {"action": "download"}), ("youtube_go", {"place": "https://evil.example"}), ("youtube_pick", {})):
        assert reg.request(tool, args)["status"] == "error"
    reg.store.set_setting("youtube_enabled", False)
    for tool, args in (("youtube_control", {"action": "pause"}), ("youtube_go", {"place": "home"}), ("youtube_play", {"query": "rice"}), ("youtube_open", {"query": "rice"})):
        assert reg.request(tool, args)["code"] == "youtube_off"
    assert not browser.asked


def test_a_page_that_breaks_in_the_middle_is_an_error_and_no_crash(reg, browser, monkeypatch):
    monkeypatch.setattr(browser, "videos", lambda: 1 / 0)
    r = reg.request("youtube_titles", {})
    assert r["status"] == "error" and r["code"] == "youtube_unreadable"


# -- the answers ---------------------------------------------------------------------------------------------------------------------------------
def _ok(**r):
    return {"status": "ok" if r.get("verified", True) else "unverified", "result": r}


def test_every_answer_exists_in_three_languages():
    results = [("youtube_control", _ok(action=a, verified=True, at=90, amount=30)) for a in actions.CONTROLS if a != "skip"]
    results += [("youtube_control", _ok(action="next", verified=True, title="Rice")), ("youtube_control", _ok(action="mute", verified=False)),
                ("youtube_control", _ok(action="faster", verified=False, sent=True)), ("youtube_go", _ok(place="back", verified=True)), ("youtube_go", _ok(place="back", verified=False)),
                ("youtube_channel", _ok(channel="Blender", verified=True)), ("youtube_titles", _ok(videos=[{"title": "Rice", "length": "5 minutes"}], count=1)),
                ("youtube_now", _ok(title="Rice", channel="Blender")), ("youtube_now", _ok(title="Rice", channel="")), ("youtube_pick", _ok(title="Rice", opened=True, verified=False))]
    results += [("youtube_go", _ok(place=x, verified=True)) for x in PLACES]
    for tool, res in results:
        lines = [phrases.phrase(tool, res, lang) for lang in ("en", "te", "hi")]
        assert all(lines) and len(set(lines)) == 3, (tool, res, lines)
    assert set(PLACES) == set(actions.PLACES)


@pytest.mark.parametrize("code", ["youtube_not_open", "youtube_not_on_page", "youtube_page_empty", "youtube_no_player", "youtube_too_far", "youtube_no_captions", "youtube_no_skip",
                                  "youtube_advert", "youtube_no_previous", "youtube_no_channel", "youtube_unreadable"])
def test_every_problem_is_told_in_three_languages(code):
    lines = [phrases.phrase("youtube_control", {"status": "error", "code": code, "error": "internal words"}, lang) for lang in ("en", "te", "hi")]
    assert all(lines) and len(set(lines)) == 3 and not any("internal words" in x for x in lines)


def test_answers_say_the_time_and_short_titles():
    assert phrases.phrase("youtube_control", _ok(action="jump", at=150, verified=True), "en") == "Now at 2 minutes 30 seconds."
    assert short_title("Best Rice 🍚 Recipe #rice #food | Easy") == "Best Rice Recipe | Easy"
    assert len(short_title("word " * 40)) <= 70 and short_title("నాటు నాటు 🎵 పాట") == "నాటు నాటు పాట"


def test_a_tablet_learns_only_that_it_is_open(monkeypatch):
    from types import SimpleNamespace

    from backend.voice.session import VoiceSession

    monkeypatch.setattr(page, "where", lambda: "front")
    for device, allowed, expected in ((None, True, "front"), ({"id": "d1"}, True, "open"), (None, False, "")):
        me = SimpleNamespace(s=SimpleNamespace(tools=SimpleNamespace(youtube_enabled=allowed)), device=device)
        assert VoiceSession._youtube(me) == expected

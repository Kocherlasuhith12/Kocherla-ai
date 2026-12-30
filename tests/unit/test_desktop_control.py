"""Desktop control: window, system, power, typing and key commands.

Routing, permissions, safety rules and replies only. The device functions are replaced by fakes
(tests/unit/conftest.py forbids the real ones); real effects are checked by hand on the device.
"""
import contextlib
import json
import zlib

import pytest

from backend.actions import desktop, phrases
from backend.actions.catalog import register_device_actions
from backend.actions.media import LocalPlayer, MediaActions, MusicLibrary
from backend.actions.router import RouteContext, route_rules
from backend.actions.system import ActionError
from backend.memory.store import Store
from backend.tools.registry import ToolRegistry

ctx = RouteContext()
REAL_CLOSE_YOUTUBE = desktop.close_youtube
REAL_TYPE_TEXT = desktop.type_text  # conftest replaces it with a guard for every test; these call it with fakes


def routed(text):
    it = route_rules(text, ctx)
    if it is None:
        return None
    return (it.tool if it.kind == "tool" else it.kind), it.args


@pytest.fixture
def reg(tmp_path):
    r = ToolRegistry(Store(tmp_path / "t.db"))
    register_device_actions(r, MediaActions(MusicLibrary(lambda: []), LocalPlayer()))
    return r


# -- routing --------------------------------------------------------------------------------------
@pytest.mark.parametrize("text,tool,args", [
    ("switch to chrome", "window_focus", {"app": "chrome"}),
    ("go to vs code", "window_focus", {"app": "vscode"}),
    ("chrome ki switch avvu", "window_focus", {"app": "chrome"}),
    ("क्रोम पर जाओ", "window_focus", {"app": "chrome"}),
    ("switch to word", "window_focus", {"app": "word"}),
    ("minimize chrome", "window_action", {"action": "minimize", "app": "chrome"}),
    ("minimise this window", "window_action", {"action": "minimize"}),
    ("notepad ni minimize cheyyi", "window_action", {"action": "minimize", "app": "notepad"}),
    ("नोटपैड को मिनिमाइज़ करो", "window_action", {"action": "minimize", "app": "notepad"}),
    ("maximize notepad", "window_action", {"action": "maximize", "app": "notepad"}),
    ("make it full screen", "window_action", {"action": "maximize"}),
    ("restore chrome", "window_action", {"action": "restore", "app": "chrome"}),
    ("snap chrome to the left", "window_action", {"action": "left", "app": "chrome"}),
    ("move notepad to the right side", "window_action", {"action": "right", "app": "notepad"}),
    ("put this on the left", "window_action", {"action": "left"}),
    ("chrome ni left ki pettu", "window_action", {"action": "left", "app": "chrome"}),
    ("क्रोम को दाएँ करो", "window_action", {"action": "right", "app": "chrome"}),
    ("show desktop", "show_desktop", {"show": True}),
    ("minimize all windows", "show_desktop", {"show": True}),
    ("డెస్క్‌టాప్ చూపించు", "show_desktop", {"show": True}),
    ("डेस्कटॉप दिखाओ", "show_desktop", {"show": True}),
    ("bring back my windows", "show_desktop", {"show": False}),
    ("what windows are open", "window_list", {}),
    ("lock the pc", "lock_pc", {}),
    ("pc lock cheyyi", "lock_pc", {}),
    ("కంప్యూటర్ లాక్ చేయి", "lock_pc", {}),
    ("कंप्यूटर लॉक करो", "lock_pc", {}),
    ("take a screenshot", "screenshot", {}),
    ("screenshot teesuko", "screenshot", {}),
    ("స్క్రీన్‌షాట్ తీయి", "screenshot", {}),
    ("स्क्रीनशॉट लो", "screenshot", {}),
    ("shut down the computer", "power", {"action": "shutdown", "minutes": 1}),
    ("shutdown in 10 minutes", "power", {"action": "shutdown", "minutes": 10.0}),
    ("turn off the laptop", "power", {"action": "shutdown", "minutes": 1}),
    ("కంప్యూటర్ ఆఫ్ చేయి", "power", {"action": "shutdown", "minutes": 1}),
    ("कंप्यूटर बंद करो", "power", {"action": "shutdown", "minutes": 1}),
    ("restart the pc", "power", {"action": "restart", "minutes": 1}),
    ("reboot", "power", {"action": "restart", "minutes": 1}),
    ("put the computer to sleep", "power", {"action": "sleep"}),
    ("laptop sleep lo pettu", "power", {"action": "sleep"}),
    ("cancel the shutdown", "power_cancel", {}),
    ("shutdown cancel karo", "power_cancel", {}),
    ("turn on dark mode", "dark_mode", {"on": True}),
    ("dark mode off", "dark_mode", {"on": False}),
    ("switch to light mode", "dark_mode", {"on": False}),
    ("డార్క్ మోడ్ ఆన్ చేయి", "dark_mode", {"on": True}),
    ("डार्क मोड चालू करो", "dark_mode", {"on": True}),
    ("open bluetooth settings", "open_settings", {"page": "bluetooth"}),
    ("wifi settings", "open_settings", {"page": "wifi"}),
    ("turn on wifi", "open_settings", {"page": "wifi"}),
    ("bluetooth on cheyyi", "open_settings", {"page": "bluetooth"}),
    ("battery percentage", "system_info", {}),
    ("battery entha", "system_info", {}),
    ("బ్యాటరీ ఎంత", "system_info", {}),
    ("बैटरी कितनी है", "system_info", {}),
    ("type hello world", "type_text", {"text": "hello world"}),
    ("type hello in notepad", "type_text", {"text": "hello", "app": "notepad"}),
    ("type in notepad: meeting at 5", "type_text", {"text": "meeting at 5", "app": "notepad"}),
    ("notepad lo hello ani type cheyyi", "type_text", {"text": "hello", "app": "notepad"}),
    ("నోట్‌ప్యాడ్‌లో నమస్తే అని టైప్ చేయి", "type_text", {"text": "నమస్తే", "app": "notepad"}),
    ("नोटपैड में नमस्ते टाइप करो", "type_text", {"text": "नमस्ते", "app": "notepad"}),
    ("type remind me at 5", "type_text", {"text": "remind me at 5"}),
    ("press enter", "press_keys", {"key": "enter"}),
    ("press ctrl c", "press_keys", {"key": "copy"}),
    ("press tab 3 times", "press_keys", {"key": "tab", "times": 3}),
    ("press ctrl s in notepad", "press_keys", {"key": "save", "app": "notepad"}),
    ("enter nokku", "press_keys", {"key": "enter"}),
    ("एंटर दबाओ", "press_keys", {"key": "enter"}),
    ("copy that", "press_keys", {"key": "copy"}),
    ("paste", "press_keys", {"key": "paste"}),
    ("undo", "press_keys", {"key": "undo"}),
    ("select all", "press_keys", {"key": "select_all"}),
    ("new tab", "press_keys", {"key": "new_tab"}),
    ("refresh the page", "press_keys", {"key": "refresh"}),
    ("copy cheyyi", "press_keys", {"key": "copy"}),
    ("पेस्ट करो", "press_keys", {"key": "paste"}),
])
def test_desktop_commands(text, tool, args):
    assert routed(text) == (tool, args)


@pytest.mark.parametrize("text", [
    "how do I take a screenshot", "my laptop shut down yesterday", "what is dark mode", "go to sleep",
    "I want to go to sleep", "type of music I like", "lock the door", "what is a keyboard shortcut",
    "copy this file to documents", "the window is open", "switch to english", "restart the song",
    "why does my computer restart", "is my battery healthy?", "explain how windows work",
])
def test_talk_about_desktop_things_is_not_a_command(text):
    r = routed(text)
    assert r is None or r[0] not in {"window_focus", "window_action", "show_desktop", "window_list", "lock_pc",
                                     "screenshot", "power", "power_cancel", "dark_mode", "open_settings",
                                     "type_text", "press_keys", "system_info"}, (text, r)


def test_other_commands_are_unchanged():
    assert routed("close chrome") == ("close_app", {"app": "chrome"})
    assert routed("shut down chrome") == ("close_app", {"app": "chrome"})
    assert routed("open settings") == ("open_app", {"app": "settings"})
    assert routed("save amma number 9876543210")[0] == "contact_save"


def test_multi_step_typing_goes_into_the_app_just_opened():
    assert routed("open notepad and type hello") == ("multi", {"steps": [
        {"tool": "open_app", "args": {"app": "notepad"}},
        {"tool": "type_text", "args": {"text": "hello", "app": "notepad"}}]})
    assert routed("type hello and press enter")[1]["steps"][1] == {"tool": "press_keys", "args": {"key": "enter"}}
    assert routed("type salt and pepper") == ("type_text", {"text": "salt and pepper"})


# -- permissions --------------------------------------------------------------------------------
def test_power_always_asks_first(reg, monkeypatch):
    calls = []
    monkeypatch.setattr(desktop, "power", lambda a, m=1: calls.append((a, m)) or
                        {"action": a, "seconds": 60, "verified": True, "verification": "ok"})
    res = reg.request("power", {"action": "shutdown", "minutes": 1}, "voice")
    assert res["status"] == "needs_confirmation" and not calls
    assert res["risk"] == "destructive"
    assert reg.confirm(res["action_id"])["status"] == "ok"
    assert calls == [("shutdown", 1)]


def test_power_and_typing_can_be_turned_off(reg, monkeypatch):
    monkeypatch.setattr(desktop, "type_text", lambda *a: pytest.fail("typed while off"))
    reg.store.set_setting("typing_enabled", False)
    assert reg.request("type_text", {"text": "hi"}, "voice")["code"] == "typing_off"
    assert reg.request("press_keys", {"key": "enter"}, "voice")["code"] == "typing_off"
    reg.store.set_setting("power_control_enabled", False)
    res = reg.request("power", {"action": "sleep"}, "voice")
    assert reg.confirm(res["action_id"])["code"] == "power_off"


def test_only_listed_keys_can_be_pressed(reg):
    assert reg.request("press_keys", {"key": "win+r"}, "voice")["code"] == "bad_args"
    vks = {vk for combo in desktop.KEYS.values() for vk in combo}
    assert not vks & {0x5B, 0x5C}  # no Windows-key shortcuts
    assert desktop.KEYS["switch_window"] == (desktop.ALT, 0x09)
    assert not any(combo == (desktop.ALT, 0x73) for combo in desktop.KEYS.values())  # no Alt+F4


def _win(**kw):
    return {"hwnd": 1, "pid": 1, "title": "x", "class": "Notepad", "process": "notepad.exe", "self": False,
            "minimized": False, **kw}


@pytest.mark.parametrize("w", [_win(process="cmd.exe", title="Command Prompt"),
                               _win(process="windowsterminal.exe", **{"class": "CASCADIA_HOSTING_WINDOW_CLASS"}),
                               _win(process="powershell.exe"), _win(process="explorer.exe", title="Run",
                                                                    **{"class": "#32770"})])
def test_no_typing_into_terminals_or_the_run_box(monkeypatch, w):
    monkeypatch.setattr(desktop, "find_window", lambda app="": w)
    with pytest.raises(ActionError) as e:
        desktop._target("")
    assert e.value.code == "typing_blocked"


def test_no_typing_into_kocherla_itself(monkeypatch):
    monkeypatch.setattr(desktop, "find_window", lambda app="": _win(self=True))
    with pytest.raises(ActionError) as e:
        desktop._target("")
    assert e.value.code == "typing_self"


def test_typing_never_presses_enter_and_sends_unicode(monkeypatch):
    sent = []
    monkeypatch.setattr(desktop, "IS_WINDOWS", True)
    monkeypatch.setattr(desktop.system, "_com", contextlib.nullcontext)
    monkeypatch.setattr(desktop, "_target", lambda app: _win())
    monkeypatch.setattr(desktop, "_focused_element", lambda: None)
    monkeypatch.setattr(desktop, "_send", lambda ev: sent.extend(ev) or len(ev))
    monkeypatch.setattr(desktop.time, "sleep", lambda s: None)
    res = REAL_TYPE_TEXT("నమస్తే\nhello")
    assert all(e.u.ki.dwFlags & desktop._UNICODE and e.u.ki.wVk == 0 for e in sent)
    units = [e.u.ki.wScan for e in sent if not e.u.ki.dwFlags & desktop._KEYUP]
    assert "".join(map(chr, units)) == "నమస్తే hello"  # the line break became a space, no Enter
    assert res["verified"] is False  # nothing could be read back: never claimed


def test_typing_to_a_password_box_is_refused(monkeypatch):
    class Box:
        CurrentIsPassword = True

    monkeypatch.setattr(desktop, "IS_WINDOWS", True)
    monkeypatch.setattr(desktop.system, "_com", contextlib.nullcontext)
    monkeypatch.setattr(desktop, "_target", lambda app: _win())
    monkeypatch.setattr(desktop, "_focused_element", lambda: Box())
    monkeypatch.setattr(desktop, "_send", lambda ev: pytest.fail("typed into a password box"))
    with pytest.raises(ActionError) as e:
        REAL_TYPE_TEXT("secret")
    assert e.value.code == "typing_password"


# -- replies -----------------------------------------------------------------------------------
def say(tool, result, status="ok", lang="en", args=None):
    return phrases.phrase(tool, {"status": status, "result": result, "args": args or {}}, lang)


def test_replies():
    assert say("window_focus", {"window": "Chrome"}, args={"app": "chrome"}) == "Switched to Chrome."
    assert say("window_focus", {"window": "Chrome"}, lang="te", args={"app": "chrome"}) == "క్రోమ్కి మారాను."
    assert say("window_action", {"window": "Notepad", "action": "left"}) == "Moved Notepad to the left half of the screen."
    assert say("power", {"action": "shutdown", "seconds": 600}).startswith("The computer will shut down in 10 minutes")
    assert "use the switch" in say("open_settings", {"page": "wifi"})
    assert say("system_info", {"battery_percent": 81.6, "plugged_in": True}) == \
        "The battery is at 82 percent, and charging."
    # key presses are never reported as more than sent
    assert say("press_keys", {"key": "enter", "label": "Enter", "window": "Notepad"}, status="unverified") == \
        "I pressed Enter in Notepad."
    assert "nothing was copied" in say("press_keys", {"key": "copy", "label": "Ctrl+C"}, status="unverified")
    assert "doesn't let me read it back" in say("type_text", {"window": "Paint"}, status="unverified")
    assert phrases.confirm_summary("power", {"action": "restart", "minutes": 1}, "en") == \
        "restart the computer in 1 minute"


@pytest.mark.parametrize("code", ["typing_blocked", "typing_password", "window_focus_failed", "power_nothing",
                                  "typing_off", "power_off"])
def test_error_replies_in_three_languages(code):
    for lang in ("en", "te", "hi"):
        text = phrases.phrase("type_text", {"status": "error", "code": code, "error": "x", "args": {}}, lang)
        assert text and "x" != text


def test_png_writer():
    import numpy as np

    rgb = np.array([[[255, 0, 0], [0, 255, 0]], [[0, 0, 255], [9, 9, 9]]], dtype=np.uint8)
    png = desktop.png_bytes(rgb)
    assert png.startswith(b"\x89PNG\r\n\x1a\n") and b"IHDR" in png and png.endswith(b"IEND\xaeB`\x82")
    i = png.index(b"IDAT")
    n = int.from_bytes(png[i - 4:i], "big")
    raw = zlib.decompress(png[i + 4:i + 4 + n])
    assert raw == b"\x00" + bytes([255, 0, 0, 0, 255, 0]) + b"\x00" + bytes([0, 0, 255, 9, 9, 9])


def test_tool_settings_api(app_client):
    info = app_client.get("/api/tools").json()
    assert info["typing_enabled"] is True and info["power_control_enabled"] is True
    info = app_client.put("/api/tools/settings", json={"typing_enabled": False, "power_control_enabled": False}).json()
    assert info["typing_enabled"] is False and info["power_control_enabled"] is False


def test_background_wake_is_off_until_turned_on(app_client):
    # The overlay keeps the microphone open in the background, so it needs the user's yes.
    assert app_client.get("/api/desktop/overlay").json()["background_wake"] is False
    assert app_client.get("/api/tools").json()["background_wake"] is False
    info = app_client.put("/api/tools/settings", json={"background_wake": True}).json()
    assert info["background_wake"] is True
    assert app_client.get("/api/desktop/overlay").json()["background_wake"] is True
    audit = app_client.get("/api/tools/audit").json()
    rows = audit if isinstance(audit, list) else audit.get("entries", audit.get("items", []))
    assert any("background_wake=True" in json.dumps(r) for r in rows)
    assert app_client.put("/api/tools/settings", json={"background_wake": False}).json()["background_wake"] is False


# -- closing apps and the YouTube tab ----------------------------------------------------------

@pytest.mark.parametrize("text,tool,args", [
    ("close youtube", "youtube_close", {}),
    ("close the youtube tab", "youtube_close", {}),
    ("youtube close cheyyi", "youtube_close", {}),
    ("youtube band karo", "youtube_close", {}),
    ("యూట్యూబ్ మూసేయి", "youtube_close", {}),
    ("यूट्यूब बंद करो", "youtube_close", {}),
    ("close notepad", "close_app", {"app": "notepad"}),
    ("spotify close cheyyi", "close_app", {"app": "spotify"}),
    ("spotify band karo", "close_app", {"app": "spotify"}),
    ("close chrome please", "close_app", {"app": "chrome"}),
    # a close verb inside a search or a song name is not a close
    ("play closer on spotify", "spotify_open", {"query": "closer"}),
    ("play band baaja on youtube", "youtube_play", {"query": "band baaja"}),
    ("youtube lo close up magic chupinchu", "youtube_open", {"query": "close up magic"}),
])
def test_close_commands(text, tool, args):
    it = route_rules(text, RouteContext())
    assert it is not None and (it.tool, it.args) == (tool, args), it


def _browser(hwnd, title, process="chrome.exe"):
    return _win(hwnd=hwnd, title=title, process=process, **{"class": "Chrome_WidgetWin_1"})


def _fake_screen(monkeypatch, titles, front_ok=True, closes=True):
    """Fake browser windows: hwnd -> title. Ctrl+W on the front window changes its title."""
    state = {"front": 0, "keys": []}
    monkeypatch.setattr(desktop, "IS_WINDOWS", True)
    monkeypatch.setattr(desktop, "windows", lambda: [_browser(h, t) for h, t in titles.items()] +
                        [_win(hwnd=99, title="Untitled - Notepad")])
    monkeypatch.setattr(desktop, "_bring_to_front", lambda h: state.update(front=h) or front_ok)
    monkeypatch.setattr(desktop, "_foreground", lambda: state["front"])
    monkeypatch.setattr(desktop, "_title", lambda h: titles.get(h, ""))

    def send(ev):
        state["keys"].append((state["front"], [e.u.ki.wVk for e in ev]))
        if closes:
            titles[state["front"]] = "New Tab - Google Chrome"
        return len(ev)

    monkeypatch.setattr(desktop, "_send", send)

    class U:
        def IsWindow(self, h):  # noqa: N802
            return True

        def IsWindowVisible(self, h):  # noqa: N802
            return True

    monkeypatch.setattr(desktop, "_user32", lambda: U())
    monkeypatch.setattr(desktop.time, "sleep", lambda s: None)
    return state


def test_close_youtube_closes_only_the_youtube_tab(monkeypatch):
    titles = {1: "Believer - YouTube - Google Chrome", 2: "Inbox - Gmail - Google Chrome"}
    st = _fake_screen(monkeypatch, titles)
    res = REAL_CLOSE_YOUTUBE()
    assert res["closed_tabs"] == 1 and res["verified"] is True
    assert st["keys"] == [(1, [0x11, 0x57, 0x57, 0x11])]  # Ctrl+W, only in the YouTube window
    assert titles[2] == "Inbox - Gmail - Google Chrome"


def test_close_youtube_presses_nothing_unless_that_window_is_in_front(monkeypatch):
    st = _fake_screen(monkeypatch, {1: "Believer - YouTube - Google Chrome"}, front_ok=False)
    res = REAL_CLOSE_YOUTUBE()
    assert st["keys"] == [] and res["closed_tabs"] == 0 and res["verified"] is False


def test_close_youtube_says_when_it_is_not_open(monkeypatch):
    _fake_screen(monkeypatch, {1: "Inbox - Gmail - Google Chrome"})
    with pytest.raises(ActionError) as e:
        REAL_CLOSE_YOUTUBE()
    assert e.value.code == "youtube_not_open"
    reply = phrases.phrase("youtube_close", {"status": "error", "code": "youtube_not_open", "error": "x"}, "en")
    assert "YouTube isn't open" in reply


def test_close_youtube_reply_never_claims_more_than_seen():
    assert phrases.phrase("youtube_close", {"status": "ok", "result": {"closed_tabs": 1}}, "en") == "Closed YouTube."
    unconfirmed = {"status": "unverified", "result": {"closed_tabs": 0}}
    assert "couldn't confirm" in phrases.phrase("youtube_close", unconfirmed, "en")

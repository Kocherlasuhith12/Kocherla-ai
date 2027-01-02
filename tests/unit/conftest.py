"""Unit tests must never act on the real computer.

Every device-level function is replaced by one that fails the test. A test that needs one
replaces it again with its own fake (its monkeypatch runs after this fixture). Real effects
are tested only in tests/integration (pytest -m device), which restore what they change.
"""
import pytest


def no_page(start=""):
    from backend.youtube.page import Unreadable

    raise Unreadable("not in unit tests")


@pytest.fixture(autouse=True)
def no_device_side_effects(monkeypatch):
    from backend.actions import desktop, media, system
    from backend.checkup import checks, programs
    from backend.network import INTERNET, NET, Network
    from backend.tools import online
    from backend.web import address, helpers, reader
    from backend.youtube import page

    def forbidden(name):
        def f(*a, **k):
            raise AssertionError(f"unit test tried to touch the real device: {name}")
        return f

    for name in ("set_volume", "change_volume", "set_mute", "get_volume", "open_app", "close_app", "open_url",
                 "spotify_open", "open_gmail", "open_mailto", "whatsapp_send", "media_key", "output_peak", "get_brightness", "set_brightness", "change_brightness", "workstation_locked"):
        monkeypatch.setattr(system, name, forbidden(f"system.{name}"))
    for name in ("windows", "find_window", "focus_window", "window_action", "show_desktop", "list_windows", "lock_pc",
                 "screenshot", "set_dark_mode", "open_settings_page", "power", "power_cancel", "type_text", "press_keys",
                 "close_youtube", "_send", "_bring_to_front", "_grab", "_suspend"):
        monkeypatch.setattr(desktop, name, forbidden(f"desktop.{name}"))
    # nor the user's programs: which run, and above all closing one
    for name in ("in_front", "own_session", "app_windows", "heard", "recording", "ask_to_close", "stop_program", "running_apps"):
        monkeypatch.setattr(programs, name, forbidden(f"programs.{name}"))
    for name in ("memory", "processor", "disk", "charging", "security_health", "microphone_state"):
        monkeypatch.setattr(checks, name, forbidden(f"checks.{name}"))
    # nor the internet: online lookups get a fake HTTP transport from the test itself. Whether this computer is connected
    # right now changes no test.
    monkeypatch.setattr(NET, "__dict__", {**Network().__dict__, "look": lambda: INTERNET, "connects": forbidden("the internet (network.connects)")})
    monkeypatch.setattr(online, "_client", forbidden("the internet (online._client)"))
    monkeypatch.setattr(reader, "_client", forbidden("the internet (reader._client)"))
    monkeypatch.setattr(reader, "_check_host", forbidden("the internet (reader._check_host)"))
    # ScrapeGraphAI and Agent-Reach are not there, whether this computer has them or not
    monkeypatch.setattr(helpers, "python", lambda: None)
    monkeypatch.setattr(helpers, "start", forbidden("the web tools (helpers.start)"))
    # nor what the user copied, or the page open in their browser
    for name in ("_clipboard_text", "_address_bar"):
        monkeypatch.setattr(address, name, forbidden(f"address.{name}"))
    # nor the user's browser: YouTube is not open, and this browser shows no page to KOCHERLA
    monkeypatch.setattr(page, "where", lambda: "")
    monkeypatch.setattr(page, "open_page", no_page)
    monkeypatch.setattr(media.LocalPlayer, "_run", lambda self, gen: forbidden("audio output")())

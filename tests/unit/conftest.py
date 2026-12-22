"""Unit tests must never act on the real computer.

Every device-level function is replaced by one that fails the test. A test that needs one
replaces it again with its own fake (its monkeypatch runs after this fixture). Real effects
are tested only in tests/integration (pytest -m device), which restore what they change.
"""
import pytest


@pytest.fixture(autouse=True)
def no_device_side_effects(monkeypatch):
    from backend.actions import media, system
    from backend.tools import online

    def forbidden(name):
        def f(*a, **k):
            raise AssertionError(f"unit test tried to touch the real device: {name}")
        return f

    for name in ("set_volume", "change_volume", "set_mute", "get_volume", "open_app", "close_app", "open_url",
                 "spotify_open", "open_gmail", "whatsapp_send", "media_key", "get_brightness", "set_brightness", "change_brightness"):
        monkeypatch.setattr(system, name, forbidden(f"system.{name}"))
    # nor the internet: online lookups get a fake HTTP transport from the test itself
    monkeypatch.setattr(online, "_client", forbidden("the internet (online._client)"))
    monkeypatch.setattr(media.LocalPlayer, "_run", lambda self, gen: forbidden("audio output")())

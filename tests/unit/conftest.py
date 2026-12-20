"""Unit tests must never act on the real computer.

Every device-level function is replaced by one that fails the test. A test that needs one
replaces it again with its own fake (its monkeypatch runs after this fixture). Real effects
are tested only in tests/integration (pytest -m integration), which restore what they change.
"""
import pytest


@pytest.fixture(autouse=True)
def no_device_side_effects(monkeypatch):
    from backend.actions import media, system

    def forbidden(name):
        def f(*a, **k):
            raise AssertionError(f"unit test tried to touch the real device: {name}")
        return f

    for name in ("set_volume", "change_volume", "set_mute", "get_volume", "open_app", "close_app", "open_url",
                 "spotify_open", "media_key"):
        monkeypatch.setattr(system, name, forbidden(f"system.{name}"))
    monkeypatch.setattr(media.LocalPlayer, "_run", lambda self, gen: forbidden("audio output")())

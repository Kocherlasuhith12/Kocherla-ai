"""'Close KOCHERLA' by voice; never on the computer's own shutdown or another app's close."""
import pytest

from backend.voice.app_commands import quit_command


@pytest.mark.parametrize("text", ["close Kocherla", "Shut down KOCHERLA.", "quit the app", "close yourself",
                                  "Close Kocharla AI please", "exit kocherla", "కోచెర్ల ఆపు", "कोचरला बंद करो"])
def test_quits(text):
    assert quit_command(text)


@pytest.mark.parametrize("text", ["shut down", "shut down the computer", "close chrome", "close the window",
                                  "turn off the lights", "close notepad", "restart"])
def test_not_a_quit(text):
    assert not quit_command(text)


def test_overlay_is_told_to_quit_only_after_the_goodbye(app_client, monkeypatch):
    import time

    assert app_client.get("/api/desktop/overlay").json()["quit"] is False
    from backend.api import rest

    services = {}
    real = rest.svc
    monkeypatch.setattr(rest, "svc", lambda r: services.setdefault("s", real(r)))
    app_client.get("/api/desktop/overlay")
    services["s"].quit_at = time.time() + 60
    assert app_client.get("/api/desktop/overlay").json()["quit"] is False  # goodbye still playing
    services["s"].quit_at = time.time() - 1
    assert app_client.get("/api/desktop/overlay").json()["quit"] is True
    services["s"].quit_at = None

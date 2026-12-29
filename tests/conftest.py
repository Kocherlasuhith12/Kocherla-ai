import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
# Tests never read this computer's settings files (.env), so results don't depend on them.
os.environ["KOCHERLA_IGNORE_ENV_FILES"] = "1"


@pytest.fixture
def app_client(tmp_path, monkeypatch):
    """Full FastAPI app against a throw-away data dir (no real user data touched).

    Speech models are looked up in the temporary dir, so they appear "not
    installed" here; tests that need real models live in tests/integration.
    """
    from fastapi.testclient import TestClient

    from backend import config

    monkeypatch.setenv("KOCHERLA_DATA_DIR", str(tmp_path / "data"))
    config.get_settings.cache_clear()
    from backend.main import create_app

    app = create_app()
    token = config.get_settings().api_token()
    with TestClient(app, base_url="http://127.0.0.1:8765") as c:
        c.headers["Authorization"] = f"Bearer {token}"
        yield c
    config.get_settings.cache_clear()


def ollama_has(model: str) -> bool:
    import httpx

    try:
        tags = httpx.get(os.environ.get("KOCHERLA_OLLAMA_URL", "http://127.0.0.1:11434") + "/api/tags", timeout=2).json()
        return any(m["name"] in (model, f"{model}:latest") for m in tags.get("models", []))
    except Exception:
        return False

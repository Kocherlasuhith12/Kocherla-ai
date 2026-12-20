import uvicorn

from .config import get_settings

if __name__ == "__main__":
    s = get_settings()
    if s.host not in ("127.0.0.1", "localhost", "::1"):
        print(f"WARNING: binding to {s.host} exposes KOCHERLA AI to your network.")
    uvicorn.run("backend.main:app", host=s.host, port=s.port, log_level="info", ws_max_size=2**20)

"""Central configuration for the KOCHERLA AI core service.

All values can be overridden with environment variables prefixed ``KOCHERLA_``
(see ``.env.example``). Defaults are chosen for a 16 GB RAM, CPU-only laptop.
"""
from __future__ import annotations

import os
import secrets
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


def _default_data_dir() -> Path:
    # Personal data (memories, audit log, voice models) is kept OUTSIDE any
    # cloud-synced folder such as OneDrive by default.
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
    return Path(base) / "KocherlaAI" / "data"


def _env_files() -> tuple[str, ...]:
    """Settings files, later ones winning: %LOCALAPPDATA%\\KocherlaAI\\.env (shared by the installed
    app and a project checkout on this computer), then .env in the working folder.
    KOCHERLA_IGNORE_ENV_FILES=1 reads neither (the test suite sets it)."""
    if os.environ.get("KOCHERLA_IGNORE_ENV_FILES"):
        return ()
    return (str(_default_data_dir().parent / ".env"), ".env")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="KOCHERLA_", env_file=_env_files(), extra="ignore")

    # --- network -----------------------------------------------------------
    host: str = "127.0.0.1"  # never bind to 0.0.0.0 by default
    port: int = 8765
    # iPad / phone access (HTTPS, paired devices only). Off until turned on in Settings.
    lan_port: int = 8766
    # Extra browser origins allowed to call the API (e.g. the Vite dev server).
    allowed_origins: list[str] = [
        "http://127.0.0.1:8765",
        "http://localhost:8765",
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ]

    # --- storage -----------------------------------------------------------
    data_dir: Path = _default_data_dir()
    models_path: Path | None = None  # defaults to <data_dir>/models

    # --- inference ---------------------------------------------------------
    default_provider: str = "ollama"
    default_model: str = "gemma3:4b"
    # Models that must not answer voice turns. qwen3:4b (this Ollama build) ignores think=false
    # and writes its reasoning into the reply, which the voice then reads aloud (measured
    # 2026-12-20: a 61 s spoken monologue). It stays usable for text chat in Open WebUI.
    voice_excluded_models: list[str] = ["qwen3:4b"]
    fallback_providers: list[str] = []  # local providers only; empty = no fallback
    ollama_url: str = "http://127.0.0.1:11434"
    llamacpp_url: str = "http://127.0.0.1:8080/v1"
    lmstudio_url: str = "http://127.0.0.1:1234/v1"
    jan_url: str = "http://127.0.0.1:1337/v1"
    gpt4all_url: str = "http://127.0.0.1:4891/v1"
    localai_url: str = "http://127.0.0.1:8081/v1"
    # Optional engines (docs/engines.md). Measured 2026-12-29 with KOCHERLA's voice prompt: the
    # iGPU builds reach the first token about twice as fast as the CPU, at the same decode speed.
    openvino_device: str = "GPU"  # OpenVINO: CPU, GPU (Intel iGPU) or AUTO
    llamacpp_managed: bool = False  # start/stop llama-server with the backend (installed separately)
    llamacpp_variant: str = "vulkan"  # "vulkan" (Intel iGPU) or "cpu"
    llamacpp_model: str = "ollama:gemma3:4b"  # GGUF path, or reuse the file Ollama already has
    llamacpp_kv_cache: str = "q8_0"  # conversation memory at 8 bits (about half the size); "f16" = full
    num_threads: int = 8  # 12C/16T i5-1340P: leave headroom for STT/TTS + UI
    num_ctx: int = 4096
    keep_alive: str = "10m"  # unload LLM after 10 idle minutes
    warm_llm: bool = True  # voice: start loading the reply model when the user starts speaking
    request_timeout_s: float = 180.0
    min_free_ram_gb: float = 0.5  # refuse to load a model below file size + this headroom

    # --- speech ------------------------------------------------------------
    stt_model: str = "small"  # faster-whisper size, run as INT8 on CPU
    # STT does not run at the same time as LLM generation in a voice turn. Measured 2026-12-29
    # (i5-1340P on battery, runs alternated): whole STT, 4 -> 8 threads, English 6.60 -> 5.62 s,
    # Telugu 7.08 -> 6.29 s.
    stt_threads: int = 4  # measured 2026-12-29: 4 is fastest on the i5-1340P (P-cores); 8 was ~25% slower
    stt_languages: list[str] = ["en", "te", "hi"]  # restrict language ID
    stt_lid_model: str = "base"  # quick language check; "" = always use the transcription model
    stt_lid_threshold: float = 0.9  # below this, or on a language switch, the transcription model decides
    # Languages accepted whenever the quick check ranks them first (measured: base never ranked
    # Telugu first for English/Hindi speech); saves ~2.1 s per Telugu turn. [] = off.
    stt_lid_trusted: list[str] = ["te"]
    stt_lid_unsure: str = "hint"  # light model unsure: "model" = ask the transcription model, "hint" = keep the conversation's language
    stt_lid_leave_threshold: float = 0.98  # surer answer needed to switch away from Telugu / Hindi (English names in their commands)
    # "auto": transcribe with whisper.cpp when its engine and ggml models are installed
    # (<data>/engines/whisper.cpp, <data>/models/whisper-ggml), else faster-whisper.
    # "faster-whisper": never use whisper.cpp.
    stt_engine: str = "auto"
    stt_cpp_min_ctx: int = 384  # smallest whisper.cpp encoder window (384 = 7.7 s); 0 = full 30 s
    stt_cpp_threads: int = 6  # whisper.cpp transcription threads (runs beside the language check)
    stt_cpp_lid_threads: int = 4  # whisper.cpp language-check threads
    wake_phrase: str = "hey kocherla"
    wake_stt_model: str = "base"  # light model used only for wake-word checks
    # Two voice sets; the Voice Assistant page switches between them (saved in the database).
    tts_gender: str = "male"  # male | female
    # Female voices, as trained.
    tts_voice_en: str = "en_US-lessac-medium"
    tts_voice_te: str = "syspin-te-female"  # falls back to te_IN-padmavathi-medium if not installed
    tts_voice_hi: str = "hi_IN-priyamvada-medium"
    tts_female_pitch: float = 1.0
    tts_female_bass_db: float = 0.0
    # Male voices, deepened: pitch 0.75..1.0 lowers pitch and formants (1.0 = off); bass_db 0..12
    # adds a low-shelf boost below ~220 Hz (0 = off). 0.9 / 6 dB was chosen by the owner on
    # 2026-12-29 (docs/user-guide.md, "A deeper voice").
    tts_male_voice_en: str = "en_US-joe-medium"
    tts_male_voice_te: str = "syspin-te-male"
    tts_male_voice_hi: str = "hi_IN-rohan-medium"
    tts_male_pitch: float = 0.9
    tts_male_bass_db: float = 6.0

    # --- web search (only while web search is on in Tools & Permissions) -----
    # Searches sent per calendar month before a provider is skipped. SerpApi's free plan is 250
    # a month; Brave's free $5 monthly credit covers about 1,000, so 900 leaves a margin for
    # anything Brave counts that KOCHERLA does not.
    serpapi_monthly_limit: int = 250
    brave_monthly_limit: int = 900

    # --- how KOCHERLA speaks to the user --------------------------------------
    address_user: str = "sir"  # what English replies call the user ("madam", ...); "" = nothing

    # --- privacy -----------------------------------------------------------
    memory_enabled: bool = True

    @property
    def models_dir(self) -> Path:
        return self.models_path or self.data_dir / "models"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "kocherla.db"

    def ensure_dirs(self) -> None:
        for p in (self.data_dir, self.models_dir / "whisper", self.models_dir / "piper"):
            p.mkdir(parents=True, exist_ok=True)

    def api_token(self) -> str:
        """Per-install secret for non-browser clients (e.g. Open WebUI).

        Stored in the data dir with a random value on first use.
        """
        self.ensure_dirs()
        f = self.data_dir / "api_token"
        if not f.exists():
            return self.renew_api_token()
        return f.read_text(encoding="utf-8").strip()

    def renew_api_token(self) -> str:
        """A new secret in place of the old one (Security page)."""
        token = secrets.token_urlsafe(32)
        new = self.data_dir / "api_token.new"
        new.write_text(token, encoding="utf-8")
        os.replace(new, self.data_dir / "api_token")
        return token


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    s.ensure_dirs()
    return s

"""Process-wide service container."""
from __future__ import annotations

from dataclasses import dataclass, field

from .config import Settings
from .inference.providers.ollama import OllamaProvider
from .inference.providers.openai_compat import build_openai_compat_providers
from .inference.providers.openvino import OpenVINOProvider
from .inference.router import InferenceRouter
from .memory.store import Store
from .monitoring.system import Monitor
from .speech.catalog import DownloadManager
from .speech.stt.whisper_stt import WhisperSTT
from .speech.tts.piper_tts import PiperTTS
from .tools.registry import ToolRegistry


@dataclass
class Services:
    settings: Settings
    router: InferenceRouter
    ollama: OllamaProvider
    store: Store
    stt: WhisperSTT
    tts: PiperTTS
    tools: ToolRegistry
    monitor: Monitor
    downloads: DownloadManager
    sessions: set = field(default_factory=set)

    @property
    def memory_enabled(self) -> bool:
        return bool(self.store.get_setting("memory_enabled", self.settings.memory_enabled))


def build_services(settings: Settings) -> Services:
    ollama = OllamaProvider(settings.ollama_url, settings.keep_alive, settings.request_timeout_s)
    providers = [ollama, *build_openai_compat_providers(settings), OpenVINOProvider(settings.models_dir)]
    store = Store(settings.db_path)
    router = InferenceRouter(
        providers,
        default_provider=store.get_setting("default_provider", settings.default_provider),
        default_model=store.get_setting("default_model", settings.default_model),
        fallback=settings.fallback_providers,
        min_free_ram_gb=settings.min_free_ram_gb,
        first_token_timeout_s=settings.request_timeout_s,
    )
    voices = {"en": settings.tts_voice_en, "te": settings.tts_voice_te, "hi": settings.tts_voice_hi}
    voices.update(store.get_setting("voices", {}))
    return Services(
        settings=settings, router=router, ollama=ollama, store=store,
        stt=WhisperSTT(settings.models_dir, settings.stt_threads, settings.stt_languages),
        tts=PiperTTS(settings.models_dir, voices),
        tools=ToolRegistry(store), monitor=Monitor(), downloads=DownloadManager(settings.models_dir),
    )

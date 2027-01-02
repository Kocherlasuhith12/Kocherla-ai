"""Process-wide service container."""
from __future__ import annotations

import os

from dataclasses import dataclass, field
from pathlib import Path

from .actions.catalog import DeviceActions, register_device_actions
from .phone.hub import PhoneHub
from .actions.shopping import register_shop_actions
from .phone.tools import register_phone_actions
from .actions.media import LocalPlayer, MediaActions, default_music_folders
from .actions.router import LLMRouter
from .checkup import AppWatch, Checkup, register_check_actions
from .config import Settings
from .expenses import register_expense_actions
from .inference.providers.ollama import OllamaProvider
from .inference.providers.openai_compat import build_openai_compat_providers
from .inference.providers.openvino import OpenVINOProvider
from .inference.router import InferenceRouter
from .learning import Learning, register_learning_actions
from .memory.store import Store
from .music.hub import MusicHub
from .music.library import MusicIndex
from .network import register_network_actions
from .monitoring.alerts import register_alert_actions
from .monitoring.system import Monitor
from .security.center import SecurityCenter
from .security.tools import register_security_actions
from .sounds.service import MODEL as SOUND_MODEL, SoundSense
from .sounds.tools import register_sound_actions
from .speech.catalog import CATALOG, DownloadManager, model_dir
from .speech.stt.whisper_stt import WhisperSTT
from .speech.stt.whispercpp import WhisperCpp
from .speech.tts.piper_tts import PiperTTS
from .tools.registry import ToolRegistry
from .web import register_web_actions
from .youtube import register_youtube_actions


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
    media: MediaActions | None = None
    devices: DeviceActions | None = None
    llm_router: LLMRouter | None = None
    music: MusicHub | None = None
    phone: PhoneHub | None = None
    security: SecurityCenter | None = None
    learning: Learning | None = None
    sounds: SoundSense | None = None
    checkup: Checkup | None = None
    sessions: set = field(default_factory=set)
    # "Close KOCHERLA" by voice: time.time() after which the desktop overlay quits the app (once the
    # goodbye has played). In memory only, so a restart never quits straight away.
    quit_at: float | None = None

    @property
    def memory_enabled(self) -> bool:
        return bool(self.store.get_setting("memory_enabled", self.settings.memory_enabled))

    @property
    def llm_router_enabled(self) -> bool:
        # Off by default. Measured 2026-12-20 (gemma3:4b, held-out commands): +3/45 commands recovered, but
        # 2/5 conversation lines turned into actions and a median 8.4 s (max 16.7 s) added before the reply.
        return bool(self.store.get_setting("llm_router_enabled", False))


def music_folders(store: Store) -> list[Path]:
    """User-chosen music folders (default: the Windows Music folder) plus approved folders."""
    chosen = store.get_setting("music_folders", None)
    base = [Path(p) for p in chosen] if chosen is not None else default_music_folders()
    extra = [Path(p) for p in store.get_setting("approved_folders", [])]
    out = []
    for p in base + extra:
        if p.is_dir() and p not in out:
            out.append(p)
    return out


def _emergency_halts(security: SecurityCenter, tools: ToolRegistry, media: MediaActions, music: MusicHub,
                     phone: PhoneHub) -> None:
    """What the emergency stop halts, besides refusing every new action. Each says what it stopped, or None."""
    from .actions import desktop

    def waiting() -> str | None:
        n = tools.cancel_pending()
        return f"{n} waiting action{'s' if n > 1 else ''}" if n else None

    def typing() -> None:
        desktop.HALT.set()

    def player() -> str | None:
        if not media.player.active:
            return None
        media.player.stop(True)
        return "the music"

    def downloads() -> str | None:
        busy = [j for j in music.downloader.list() if j["state"] in ("queued", "downloading", "verifying")]
        n = sum(bool(music.downloader.cancel(j["id"])) for j in busy)
        return f"{n} download{'s' if n > 1 else ''}" if n else None

    def power() -> str | None:
        if not desktop.power_pending():
            return None
        desktop.power_cancel()
        return "the planned shutdown, restart or sleep"

    def phone_commands() -> str | None:
        n = phone.drop_pending()
        return f"{n} phone command{'s' if n > 1 else ''}" if n else None

    def phone_ringing() -> str | None:  # after phone_commands, which would drop this one as well
        return "the ringing of your phone" if phone.hush() else None

    security.halts += [typing, waiting, power, player, downloads, phone_commands, phone_ringing]


def build_services(settings: Settings) -> Services:
    ollama = OllamaProvider(settings.ollama_url, settings.keep_alive, settings.request_timeout_s,
                            num_ctx=settings.num_ctx, num_threads=settings.num_threads)
    openvino = OpenVINOProvider(settings.models_dir, device=settings.openvino_device,
                                cache_dir=settings.data_dir / "cache" / "openvino")
    providers = [ollama, *build_openai_compat_providers(settings), openvino]
    store = Store(settings.db_path)
    router = InferenceRouter(
        providers,
        default_provider=store.get_setting("default_provider", settings.default_provider),
        default_model=store.get_setting("default_model", settings.default_model),
        fallback=settings.fallback_providers,
        min_free_ram_gb=settings.min_free_ram_gb,
        first_token_timeout_s=settings.request_timeout_s,
    )
    female = {"en": settings.tts_voice_en, "te": settings.tts_voice_te, "hi": settings.tts_voice_hi}
    female.update(store.get_setting("voices", {}))  # per-language picks saved before profiles existed
    female.update(store.get_setting("voices_female", {}))
    male = {"en": settings.tts_male_voice_en, "te": settings.tts_male_voice_te, "hi": settings.tts_male_voice_hi}
    male.update(store.get_setting("voices_male", {}))
    voice_profiles = {
        "male": {"voices": male, "pitch": settings.tts_male_pitch, "bass_db": settings.tts_male_bass_db},
        "female": {"voices": female, "pitch": settings.tts_female_pitch, "bass_db": settings.tts_female_bass_db},
    }
    voice_gender = store.get_setting("voice_gender", settings.tts_gender)
    tools = ToolRegistry(store)
    security = tools.security = SecurityCenter(store)
    store.on_audit = security.on_audit
    register_security_actions(tools, security)

    def download_default() -> Path:
        music = default_music_folders()
        return music[0] / "KOCHERLA Downloads" if music else settings.data_dir / "music"

    def library_roots() -> list[Path]:
        roots = music_folders(store)
        dl = Path(store.get_setting("music_download_folder", "") or download_default())
        return roots + [dl] if dl.is_dir() and dl not in roots else roots

    index = MusicIndex(store, library_roots)
    media = MediaActions(index, LocalPlayer())
    devices = register_device_actions(tools, media)
    phone = PhoneHub(store)
    register_phone_actions(tools, phone)
    register_shop_actions(tools, phone)
    from .dictionary import register_dictionary_actions

    register_dictionary_actions(tools, settings.data_dir)  # offline English dictionary, once downloaded
    tts = PiperTTS(settings.models_dir, {}, profiles=voice_profiles, gender=voice_gender)
    learning = register_learning_actions(tools, store, tts.phonemes)
    register_expense_actions(tools, store)
    register_alert_actions(tools, store)
    register_network_actions(tools)
    downloads = DownloadManager(settings.models_dir)
    sounds = SoundSense(store, model_dir(settings.models_dir, CATALOG[SOUND_MODEL]))
    register_sound_actions(tools, sounds, downloads)
    from .tools import online

    music = MusicHub(store, media, index, lambda: online._client(), download_default,
                     youtube_key=lambda: tools.youtube_api_key, youtube_play=devices.youtube_play,
                     youtube_allowed=lambda: tools.youtube_enabled,
                     cache_folder=lambda: settings.data_dir / "cache" / "music")
    devices.hub = music
    _emergency_halts(security, tools, media, music, phone)
    from .actions.spotify import Spotify, start_spotify_app

    devices.spotify = Spotify(store, settings.port, lambda: online._client(), start_spotify_app)
    music.restore_queue()
    llm_router = LLMRouter(settings.ollama_url, lambda: router.default_model,
                           lambda: tools.function_specs(routable_only=True),
                           num_ctx=settings.num_ctx, num_threads=settings.num_threads,
                           keep_alive=settings.keep_alive)
    services = Services(
        settings=settings, router=router, ollama=ollama, store=store,
        stt=WhisperSTT(settings.models_dir, settings.stt_threads, settings.stt_languages,
                       lid_model=settings.stt_lid_model or None, lid_threshold=settings.stt_lid_threshold,
                       lid_trusted=tuple(settings.stt_lid_trusted), lid_unsure=settings.stt_lid_unsure,
                       lid_leave_threshold=settings.stt_lid_leave_threshold,
                       cpp=(WhisperCpp.discover(settings.models_dir, settings.stt_cpp_threads, settings.stt_cpp_min_ctx,
                                               use_servers=not os.environ.get("PYTEST_CURRENT_TEST"),
                                               lid_threads=settings.stt_cpp_lid_threads)
                            if settings.stt_engine == "auto" else None)),
        tts=tts, tools=tools, monitor=Monitor(), downloads=downloads,
        media=media, devices=devices, llm_router=llm_router, music=music, phone=phone, security=security,
        learning=learning, sounds=sounds,
    )
    services.checkup = Checkup(services, AppWatch())
    register_check_actions(tools, services.checkup)
    register_youtube_actions(tools)
    register_web_actions(tools, lambda: (
        getattr(router.providers.get(router.default_provider), "base_url", "").removesuffix("/v1") + "/v1", router.default_model))
    return services

"""Offline speech-to-text: faster-whisper (CTranslate2, INT8 on CPU) for language ID, and
whisper.cpp for transcription when it is installed (see whispercpp.py), else faster-whisper."""
from __future__ import annotations

import asyncio
import concurrent.futures as cf
import logging
import threading
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from ..catalog import CATALOG, is_installed, model_dir
from .whispercpp import WhisperCpp, WhisperCppError

log = logging.getLogger("kocherla.stt")

SR = 16000

# Initial prompts nudge Whisper towards the right script and vocabulary.
PROMPTS = {
    "te": "ఇది తెలుగు సంభాషణ.",
    "hi": "यह हिंदी बातचीत है।",
    # Command vocabulary: on 40 synthetic commands (4 voices) this fixed "Open WATER" (WhatsApp),
    # "Often YouTube", "Play a Psalm" (song): 32/40 -> 36/40 exact (2026-12-29).
    "en": ("Voice commands for KOCHERLA AI: open Spotify, open YouTube, open Instagram, open WhatsApp, "
           "open Chrome, play a song, pause, volume up, what's the time?"),
}


class STTUnavailable(RuntimeError):
    pass


@dataclass
class Transcript:
    text: str
    language: str
    language_probability: float | None
    audio_s: float
    processing_s: float
    rtf: float  # processing time / audio duration (< 1 is faster than real time)
    model: str
    language_candidates: dict | None = None
    language_model: str | None = None  # model that decided the language (None: language was given)
    engine: str = "faster-whisper"  # or "whisper.cpp"

    def to_dict(self) -> dict:
        return asdict(self)


class WhisperSTT:
    def __init__(self, models_root: Path, threads: int = 4, allowed_languages: list[str] | None = None,
                 idle_unload_s: float = 600.0, language_models: dict[str, str] | None = None,
                 lid_model: str | None = None, lid_threshold: float = 0.9,
                 lid_languages: tuple[str, ...] = ("en", "hi"),
                 lid_trusted: tuple[str, ...] = ("te",), lid_unsure: str = "model",
                 cpp: WhisperCpp | None = None, lid_leave_threshold: float = 0.98,
                 lid_sticky: tuple[str, ...] = ("te", "hi")) -> None:
        self.models_root = models_root
        self.threads = threads
        self.allowed = allowed_languages or ["en", "te", "hi"]
        # Fast language ID: a smaller Whisper decides the language when it is sure, the
        # language is one it recognises reliably, and it agrees with the conversation's
        # language; otherwise the transcription model decides (see _detect).
        self.lid_model = lid_model
        self.lid_threshold = lid_threshold
        self.lid_languages = lid_languages
        # Accepted whenever the light model ranks them first, sure or not (see _detect).
        self.lid_trusted = tuple(lid_trusted)
        # When the light model is unsure: "model" asks the transcription model (about 1.7 s more for
        # whisper-small on an i5-1340P), "hint" keeps the conversation's language (see _detect).
        self.lid_unsure = lid_unsure
        # Leaving a sticky language (Telugu, Hindi) needs a surer answer: their commands are full of
        # English names ("नोटपैड खोलो"), which whisper-base heard as English with p up to 0.97 on
        # 8 takes of the same phrase (2026-12-29); real English commands mostly scored >= 0.98.
        self.lid_leave_threshold = lid_leave_threshold
        self.lid_sticky = tuple(lid_sticky)
        self.cpp = cpp  # whisper.cpp transcriber, or None for faster-whisper only
        self.vocab: list[str] = []  # names to spell right (the saved contacts), set by the voice session
        self._pool = cf.ThreadPoolExecutor(max_workers=1, thread_name_prefix="whispercpp")
        self.speculate = True
        self.idle_unload_s = idle_unload_s
        # Language-specialised models used after language ID, when installed,
        # e.g. {"te": "te-small"}: multilingual Whisper small fails on Telugu.
        self.language_models = (language_models if language_models is not None
                                else {"te": "te-small", "hi": "hi-small"})
        self._models: dict[str, object] = {}
        self._last_used: dict[str, float] = {}
        self._lock = threading.Lock()

    @staticmethod
    def catalog_id(size: str) -> str:
        return size if size.startswith("whisper-") else f"whisper-{size}"

    def available(self, size: str) -> bool:
        m = CATALOG.get(self.catalog_id(size))
        return bool(m and is_installed(self.models_root, m))

    def _get(self, size: str):
        cid = self.catalog_id(size)
        if cid not in self._models:
            m = CATALOG.get(cid)
            if m is None or not is_installed(self.models_root, m):
                raise STTUnavailable(f"speech model '{cid}' is not installed; download it from AI Models > Speech")
            from faster_whisper import WhisperModel

            self._models[cid] = WhisperModel(str(model_dir(self.models_root, m)), device="cpu",
                                             compute_type="int8", cpu_threads=self.threads)
        self._last_used[cid] = time.monotonic()
        return self._models[cid]

    def loaded(self) -> list[str]:
        return list(self._models)

    def unload_idle(self) -> list[str]:
        now = time.monotonic()
        gone = [k for k, t in self._last_used.items() if now - t > self.idle_unload_s and k in self._models]
        for k in gone:
            self._models.pop(k, None)
        return gone

    def unload_all(self) -> None:
        self._models.clear()

    def _rank(self, model, audio: np.ndarray) -> tuple[str, float, dict]:
        # Restrict language ID to the languages KOCHERLA supports, so Hindi is not
        # reported as Urdu and Telugu not as Tamil/Kannada.
        _, _, all_probs = model.detect_language(audio)
        ranked = {lang: p for lang, p in all_probs if lang in self.allowed}
        language = max(ranked, key=ranked.get) if ranked else "en"
        total = sum(ranked.values()) or 1.0
        return language, ranked.get(language, 0.0) / total, {k: round(v / total, 3) for k, v in ranked.items()}

    def _detect(self, audio: np.ndarray, size: str, hint: str | None) -> tuple[str, float, dict, str]:
        """Language of the audio, and the model that decided it.

        The light model is asked first. Its answer is kept when it ranks a ``lid_trusted``
        language (Telugu) first, or when it is confident, the language is in ``lid_languages``
        and it matches ``hint`` (the conversation's language). Otherwise (a language switch to
        English/Hindi, or an unsure answer) the transcription model decides.

        Measured 2026-12-29 (i5-1340P, synthetic TTS speech, not yet real voices):
        * 9 en/te/hi commands: base wrong once (Telugu heard as English, p=0.73, which goes to
          the full check); small right 9/9. English STT: 5.62 s without base, 3.95 s with it.
        * 16 Telugu sentences (2 voices): base ranked Telugu first 15/16, often unsure (p 0.40-1.0);
          the one miss said English (p=0.76) and goes to the full check. 16 English/Hindi
          sentences: base never ranked Telugu first (largest Telugu share 0.005). Language ID
          time: base 0.94 s, small 3.09 s, so trusting base's "Telugu" saves ~2.1 s per turn.
        """
        lid = self.lid_model
        if lid and self.catalog_id(lid) != self.catalog_id(size) and self.available(lid):
            lang, p, cands, decider = self._lid_rank(audio, lid)
            if lang in self.lid_trusted:
                return lang, p, cands, decider
            if p >= self.lid_threshold and lang in self.lid_languages and (hint is None or hint == lang):
                return lang, p, cands, decider
            if self.lid_unsure == "hint":
                bar = self.lid_leave_threshold if hint in self.lid_sticky else self.lid_threshold
                if p >= bar and lang in self.lid_languages:
                    return lang, p, cands, decider  # a sure switch to English / Hindi
                if hint in self.allowed:
                    return hint, cands.get(hint, 0.0), cands, "hint"
        lang, p, cands = self._rank(self._get(size), audio)
        return lang, p, cands, self.catalog_id(size)

    def _lid_rank(self, audio: np.ndarray, lid: str) -> tuple[str, float, dict, str]:
        """The light model's ranking: whisper.cpp's resident base server when it runs (short
        window, ~0.4 s, alongside the transcription), else faster-whisper base (~0.7 s)."""
        if self.cpp is not None:
            try:
                got = self.cpp.detect(audio, self.allowed, lid)
                if got is not None:
                    return (*got, "whisper.cpp-" + lid)
            except WhisperCppError as e:
                log.warning("whisper.cpp language check failed, using faster-whisper: %s", e)
        lang, p, cands = self._rank(self._get(lid), audio)
        return lang, p, cands, self.catalog_id(lid)

    def transcribe_sync(self, audio: np.ndarray, size: str, language: str | None = None,
                        beam_size: int = 1, initial_prompt: str | None = None,
                        use_language_models: bool = True, hint: str | None = None) -> Transcript:
        dur = len(audio) / SR
        with self._lock:
            t0 = time.perf_counter()
            candidates = None
            prob = None
            lid_used = None
            ahead = None
            if language is None:
                # whisper.cpp starts on the conversation's language while language ID runs; most
                # turns keep it, which saves the ~0.7 s language check.
                if self.cpp is not None and self.speculate and hint in self.allowed:
                    ahead = (hint, self._pool.submit(self._cpp, audio, hint,
                                                     self._name(hint, size, use_language_models), initial_prompt))
                language, prob, candidates, lid_used = self._detect(audio, size, hint)
            used = size
            special = self.language_models.get(language) if use_language_models else None
            if ahead and ahead[0] == language:
                text = ahead[1].result()
            else:
                if ahead:
                    ahead[1].cancel()
                text = self._cpp(audio, language, special or size, initial_prompt)
            if text is not None:
                if special:
                    used = special
                dt = time.perf_counter() - t0
                return Transcript(text=text, language=language,
                                  language_probability=round(prob, 3) if prob is not None else None,
                                  audio_s=round(dur, 3), processing_s=round(dt, 3),
                                  rtf=round(dt / dur, 3) if dur else 0.0, model=self.catalog_id(used),
                                  language_candidates=candidates, language_model=lid_used, engine="whisper.cpp")
            model = self._get(size)
            if special and special != size and self.available(special):
                model = self._get(special)
                used = special
                # The fine-tune learned its own output style; a generic prompt can hurt it.
                if initial_prompt is None:
                    initial_prompt = ""
            segments, _info = model.transcribe(
                audio, language=language, beam_size=beam_size, vad_filter=False,
                condition_on_previous_text=False, without_timestamps=True,
                initial_prompt=(initial_prompt if initial_prompt is not None else self._prompt(language)) or None,
                # Guards against Whisper's repetition loops, which otherwise turn a 3 s
                # utterance into 20 s of decoding on CPU.
                temperature=[0.0, 0.4], compression_ratio_threshold=2.2, no_repeat_ngram_size=4,
                repetition_penalty=1.1, max_new_tokens=min(440, int(40 + dur * 30)),
            )
            text = " ".join(s.text.strip() for s in segments).strip()
            dt = time.perf_counter() - t0
        return Transcript(text=text, language=language,
                          language_probability=round(prob, 3) if prob is not None else None,
                          audio_s=round(dur, 3), processing_s=round(dt, 3),
                          rtf=round(dt / dur, 3) if dur else 0.0, model=self.catalog_id(used),
                          language_candidates=candidates, language_model=lid_used)

    def _name(self, language: str, size: str, use_language_models: bool) -> str:
        return (self.language_models.get(language) if use_language_models else None) or size

    def _prompt(self, language: str | None) -> str | None:
        """The prompt for a language; English also lists the contact names, so Whisper writes
        "Amma" instead of "Aama" or "mama" (Telugu / Hindi use their fine-tunes, which take no prompt)."""
        base = PROMPTS.get(language)
        names = [n for n in self.vocab if n][:20]
        if language == "en" and base and names:
            return f"{base} Contacts: {', '.join(names)}."
        return base

    def _cpp(self, audio: np.ndarray, language: str, name: str, initial_prompt: str | None) -> str | None:
        """Transcribe with whisper.cpp when it and the model are installed; None means use
        faster-whisper (not installed, or it failed: the failure is logged, never hidden)."""
        if self.cpp is None:
            return None
        path = self.cpp.model_path(name)
        if path is None:
            return None
        # Fine-tunes learned their own output style; a generic prompt can hurt them.
        prompt = initial_prompt if initial_prompt is not None else ("" if "-" in name else self._prompt(language))
        try:
            return self.cpp.transcribe(audio, language, path, prompt or None)
        except WhisperCppError as e:
            log.warning("whisper.cpp failed, using faster-whisper: %s", e)
            return None

    async def transcribe(self, audio: np.ndarray, size: str, language: str | None = None, **kw) -> Transcript:
        return await asyncio.to_thread(self.transcribe_sync, audio, size, language, **kw)


def load_audio_file(data: bytes) -> np.ndarray:
    """Decode any container/codec supported by PyAV to 16 kHz mono float32."""
    import io

    from faster_whisper.audio import decode_audio

    return decode_audio(io.BytesIO(data), sampling_rate=SR)

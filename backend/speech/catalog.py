"""Catalog and verified downloads for offline speech models.

Downloads are NEVER started automatically: they run only through
``POST /api/speech/models/{id}/download`` (an explicit user action) or
``scripts/download_speech_models.py``. Every file is integrity-checked:

* Piper voices: MD5 digests pinned in this file (from the official
  rhasspy/piper-voices ``voices.json``).
* Whisper (CTranslate2) models: SHA-256 for LFS weights and git-blob SHA-1 for
  small files, as published by the Hugging Face tree API, verified after the
  transfer. A file that fails verification is deleted.
* The sound model of Sound Sense: SHA-256 digests and the revision pinned in this file.
"""
from __future__ import annotations

import hashlib
import shutil
import threading
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

import httpx

HF = "https://huggingface.co"
PIPER_REPO = "rhasspy/piper-voices"


@dataclass(frozen=True)
class SpeechModel:
    id: str
    kind: str  # stt | tts | sound
    languages: tuple[str, ...]
    size_mb: int
    license: str
    redistributable: bool  # may it be bundled inside a commercial installer/APK?
    notes: str = ""
    repo: str = ""
    files: tuple[tuple[str, int, str], ...] = ()  # (repo path, size, md5; sound: sha256) for pinned files
    install: str = "download"  # download | convert (built locally by a script, see notes)
    engine: str = ""  # tts only: "piper" (default) or "vits" (Coqui VITS exported to ONNX)
    revision: str = "main"  # of the repo


PIPER = [
    SpeechModel("te_IN-padmavathi-medium", "tts", ("te",), 64, "CC-BY-4.0 (IndicVoices-R)", True,
                "Female Telugu voice. Attribution required.", PIPER_REPO,
                (("te/te_IN/padmavathi/medium/te_IN-padmavathi-medium.onnx", 63516050, "1a7fb140ecc8b5e8b3e80e460b719319"),
                 ("te/te_IN/padmavathi/medium/te_IN-padmavathi-medium.onnx.json", 4974, "3f07441340aecc2a8b89987361e8078e"))),
    SpeechModel("te_IN-venkatesh-medium", "tts", ("te",), 64, "CC-BY-4.0 (IndicVoices-R)", True,
                "Male Telugu voice. Attribution required.", PIPER_REPO,
                (("te/te_IN/venkatesh/medium/te_IN-venkatesh-medium.onnx", 63516050, "145092d2d110c4df0fa385dc606fe103"),
                 ("te/te_IN/venkatesh/medium/te_IN-venkatesh-medium.onnx.json", 4973, "eaa45c58d43c518c7b2638058f6f1866"))),
    SpeechModel("hi_IN-priyamvada-medium", "tts", ("hi",), 64, "CC-BY-NC-SA-4.0", False,
                "Female Hindi voice. NON-COMMERCIAL: personal use only, do not bundle in a paid/Play Store build.",
                PIPER_REPO,
                (("hi/hi_IN/priyamvada/medium/hi_IN-priyamvada-medium.onnx", 63516050, "7d5e20c2d1e72de8ed772f222e679626"),
                 ("hi/hi_IN/priyamvada/medium/hi_IN-priyamvada-medium.onnx.json", 4973, "599ca4dc5d421a9c66692433f618e080"))),
    SpeechModel("hi_IN-rohan-medium", "tts", ("hi",), 64, "IIT Madras IndicTTS licence (review required)", False,
                "Male Hindi voice. Licence terms must be reviewed before any redistribution.", PIPER_REPO,
                (("hi/hi_IN/rohan/medium/hi_IN-rohan-medium.onnx", 63221984, "39f76bf6bf4d9e5de47a79564c516096"),
                 ("hi/hi_IN/rohan/medium/hi_IN-rohan-medium.onnx.json", 6357, "bf5ca3199e730bba3a19de2b46844cb6"))),
    SpeechModel("en_US-lessac-medium", "tts", ("en",), 64, "Blizzard 2013 Lessac dataset licence (non-commercial terms)", False,
                "English voice. Dataset licence restricts commercial use.", PIPER_REPO,
                (("en/en_US/lessac/medium/en_US-lessac-medium.onnx", 63201294, "2fc642b535197b6305c7c8f92dc8b24f"),
                 ("en/en_US/lessac/medium/en_US-lessac-medium.onnx.json", 4885, "c1f2b7bddefe113f3255ff9ef234cfd3"))),
    # Male English voices (added 2026-12-29 for a deeper voice). Licences from each voice's MODEL_CARD.
    SpeechModel("en_US-ryan-medium", "tts", ("en",), 64, "CC-BY-NC-SA-4.0 (RyanSpeech)", False,
                "Deep male English voice. NON-COMMERCIAL: personal use only.", PIPER_REPO,
                (("en/en_US/ryan/medium/en_US-ryan-medium.onnx", 63221984, "6431a4a167687c60044d9768a47befa3"),
                 ("en/en_US/ryan/medium/en_US-ryan-medium.onnx.json", 6382, "d419c3b6ca92515179541f9e6facc266"))),
    SpeechModel("en_US-joe-medium", "tts", ("en",), 64, "CC0 (OHF-Voice voice-datasets)", True,
                "Male English voice.", PIPER_REPO,
                (("en/en_US/joe/medium/en_US-joe-medium.onnx", 63221984, "8dd388e2a102cbde27ca3fba4e78f488"),
                 ("en/en_US/joe/medium/en_US-joe-medium.onnx.json", 6284, "52d70146e7b2340ff5fee410f2dc9041"))),
    SpeechModel("en_US-norman-medium", "tts", ("en",), 64, "Public domain (LibriVox)", True,
                "Male English voice.", PIPER_REPO,
                (("en/en_US/norman/medium/en_US-norman-medium.onnx", 63531379, "829cea515dc724d694b83b71e8083f9f"),
                 ("en/en_US/norman/medium/en_US-norman-medium.onnx.json", 4968, "975830d6f230f6eccf657d265de99eba"))),
]

WHISPER = [
    SpeechModel("whisper-base", "stt", ("en", "te", "hi"), 145, "MIT (OpenAI Whisper weights)", True,
                "Fast. Used for wake-word checks. Weak on Telugu.", "Systran/faster-whisper-base"),
    SpeechModel("whisper-small", "stt", ("en", "te", "hi"), 484, "MIT (OpenAI Whisper weights)", True,
                "Default conversational STT on CPU (INT8).", "Systran/faster-whisper-small"),
    SpeechModel("whisper-medium", "stt", ("en", "te", "hi"), 1530, "MIT (OpenAI Whisper weights)", True,
                "Better Telugu/Hindi, ~3x slower than small on CPU.", "Systran/faster-whisper-medium"),
    SpeechModel("whisper-large-v3-turbo", "stt", ("en", "te", "hi"), 1620, "MIT (OpenAI Whisper weights)", True,
                "Best multilingual quality that is still practical on CPU; high RAM use.",
                "mobiuslabsgmbh/faster-whisper-large-v3-turbo"),
    SpeechModel("whisper-te-small", "stt", ("te",), 250, "Apache-2.0 (vasista22/whisper-telugu-small, IIT Madras)", True,
                "Telugu fine-tune of Whisper small, converted to INT8. Used automatically for Telugu speech. "
                "Install: scripts/convert_hf_whisper.py vasista22/whisper-telugu-small whisper-te-small",
                "vasista22/whisper-telugu-small", install="convert"),
    SpeechModel("whisper-hi-small", "stt", ("hi",), 250, "Apache-2.0 (vasista22/whisper-hindi-small, IIT Madras)", True,
                "Hindi fine-tune of Whisper small, converted to INT8. Used automatically for Hindi speech. "
                "Install: scripts/convert_hf_whisper.py vasista22/whisper-hindi-small whisper-hi-small",
                "vasista22/whisper-hindi-small", install="convert"),
]

VITS = [
    # Chosen by the project owner in a blind listening test on 2026-12-20 as the most native-sounding
    # of four Telugu voices (benchmarks/results/tts-telugu-comparison-2026-12-20.md).
    SpeechModel("syspin-te-female", "tts", ("te",), 115, "MIT (SYSPIN/vits_Telugu_Female)", True,
                "Native-sounding Telugu female voice (VITS, 22 kHz). The 1 GB training checkpoint is exported "
                "once to a 114 MB ONNX model: scripts/tts_eval/fetch_file.py + scripts/tts_eval/export_vits_onnx.py "
                "(see docs/telugu-voice.md). Speaks Telugu script only.",
                "SYSPIN/vits_Telugu_Female", install="convert", engine="vits"),
    SpeechModel("syspin-te-male", "tts", ("te",), 115, "MIT (SYSPIN/vits_Telugu_Male)", True,
                "Native Telugu male voice (VITS, 22 kHz), exported to ONNX the same way as syspin-te-female "
                "(docs/telugu-voice.md). Speaks Telugu script only.",
                "SYSPIN/vits_Telugu_Male", install="convert", engine="vits"),
]

SOUND = [
    SpeechModel("ced-tiny", "sound", (), 6, "Apache-2.0 (mispeech/ced-tiny weights); the ONNX copy states no licence", False,
                "Recognises everyday sounds. Used by Sound Sense for the doorbell and the pressure cooker. Trained on AudioSet. "
                "The copy's licence must be reviewed before any redistribution.",
                "k2-fsa/sherpa-onnx-ced-tiny-audio-tagging-2024-04-19",
                (("model.int8.onnx", 6133417, "73aa22e783115f6a4ae169b36089907e07d0fd44795595eddea9c1bfc74cc945"),
                 ("class_labels_indices.csv", 14675, "cdd1049833c4b86127c2773ac0d14a2754b6a6d0d1798002ed5c66e699708429")),
                revision="efe3a5cfad74e56598d855d055006903adc00e38"),
]

CATALOG: dict[str, SpeechModel] = {m.id: m for m in PIPER + VITS + WHISPER + SOUND}


def tts_engine(m: SpeechModel) -> str:
    return m.engine or "piper"


def model_dir(models_root: Path, m: SpeechModel) -> Path:
    if m.kind == "tts":
        return models_root / ("vits" if tts_engine(m) == "vits" else "piper") / m.id
    return models_root / ("sound" if m.kind == "sound" else "whisper") / m.id


def is_installed(models_root: Path, m: SpeechModel) -> bool:
    d = model_dir(models_root, m)
    if m.kind == "tts" and tts_engine(m) == "vits":
        return all((d / f).exists() for f in ("model.onnx", "tokenizer.json", ".verified"))
    if m.kind == "tts":
        return (d / f"{m.id}.onnx").exists() and (d / f"{m.id}.onnx.json").exists()
    if m.kind == "sound":
        return all((d / f).exists() for f in (*(p for p, _, _ in m.files), ".verified"))
    return (d / "model.bin").exists() and (d / ".verified").exists()


def _git_blob_sha1(path: Path) -> str:
    h = hashlib.sha1()
    h.update(f"blob {path.stat().st_size}\0".encode())
    with path.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _digest(path: Path, algo: str) -> str:
    h = hashlib.new(algo)
    with path.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


@dataclass
class DownloadJob:
    model_id: str
    status: str = "queued"  # queued | downloading | verifying | done | error | cancelled
    bytes_done: int = 0
    bytes_total: int = 0
    error: str | None = None
    started_at: float = field(default_factory=time.time)
    _cancel: threading.Event = field(default_factory=threading.Event, repr=False)

    def to_dict(self) -> dict:
        d = asdict(self)
        d.pop("_cancel", None)
        d["progress"] = round(self.bytes_done / self.bytes_total, 4) if self.bytes_total else 0.0
        return d


class DownloadManager:
    """Background, cancellable, verified downloads (one thread per job)."""

    def __init__(self, models_root: Path) -> None:
        self.root = models_root
        self.jobs: dict[str, DownloadJob] = {}

    def start(self, model_id: str) -> DownloadJob:
        m = CATALOG.get(model_id)
        if m is None:
            raise KeyError(model_id)
        if m.install != "download":
            raise ValueError(f"{model_id} is installed by conversion, not download: see its notes")
        job = self.jobs.get(model_id)
        if job and job.status in ("queued", "downloading", "verifying"):
            return job
        job = DownloadJob(model_id)
        self.jobs[model_id] = job
        threading.Thread(target=self._run, args=(m, job), daemon=True).start()
        return job

    def cancel(self, model_id: str) -> bool:
        job = self.jobs.get(model_id)
        if job and job.status in ("queued", "downloading"):
            job._cancel.set()
            return True
        return False

    def delete(self, model_id: str) -> bool:
        m = CATALOG[model_id]
        d = model_dir(self.root, m)
        if d.exists():
            shutil.rmtree(d)
            return True
        return False

    # -- internals ------------------------------------------------------------
    def _plan(self, m: SpeechModel, client: httpx.Client) -> list[tuple[str, str, int, str, str]]:
        """Return [(url, local_name, size, algo, expected_digest)]."""
        if m.files:
            algo = "sha256" if m.kind == "sound" else "md5"
            return [(f"{HF}/{m.repo}/resolve/{m.revision}/{p}", Path(p).name, size, algo, d) for p, size, d in m.files]
        r = client.get(f"{HF}/api/models/{m.repo}/tree/main")
        r.raise_for_status()
        plan = []
        for f in r.json():
            if f["type"] != "file" or f["path"] in (".gitattributes", "README.md"):
                continue
            lfs = f.get("lfs")
            algo, digest = ("sha256", lfs["oid"]) if lfs else ("gitsha1", f["oid"])
            plan.append((f"{HF}/{m.repo}/resolve/main/{f['path']}", f["path"], f["size"], algo, digest))
        return plan

    def _run(self, m: SpeechModel, job: DownloadJob) -> None:
        dest = model_dir(self.root, m)
        tmp = dest.with_name(dest.name + ".partial")
        try:
            tmp.mkdir(parents=True, exist_ok=True)
            with httpx.Client(follow_redirects=True, timeout=httpx.Timeout(60.0, connect=10.0)) as client:
                plan = self._plan(m, client)
                job.bytes_total = sum(p[2] for p in plan)
                job.status = "downloading"
                for url, name, size, algo, digest in plan:
                    target = tmp / name
                    if target.exists() and target.stat().st_size == size:
                        job.bytes_done += size
                        continue
                    with client.stream("GET", url) as r:
                        r.raise_for_status()
                        with target.open("wb") as fh:
                            for chunk in r.iter_bytes(1 << 16):
                                if job._cancel.is_set():
                                    raise _Cancelled()
                                fh.write(chunk)
                                job.bytes_done += len(chunk)
                job.status = "verifying"
                for _, name, size, algo, digest in plan:
                    target = tmp / name
                    actual = _git_blob_sha1(target) if algo == "gitsha1" else _digest(target, algo)
                    if target.stat().st_size != size or actual != digest:
                        target.unlink(missing_ok=True)
                        raise ValueError(f"integrity check failed for {name} ({algo})")
            (tmp / ".verified").write_text(time.strftime("%Y-%m-%dT%H:%M:%S"), encoding="utf-8")
            if dest.exists():
                shutil.rmtree(dest)
            tmp.rename(dest)
            job.status = "done"
        except _Cancelled:
            job.status = "cancelled"
            shutil.rmtree(tmp, ignore_errors=True)
        except Exception as e:  # noqa: BLE001
            job.status = "error"
            job.error = f"{type(e).__name__}: {e}"


class _Cancelled(Exception):
    pass


def catalog_status(models_root: Path) -> list[dict]:
    out = []
    for m in CATALOG.values():
        d = asdict(m)
        d.pop("files", None)
        d["installed"] = is_installed(models_root, m)
        out.append(d)
    return out

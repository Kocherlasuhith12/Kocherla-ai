"""Measure the "Hey Kocherla" wake check with the real Whisper model, on synthetic voices.

    .\\.venv\\Scripts\\python.exe scripts\\eval_wakeword.py [--compare-git HEAD]

KOCHERLA's installed voices (Piper / VITS) say:
* calls that must wake it: "Hey Kocherla", "Kocherla", "Hey Kocherla, what time is it?",
  in English, Telugu and Hindi spellings;
* speech that must not: look-alikes ("hey Karla", "hey Kerala", "hey Kochi"), the name in
  the middle of a sentence ("I told Kocherla about it"), ordinary commands;
plus noise-only clips. Each clip is heard clean and with background noise (10 dB SNR).

The wake model transcribes each clip exactly as the voice session does (same model, prompt
and opening-seconds cut), and the matcher in backend/speech/wakeword.py decides. With
--compare-git, the matcher from that git revision is scored on the same transcripts.

These are SYNTHETIC voices, not real people: the numbers show how the rules behave on
Whisper's real output, not how often a real person's call is missed. Nothing is recorded,
downloaded or sent anywhere. The report goes to benchmarks/results.
"""
from __future__ import annotations

import argparse
import datetime as dt
import subprocess
import sys
import types
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.config import get_settings  # noqa: E402
from backend.speech.catalog import CATALOG, is_installed  # noqa: E402
from backend.speech.stt.whisper_stt import WhisperSTT  # noqa: E402
from backend.speech.stt.whispercpp import WhisperCpp  # noqa: E402
from backend.speech.tts.piper_tts import PiperTTS, resample_pcm16  # noqa: E402
from backend.speech.wakeword import WAKE_PROMPT, match_wake  # noqa: E402
from backend.voice.session import WAKE_HEAD_S  # noqa: E402

SR = 16000
WAKE = {
    "en": ["Hey Kocherla.", "Kocherla.", "Hey Kocherla, what time is it?", "Hi Kocherla.", "Okay Kocherla, play some music."],
    "te": ["హే కొచ్చెర్ల.", "కొచ్చెర్ల.", "హే కొచ్చెర్ల, టైమ్ ఎంత?"],
    "hi": ["हे कोचेर्ला.", "कोचेर्ला.", "हे कोचेर्ला, टाइम क्या है?"],
}
NOT_WAKE = {
    "en": ["Hey Karla.", "Hey Kerala.", "Hey Kochi.", "Hey cholera.", "Hey Kamala.", "Hey Charlie.", "Hey Coach.",
           "Hey Carla, come here.", "Hey Cortana.", "I told Kocherla about it.", "Where is Kocherla now?",
           "What time is it?", "Play some music.", "Hey, how are you?", "Okay, cool.", "Hey Michelle.",
           "Hey Kohli.", "Hello there."],
    "te": ["హే కేరళ.", "హే కొచ్చి.", "హలో.", "హే కమల.", "నేను కొచ్చెర్ల గురించి చెప్పాను.", "ఈరోజు వాతావరణం ఎలా ఉంది?"],
    "hi": ["हे केरला.", "हे कोच्चि.", "हैलो.", "हे कमला.", "मैंने कोचेर्ला को बताया.", "आज मौसम कैसा है?"],
}


def voices(models_dir: Path) -> list[tuple[str, str]]:
    out = []
    for m in CATALOG.values():
        if m.kind == "tts" and is_installed(models_dir, m):
            lang = next((l for l in m.languages if l in ("en", "te", "hi")), None)
            if lang:
                out.append((m.id, lang))
    return sorted(out)


def speak(tts: PiperTTS, voice: str, text: str) -> np.ndarray:
    sp = tts.synthesize_sync(text, voice_id=voice)
    x = resample_pcm16(sp.pcm16, sp.sample_rate, SR).astype(np.float32)
    pad = np.zeros(int(0.3 * SR), np.float32)
    return np.concatenate([pad, x, pad])


def noisy(x: np.ndarray, rng, snr_db: float = 10.0) -> np.ndarray:
    n = np.fft.irfft(np.fft.rfft(rng.standard_normal(len(x))) / np.sqrt(np.maximum(np.arange(len(x) // 2 + 1), 1)),
                     len(x)).astype(np.float32)
    n /= n.std() + 1e-9
    p = np.sqrt(np.mean(x[np.abs(x) > 0.02 * np.abs(x).max()] ** 2))
    return x + n * p / 10 ** (snr_db / 20)


def noise_clips(rng) -> list[tuple[str, np.ndarray]]:
    t = np.arange(SR) / SR
    out = [("white noise", (rng.standard_normal(SR) * 0.05).astype(np.float32)),
           ("hum", (0.1 * np.sin(2 * np.pi * 50 * t) + 0.05 * np.sin(2 * np.pi * 150 * t)).astype(np.float32)),
           ("click", np.concatenate([np.zeros(8000), rng.standard_normal(400) * 0.5, np.zeros(8000)]).astype(np.float32)),
           ("silence", (rng.standard_normal(SR) * 1e-4).astype(np.float32))]
    burst = rng.standard_normal(int(0.35 * SR)) * np.hanning(int(0.35 * SR)) * 0.3  # a cough-like burst
    out.append(("burst", np.concatenate([np.zeros(4000), burst, np.zeros(4000)]).astype(np.float32)))
    return out


def old_matcher(rev: str):
    src = subprocess.run(["git", "show", f"{rev}:backend/speech/wakeword.py"], cwd=ROOT, capture_output=True,
                         text=True, encoding="utf-8", check=True).stdout
    mod = types.ModuleType("old_wakeword")
    sys.modules["old_wakeword"] = mod  # dataclasses look the module up
    exec(compile(src, "old_wakeword", "exec"), mod.__dict__)
    return mod.match_wake


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--compare-git", default="", help="also score the matcher from this git revision (e.g. HEAD)")
    ap.add_argument("--no-second", action="store_true", help="skip the second listen with the main model")
    args = ap.parse_args()
    s = get_settings()
    cpp = WhisperCpp.discover(s.models_dir, s.stt_cpp_threads, s.stt_cpp_min_ctx, use_servers=True,
                              lid_threads=s.stt_cpp_lid_threads) if s.stt_engine == "auto" else None
    stt = WhisperSTT(s.models_dir, s.stt_threads, s.stt_languages, lid_model=None, cpp=cpp)
    wake_model, main_model = s.wake_stt_model, s.stt_model
    if not stt.available(wake_model):
        print(f"Wake model whisper-{wake_model} is not installed.")
        return 1
    tts = PiperTTS(s.models_dir, {}, threads=4)
    old = old_matcher(args.compare_git) if args.compare_git else None
    rng = np.random.default_rng(3)
    cases = []  # (should_wake, label, voice, condition, audio)
    for voice, lang in voices(s.models_dir):
        for want, texts in ((True, WAKE[lang]), (False, NOT_WAKE[lang])):
            for text in texts:
                x = speak(tts, voice, text)
                cases.append((want, text, voice, "clean", x))
                cases.append((want, text, voice, "noise 10 dB", noisy(x, rng)))
    for name, x in noise_clips(rng):
        cases.append((False, name, "-", "noise only", x))
    print(f"{len(cases)} clips; transcribing with whisper-{wake_model}...", flush=True)

    rows, second_runs = [], 0
    for i, (want, text, voice, cond, x) in enumerate(cases):
        head = x[: int(WAKE_HEAD_S * SR)]
        heard = stt.transcribe_sync(head, wake_model, language="en", initial_prompt=WAKE_PROMPT).text
        new = match_wake(heard)
        new_ok, heard2 = new.matched, ""
        if not new.matched and new.near_miss and not args.no_second and stt.available(main_model) and main_model != wake_model:
            second_runs += 1
            heard2 = stt.transcribe_sync(head, main_model, language="en", initial_prompt=WAKE_PROMPT).text
            new_ok = match_wake(heard2).matched
        old_ok = old(heard).matched if old else None
        rows.append((want, text, voice, cond, heard, heard2, new.matched, new_ok, old_ok))
        if (i + 1) % 50 == 0:
            print(f"  {i + 1}/{len(cases)}", flush=True)
    if cpp is not None:
        cpp.close()
    report(rows, second_runs, wake_model, main_model, args)
    return 0


def report(rows, second_runs, wake_model, main_model, args) -> None:
    def rate(sel, col):
        r = [x for x in rows if sel(x)]
        if not r:
            return "-"
        hits = sum(bool(x[col]) for x in r)
        return f"{hits}/{len(r)} ({hits / len(r):.0%})"

    cols = [("new rules, one listen", 6), ("new rules + second listen", 7)]
    if args.compare_git:
        cols.insert(0, (f"old rules ({args.compare_git})", 8))
    groups = [("Calls that should wake it", lambda x: x[0]),
              ("  clean", lambda x: x[0] and x[3] == "clean"),
              ("  with noise", lambda x: x[0] and x[3] != "clean"),
              ("Other speech that should not (false wakes)", lambda x: not x[0] and x[3] != "noise only"),
              ("  look-alike names", lambda x: not x[0] and x[1].startswith(("Hey", "హే", "हे")) and "Kocherla" not in x[1]),
              ("  the name mid-sentence", lambda x: not x[0] and any(n in x[1] for n in ("Kocherla", "కొచ్చెర్ల", "कोचेर्ला"))),
              ("Noise only (false wakes)", lambda x: x[3] == "noise only")]
    day = dt.date.today().isoformat()
    lines = [f"# Wake check on synthetic voices ({day})", "",
             f"**Synthetic voices only** (KOCHERLA's installed Piper/VITS voices), heard by the real "
             f"whisper-{wake_model} wake model with the session's prompt and its {WAKE_HEAD_S:.0f}-second cut. "
             "Real voices, rooms and microphones are not measured here.", "",
             f"Second listen: whisper-{main_model}, run {second_runs} times, only when the first transcript "
             "sounded partly like the name.", "",
             "| | " + " | ".join(c for c, _ in cols) + " |", "|---|" + "---|" * len(cols)]
    for name, sel in groups:
        lines.append(f"| {name} | " + " | ".join(rate(sel, col) for _, col in cols) + " |")
    lines += ["", "## Every clip the new rules got wrong", "", "| Should wake | Said | Voice | Condition | Heard | Second listen |",
              "|---|---|---|---|---|---|"]
    for want, text, voice, cond, heard, heard2, _, ok, _ in rows:
        if bool(ok) != want:
            lines.append(f"| {'yes' if want else 'no'} | {text} | {voice} | {cond} | {heard} | {heard2} |")
    f = ROOT / "benchmarks" / "results" / f"wake-check-synthetic-{day}.md"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:len(groups) + 8]))
    print(f"\nReport: {f}")


if __name__ == "__main__":
    raise SystemExit(main())

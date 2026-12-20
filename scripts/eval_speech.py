"""Measure offline speech quality and speed on THIS machine.

Modes
-----
roundtrip (default): Piper speaks each reference sentence, Whisper transcribes it.
    Measures TTS/STT speed, language-ID accuracy and CER/WER. This is a
    SYNTHETIC proxy: clean TTS audio is easier than real human speech, and it
    measures TTS intelligibility and STT accuracy together.
recordings --dir D: real recordings. D contains <name>.wav files and a
    transcripts.tsv with lines "<name>.wav<TAB><lang><TAB><reference text>".
wake: synthetic wake-phrase positives/negatives through the wake pipeline.

Results are written to benchmarks/results/ as JSON + Markdown.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import platform
import statistics
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.config import get_settings  # noqa: E402
from backend.evaluation.metrics import cer, wer  # noqa: E402
from backend.speech.stt.whisper_stt import WhisperSTT, load_audio_file  # noqa: E402
from backend.speech.tts.piper_tts import PiperTTS, resample_pcm16  # noqa: E402
from backend.speech.wakeword import WAKE_PROMPT, match_wake  # noqa: E402

DATA = json.loads((ROOT / "benchmarks/datasets/speech_sentences.json").read_text(encoding="utf-8"))


def env_info() -> dict:
    import psutil

    return {"date": dt.datetime.now().isoformat(timespec="seconds"), "cpu": platform.processor(),
            "logical_cpus": psutil.cpu_count(), "ram_gb": round(psutil.virtual_memory().total / 1024**3, 1),
            "python": platform.python_version()}


def roundtrip(stt: WhisperSTT, tts: PiperTTS, size: str, langs: list[str], lang_models: bool = True) -> dict:
    rows = []
    for lang in langs:
        for ref in DATA[lang]:
            sp = tts.synthesize_sync(ref, lang=lang)
            audio = resample_pcm16(sp.pcm16, sp.sample_rate, 16000)
            auto = stt.transcribe_sync(audio, size, use_language_models=lang_models)  # language auto-detected
            forced = stt.transcribe_sync(audio, size, language=lang, use_language_models=lang_models)
            rows.append({
                "lang": lang, "ref": ref, "voice": sp.voice, "tts_rtf": round(sp.processing_s / sp.audio_s, 3),
                "audio_s": sp.audio_s, "auto_lang": auto.language, "auto_lang_ok": auto.language == lang,
                "hyp_auto": auto.text, "hyp_forced": forced.text,
                "cer_auto": round(cer(ref, auto.text), 3), "cer_forced": round(cer(ref, forced.text), 3),
                "wer_forced": round(wer(ref, forced.text), 3),
                "stt_rtf": forced.rtf, "stt_s": forced.processing_s, "stt_model_used": forced.model,
            })
            print(f"[{lang}] {forced.processing_s:5.2f}s cer={rows[-1]['cer_forced']:.2f} lang={auto.language} "
                  f"model={forced.model} | {forced.text}", flush=True)
    return {"mode": "roundtrip", "stt_model": size + ("+lang-models" if lang_models else ""), "rows": rows,
            "summary": summarize(rows)}


def recordings(stt: WhisperSTT, size: str, d: Path) -> dict:
    rows = []
    for line in (d / "transcripts.tsv").read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        name, lang, ref = line.split("\t", 2)
        audio = load_audio_file((d / name).read_bytes())
        auto = stt.transcribe_sync(audio, size)
        forced = stt.transcribe_sync(audio, size, language=lang)
        rows.append({"lang": lang, "ref": ref, "file": name, "auto_lang": auto.language,
                     "auto_lang_ok": auto.language == lang, "hyp_auto": auto.text, "hyp_forced": forced.text,
                     "cer_auto": round(cer(ref, auto.text), 3), "cer_forced": round(cer(ref, forced.text), 3),
                     "wer_forced": round(wer(ref, forced.text), 3), "stt_rtf": forced.rtf,
                     "stt_s": forced.processing_s, "audio_s": forced.audio_s})
        print(f"[{lang}] cer={rows[-1]['cer_forced']:.2f} | {forced.text}", flush=True)
    return {"mode": "recordings", "stt_model": size, "rows": rows, "summary": summarize(rows)}


def wake(stt: WhisperSTT, tts: PiperTTS, size: str) -> dict:
    rows = []
    for label, items in (("positive", DATA["wake_positive"]), ("negative", DATA["wake_negative"])):
        for text in items:
            for voice_lang in ("en", "te", "hi"):
                # Indic voices read the Latin phrase poorly, so give them native-script renderings.
                spoken = text if voice_lang == "en" else {
                    "te": text.replace("Hey Kocherla", "హే కొచ్చెర్ల").replace("Hi Kocherla", "హాయ్ కొచ్చెర్ల"),
                    "hi": text.replace("Hey Kocherla", "हे कोचेर्ला").replace("Hi Kocherla", "हाय कोचेर्ला"),
                }[voice_lang]
                if voice_lang != "en" and spoken == text:
                    continue  # negatives are only spoken by the English voice
                sp = tts.synthesize_sync(spoken, lang=voice_lang)
                audio = resample_pcm16(sp.pcm16, sp.sample_rate, 16000)
                tr = stt.transcribe_sync(audio, size, language="en", initial_prompt=WAKE_PROMPT)
                m = match_wake(tr.text)
                rows.append({"label": label, "voice_lang": voice_lang, "spoken": spoken, "heard": tr.text,
                             "matched": m.matched, "score": m.score, "stt_s": tr.processing_s})
                print(f"[{label}/{voice_lang}] matched={m.matched} heard={tr.text!r}", flush=True)
    pos = [r for r in rows if r["label"] == "positive"]
    neg = [r for r in rows if r["label"] == "negative"]
    return {"mode": "wake", "stt_model": size, "rows": rows, "summary": {
        "positives": len(pos), "detected": sum(r["matched"] for r in pos),
        "negatives": len(neg), "false_accepts": sum(r["matched"] for r in neg),
        "median_check_s": statistics.median(r["stt_s"] for r in rows)}}


def summarize(rows: list[dict]) -> dict:
    out = {}
    for lang in sorted({r["lang"] for r in rows}):
        rs = [r for r in rows if r["lang"] == lang]
        out[lang] = {
            "n": len(rs),
            "lang_id_accuracy": round(sum(r["auto_lang_ok"] for r in rs) / len(rs), 3),
            "cer_forced_mean": round(statistics.mean(r["cer_forced"] for r in rs), 3),
            "cer_auto_mean": round(statistics.mean(r["cer_auto"] for r in rs), 3),
            "wer_forced_mean": round(statistics.mean(r["wer_forced"] for r in rs), 3),
            "stt_rtf_median": round(statistics.median(r["stt_rtf"] for r in rs), 3),
            "stt_s_median": round(statistics.median(r["stt_s"] for r in rs), 3),
            **({"tts_rtf_median": round(statistics.median(r["tts_rtf"] for r in rs), 3)} if "tts_rtf" in rs[0] else {}),
        }
    return out


def to_markdown(res: dict, env: dict) -> str:
    lines = [f"# Speech evaluation ({res['mode']}, {res['stt_model']})", "", f"Run: {env['date']} on {env['cpu']} "
             f"({env['logical_cpus']} threads, {env['ram_gb']} GB RAM)", ""]
    if res["mode"] == "roundtrip":
        lines += ["> SYNTHETIC: Piper TTS audio transcribed by Whisper. Real human speech will score worse; "
                  "use `--mode recordings` for real accuracy.", ""]
    if res["mode"] == "wake":
        s = res["summary"]
        lines += [f"Detected {s['detected']}/{s['positives']} positives, {s['false_accepts']}/{s['negatives']} false accepts, "
                  f"median check {s['median_check_s']} s.", "", "| label | voice | spoken | heard | matched |", "|---|---|---|---|---|"]
        lines += [f"| {r['label']} | {r['voice_lang']} | {r['spoken']} | {r['heard']} | {r['matched']} |" for r in res["rows"]]
        return "\n".join(lines) + "\n"
    lines += ["| lang | n | lang-ID acc | CER (forced lang) | CER (auto lang) | WER (forced) | STT RTF | STT s | TTS RTF |",
              "|---|---|---|---|---|---|---|---|---|"]
    for lang, s in res["summary"].items():
        lines.append(f"| {lang} | {s['n']} | {s['lang_id_accuracy']:.0%} | {s['cer_forced_mean']:.3f} | {s['cer_auto_mean']:.3f} | "
                     f"{s['wer_forced_mean']:.3f} | {s['stt_rtf_median']} | {s['stt_s_median']} | {s.get('tts_rtf_median', '-')} |")
    lines += ["", "| lang | reference | transcript (forced) | CER |", "|---|---|---|---|"]
    lines += [f"| {r['lang']} | {r['ref']} | {r['hyp_forced']} | {r['cer_forced']} |" for r in res["rows"]]
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["roundtrip", "recordings", "wake"], default="roundtrip")
    ap.add_argument("--stt", default=None, help="whisper size, e.g. small / base / medium")
    ap.add_argument("--langs", default="en,te,hi")
    ap.add_argument("--dir", type=Path)
    ap.add_argument("--no-lang-models", action="store_true", help="disable language-specialised STT models")
    a = ap.parse_args()
    s = get_settings()
    stt = WhisperSTT(s.models_dir, s.stt_threads, s.stt_languages)
    tts = PiperTTS(s.models_dir, {"en": s.tts_voice_en, "te": s.tts_voice_te, "hi": s.tts_voice_hi})
    size = a.stt or (s.wake_stt_model if a.mode == "wake" else s.stt_model)
    t0 = time.perf_counter()
    if a.mode == "roundtrip":
        res = roundtrip(stt, tts, size, a.langs.split(","), not a.no_lang_models)
    elif a.mode == "recordings":
        res = recordings(stt, size, a.dir)
    else:
        res = wake(stt, tts, size)
    env = env_info()
    res["env"] = env
    res["total_s"] = round(time.perf_counter() - t0, 1)
    out = ROOT / "benchmarks" / "results"
    out.mkdir(parents=True, exist_ok=True)
    langs = "" if a.mode != "roundtrip" or a.langs == "en,te,hi" else "-" + a.langs.replace(",", "")
    stem = f"speech-{res['mode']}-{res['stt_model']}{langs}-{dt.date.today().isoformat()}"
    (out / f"{stem}.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / f"{stem}.md").write_text(to_markdown(res, env), encoding="utf-8")
    print(json.dumps(res["summary"], ensure_ascii=False, indent=2))
    print("wrote", out / f"{stem}.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

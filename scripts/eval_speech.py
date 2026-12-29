"""Measure offline speech quality and speed on THIS machine.

Modes
-----
roundtrip (default): Piper speaks each reference sentence, Whisper transcribes it.
    --set commands speaks the command benchmark instead (script-style entries of
    voice_commands.json) and also checks that each transcript still routes to the
    expected action. "app" columns time the path the app uses (fast language check
    with the light model, the conversation's language as the hint, then the
    transcription), with the app's own STT settings.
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


def command_set(limit: int) -> tuple[dict[str, list[str]], dict[str, dict]]:
    """Script-style commands per language (the TTS voices read native script), and what each
    must route to."""
    data = json.loads((ROOT / "benchmarks/datasets/voice_commands.json").read_text(encoding="utf-8"))
    texts: dict[str, list[str]] = {}
    expect: dict[str, dict] = {}
    for c in data["commands"]:
        if c.get("style") != "script" or c.get("expect") is None:
            continue
        lst = texts.setdefault(c["lang"], [])
        if len(lst) < limit:
            lst.append(c["text"])
            expect[c["text"]] = c["expect"]
    return texts, expect


def routes_to(text: str, expect: dict) -> bool:
    from backend.actions.router import RouteContext, route_rules

    it = route_rules(text, RouteContext())
    if it is None or it.kind != "tool":
        return False
    return it.tool == expect["tool"] and all(it.args.get(k) == v for k, v in expect.get("args", {}).items())


def roundtrip(stt: WhisperSTT, tts: PiperTTS, size: str, langs: list[str], lang_models: bool = True,
              app_stt: WhisperSTT | None = None, sentences: dict | None = None,
              expect: dict | None = None, hint_mode: str = "same") -> dict:
    rows = []
    sentences = sentences or DATA
    for lang in langs:
        for ref in sentences.get(lang, []):
            sp = tts.synthesize_sync(ref, lang=lang)
            audio = resample_pcm16(sp.pcm16, sp.sample_rate, 16000)
            auto = stt.transcribe_sync(audio, size, use_language_models=lang_models)  # language auto-detected
            forced = stt.transcribe_sync(audio, size, language=lang, use_language_models=lang_models)
            app_hint = {"same": lang, "none": None, "other": "en" if lang != "en" else "te"}[hint_mode]
            app = app_stt.transcribe_sync(audio, size, hint=app_hint) if app_stt else None
            extra = {}
            if app is not None:
                extra = {"hyp_app": app.text, "app_lang": app.language, "app_lang_ok": app.language == lang,
                         "cer_app": round(cer(ref, app.text), 3), "app_s": app.processing_s,
                         "app_model": app.model, "app_lid_model": app.language_model}
            if expect is not None and ref in expect:
                extra["route_ref_ok"] = routes_to(ref, expect[ref])
                extra["route_app_ok"] = routes_to(app.text if app else forced.text, expect[ref])
            rows.append({**extra,
                "lang": lang, "ref": ref, "voice": sp.voice, "tts_rtf": round(sp.processing_s / sp.audio_s, 3),
                "audio_s": sp.audio_s, "auto_lang": auto.language, "auto_lang_ok": auto.language == lang,
                "hyp_auto": auto.text, "hyp_forced": forced.text,
                "cer_auto": round(cer(ref, auto.text), 3), "cer_forced": round(cer(ref, forced.text), 3),
                "wer_forced": round(wer(ref, forced.text), 3),
                "stt_rtf": forced.rtf, "stt_s": forced.processing_s, "stt_model_used": forced.model,
            })
            print(f"[{lang}] forced {forced.processing_s:5.2f}s" + (f" app {app.processing_s:5.2f}s" if app else "")
                  + f" cer={rows[-1]['cer_forced']:.2f} lang={auto.language} model={forced.model}"
                  + (f" route={'ok' if extra.get('route_app_ok') else 'WRONG'}" if 'route_app_ok' in extra else "")
                  + f" | {app.text if app else forced.text}", flush=True)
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
        if "app_s" in rs[0]:
            out[lang].update({
                "app_s_median": round(statistics.median(r["app_s"] for r in rs), 3),
                "app_s_max": round(max(r["app_s"] for r in rs), 3),
                "app_lang_id_accuracy": round(sum(r["app_lang_ok"] for r in rs) / len(rs), 3),
                "cer_app_mean": round(statistics.mean(r["cer_app"] for r in rs), 3),
                "audio_s_median": round(statistics.median(r["audio_s"] for r in rs), 3),
            })
        if "route_app_ok" in rs[0]:
            out[lang].update({"route_ref_ok": sum(r["route_ref_ok"] for r in rs),
                              "route_app_ok": sum(r["route_app_ok"] for r in rs)})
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
    if res["rows"] and "app_s" in res["rows"][0]:
        lines += ["", f"App path (the app's STT settings: {res.get('app_config')}; hint = the conversation's "
                  "language: same / other (a language switch) / none):", "",
                  "| lang | n | audio s (median) | app STT s (median) | app STT s (max) | lang-ID acc | CER | routes right |",
                  "|---|---|---|---|---|---|---|---|"]
        for lang, s in res["summary"].items():
            routes = f"{s['route_app_ok']}/{s['n']} (text itself: {s['route_ref_ok']}/{s['n']})" if "route_app_ok" in s else "-"
            lines.append(f"| {lang} | {s['n']} | {s['audio_s_median']} | {s['app_s_median']} | {s['app_s_max']} | "
                         f"{s['app_lang_id_accuracy']:.0%} | {s['cer_app_mean']:.3f} | {routes} |")
    lines += ["", "| lang | reference | transcript (forced) | transcript (app) | CER | app s |", "|---|---|---|---|---|---|"]
    lines += [f"| {r['lang']} | {r['ref']} | {r['hyp_forced']} | {r.get('hyp_app', '-')} | {r['cer_forced']} | "
              f"{r.get('app_s', '-')} |" for r in res["rows"]]
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["roundtrip", "recordings", "wake"], default="roundtrip")
    ap.add_argument("--stt", default=None, help="whisper size, e.g. small / base / medium")
    ap.add_argument("--langs", default="en,te,hi")
    ap.add_argument("--dir", type=Path)
    ap.add_argument("--no-lang-models", action="store_true", help="disable language-specialised STT models")
    ap.add_argument("--set", choices=["sentences", "commands"], default="sentences")
    ap.add_argument("--limit", type=int, default=12, help="commands per language (--set commands)")
    ap.add_argument("--label", default="", help="added to the result file name, e.g. baseline")
    ap.add_argument("--hint", choices=["same", "other", "none"], default="same",
                    help="app path: the conversation's language is the spoken one (same), another (other: a switch), or unknown")
    a = ap.parse_args()
    s = get_settings()
    stt = WhisperSTT(s.models_dir, s.stt_threads, s.stt_languages)
    tts = PiperTTS(s.models_dir, {"en": s.tts_voice_en, "te": s.tts_voice_te, "hi": s.tts_voice_hi})
    size = a.stt or (s.wake_stt_model if a.mode == "wake" else s.stt_model)
    t0 = time.perf_counter()
    if a.mode == "roundtrip":
        # the app's own configuration (services.py), for the "app" columns
        app_stt = WhisperSTT(s.models_dir, s.stt_threads, s.stt_languages, lid_model=s.stt_lid_model or None,
                             lid_threshold=s.stt_lid_threshold, lid_trusted=tuple(s.stt_lid_trusted), lid_unsure=s.stt_lid_unsure)
        sentences, expect = command_set(a.limit) if a.set == "commands" else (None, None)
        res = roundtrip(stt, tts, size, a.langs.split(","), not a.no_lang_models, app_stt, sentences, expect, a.hint)
        res["set"] = a.set
        res["app_config"] = {"stt_threads": s.stt_threads, "lid_model": s.stt_lid_model,
                             "lid_threshold": s.stt_lid_threshold, "lid_unsure": s.stt_lid_unsure, "hint": a.hint}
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
    tag = ("-commands" if res.get("set") == "commands" else "") + (f"-{a.label}" if a.label else "")
    stem = f"speech-{res['mode']}-{res['stt_model']}{langs}{tag}-{dt.date.today().isoformat()}"
    (out / f"{stem}.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / f"{stem}.md").write_text(to_markdown(res, env), encoding="utf-8")
    print(json.dumps(res["summary"], ensure_ascii=False, indent=2))
    print("wrote", out / f"{stem}.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

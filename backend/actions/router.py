"""Intent router: text -> action intent, or None for ordinary conversation.

Order:
0. While a call rings on the paired phone: "answer it", "cut it", "who is it" (backend/phone); while it rings because it
   is looked for: "stop", "found it". Then "reply ..." to a
   message on the phone: all the words after it are the message, so they are no command of their own. Then the
   security commands: "stop all automations", "disconnect this device" (backend/security/intents.py).
1. Core intents (backend/voice/intents.py): stop, yes/no, remember, notes, reminders, time,
   weather, calculator, open app.
2. Routine triggers ("good morning", "coding mode on", "స్టడీ మోడ్ ఆన్ చేయి"). Then small talk: an utterance
   that is only greetings ("hi", "how are you", "thank you", "bye", "happy Diwali") gets a fixed reply
   (backend/voice/greetings.py).
3. Device command rules (backend/actions/commands.py).
4. Multi-step commands joined by "and / then / aur / ఆ తర్వాత": every part must match a rule.
5. Optional local-LLM classifier, for short command-like texts that no rule matched. It uses the
   local Ollama model with a JSON-schema constrained output ("structured outputs") listing the
   action schemas, and its choice is validated by the action engine like any other call.
   It never runs for questions or long texts, so conversation is not slowed down.
"""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field

import httpx

from ..phone.find import rung_intent
from ..phone.intents import active_call_intent, call_command, phone_intent, ringing_intent
from ..phone.reply import loose_reply, reply_intent
from ..security.intents import security_intent
from ..voice.greetings import small_talk_intent
from ..voice.intents import Intent, parse_intent
from ..youtube.intents import youtube_intent
from .commands import QUESTION, parse_command
from .routines import match_routine

SPLIT = re.compile(r"\s*(?:,?\s*\band then\b|,?\s*\bthen\b|,?\s*\band also\b|,?\s*\band\b|\baur phir\b|\baur\b|"
                   r"\btarvata\b|(?<!\w)ఆ\s*తర్వాత(?!\w)|(?<!\w)తర్వాత(?!\w)|(?<!\w)ఇంకా(?!\w)|(?<!\w)और(?!\w)|"
                   r"(?<!\w)फिर(?!\w))\s*", re.I)
ACTION_HINT = re.compile(
    r"\b(open|launch|play|close|quit|set|turn|start|stop|pause|resume|skip|increase|decrease|raise|lower|mute|"
    r"unmute|search|show|put|switch|volume|sound|music|song|songs|timer|alarm|youtube|spotify|routine|mode|"
    r"brightness|screen|dim|task|tasks|todo|google|news|headlines|varthalu|khabar|gmail|inbox|whatsapp|"
    r"swiggy|zomato|blinkit|instamart|zepto|flashlight|torch|"
    r"pettu|cheyyi|chey|karo|kar do|chalao|lagao|bajao|band|kholo|penchu|tagginchu|aapu|vinipinchu)\b|"
    r"పెట్టు|చేయి|చెయ్యి|తెరువు|పెంచు|తగ్గించు|ఆపు|మూసేయి|వినిపించు|ఓపెన్|ప్లే|"
    r"करो|चलाओ|लगाओ|बजाओ|खोलो|बढ़ाओ|घटाओ|बंद|प्ले", re.I)
LLM_MAX_WORDS = 14
# Narration and comparisons mention actions without asking for them: "my friend told me to open...",
# "which is better, spotify or youtube?" (both became wrong actions in the 2026-12-20 benchmark)
NARRATIVE = re.compile(r"\b(told|said|says|asked|wanted|watched|played|opened|yesterday|which|better|or|than|"
                       r"friend|someone|he|she|they|cheppadu|chesadu|kaha|bola)\b|\?", re.I)


@dataclass
class RouteContext:
    routines: list[dict] = field(default_factory=list)
    player_active: bool = False
    player_paused: bool = False
    phone_ringing: bool = False  # a call rings on the paired phone: "answer it", "cut it", "who is it"
    phone_active: bool = False  # a call is on: "cut it" ends it
    phone_rung: bool = False  # it rings because it is looked for ("where's my phone?"): "stop", "found it"
    phone: bool = False  # a phone is, or was, connected: "reply ..." is about its messages
    chats: tuple[str, ...] = ()  # the chats that were read out in the last minutes
    chat_just_read: bool = False  # ... and one a moment ago: "tell him ..." answers it
    devices: tuple[str, ...] = ()  # names of the paired devices: "disconnect Suhith's iPad"
    youtube: str = ""  # YouTube in the browser: "front" (the page being looked at), "open" (in another window) or ""


# Actions whose free-text argument may itself contain "and" ("play tom and jerry on youtube")
QUERY_TOOLS = {"media_play", "youtube_open", "youtube_play", "spotify_open", "web_search", "task_add", "news",
               "whatsapp_send", "type_text", "email_draft", "shop_search", "phone_media", "web_read", "web_list", "github_search", "youtube_channel"}


_YT_STEPS = {"youtube_open", "youtube_play", "youtube_pick", "youtube_go", "youtube_channel", "youtube_control"}


def _youtube(ctx: RouteContext) -> str:
    """While KOCHERLA plays its own music, "pause" and "next" are about that, not about the page."""
    return "open" if ctx.youtube and ctx.player_active else ctx.youtube


_ALSO_ON_PHONE = {"media_play", "media_control", "set_alarm", "set_timer"}


def _multi(text: str, ctx: RouteContext) -> Intent | None:
    parts = [p for p in SPLIT.split(text) if p and p.strip()]
    if len(parts) < 2:
        return None
    steps = []
    for p in parts:
        # "open youtube and search for X": what follows is about the page that has just been opened
        s = youtube_intent(p, "front" if steps and steps[-1]["tool"] in _YT_STEPS else _youtube(ctx))
        s = s or parse_intent(p) or parse_command(p, ctx.player_active, ctx.player_paused)
        if s and steps and steps[-1]["tool"] == "phone_open_app" and s.tool in _ALSO_ON_PHONE:
            # "open youtube on my phone and play music": the music is on the phone too
            s = phone_intent(p + " on my phone") or s
        if s is None or s.kind != "tool":
            return None
        steps.append({"tool": s.tool, "args": s.args})
    # "open youtube, then play X": the song is for YouTube, not the local music folder
    merged: list[dict] = []
    for st in steps:
        prev = merged[-1] if merged else None
        if (prev and prev["tool"] == "youtube_open" and not prev["args"].get("query")
                and st["tool"] == "media_play"):
            from .commands import _default_song_query

            merged[-1] = {"tool": "youtube_play", "args": {"query": st["args"].get("query") or _default_song_query(text)}}
            continue
        if prev and prev["tool"] == "youtube_open":
            first = st["tool"] == "youtube_control" and st["args"]["action"] == "play" or st["tool"] == "youtube_pick" and st["args"].get("number") == 1
            if not prev["args"].get("query") and st["tool"] in _YT_STEPS:  # it opens YouTube itself
                merged[-1] = st
                continue
            if prev["args"].get("query") and first:  # "search youtube for X and play it"
                merged[-1] = {"tool": "youtube_play", "args": prev["args"]}
                continue
        # "open notepad and type hello", "switch to chrome and press ctrl t": into that app
        if (prev and prev["tool"] in ("open_app", "window_focus") and st["tool"] in ("type_text", "press_keys")
                and not st["args"].get("app")):
            st = {"tool": st["tool"], "args": {**st["args"], "app": prev["args"].get("app", "")}}
        merged.append(st)
    if len(merged) == 1:  # "open youtube and go to my history" is one thing
        return Intent("tool", merged[0]["tool"], merged[0]["args"])
    return Intent("multi", args={"steps": merged})


def route_rules(text: str, ctx: RouteContext) -> Intent | None:
    """Deterministic routing only (no model)."""
    if ctx.phone_ringing and (ring := call_command(text, True) or ringing_intent(text)):
        return ring
    if ctx.phone_active and (end := call_command(text, False) or active_call_intent(text)):
        return end
    if ctx.phone_rung and (found := rung_intent(text)):
        return found
    if (ctx.phone or ctx.chats) and (answer := reply_intent(text, ctx.chats, ctx.chat_just_read, ctx.phone)):
        return answer
    if not text.lower().lstrip().startswith("type ") and (sec := security_intent(text, ctx.devices)):
        return sec  # before "stop ...", "open ..." and the phone: these words mean the whole of KOCHERLA
    it = youtube_intent(text, _youtube(ctx)) or parse_intent(text)
    if it is not None and it.kind != "tool":
        return it  # stop / yes / no / remember
    if it is None:
        r = match_routine(text, ctx.routines)
        if r is not None:
            return Intent("tool", "run_routine", {"routine": r["id"]})
        if talk := small_talk_intent(text):
            return talk  # "hi", "thank you", "bye": answered at once, without the local model
        it = parse_command(text, ctx.player_active, ctx.player_paused)
    multi = _multi(text, ctx)
    # Prefer the multi-step reading when it includes a non-search step:
    # "set volume to 30 and play some music", but not "play tom and jerry on youtube".
    if multi is not None and (it is None or multi.kind == "tool" and it.tool == "youtube_open"
                              or any(s["tool"] not in QUERY_TOOLS for s in multi.args.get("steps", []))):
        return multi
    return it or (loose_reply(text, ctx.chats) if ctx.chat_just_read else None)


def looks_like_command(text: str) -> bool:
    words = text.split()
    return (0 < len(words) <= LLM_MAX_WORDS and bool(ACTION_HINT.search(text)) and not QUESTION.search(text)
            and not NARRATIVE.search(text))


SYSTEM = """You map one spoken command to one action for KOCHERLA, a voice assistant on a Windows laptop.
Commands may be English, Telugu, Hindi, romanised Telugu/Hindi, or a mix.
Choose "none" if the text is conversation, a question, or does not clearly ask for one of the actions.
Use only the listed actions and arguments. Leave out arguments you are not sure about.
Actions:
{actions}
Examples:
"naaku manchi melody songs vinipinchu" -> {{"tool": "media_play", "args": {{"query": "melody"}}}}
"konchem sound penchu" -> {{"tool": "volume_change", "args": {{"delta": 10}}}}
"vs code ni close cheyyi" -> {{"tool": "close_app", "args": {{"app": "vscode"}}}}
"गाना थोड़ी देर रोक दो" -> {{"tool": "media_control", "args": {{"action": "pause"}}}}
"what do you think about music?" -> {{"tool": "none", "args": {{}}}}"""


class LLMRouter:
    """Classifies command-like text with the local model (structured JSON output)."""

    def __init__(self, ollama_url: str, model_fn, specs_fn, num_ctx: int = 4096, keep_alive: str = "10m",
                 timeout_s: float = 20.0, num_threads: int | None = None) -> None:
        self.url = ollama_url.rstrip("/")
        self.model_fn = model_fn
        self.specs_fn = specs_fn
        self.num_ctx = num_ctx
        # Must match the reply's num_thread, or Ollama reloads the model twice per turn
        # (once for this call, once for the reply).
        self.num_threads = num_threads
        self.keep_alive = keep_alive
        self.timeout_s = timeout_s
        self.last: dict = {}

    def _prompt(self, specs: list[dict]) -> str:
        lines = []
        for s in specs:
            props = s["parameters"]["properties"]
            args = ", ".join(f"{k}: {v.get('type')}" + (f" one of {v['enum']}" if "enum" in v else "")
                             for k, v in props.items())
            lines.append(f"- {s['name']}({args}): {s['description']}")
        return SYSTEM.format(actions="\n".join(lines))

    async def classify(self, text: str) -> Intent | None:
        specs = self.specs_fn()
        schema = {"type": "object", "properties": {
            "tool": {"type": "string", "enum": [s["name"] for s in specs] + ["none"]},
            "args": {"type": "object"}}, "required": ["tool", "args"]}
        body = {"model": self.model_fn(), "stream": False, "format": schema, "keep_alive": self.keep_alive,
                "messages": [{"role": "system", "content": self._prompt(specs)}, {"role": "user", "content": text}],
                "options": {"temperature": 0, "num_predict": 96, "num_ctx": self.num_ctx,
                            **({"num_thread": self.num_threads} if self.num_threads else {})}}
        if "qwen3" in body["model"]:
            body["think"] = False
        t0 = time.perf_counter()
        from ..inference.base import shared_ssl_context

        async with httpx.AsyncClient(timeout=self.timeout_s, verify=shared_ssl_context()) as c:
            r = await c.post(f"{self.url}/api/chat", json=body)
            r.raise_for_status()
            content = r.json().get("message", {}).get("content", "")
        self.last = {"text": text, "raw": content, "latency_s": round(time.perf_counter() - t0, 3)}
        try:
            data = json.loads(content)
        except json.JSONDecodeError:
            return None
        tool, args = data.get("tool"), data.get("args") or {}
        if tool in (None, "none") or not isinstance(args, dict):
            return None
        return Intent("tool", tool, args)


async def route(text: str, ctx: RouteContext, llm: LLMRouter | None = None) -> tuple[Intent | None, str]:
    """Returns (intent, how): how is "rules", "llm" or "none"."""
    it = route_rules(text, ctx)
    if it is not None:
        return it, "rules"
    if llm is not None and looks_like_command(text):
        try:
            it = await llm.classify(text)
        except Exception:  # noqa: BLE001 - model unavailable: treat as conversation
            it = None
        if it is not None:
            return it, "llm"
    return None, "none"

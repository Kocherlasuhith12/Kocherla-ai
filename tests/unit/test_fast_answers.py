"""Answers of the AI model that start sooner (docs/voice-latency.md, 31 December 2026): what the engine has
read is kept and read ahead, speech-to-text starts in the pause that ends a question, and the first words are
spoken before the whole sentence is there. No engine, speech model or microphone runs here."""
import asyncio
import datetime as dt
import json
import time
import types

import httpx
import numpy as np
import pytest

from backend.config import Settings
from backend.inference import llamacpp_server as ls
from backend.inference.base import ChatMessage, GenerationOptions, InferenceProvider
from backend.inference.providers import openai_compat
from backend.inference.providers.openai_compat import OpenAICompatProvider, build_openai_compat_providers
from backend.inference.router.router import InferenceRouter, RouteDecision, StreamChunk
from backend.memory.store import Store
from backend.multilingual.policy import build_system_prompt, clock_line, question_with, time_note
from backend.speech.segmenter import SentenceSegmenter, ends_sentence
from backend.speech.tts.piper_tts import trim_silence
from backend.speech.vad import FRAME, SR, EndpointConfig, Endpointer
from backend.voice import session as vs
from backend.voice.session import VoiceSession, trim_history

SYS, U, A = (lambda t: ChatMessage("system", t)), (lambda t: ChatMessage("user", t)), (lambda t: ChatMessage("assistant", t))


# -- the engine's settings ---------------------------------------------------------------------

@pytest.mark.parametrize("variant", ["vulkan", "cpu"])
def test_the_engine_keeps_what_it_has_read_and_refuses_web_pages(variant):
    cmd = ls.build_command("s.exe", "m.gguf", "m", "127.0.0.1", 8080, variant=variant, threads=8, ctx=4096)
    assert "--swa-full" in cmd
    assert cmd[cmd.index("--cache-ram") + 1] == "0"
    # the English and Telugu instructions share about a third of their text: they must not share a slot
    assert 0.4 < float(cmd[cmd.index("-sps") + 1]) < 0.9
    assert cmd[cmd.index("--cors-origins") + 1] == "localhost"


# -- reading ahead -------------------------------------------------------------------------------

class Engine:
    """llama-server's side: records the requests; a prompt read ahead takes ``read_s``."""

    def __init__(self, monkeypatch, read_s=0.0, status=200):
        self.bodies, self.events, self.read_s, self.status = [], [], read_s, status
        self.p = OpenAICompatProvider("llamacpp", "http://127.0.0.1:8080/v1")
        self.p.sleeper = types.SimpleNamespace(asleep=False, wake=self._awake, touch=lambda: None)
        monkeypatch.setattr(self.p, "_client", lambda: httpx.AsyncClient(
            base_url=self.p.base_url, transport=httpx.MockTransport(self.handle)))

    async def _awake(self):
        return False

    async def handle(self, req):
        body = json.loads(req.content)
        self.bodies.append(body)
        if body.get("stream"):
            self.events.append("question")
            last = {"choices": [], "usage": {"prompt_tokens": 320, "completion_tokens": 5,
                                             "prompt_tokens_details": {"cached_tokens": 307}}}
            sse = 'data: {"choices":[{"delta":{"content":"Hi"}}]}\n\ndata: ' + json.dumps(last) + "\n\ndata: [DONE]\n\n"
            return httpx.Response(200, text=sse, headers={"content-type": "text/event-stream"})
        self.events.append("reading")
        try:
            await asyncio.sleep(self.read_s)
        except asyncio.CancelledError:
            self.events.append("stopped")
            raise
        self.events.append("read")
        return httpx.Response(self.status, json={"choices": [{"message": {"content": "."}}]})

    async def ask(self, msgs, model="gemma3:4b"):
        return [c async for c in self.p.stream_generate(model, msgs, GenerationOptions(), "r")]


START = [SYS("instructions"), U("Why is the sky blue?"), A("Light scatters.")]


def test_reading_ahead_sends_everything_but_the_question(monkeypatch):
    e = Engine(monkeypatch)
    assert asyncio.run(e.p.prime("gemma3:4b", START)) is True
    body = e.bodies[0]
    assert [m["content"] for m in body["messages"]] == ["instructions", "Why is the sky blue?", "Light scatters.", "."]
    assert [m["role"] for m in body["messages"]] == ["system", "user", "assistant", "user"]
    assert body["max_tokens"] == 1 and not body.get("stream")


def test_a_question_waits_for_its_own_prompt_to_be_read(monkeypatch):
    e = Engine(monkeypatch, read_s=0.05)

    async def go():
        ahead = asyncio.create_task(e.p.prime("gemma3:4b", START))
        await asyncio.sleep(0.01)
        chunks = await e.ask([*START, U("And at night?")])
        assert await ahead is True
        return chunks

    chunks = asyncio.run(go())
    assert e.events == ["reading", "read", "question"]  # not both at once: that would read it twice
    assert chunks[-1].metrics["cached_tokens"] == 307 and chunks[-1].metrics["ttft_s"] >= 0.03  # the wait counts


@pytest.mark.parametrize("model,msgs", [("gemma3:4b", [SYS("Telugu instructions"), U("వర్షం ఎందుకు పడుతుంది?")]),
                                        ("other:1b", [*START, U("And at night?")])])
def test_reading_another_prompt_is_stopped_for_a_question(monkeypatch, model, msgs):
    e = Engine(monkeypatch, read_s=5.0)

    async def go():
        ahead = asyncio.create_task(e.p.prime("gemma3:4b", START))
        await asyncio.sleep(0.01)
        t0 = time.perf_counter()
        await e.ask(msgs, model)
        assert time.perf_counter() - t0 < 1.0
        assert await ahead is False  # and whoever asked for it is told, not cancelled

    asyncio.run(go())
    assert e.events[0] == "reading" and set(e.events[1:]) == {"stopped", "question"}


def test_a_newer_prompt_replaces_the_one_being_read_and_the_same_one_is_read_once(monkeypatch):
    e = Engine(monkeypatch, read_s=0.05)

    async def go():
        a = asyncio.create_task(e.p.prime("m", START))
        b = asyncio.create_task(e.p.prime("m", list(START)))
        await asyncio.sleep(0.01)
        c = asyncio.create_task(e.p.prime("m", START[:1]))
        return await asyncio.gather(a, b, c)

    assert asyncio.run(go()) == [False, False, True]
    assert e.events == ["reading", "stopped", "reading", "read"] or e.events == ["reading", "reading", "stopped", "read"]
    assert e.p._ahead is None


def test_a_question_does_not_wait_for_ever(monkeypatch):
    monkeypatch.setattr(openai_compat, "AHEAD_WAIT_S", 0.05)
    e = Engine(monkeypatch, read_s=5.0)

    async def go():
        ahead = asyncio.create_task(e.p.prime("gemma3:4b", START))
        await asyncio.sleep(0.01)
        chunks = await e.ask([*START, U("And at night?")])
        ahead.cancel()
        return chunks

    assert asyncio.run(go())[0].text == "Hi"


def test_only_the_engine_kocherla_starts_itself_reads_ahead(monkeypatch):
    e = Engine(monkeypatch)
    e.p.sleeper.asleep = True  # stopped to save memory: not started for this
    assert asyncio.run(e.p.prime("m", START)) is False
    e.p.sleeper = None  # started by hand: it may not keep what it reads
    assert asyncio.run(e.p.prime("m", START)) is False
    assert e.bodies == []
    assert all(p.sleeper is None for p in build_openai_compat_providers(Settings()))
    assert asyncio.run(InferenceProvider.prime(e.p, "m", START)) is False  # the default for other engines


def test_an_engine_that_fails_to_read_ahead_says_so_and_still_answers(monkeypatch):
    e = Engine(monkeypatch, status=500)

    async def go():
        assert await e.p.prime("m", START) is False
        return await e.ask([*START, U("And at night?")])

    assert asyncio.run(go())[0].text == "Hi"


def test_the_router_reads_ahead_in_the_engine_that_would_answer():
    seen = []

    class P(InferenceProvider):
        name = "llamacpp"

        async def prime(self, model, messages):
            seen.append((model, messages))
            return True

        async def health_check(self): ...
        async def list_models(self): ...
        def stream_generate(self, *a): ...

    r = InferenceRouter([P()], "llamacpp", "gemma3:4b")

    async def decide(provider, model, allow_fallback=False):
        return RouteDecision("llamacpp", model or "gemma3:4b", "default")

    r.decide = decide
    assert asyncio.run(r.prime(START)) is True and seen == [("gemma3:4b", START)]


# -- instructions that stay the same ---------------------------------------------------------------

DAY = dt.datetime(2026, 12, 31, 9, 0)


@pytest.mark.parametrize("lang", ["en", "te", "hi"])
@pytest.mark.parametrize("voice", [True, False])
def test_the_instructions_do_not_change_from_minute_to_minute(lang, voice):
    at = [build_system_prompt(lang, "native", voice, ["Likes tea"], now=DAY + dt.timedelta(minutes=m)) for m in (0, 1, 170)]
    assert at[0] == at[1] == at[2]
    assert build_system_prompt(lang, "native", voice, ["Likes tea"], now=DAY + dt.timedelta(hours=4)) != at[0]


@pytest.mark.parametrize("hour,part", [(4, "night"), (5, "morning"), (11, "morning"), (12, "afternoon"), (16, "afternoon"),
                                       (17, "evening"), (20, "evening"), (21, "night"), (23, "night")])
def test_the_date_and_part_of_the_day_are_known(hour, part):
    line = clock_line(DAY.replace(hour=hour))
    assert "Thursday, 31 December 2026" in line and f"it is {part}." in line and ":" not in line.split("only:")[1]


@pytest.mark.parametrize("text", ["How long until 5 pm?", "Is it too late to call my mother?", "What should I do now?", "Shall we meet at 7:30?",
                                  "how many hours are left today", "రాత్రి పదికి ఇంకా ఎంత టైమ్ ఉంది?", "ఇప్పుడు ఏం చేయాలి?", "इतनी देर हो गई, अब क्या करूँ?",
                                  "ippudu em cheyali", "abhi kya karun", "a meeting at 9am tomorrow"])
def test_questions_about_time_get_the_time(text):
    note = time_note(text, DAY.replace(hour=18, minute=5))
    assert "6:05 PM" in note
    assert question_with(text, note).endswith("\n\n" + text)


@pytest.mark.parametrize("text", ["Why is the sky blue?", "Tell me a joke.", "I am happy", "వర్షం ఎందుకు పడుతుంది?", "बारिश क्यों होती है?", "What is AM radio?"])
def test_other_questions_do_not(text):
    assert time_note(text, DAY) is None
    assert question_with(text, None, None) == text


# -- memories -----------------------------------------------------------------------------------------

def test_the_memory_list_does_not_depend_on_the_question(tmp_path):
    s = Store(tmp_path / "t.db")
    for i in range(20):
        s.add_memory(f"fact number {i} about " + ("cricket" if i == 2 else "tea"))
    s.add_memory("likes short answers", category="preference")
    steady = s.steady_memories()
    assert steady[0] == "likes short answers" and steady[1:4] == [f"fact number {i} about tea" for i in (19, 18, 17)]
    assert len(steady) == 12 and s.steady_memories() == steady
    # a store larger than that: what matches the question comes with the question
    assert s.matching_memories("tell me about cricket", steady)[0] == "fact number 2 about cricket"
    assert s.matching_memories("tell me about tea", steady) and not set(s.matching_memories("tea", steady)) & set(steady)
    assert s.matching_memories("", steady) == []


def test_a_small_store_is_read_once_and_long_memories_are_limited(tmp_path):
    s = Store(tmp_path / "t.db")
    assert s.steady_memories() == [] == s.matching_memories("tea", [])
    for t in ("a" * 1400, "b" * 1400, "short one"):
        s.add_memory(t)
    assert s.steady_memories() == ["short one", "b" * 1400]  # newest first, about 1500 letters
    s2 = Store(tmp_path / "u.db")
    s2.add_memory("x" * 4000)
    assert s2.steady_memories() == ["x" * 4000]  # one long memory is still used
    s2.add_memory("x" * 4000)
    assert len(s2.steady_memories()) == 1 and s2.matching_memories("x" * 4000, s2.steady_memories()) == []


# -- the conversation -----------------------------------------------------------------------------------

def _turns(n, size=20):
    return [m for i in range(n) for m in (U(f"q{i} " + "a" * size), A(f"a{i} " + "b" * size))]


def test_old_turns_are_dropped_in_groups():
    h, sizes = [], []
    for i in range(30):
        h += [U(f"q{i}"), A(f"a{i}")]
        trim_history(h)
        sizes.append(len(h) // 2)
        assert h[-2].content == f"q{i}" and h[0].role == "user"
    assert min(sizes[5:]) == vs.MAX_HISTORY_TURNS and max(sizes) == vs.HISTORY_GROW_TURNS
    assert sum(a > b for a, b in zip(sizes, sizes[1:])) <= 5  # the start changes about every fifth question, not every one


def test_long_answers_are_dropped_sooner_but_never_below_six():
    h = _turns(7, size=800)  # about 2800 tokens
    trim_history(h)
    assert len(h) == 12 and h[0].content.startswith("q1 ")
    h = _turns(6, size=2000)
    trim_history(h)
    assert len(h) == 12
    te = [m for i in range(7) for m in (U("వ" * 200), A("వ" * 300))]  # Telugu takes about twice the tokens
    trim_history(te)
    assert len(te) == 12


# -- a pause, long before the turn ends ------------------------------------------------------------------

def _push(ep, probs):
    out = []
    for i, p in enumerate(probs):
        out += [(i, k, a) for k, a in ep.push(np.zeros(FRAME, dtype=np.float32), p)]
    return out


def test_the_detector_reports_a_pause_and_still_waits_for_the_full_second():
    ep = Endpointer(EndpointConfig(pause_ms=290))
    ev = _push(ep, [0.9] * 40 + [0.1] * 40)
    assert [k for _, k, _ in ev] == ["start", "pause", "end"]
    pause_at, end_at = (ev[1][0] - 39) * FRAME / SR, (ev[2][0] - 39) * FRAME / SR
    assert 0.25 <= pause_at <= 0.3 and end_at >= 0.99
    assert len(ev[2][2]) - len(ev[1][2]) == ev[2][0] * FRAME - ev[1][0] * FRAME  # the same recording, but for the silence
    assert ep.paused and ep.last_silence_s >= 0.99


def test_going_on_after_a_pause_gives_a_new_one():
    ep = Endpointer(EndpointConfig(pause_ms=290))
    ev = _push(ep, [0.9] * 20 + [0.1] * 15 + [0.9] * 20 + [0.1] * 40)
    assert [k for _, k, _ in ev] == ["start", "pause", "pause", "end"]
    assert len(ev[2][2]) > len(ev[1][2])


def test_a_recording_that_is_too_long_did_not_end_in_a_pause():
    ep = Endpointer(EndpointConfig(pause_ms=290, max_utterance_s=2.0))
    ev = _push(ep, [0.9] * 20 + [0.1] * 12 + [0.9] * 60)
    assert [k for _, k, _ in ev][:3] == ["start", "pause", "end"] and ep.paused is False


def test_no_pause_is_reported_unless_asked_for():
    assert [k for _, k, _ in _push(Endpointer(EndpointConfig()), [0.9] * 40 + [0.1] * 40)] == ["start", "end"]
    ep = Endpointer(EndpointConfig(pause_ms=290))
    ep.force_start()  # push-to-talk: the button says when it is over
    assert _push(ep, [0.9] * 20 + [0.1] * 40) == [] and ep.force_end() is not None and not ep.paused


# -- the first words of a reply ------------------------------------------------------------------------------

def _pieces(text, hurry=True):
    """The pieces of a reply that arrives word by word; only the first one is in a hurry."""
    s, out = SentenceSegmenter(), []
    for w in text.replace(" ", "\0 ").split("\0"):
        out += s.feed(w, hurry and not out)
    return out + ([t] if (t := s.flush()) else [])


@pytest.mark.parametrize("text,first", [
    ("The sea is salty because over millions of years, rain washed minerals into it.", "The sea is salty"),
    ("Cats sleep to save energy. They are hunters.", "Cats sleep to save energy."),
    ("The moon has no air, so nothing burns up in it.", "The moon has no air,"),
    ("Yes, the sky is blue because light scatters.", "Yes, the sky is blue"),  # "Yes," alone is too short
    ("It lasts for a while but then it stops.", "It lasts for a while"),
    ("Drink water even if you are not thirsty, in small sips.", "Drink water even if you are not thirsty,"),
    ("Dr. Smith lives 3.5 km away, near a lake.", "Dr. Smith lives 3.5 km away,"),
    ("వర్షం రావడానికి గల కారణం ఏమిటంటే, గాలిలో నీటి ఆవిరి ఉంటుంది.", "వర్షం రావడానికి గల కారణం ఏమిటంటే,"),
    ("ఫోన్ పక్కన పెట్టు కానీ పుస్తకం చదువు.", "ఫోన్ పక్కన పెట్టు"),
    ("बारिश तब होती है जब बादल ठंडे होते हैं।", "बारिश तब होती है"),
    # a long first sentence with none of those: up to the end of a phrase, once there are about 2 s to hear
    ("The moon is slowly moving away from Earth at a rate of 4 cm a year.", "The moon is slowly moving away from Earth"),
    ("Try associating the person’s name with a distinctive feature.", "Try associating the person’s name"),
    ("Most of the food people eat today comes from farms that are far away.", "Most of the food people eat today comes"),
])
def test_the_first_piece_may_be_part_of_a_sentence(text, first):
    pieces = _pieces(text)
    assert pieces[0] == first
    assert " ".join(pieces) == text  # nothing lost, nothing said twice
    whole = _pieces(text, hurry=False)
    assert len(whole[0]) >= len(first) and ends_sentence(whole[0])


@pytest.mark.parametrize("text", ["Walk with a friend after dinner.", "Bees make honey from the nectar."])
def test_a_short_beginning_is_not_split_at_a_phrase(text):
    assert _pieces(text) == [text]


def test_a_finished_sentence_is_not_held_back_for_the_next_word():
    s = SentenceSegmenter()
    assert s.feed("Cats sleep to save energy.", hurry=True) == ["Cats sleep to save energy."]
    for text in ("The answer is about 3.", "The room was full of Dr.", "They moved to the U.S."):  # may go on
        assert SentenceSegmenter().feed(text, hurry=True) == []
    assert SentenceSegmenter().feed("Cats sleep to save energy.") == []  # not in a hurry: as before


def test_only_one_piece_at_a_time_is_hurried():
    assert SentenceSegmenter().feed("The sea is salty, very salty, and very deep, too, you know", hurry=True) == ["The sea is salty,"]


@pytest.mark.parametrize("text,end", [("It is.", True), ("Is it?", True), ('He said "yes."', True), ("ఉంది।", True), ("The sea is salty", False), ("Well,", False)])
def test_ends_sentence(text, end):
    assert ends_sentence(text) is end


def test_silence_is_cut_but_not_the_words():
    sr = 1000
    x = np.concatenate([np.zeros(230), np.full(500, 8000), np.zeros(100), np.full(300, -8000), np.zeros(300)]).astype(np.int16)
    n = lambda **kw: len(trim_silence(x.tobytes(), sr, **kw)) // 2  # noqa: E731
    assert n() == 1430 and n(lead_s=0.04) == 1430 - 190 and n(tail_s=0.1) == 1430 - 200
    y = np.frombuffer(trim_silence(x.tobytes(), sr, 0.04, 0.1), np.int16)
    assert len(y) == 40 + 900 + 100 and y[40] == 8000 and y[939] == -8000
    assert trim_silence(np.zeros(50, np.int16).tobytes(), sr, 0.0, 0.0) == b"\0" * 100  # all silence: left alone
    assert trim_silence(b"", sr, 0.0, 0.0) == b""

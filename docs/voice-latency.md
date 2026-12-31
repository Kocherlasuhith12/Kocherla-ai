# Voice reply latency

How long KOCHERLA takes from the end of your speech to the first word of its reply
(`first_audio_s`), where that time goes, and what was changed on 29 and 31 December 2026. The newest
work comes first.

## AI answers that start sooner (31 December 2026)

Commands ("open YouTube") already got their reply in about a second. Answers written by the AI model took
much longer. Measured in the running app on the same laptop (on battery, gemma3:4b in llama.cpp on the
Intel iGPU), with synthetic questions streamed in real time, as the microphone does. Medians:

| | After your last word: before | now | `first_audio_s`: before | now |
|---|---|---|---|---|
| English, 7 questions | 4.67 s | **2.00 s** (1.8–2.7) | 3.66 s | **0.96 s** (0.8–1.7) |
| Hindi, 3 | 6.11 s | 1.91 s | 5.09 s | 0.91 s |
| Telugu, 3 | 7.87 s | 5.24 s | 6.84 s | 4.23 s |

`first_audio_s` counts from the moment KOCHERLA decides that you have finished, after one second of
silence. "After your last word" includes that second: it is the wait you notice.

- The "now" run leaves time to hear each reply before the next question. The "before" run asked the next
  question at once; asked that way, a nearly finished version took 2.62 s in English (see "The slow window").
- Hindi and Telugu were measured shortly before the last change, which is for English only. Whether
  their replies still sound right is not checked yet.
- Real voices and noisy rooms are not measured.

### What changed

1. **The engine keeps what it has read.** gemma3 normally remembers only a sliding window of the prompt,
   so llama.cpp read the instructions and the conversation again for most questions. The server that
   KOCHERLA starts now keeps all of it (`engines.md`). It uses no more graphics memory than before.
2. **The instructions stay the same from question to question.** The exact time was part of them, so
   everything after it was read again when the minute changed. They now hold the date and the part of the
   day. The exact time, web results, text from the screen and memories that fit only one question
   go with that question.
3. **Reading ahead.** The engine reads the instructions when the app starts, and the conversation so far
   while you listen to a reply. Only your question is left: the first word comes after 0.4–0.5 s.
4. **Speech-to-text starts in the pause.** It begins after 0.19 s of silence, while KOCHERLA still waits
   the full second to be sure that you have finished. If you go on, that text is dropped. It had the same
   words as after the full second in 19 of 20 English clips, and in all 3 Telugu and 3 Hindi clips.
5. **So does the answer.** When the text is a whole question for the AI model, the model starts writing in
   the rest of that second. Nothing of it is shown, spoken or saved unless your turn ends there with the
   same question. Commands, web searches, half sentences and replies such as "yes" are never begun early.
6. **The first words don't wait for the whole sentence.** While there is nothing to hear yet, a part is
   enough: up to a comma, up to a word such as "because" ("The sea is salty | because ..."), or, in a
   long English sentence, up to the end of a phrase ("The moon is slowly moving away from Earth | at a
   rate of ...").
7. **No silence before the first word.** The Piper voices put about a quarter of a second of silence before
   every piece. It is cut before the first word and where a sentence is split.

Questions about the time were compared with the real model, 3 tries each at 2:20 PM ("How long until
5 pm?"): English was right 3 times (before: 1), Hindi 3 (before: 0), and Telugu said "two hours" both ways.
The model is not a calculator: at another time of day it got the difference wrong.

### The slow window

A question that reaches the engine 1 to 2 seconds after its last work waited 0.5–1.3 s for its first
word instead of 0.4 s. Earlier or later it was quick. The graphics driver may be tidying up at that moment;
the cause is not confirmed. In normal use you are listening to the reply then. KOCHERLA reads nothing
ahead while someone is speaking unless the instructions have changed or were last read over 10 minutes ago.

### Tried and not used

- **Asking for a very short first sentence** (four wordings): the Telugu and Hindi answers got worse
  ("I'm sorry, I can't do that"), or every answer opened with a filler ("That's a great question!").
- **Small "stay awake" requests** against the slow window: they didn't remove it.
- **Stopping an outdated transcription:** whisper-server finishes it even when the connection is closed.
  So one that is known to be out of date is never started.

### What is still slow

- **Telugu speech-to-text** takes 2–3.7 s per question and is now the largest part.
- **Push-to-talk:** nothing is begun early, because the button says when you have finished. The one English
  question measured with the final version took 3.8 s after the last word, and 2.3 s the second time.
- **Long first phrases**, and sentences with a pause in the middle: up to 3 s after the last word.
- Every pause of 0.19 s or more inside a sentence starts a transcription, which costs some battery.
- These gains need llama.cpp started by KOCHERLA (`KOCHERLA_LLAMACPP_MANAGED=true`). With Ollama only
  points 4 to 7 apply.

The sections below are the earlier work of 29 December 2026.

All numbers below were measured on the development laptop (Intel i5-1340P, 16 GB RAM, CPU only,
**on battery, Balanced power plan**, gemma3:4b in Ollama 0.40). The input speech was
synthetic: KOCHERLA's own Piper and SYSPIN voices read the sentences. Real voices in a real room
have not been measured yet. Plugged in, all numbers are likely lower. The machine was noisy
between runs, so treat single numbers as ±1–2 s.

## Where the time went (before)

From 119 stored turns in the local history (medians):

| Stage | Median | Note |
|---|---|---|
| Speech-to-text (`stt_s`) | 4.0 s for 2.6 s of speech | slower than real time |
| Model's first token (`llm_ttft_s`) | 6.7 s | includes model loading after idle |
| Text-to-speech | 0.12× real time | not a bottleneck |
| First reply audio (`first_audio_s`) | 7.5 s (all turns), 11–14 s (turns answered by the model) | |

Measured separately:

* **Language check.** For speech without a fixed language, Whisper first checks the language
  (a full pass of its encoder), then transcribes (a second pass). With whisper-small the check
  cost as much as the transcription.
* **Model loading.** After 10 idle minutes Ollama unloads the model. Loading gemma3:4b again took
  6–8 s.
* **Hidden reloads.** Ollama reloads the model whenever `num_ctx` or `num_thread` differ from
  the loaded copy (6.5 s each time). The optional AI command router sent no `num_thread`, and
  the reply sent 8, so with the router on every turn reloaded the model twice.
* **Prompt reading.** gemma3:4b reads about 75–90 prompt tokens per second here. Ollama reused
  its cache only for an exact repeat of the whole conversation, not for a shared start, so
  the system prompt is read in full on every turn: 307 tokens for English (about 4 s),
  561 for Telugu (about 7 s).

## What changed

| Change | Setting | Effect (measured) |
|---|---|---|
| Speech-to-text uses 8 threads instead of 4. STT does not run during LLM generation. | `KOCHERLA_STT_THREADS` (8) | Whole STT, runs alternated: English 6.60 → 5.62 s, Telugu 7.08 → 6.29 s |
| Quick language check with whisper-base. Its answer is kept only if it is at least 90 % sure, is English or Hindi, and matches the conversation's language; otherwise whisper-small decides, as before. In a Telugu conversation it is skipped. | `KOCHERLA_STT_LID_MODEL` (`base`; empty = off), `KOCHERLA_STT_LID_THRESHOLD` (0.9) | English STT 5.62 → 3.95 s. Language ID on 9 synthetic en/te/hi commands: base wrong once (Telugu as English, 73 % sure), which the rule sends to whisper-small. |
| The reply model starts loading when you start speaking (push-to-talk, wake phrase, or speech in the listening window), through the router's usual health and free-memory checks. At most once per 30 s. | `KOCHERLA_WARM_LLM` (true) | Model load inside the reply: 6.1–6.4 s → 0 s |
| One set of Ollama runtime options (`num_ctx`, `num_thread`) for replies, preloads and the command router. | `KOCHERLA_NUM_CTX`, `KOCHERLA_NUM_THREADS` | No more reloads between the router and the reply |
| Each turn now also records `llm_load_s`, `prompt_tokens` and `stt_language_model`. | | Lets later measurements separate loading from reading |

Why the Telugu exception: on a Telugu sentence whisper-base was never 90 % sure, so whisper-small
decided anyway, and asking base first made STT slower (6.29 → 7.44 s).

## Result (end-to-end, push-to-talk, audio streamed in real time)

Time from end of speech to first reply audio, two runs each:

| Turn | Before | After |
|---|---|---|
| English, model not loaded yet | 19.4 s, 20.8 s | 15.1 s, 14.7 s |
| English, model loaded | 11.4 s, 11.7 s | 9.2 s, 8.4 s |
| Telugu, model loaded | 15.1 s, 15.2 s, 22.9 s, 19.9 s | 17.8 s, 15.7 s, 17.8 s |

English is clearly faster. Telugu did not measurably improve: run-to-run noise is larger than
the gain from more STT threads. (One Telugu "after" run, 9.1 s, is excluded: the test repeated the
identical conversation, which let Ollama reuse its cache. Real conversations do not do that.)

The roadmap target of first audio under 3 s is not met. (Met for English and Hindi on 31 December, see above.)

## Shorter Telugu voice instructions

The Telugu voice prompt carried a 154-token style guide and two example chats (73 tokens). Voice
replies now use a shorter guide with the same rules (everyday spoken Telugu, informal నువ్వు,
English words kept as people say them, no Kannada/Tamil/heavy Sanskrit, help first) and one
example (`TE_VOICE_STYLE` in `backend/multilingual/policy.py`). Typed chat keeps the full guide.
Whole Telugu voice system prompt: 537 → 429 tokens (gemma3:4b tokenizer).

Real comparison, 12 Telugu questions from `benchmarks/datasets/telugu_conversation.json`,
`python scripts/eval_llm_style.py --variants long,new --langs te` (report:
`benchmarks/results/llm-style-gemma3-4b-short-te-guide-2026-12-29.md`):

| | Full guide | Short guide |
|---|---|---|
| Model's first token, median | 6.83 s | 5.66 s |
| Share of Telugu script | 0.988 | 0.989 |
| Replies with Kannada/Tamil letters | 0 | 0 |
| Formal / casual register words | 1 / 28 | 0 / 33 |
| Replied in the wrong language | 0 | 0 |

These are proxies. Naturalness has not been rated by a native speaker yet; the replies are side
by side in the report. Visible in the replies: with the full guide, the model copied an example
reply word for word into an unrelated answer ("ఏం లేదు! చెప్పు…" to "I can't sleep"); with the
short guide, a few replies ask a question back instead of suggesting something (rain, interview).

## Telugu speech-to-text: trust the quick check's "Telugu" (29 December 2026)

Telugu STT ran two "small"-size models, each on audio padded to 30 s: whisper-small to detect the
language, then whisper-te-small to write the text. Profiled on 16 Telugu reference sentences
(`benchmarks/datasets/speech_sentences.json`, 2 voices: SYSPIN and Piper Padmavathi), median:

| Step | Time |
|---|---|
| Language detection, whisper-small | 3.09 s |
| Language detection, whisper-base | 0.94 s |
| Transcription, whisper-te-small | 3.63 s |

- whisper-base ranked Telugu first for 15 of 16 Telugu clips, often without being sure (p 0.40 to
  1.0). The one miss said English (p = 0.76), which still goes to the full check. For the 16
  English and Hindi sentences it never ranked Telugu first; the largest Telugu share it gave any of
  them was 0.005.
- The other ideas didn't help:
  - The second decoding pass at a higher temperature never triggered.
  - A shorter padded window (`chunk_length` 10 or 15 s) didn't change the time or the text.

**Change:** the quick check is always asked first. When it ranks Telugu first, Telugu is accepted
(`KOCHERLA_STT_LID_TRUSTED`, default `["te"]`; `[]` restores full checking). Its English and Hindi
answers keep the old rule (at least 90 % sure, and the conversation's language).

**Result,** whole STT with old and new rules alternated on every clip, same 16 Telugu clips:

| | Old | New |
|---|---|---|
| Telugu STT, median (min–max) | 7.11 s (6.65–7.65) | **4.98 s** (4.45–7.96) |
| Language right | 16/16 | 16/16 |
| Mean CER | 0.074 | 0.074 |
| Switching from Telugu to English/Hindi (8 sentences, 2 runs each) | 6.58–6.75 s | 7.42–7.83 s |

Staying in Telugu saves about 2.1 s per turn. Switching to English or Hindi mid-conversation costs
about 1 s more, because the quick check runs before the full one. That switch check is kept, since
it is what stops a Telugu sentence from being transcribed as English. Synthetic speech only; real
voices still need checking.

A whole-turn timing run on the same day was disturbed by OneDrive syncing build output, which used
about a third of the CPU and slowed English STT too, so it is not reported as a before/after.

## What is still slow, and options

1. **Telugu prompt length.** Still 429 tokens, against 283 for English. Shorter still is
   possible but needs a native-speaker rating of the replies first.
2. **Telugu speech-to-text** is still about 5 s: the quick check (~0.9 s), then whisper-te-small
   (~3.6 s, mostly its encoder working through 30 s of padded audio on the CPU). The next step would
   be running whisper-te-small on the iGPU (OpenVINO's Whisper pipeline, after converting the model),
   which is not done.
3. **Prompt cache.** Ollama does not reuse the shared start of the prompt with gemma3:4b. Another
   engine or model that does would remove most of the prompt reading. (Done with llama.cpp on
   31 December, see above.)
4. **Keeping the model loaded longer** (`KOCHERLA_KEEP_ALIVE`, now 10 minutes) avoids cold
   starts at the cost of about 4 GB of RAM held while idle.
5. **Plugged-in power** and the Best performance power plan.

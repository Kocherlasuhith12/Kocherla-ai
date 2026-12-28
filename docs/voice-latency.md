# Voice reply latency

How long KOCHERLA takes from the end of your speech to the first word of its reply
(`first_audio_s`), where that time goes, and what was changed on 29 December 2026.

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

The roadmap target of first audio under 3 s is not met.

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

## What is still slow, and options

1. **Telugu prompt length.** Still 429 tokens, against 283 for English. Shorter still is
   possible but needs a native-speaker rating of the replies first.
2. **Telugu speech-to-text needs two passes** (language check with whisper-small, then the
   Telugu model). Skipping the check in a Telugu conversation would save about 3 s but would
   mishear a switch to English. Not done.
3. **Prompt cache.** Ollama does not reuse the shared start of the prompt with gemma3:4b. Another
   engine or model that does would remove most of the prompt reading.
4. **Keeping the model loaded longer** (`KOCHERLA_KEEP_ALIVE`, now 10 minutes) avoids cold
   starts at the cost of about 4 GB of RAM held while idle.
5. **Plugged-in power** and the Best performance power plan.

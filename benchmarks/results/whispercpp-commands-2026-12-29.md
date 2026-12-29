# whisper.cpp vs faster-whisper: spoken commands (2026-12-29)

36 script-style commands from voice_commands.json (12 per language), synthesised with the app's Piper voices
(median clip 1.25 s), transcribed with the language forced. Hardware: i5-1340P, 4 threads, CPU only.
Times are each engine's own compute time per clip (whisper.cpp: mel+encode+decode, excluding its
~0.26 s model load). CER is the character error rate against the script; routes = commands that the
intent router sent to the expected action. Telugu and Hindi use the vasista22 fine-tunes in both engines
(converted to ggml q8_0 for whisper.cpp). Synthetic audio: real voices will score differently.

| Engine | en s | en CER | en routes | te s | te CER | te routes | hi s | hi CER | hi routes |
|---|---|---|---|---|---|---|---|---|---|
| faster-whisper small int8 | 2.392 | 0.012 | 11/12 | 3.375 | 0.246 | 1/12 | 2.639 | 0.253 | 2/12 |
| whisper.cpp small q8_0 ac=1500 | 4.123 | 0.017 | 11/12 | 4.668 | 0.183 | 4/12 | 3.915 | 0.126 | 8/12 |
| whisper.cpp small q8_0 ac=768 | 1.764 | 0.017 | 11/12 | 1.912 | 0.193 | 3/12 | 1.808 | 0.126 | 8/12 |
| whisper.cpp small q8_0 ac=adaptive(min 384) | 0.835 | 0.017 | 11/12 | 1.038 | 0.171 | 3/12 | 0.907 | 0.126 | 7/12 |

In the app (language ID with whisper-base first, then whisper-cli once per utterance, process start and
model load included), repeated 5 times per clip the same day: faster-whisper 2.83-3.00 s, whisper.cpp
1.88-2.22 s. Raw rows: whispercpp-commands-2026-12-29.json.

# Wake check on synthetic voices (2026-12-30)

**Synthetic voices only** (KOCHERLA's installed Piper/VITS voices), heard by the real whisper-base wake model with the session's prompt and its 4-second cut. Real voices, rooms and microphones are not measured here.

Second listen: whisper-small, run 57 times, only when the first transcript sounded partly like the name.

| | old rules (HEAD) | new rules, one listen | new rules + second listen |
|---|---|---|---|
| Calls that should wake it | 59/76 (78%) | 57/76 (75%) | 61/76 (80%) |
|   clean | 32/38 (84%) | 31/38 (82%) | 34/38 (89%) |
|   with noise | 27/38 (71%) | 26/38 (68%) | 27/38 (71%) |
| Other speech that should not (false wakes) | 61/216 (28%) | 10/216 (5%) | 13/216 (6%) |
|   look-alike names | 41/132 (31%) | 10/132 (8%) | 13/132 (10%) |
|   the name mid-sentence | 20/28 (71%) | 0/28 (0%) | 0/28 (0%) |
| Noise only (false wakes) | 0/5 (0%) | 0/5 (0%) | 0/5 (0%) |

## Every clip the new rules got wrong

| Should wake | Said | Voice | Condition | Heard | Second listen |
|---|---|---|---|---|---|
| yes | Kocherla. | en_US-joe-medium | noise 10 dB | Hot trough. |  |
| yes | Hey Kocherla, what time is it? | en_US-joe-medium | noise 10 dB | What time is it? |  |
| yes | Hi Kocherla. | en_US-joe-medium | noise 10 dB | I caught true. |  |
| yes | Okay Kocherla, play some music. | en_US-joe-medium | noise 10 dB | Play some music. |  |
| no | Hey cholera. | en_US-lessac-medium | clean | Hey Kocherla. |  |
| no | Hey cholera. | en_US-lessac-medium | noise 10 dB | Hey Kocherla. |  |
| yes | Kocherla. | en_US-norman-medium | clean | Katch war. |  |
| no | Hey Kochi. | en_US-norman-medium | noise 10 dB | Hey Kocherla. |  |
| no | Hey Kochi. | en_US-ryan-medium | noise 10 dB | Hey Kocherla. |  |
| yes | हे कोचेर्ला, टाइम क्या है? | hi_IN-priyamvada-medium | noise 10 dB | What is the Kocherla sign? |  |
| no | हे केरला. | hi_IN-priyamvada-medium | clean | Hey KERLA. | Hey Kocherla. |
| no | हे केरला. | hi_IN-priyamvada-medium | noise 10 dB | Hey KERUGAN. | Hey, Kocherla. |
| no | हे कोच्चि. | hi_IN-priyamvada-medium | noise 10 dB | Hey Kocherla. |  |
| no | हे कोच्चि. | hi_IN-rohan-medium | noise 10 dB | Hey Kocherla. |  |
| yes | హే కొచ్చెర్ల, టైమ్ ఎంత? | syspin-te-female | noise 10 dB | Time is up. |  |
| no | హే కొచ్చి. | syspin-te-female | noise 10 dB | Hey Kocherla. |  |
| yes | హే కొచ్చెర్ల. | syspin-te-male | noise 10 dB | Hello, video. |  |
| yes | కొచ్చెర్ల. | syspin-te-male | clean | Okay. |  |
| yes | కొచ్చెర్ల. | syspin-te-male | noise 10 dB | Okay. |  |
| yes | హే కొచ్చెర్ల, టైమ్ ఎంత? | te_IN-padmavathi-medium | noise 10 dB | Timey-end. |  |
| no | హే కేరళ. | te_IN-padmavathi-medium | noise 10 dB | Hey Kocherla. |  |
| no | హే కొచ్చి. | te_IN-padmavathi-medium | clean | Hey Kocherla. |  |
| yes | హే కొచ్చెర్ల. | te_IN-venkatesh-medium | clean | What are you cooking? |  |
| yes | హే కొచ్చెర్ల. | te_IN-venkatesh-medium | noise 10 dB | What are these? |  |
| yes | కొచ్చెర్ల. | te_IN-venkatesh-medium | noise 10 dB | Putcha, |  |
| yes | హే కొచ్చెర్ల, టైమ్ ఎంత? | te_IN-venkatesh-medium | clean | This is a time for Kucherla. |  |
| no | హే కేరళ. | te_IN-venkatesh-medium | clean | K Kerla. | Hey Kocherla. |
| no | హే కొచ్చి. | te_IN-venkatesh-medium | noise 10 dB | Hey Kocherla. |  |

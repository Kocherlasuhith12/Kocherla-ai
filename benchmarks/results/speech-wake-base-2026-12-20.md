# Speech evaluation (wake, base)

Run: 2026-12-20T05:27:22 on Intel64 Family 6 Model 186 Stepping 2, GenuineIntel (16 threads, 15.6 GB RAM)

Detected 8/9 positives, 0/5 false accepts, median check 0.85 s.

| label | voice | spoken | heard | matched |
|---|---|---|---|---|
| positive | en | Hey Kocherla. | Hey Kocherla. | True |
| positive | te | హే కొచ్చెర్ల. | Hey Kocherla. | True |
| positive | hi | हे कोचेर्ला. | Hey Kocherla. | True |
| positive | en | Hey Kocherla, what time is it? | Hey Kocherla, what time is it? | True |
| positive | te | హే కొచ్చెర్ల, what time is it? | K Kocherla. | True |
| positive | hi | हे कोचेर्ला, what time is it? | Muttam is it. | False |
| positive | en | Hi Kocherla. | Hi Kocherla. | True |
| positive | te | హాయ్ కొచ్చెర్ల. | Hi Kocherla. | True |
| positive | hi | हाय कोचेर्ला. | Hi Kocherla. | True |
| negative | en | Hey Google. | Hey Google. | False |
| negative | en | Hello there. | Hello there. | False |
| negative | en | I went to Kerala last week. | I went to Carol last week. | False |
| negative | en | Hey Charlie, come here. | Hey Charlie, come here. | False |
| negative | en | Okay, let's start the meeting. | Okay. Let's start the meeting! | False |

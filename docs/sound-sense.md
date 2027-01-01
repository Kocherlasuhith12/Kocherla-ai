# Sound Sense

KOCHERLA tells you when the doorbell rings, when the pressure cooker whistles, when the laptop's fan starts to rattle or
whine, and when the laptop gets too hot. Code: `backend/sounds`.

It is **off until you turn it on**: on the **Reminders & Alarms** page, or by saying *"turn on sound sense"*. The first
time it asks whether it may download its sound model (6 MB, once). After that it needs no internet.

## What you can say

| You say | What happens |
|---|---|
| "turn on sound sense", "listen for the doorbell" | It starts listening |
| "turn off sound sense" | It stops, and the microphone is released |
| "learn my doorbell" | Ring it twice within a minute, a few seconds apart |
| "forget my doorbell" | Only the common doorbells are known again |
| "did the doorbell ring?" | The times of today |
| "tell me after 3 whistles" | It counts silently and speaks at the third |
| "how many whistles?", "count the whistles" | The number so far; start again at zero |
| "check the laptop's fan" | Ten quiet seconds of listening, then the answer |
| "how hot is the laptop?" | The temperature that Windows reports |

The same works in Telugu and Hindi: `docs/commands.md`.

## When it listens, and what it keeps

- It listens **as long as KOCHERLA is open**, in the window of the overlay, also when Home is closed or "Hey Kocherla" is
  off. In an ordinary browser it listens only while Home or the Voice Assistant is open.
- You can see that: "Sound Sense is listening" stands at the bottom of the menu, the pill is shown when the main window is
  away, and Windows shows its microphone sign.
- **Nothing is recorded.** The last ten seconds are in memory. What is kept: the time at which something was heard, a
  fingerprint of your doorbell (loudness in 84 tones over time, no sound) and three numbers for each look at the fan.
  *Settings > Export* contains the times; *Erase* deletes all of it.
- A paired tablet or phone can ask "did the doorbell ring?" if it may see your data. It cannot turn the microphone on.
- With a **Bluetooth headset** as the microphone, Windows switches the headset to its telephone sound as long as
  something listens. Choose the laptop's own microphone in Windows then.

## How it works

The voice's microphone stream has echo, noise and background removed, which would remove doorbells too. So a second,
untouched stream goes to the local service (`/ws/sounds`, 16 kHz, half a second at a time).

- **Doorbell.** When tones stand out of the room's sound, CED-tiny (a small sound recogniser trained on AudioSet) says how
  sure it is of a doorbell. Your own doorbell is recognised by its fingerprint instead, without the model.
- **Pressure cooker.** A jet of steam starts at once, lies mostly above 1.5 kHz and ends at once. The model must agree that
  it is steam. Two jets less than 3 seconds apart are one whistle; after half an hour without one the count starts again.
- **Fan.** Every ten quiet seconds become three numbers: loudness, how far a steady tone stands out, and how much the sound
  flutters at the speed of a fan. Ten minutes are learned as normal. It speaks when 24 of the last 30 looks differ clearly.
- **Heat.** Windows' own temperature reading, every 30 seconds. It speaks at 95 °C for three minutes.
- KOCHERLA's own voice and chimes, and the ringing of your phone, are not taken for a doorbell. While the laptop plays
  sound, a doorbell must be clearer, because it may be in the film.

It takes under 3% of one processor core (measured: 0.8% in a quiet room, 2.5% with music).

## How well it does (measured on 1 and 2 January 2027)

All of this was measured with recordings from the internet, not in your home. "In a room" means that echo and a muffling
doorway were added by calculation.

| | Result |
|---|---|
| Doorbells it was never taught | **24 of 68** told close by, 22 of 68 in a room |
| False doorbells in 275 other recordings | 1 close by, 2 in a room (a counter bell, an alarm); none in 150 everyday sounds, 22 of speech, 22 of music, 10 ringtones |
| Learning a doorbell from two rings | 66 of 68 |
| The learned doorbell afterwards | 64 of 68 in quiet, 56 with a fan, 53 with talking, 57 with music |
| Another doorbell taken for yours | about 1 in 100 |
| Cooker recordings recognised | 3 of 3 |
| False whistles | 1 of 150 everyday sounds (brushing teeth), 9 of 22 recordings of hissing (mostly real steam or spray), none of speech or music |
| Fans: nothing changed, or another speed | 0 false alerts for 8 fans |
| Fans: a rattle was added | 24 of 24 noticed |
| Fans: a whine was added | 22 of 24 noticed |
| A fan that is switched on after the learning | 1 of 19 told as new (it does rattle) |
| Really damaged industrial fans (MIMII DG) | **0 of 60 noticed** |

So: **teach it your doorbell**; without that it misses about two of three. The **fan watch is experimental**: it notices a
clear new rattle or whine, not a fan that fails quietly. The heat alert is the surer sign.

Not tested: a real doorbell in a real home, and an Indian kitchen's whistle (no free recording of one was found; the three
cookers were recorded elsewhere).

Recordings used for testing only, none of them is part of KOCHERLA: FSD50K (`Fhrozen/FSD50k`), ESC-50 (CC BY-NC), MIMII DG
(CC BY-NC-SA 4.0), eight doorbells and "Panela de pressão" from Wikimedia Commons.

## The model

`ced-tiny` in `backend/speech/catalog.py`: `k2-fsa/sherpa-onnx-ced-tiny-audio-tagging-2024-04-19` on Hugging Face, one fixed
revision, checked with SHA-256. The weights (`mispeech/ced-tiny`) are Apache-2.0; the ONNX copy states no licence, so
KOCHERLA downloads it for you and does not redistribute it.

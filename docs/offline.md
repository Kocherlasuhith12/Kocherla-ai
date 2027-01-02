# Without internet

KOCHERLA hears, thinks and speaks on your computer, so nothing has to be switched when the internet goes: the AI model is
always the local one, and there is no cloud model to fall back from. What changes is the part that needs the internet.
KOCHERLA notices, says so, and does the next best thing. Code: `backend/network.py`.

| You ask | With internet | Without |
|---|---|---|
| a question, a command, a reminder, your own music, the laptop | on this computer | the same |
| "search the web for the highest mountain" | the web's answer | *"I can't search the web right now, so this is what I know myself."* and the local AI's answer |
| "search the web for the gold price", a score, the news, who holds an office | the web's answer | *"... that changes too often for me to know it."* It is not guessed |
| to read a web page | reads it | *"I couldn't reach that page."* Questions about a page it has already read still work |
| the weather | live | the forecast saved the last time you asked for that city, with its time. It reaches seven days ahead; five cities are kept |
| the news | live | the last headlines, with their time, for up to two days |
| "play X on YouTube" or "on Spotify" | opens it | plays X from your own music if it is there. If not, it says so and opens nothing |
| a song that is not in your music | offers YouTube, or free music if that is on | says that there is no internet to look for it |
| "open Gmail", "open YouTube" | opens it | says that there is no internet |

It also says by itself *"The internet is gone. I keep working without it."* and *"The internet is back."*, at a quiet moment.
That takes 20 to 40 seconds, so that a short drop is not worth a word, and happens at most once in 15 minutes. It is silent
if search, news, weather and free music are all off, and after *"turn off alerts"*. The menu shows "No internet. KOCHERLA
keeps working."

Ask *"is the internet working?"* or *"can you work without the internet?"*. Both also work in Telugu and Hindi.

## How it knows

Windows knows whether there is internet, and KOCHERLA asks Windows. That sends nothing. If Windows says "no", KOCHERLA still
tries one connection to the site it needs, for 2.5 seconds, because Windows can be wrong (for example, when a filter blocks
its own check). After that nothing waits for long timeouts.

## If the local AI stops

With the llama.cpp engine that KOCHERLA starts itself, a server that ended by itself (a graphics driver that was reset, no
memory left) is started again by the next question. That question waits until the model is loaded.

## Limits

- The local AI is a small model. It can be wrong about facts, and it is told to say when it does not know.
- What "changes often" is decided by words in the question (price, score, latest, chief minister ...), not by understanding.
- Questions that need no search go to the local AI as always, with or without internet.
- WhatsApp, and the store searches on your phone, are not covered: the message or the store's own app shows that it is offline.

Checked on 2 January 2027 with the real service, the real AI model and the real pages, where only Windows' answer was replaced
by "no network". Not tried by really turning the Wi-Fi off.

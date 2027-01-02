# User guide

This guide is for people using KOCHERLA AI on Windows. For installation, see the
[README](../README.md#quick-start).

## Starting

1. Make sure **Ollama** is running. It starts with Windows after you install it.
2. Run `scripts\start.ps1`. It opens **http://127.0.0.1:8765** in your browser. Use Chrome or
   Edge.
3. The bottom of the menu says **Everything is ready**, or names what is missing: the core
   service, the LLM engine or the speech models. **Home** shows them too. Point at the text below it
   to see which features that use the internet are switched on.

The search field at the top of the menu finds pages: type *alarm* and press Enter to open
*Reminders & Alarms*. If no page fits, it searches your conversations. In a narrow window the menu
is behind the **Menu** button. Three entries hold two pages each, with tabs at the top: **AI Models &
Engines**, **Security & Permissions** (with *Tools & Permissions*) and **Settings** (with *System
Resources*).

## Home

KOCHERLA opens on **Home**. It shows your day on one page. Everything on it comes from KOCHERLA's own
data.

- **Under the greeting:** the weather, your phone's battery, and the next alarm, timer or reminder.
- **The toggle at the top right** shows the time of day by your PC's clock: the sun from 6 am, the
  sunset from 5 pm and the moon from 8 pm. KOCHERLA is white with the sun, and black with the sunset and
  the moon. Click another place on it to change it for now; at the next change the clock decides again.
- **Today:** your open tasks and the ones you finished today. Each click on the circle moves a task
  on: *To do*, *In progress*, *Done*. Add a new one below the list.
- **Music:** what is playing, with play and pause. When nothing is on, the button does the same as
  saying *"play Telugu songs"*.
- **Phone:** whether your phone is connected, and its battery.
- **Model, Speech, Security:** if something is wrong, the text is a link to the page that helps.
- **Ask KOCHERLA**, at the bottom: type a question or a command and press the round arrow
  (**Ask**) or Enter. Or press the microphone and speak; you don't need the wake phrase. The
  microphone goes off by itself when the conversation is over. The answer appears above the box,
  beside an orb that moves while KOCHERLA is thinking or speaking (it stands still when *Animation
  effects* are off in the Windows settings, under Accessibility > Visual effects). It is the same
  conversation as on the **Voice Assistant** page. A coloured light on the edge of the box shows
  that KOCHERLA is still working on your question or speaking the answer.
- **Open conversation**, beside the answer: opens the **Conversations** page with all messages. This
  ends the conversation on Home.
- **Attach**, below the box: choose a PDF, Word (.docx), text or picture file and ask about it, for
  example *"What is the total, and when is it due?"*. KOCHERLA reads the file on your PC and does not
  keep it; the conversation shows only its name. You can go on asking about it.
  - It uses the beginning of the file, about 1,000 words, and says so when there was more.
  - From a picture it uses only the text it can read in it. Text in columns can get mixed up.
  - One file at a time, up to 20 MB. The first answer about a long file can take half a minute.
  - Until you start a new conversation, KOCHERLA does not look things up on the web by itself, because
    your next questions may be about the file. *"Search …"* still works.

The weather stays off until you turn on **Live weather** in *Security & Permissions → Tools &
Permissions*. After that, KOCHERLA sends the name of your city to Open-Meteo at most once every 30 minutes while Home is open.

## Talking to KOCHERLA

Open **Voice Assistant** and press **Start assistant**. The browser asks for microphone access
once.

| What you see | What it means |
|---|---|
| “Say ‘Hey Kocherla’” | Waiting for the wake phrase. Nothing is sent anywhere and nothing is recorded. |
| **Listening…** | It is hearing you. A red *Microphone on* badge is shown whenever the mic is active. “Say ‘take rest’ when you don’t need me” under it means that it stays awake. |
| **Thinking…** | Your speech is being transcribed and answered on this computer. |
| **Speaking** | It is answering. **Just start talking to interrupt it.** |

The ring bends with your voice while it is listening, and with KOCHERLA's voice while it is speaking.
It is dim and still while the assistant is off. The edge of **Stop** is lit as long as there is
something to stop.

Below the ring you see your last question, as KOCHERLA heard it, and the answer, with its links or
email draft. When an action needs your OK, **Allow** and **Deny** appear there too. Older messages are
on the **Conversations** page.

- **Wake phrase.** Say *"Hey Kocherla"* or just *"Kocherla"*, then your question. You can say
  both in one breath, e.g. *"Hey Kocherla, what time is it?"*. The Telugu (*హే కొచ్చెర్ల*) and
  Hindi (*हे कोचेर्ला*) forms work too. It wakes only when the name **opens** what you say
  (after *hey*, *hi*, *okay* or *hello*, if you like): *"I told Kocherla"* does not wake it, and
  neither do sound-alikes such as *"hey Karla"*, *"hey Kerala"* or *"hey Kochi"*. If the first
  listen is unsure, KOCHERLA listens once more with its more accurate model before deciding.
- **Push-to-talk.** Hold **Space**, or the mic button, while you speak. This is useful in noisy
  rooms or if the wake phrase is missed.
- **It stays awake.** Called by name, KOCHERLA goes on listening after each answer, also when you are
  quiet for a long time, so you don't say the name again. To end it, say *"take rest"*, *"okay, now you can rest"*,
  *"you can sleep"* or *"sleep mode activate"*. It says that it rests and then waits for *"Hey Kocherla"*.
  Turning the microphone off ends it too. **Stop** ends only the answer.
  - While it is awake, it cannot tell whether you are talking to it or to somebody else in the room. It may answer
    other talk, and what it heard is kept in **Conversations** like any question. Say *"take rest"* before you
    talk to others.
  - It waits for its name while this computer plays music or a video, and while you are on a phone call
    on the paired phone. A few seconds after that is over, it listens on by itself. A TV or radio in the
    room is not noticed.
  - *"Sleep mode"* means KOCHERLA. For the computer, name it: *"put my laptop to sleep"*.
- **Follow-up after the talk button.** If you did not call it by name (push-to-talk, or the microphone
  button on Home), it listens for 8 seconds after an answer.
- **Typing.** Use the box on **Home**. It is the same conversation, and the answers are shown and
  spoken there, too.
- **Turn off.** Press *Turn off microphone*. The microphone is never used in the background
  when the assistant is off, unless you turn on background listening (below).

### "Hey Kocherla" from anywhere on the desktop (desktop app only)

Turn on **Security & Permissions → Tools & Permissions → Desktop control → Listen for "Hey
Kocherla" in the background**. It is off by default. While it is on:

- Closing the KOCHERLA window hides it to the **tray** (the icon by the clock) instead of
  quitting. Click the tray icon to open it again, or right-click it and choose **Quit KOCHERLA**.
- While the window is minimised or in the tray, the microphone stays on and only listens for
  the wake phrase, on this computer. Windows shows its own microphone icon in the taskbar
  while it does, and the tray tooltip says *listening for "Hey Kocherla"*.
- A small dark pill hangs from the top centre of the screen while it listens. Click it to type.
- The orb in it, its ring and the wave show what KOCHERLA is doing. They bend with your voice while it
  listens and with its own voice while it speaks. While it thinks, one light runs round the ring. With
  *Animation effects* off in the Windows settings they rest while KOCHERLA waits, and still move while it
  listens, thinks or speaks.
- Saying *"Hey Kocherla"* drops the pill down into a card: what you said in a bubble, the
  answer under it, and a box to type in (press Enter or the round arrow to send). A light runs
  round the box while KOCHERLA is thinking. Once it is quiet, the card folds back up: after 16 seconds
  while KOCHERLA is awake (the pill goes on listening, without the name), otherwise after 8. Press **Esc** or the stop button to fold it at once. The orb at the top
  left opens the full KOCHERLA window.
- **New notifications of your phone** drop down in the card and are read aloud, if you allow that in the Companion app
  on the phone. Press **Esc** or the stop button to cut one short; *"stop reading my notifications"* turns it off. Ask
  *"what are the recent notifications?"* or *"what's on my mobile screen?"* at any time. See
  [android-companion.md](android-companion.md#notifications).
- **Answer a message by voice:** when one was read, say *"reply, yes, I'm on my way"*. KOCHERLA asks *"Shall I reply … to
  Ravi on WhatsApp?"* and sends it only after you say yes. See
  [android-companion.md](android-companion.md#answering-messages).
- **It also speaks up by itself** when the laptop's battery is low, and 5 minutes before a reminder. *"Turn off alerts"* ends that.
- **Hold Ctrl+Alt to speak**, then let go. This works whenever the desktop app is running,
  even with background listening off. The microphone is open only while you hold the keys and
  for the follow-up after the answer. Ctrl+Alt shortcuts that use another key (and AltGr
  letters) do not start it.
- While the main window is open on screen, the overlay does not listen for its name. Use the main window's
  microphone button instead. If KOCHERLA is awake when you open the main window, it goes on there when that
  microphone is on, and otherwise in the pill. Only one of the two answers.

### Languages

Speak English, Telugu or Hindi, or mix them. KOCHERLA detects the language and answers in
the same one. To force a language, say so, e.g. *"reply in Telugu"* or *"हिंदी में बताओ"*.
Spoken replies are written in Telugu or Devanagari script so the voice can pronounce them.
Typed romanised messages ("nenu bagunnanu") get a reply in the same style.

The language of the buttons and labels can be changed separately, at the bottom of the
sidebar. Every page has Telugu and Hindi labels. Your own content (task and note text,
contact names, model replies) is shown as written. Error messages from the service and the
names of tools and models stay in English.

## Things you can ask

| Say | Result |
|---|---|
| "What time is it?" / "ఎన్ని గంటలు?" / "कितने बजे हैं?" | tells the time |
| "Calculate 23 * 47" / "What is 23 x 47?" | calculated exactly, without the LLM. Number words like "23 times 47" go to the LLM instead |
| "Remember that my sister's birthday is on March 4" | saves a memory |
| "Take a note: buy milk" / "రేపు మీటింగ్ ఉంది అని నోట్ రాసుకో" / "ek note likho: doodh lana hai" | creates a note |
| "Remind me to call home in 10 minutes" / "naaku 5 nimishalalo gurthu cheyyi" / "10 मिनट बाद याद दिलाना" | sets a reminder; it is spoken when due |
| "Remind me at 9 pm to take medicine" / "సాయంత్రం 6 గంటలకి మందులు అని గుర్తు చేయి" / "शाम छह बजे दवाई याद दिलाना" | a reminder at a clock time (tomorrow if that time has passed today) |
| "What are my reminders?" / "నా అలారాలు ఏమున్నాయి" / "mere notes dikhao" | reads out what is coming up, or your latest notes |
| "Spent 250 on lunch" / "పెట్రోల్‌కి 500" / "auto ke 80 diye" | saves the expense (see "Expenses" below) |
| "How much did I spend this week?" / "ఈ వారం ఎంత ఖర్చు చేశాను" / "इस हफ्ते कितना खर्च किया" | the total in rupees, by category |
| "Word of the day", "teach me a new word" | an English word with its meaning and an example |
| "Quiz me" / "క్విజ్ మొదలుపెట్టు" / "क्विज़ शुरू करो" | five spoken vocabulary questions (see "Learning English words" below) |
| "How do I say entrepreneur?" / "entrepreneur ela palakali" | says it slowly, listens to you, and tells which word it heard |
| "Where's my phone?" / "నా ఫోన్ ఎక్కడ ఉంది" / "मेरा फ़ोन कहाँ है" | the paired phone rings at full volume, also on silent. Say "stop ringing" when you find it ([more](android-companion.md#finding-the-phone)) |
| "Open Notepad" / "Calculator kholo" | opens an allowed app, after you confirm |
| "Switch to Chrome" / "chrome ki switch avvu" / "क्रोम पर जाओ" | brings that window to the front |
| "Minimise Chrome", "maximise this", "snap Notepad to the left" / "notepad ni minimize cheyyi" / "क्रोम को दाएँ करो" | minimises, maximises or snaps the window |
| "Show desktop" / "డెస్క్‌టాప్ చూపించు" / "डेस्कटॉप दिखाओ"; "bring back my windows" | minimises everything, and back |
| "What windows are open?" | names the open windows |
| "Lock the PC" / "pc lock cheyyi" / "कंप्यूटर लॉक करो" | locks the computer |
| "Take a screenshot" / "స్క్రీన్‌షాట్ తీయి" / "स्क्रीनशॉट लो" | saves a screenshot on this computer only |
| "Turn on dark mode" / "light mode" / "డార్క్ మోడ్ ఆన్ చేయి" | Windows dark or light mode |
| "Open Bluetooth settings", "turn on Wi-Fi" | opens that Settings page (Windows doesn't let apps flip the Wi-Fi or Bluetooth switch) |
| "Battery entha?" / "బ్యాటరీ ఎంత" / "बैटरी कितनी है" | battery level and charging |
| "Shut down the computer", "restart in 10 minutes", "put the laptop to sleep" | asks first, then waits; say "cancel shutdown" to stop it |
| "Type hello in Notepad" / "notepad lo hello ani type cheyyi" / "नोटपैड में नमस्ते टाइप करो" | types the text into that app (or the window you were using) |
| "Press Enter", "press Ctrl S", "copy that", "paste", "undo", "new tab" / "enter nokku" / "पेस्ट करो" | presses that key |
| "Open Notepad and type hello" | opens Notepad (after you confirm) and types into it |
| "Stop" / "ఆపు" / "रुको" | stops speaking |
| anything else | answered by the local LLM |

### System check

Say **"check the system"**. KOCHERLA goes through the memory, processor, disk, battery, internet, Windows security, microphone,
AI model and phone, tells you what is wrong, and lists the open apps that you aren't using. Then answer "close them all", "close
Teams" or "keep them", or use the buttons. An app with unsaved work can still ask you to save it. If one stays open, KOCHERLA asks
whether to end it; unsaved work in it is then lost. It closes nothing by itself.

The same check is on top of **Settings > System Resources**. An app counts as unused when its window was not in front for half an
hour while KOCHERLA was running, or when it only runs in the background. What is never listed, and why: [actions.md](actions.md#system-check).

### Confirmations

Anything that opens apps or files, or moves files, asks first, e.g. *"Open Notepad?"*. Answer
**yes** or **no**, in any of the three languages, or click the buttons. If you do nothing for
2 minutes, the request is cancelled.

## Email drafts

Say *"Send an email to my boss saying I can't come to work because I'm sick"*. Telugu
(*"బాస్ కి మెయిల్ పంపు …"*) and Hindi (*"बॉस को ईमेल भेजो कि …"*) work too. The local model
writes it, in English unless you ask for a Telugu or Hindi email. The draft appears as a card,
in the overlay or the main window:

- **To** comes from the contact's email on the **Contacts** page. If none is saved, type it in.
- Every field can be edited, and the copy buttons copy the subject or the body.
- **Send** opens the draft in Gmail in your browser, signed in as you. Check it and press
  Send in Gmail. KOCHERLA does not send email itself and never says an email was sent.

## Reminders, notes, routines and music

- **Reminders & Alarms** lists every alarm, timer and reminder, whether set by voice or on the
  page, with a live countdown. **Cancel** removes one that has not gone off yet. Ones that have
  gone off move to *Gone off*, which you can clear. When one goes off, KOCHERLA rings, says it
  aloud and shows an alert on every page. KOCHERLA must be
  open in the browser for this: it cannot wake a sleeping computer.
- **Speak up by itself**, at the top of that page: KOCHERLA says *"Battery at 15 percent, please plug in"* (and once more at 7
  percent), and *"Your reminder is in 5 minutes"* for a reminder you set at least 10 minutes ahead. It also says when the
  internet is gone or back, if you use something that needs it. It waits until you have finished talking. Turn it off there, or say *"turn off alerts"*.
- **Sounds**, in Settings, turns the sound effects on or off: when KOCHERLA opens (`start`), an alarm or timer goes off
  (`alarm`, three times) or a reminder is due (`reminder`), it speaks by itself (`notify`), something was done (`done`: a yes of
  yours was carried out, or something was sent, set or saved) or did not work (`error`), it goes to rest (`rest`), and for a press on
  the day and night switch, the microphone or send (`click`). **No sound files come with KOCHERLA**: put your own into `sounds` in the
  data folder (Settings shows where), named like the words above, as `.wav`, `.mp3` or `.ogg` (`start` only as `.wav`), up to 5 MB.
  A moment without a file is silent. An alarm or reminder always makes a sound: without a file, or with the sounds off, it beeps.
  `wake` in the same folder replaces the sound of "Hey Kocherla".
- **Sound Sense**, on the same page: KOCHERLA listens for the doorbell, the pressure cooker's whistles and the laptop's fan, and
  warns when the laptop gets too hot. It is off until you turn it on, and then listens as long as KOCHERLA is open: "Sound
  Sense is listening" stands at the bottom of the menu. Nothing is recorded. **Teach it your doorbell** (ring it twice): without
  that it misses about two of three. The fan is experimental. See [sound-sense.md](sound-sense.md).
- **Notes** shows the notes saved by *"take a note: …"* and lets you write, edit, search and
  delete them (**Ctrl+S** saves). Notes, reminders, alarms and timers by voice work in
  English, Telugu and Hindi, in the script or romanised. A reminder needs a time ("in 10
  minutes", "at 6 pm", "tomorrow at 9 am", "on Monday at 10"): without one, nothing is set and the assistant answers in conversation.
- **Routines** lists Good Morning, Good Night, Coding Mode, Study Mode and Entertainment
  Mode. You can switch each on or off, run it now, edit its phrases and steps, create your
  own, or reset to the built-in ones. Edits are checked when you save. **Run now** runs the
  steps without speaking; say the routine's phrase to hear it.
- **Good Morning** also tells the English **word of the day**. If you have changed your routines before, they are kept as they were:
  add the step yourself, or reset them.
- A **player bar** appears at the bottom of every page (except Music) while KOCHERLA is playing
  music from your music folders, with previous, pause or resume, next and stop. It does not
  control YouTube or Spotify in the browser; for YouTube, say it (see [YouTube](#youtube)).

## Music

Open **Music** in the sidebar.
- **Now playing** shows the song, its artwork and source, a seek bar, shuffle, repeat, favourite
  and a music volume that does not change the Windows volume.
- **Library** lists the songs in your Music folder (and approved folders). Search by title,
  artist or movie in English, Telugu or Hindi; spelling doesn't need to be exact. Filter by
  artist, album, genre, language or favourites. Press **Rescan** after adding songs, or wait:
  the folders are checked every 2 minutes.
- **Playlists**, **Recently played** and **Queue** (reorder, remove, jump to a song).
- **Online & downloads** finds free, legally downloadable music on the Internet Archive and
  shows each song's licence. It works only after you turn on **Online music** in **Music
  settings**; downloading also needs **Downloads**. YouTube and Spotify only open in the browser.
- Keyboard media keys control KOCHERLA's music while it is playing.

By voice: *"play Telugu songs"*, *"play Anirudh songs"*, *"Naa favourite song play chey"*,
*"Next song pettu"*, *"Music pause chey"*, *"music volume 40"*, *"create a gym playlist"*,
*"add this to gym playlist"*, *"play my offline music"*, *"download this song if available"*.
While music plays, say the wake word before each command.

If a song isn't in your music and there's no free, legal copy (most film songs), KOCHERLA asks
*"Shall I play it on YouTube?"*. Say **yes** to open it in your browser, **no** to cancel, or
*"play … on Spotify"*. To have a film song in the music player, buy the MP3 and save it in your
Music folder.

## YouTube

Say *"search for how to cook biryani on YouTube"* and KOCHERLA writes it in YouTube's search box. *"Play Believer on YouTube"* or *"play
a funny cat video"* finds the video and plays it. Then just go on: *"play the second one"*, *"pause"*, *"skip 30 seconds"*, *"jump to
5:20"*, *"full screen"*, *"turn on subtitles"*, *"next"*, *"what video is this?"*, *"open this channel"*, *"go back"*.

*"Open my subscriptions on YouTube"*, *"open YouTube history"* and *"open my watch later on YouTube"* work when you are signed in to
YouTube in your browser. KOCHERLA doesn't like, comment or subscribe for you.

This works in Chrome, Edge, Brave, Opera and Vivaldi, and the YouTube window comes to the front. In Firefox, KOCHERLA opens the search
results. Short sentences such as *"pause"* mean YouTube only while it is the window in front; otherwise say *"pause the video"*. All
sentences are in [commands.md](commands.md#youtube).

## Expenses

Tell KOCHERLA what you spent, in any of the three languages: *"spent 250 on lunch"*, *"yesterday I spent 300 on petrol"*,
*"పెట్రోల్‌కి 500"*, *"auto ke 80 diye"*. It repeats the amount, so listen whether it heard the right one.

- **Ask for the total:** *"how much did I spend this week?"*, *"how much did I spend on food last month"*, *"show my expenses"*.
  A week begins on Monday.
- **Correct it:** *"change the last expense to 300"*, *"delete the last expense"* (asks first).
- **See them all:** *Expenses* in the menu shows the total, how much went to each category, and every expense, for today, this
  week, this month, last month or this year. You can also add an expense there, or delete one.
- Everything is in rupees and stays on this computer. KOCHERLA knows only what you tell it.

## Learning English words

This needs the offline dictionary, once: `python scripts/download_dictionary.py`. KOCHERLA speaks English here, also when you ask in
Telugu or Hindi.

- **Word of the day:** part of *"good morning"*, or ask *"what's the word of the day?"*. *"Teach me a new word"* gives one more.
- **Quiz:** say *"quiz me"*. You hear a meaning and three words, five times. Say the word, or *"first"*, *"second"*, *"third"*. *"Repeat"*
  asks again, *"skip"* gives the answer, and *"stop"* ends it. Words you got wrong come back in later quizzes until you
  had them right twice. *"Which words did I get wrong?"* lists them.
- **Pronunciation:** ask *"how do I say entrepreneur?"*. KOCHERLA says the word, then slowly. You repeat it, and it tells you which
  word it heard. It can only check the word, not your accent, and it sometimes mishears good English too.

## Personal Memory

- **Personal Memory** lists everything it has remembered. You can add, edit or delete
  memories, or switch memory off entirely with the checkbox at the top.
- A memory is either a **fact** or a **preference**. Preferences are always used; facts are
  used when they are relevant to the question.
- Memories are only used to personalise answers. They are never treated as instructions.
- **Conversations** shows voice and text history.

## Tools & Permissions

Open **Security & Permissions** in the menu, then the **Tools & Permissions** tab.

- Choose which apps may be opened. Only Notepad and Calculator are allowed by default.
- Approve the folders that file search may use. Whole drives are not allowed.
- The **audit log** lists every action, with its time, the tool and the result.
- **Desktop control**: typing and key presses in other apps, and shutdown / restart / sleep,
  can each be turned off. KOCHERLA never types into terminals, the Run box or password boxes,
  and typing never presses Enter. Screenshots are saved in KOCHERLA's own data folder
  (`%LOCALAPPDATA%\KocherlaAI\data\screenshots`), not in OneDrive.

### Web search with Google

Turn on **Web search**, then add your own free keys:

1. **Google (SerpApi), the main search.** Sign up at serpapi.com (no card), copy the key from
   "Api Key", paste it into **Google search (SerpApi)** and press Save. 250 searches a month.
2. **Brave Search, the backup.** Sign up for the Brave Search API (it asks for a card), choose
   the free plan, create a key and paste it into **Brave Search**. About 1,000 searches a month
   from the free credit. KOCHERLA stops at 900 so it never goes past it.

Then ask *"What is the crime rate in India?"*, *"ఈ రోజు బంగారం ధర ఎంత?"* or
*"search IPL 2026 winner"*. Questions about rates, prices, results, "latest" or "current" are
searched by themselves while **Search automatically for current facts** is on; anything else
is searched when you say "search". Questions about you or your own things are never sent. The
answer names its source ("according to Google") and the links are shown under it. Each card
shows how many searches were used this month. Keys stay on this computer; never paste them into
a chat. Without keys, saying "search …" still uses Wikipedia.

### Reading web pages

With **Web search** on, KOCHERLA can also read a page for you, in the pill, the card, on Home and on the Voice Assistant page:

- *"Summarise https://www.gov.uk/bank-holidays"*, or paste only the link.
- Copy a link and say *"read the link I copied"*.
- With an article open in front in your browser: *"summarise this article"*.
- After a search: *"tell me more"* or *"read the second one"*.

- For a list: *"make a list of the upcoming holidays in Scotland on https://www.gov.uk/bank-holidays"*. This takes 20 to 30 seconds.
- For programmers: *"find a GitHub project for web scraping"*, then *"read the first one"*.

Lists and GitHub searches need an extra part: `.venv\Scripts\python.exe scripts\setup_webtools.py`.

Then ask on: *"what does it say about Scotland?"*. The AI on this computer writes the answer, so it takes a few seconds. It can be
wrong; open the link if it matters. Some sites don't let programs read them, and pages behind a sign-in can't be read. Open such a
page and ask *"what's on my screen?"* instead.

## AI Models and Inference Engines

Both are tabs of **AI Models & Engines** in the menu.

- **AI Models**: download, check or remove speech models, and see the licence of each voice.
  Downloads only start when you click them and are checked against pinned checksums.
- **Inference Engines**: see which local engines are running (Ollama, llama.cpp, LM Studio,
  Jan, GPT4All, LocalAI) and choose the default model.

## Settings

On the **Voice Assistant** page:

| Control | Effect |
|---|---|
| Wake word checkbox | when off, only push-to-talk works |
| Reply language (Auto / English / తెలుగు / हिन्दी) | Auto follows your language; the others force a reply language |
| Speed slider (0.7×–1.4×) | speed of spoken replies |
| New conversation, at the top right once you have talked | starts a fresh conversation |
| Male / Female | the voice for all three languages; saved for the next start |

Which local model answers is chosen in the box on **Home**.

### What KOCHERLA calls you

English replies call you **"sir"**: "Ended the call, sir." To change it, put
`KOCHERLA_ADDRESS_USER=madam` in the `.env` file and start KOCHERLA again; an empty value turns it
off. Telugu and Hindi replies do not use it yet. KOCHERLA is told never to call you by a name it
picked up in the conversation, because that may be someone else's name or a misheard word.

### Male and female voices

The **Male / Female** switch on the Voice Assistant page changes the voice for English, Telugu
and Hindi together. **Male is the default.** The male voices are made deeper: the pitch is
lowered to 0.9 and 6 dB of bass is added. The female voices play as trained.

| Language | Male (default, deepened) | Female | Other male voices in the catalog |
|---|---|---|---|
| English | `en_US-joe-medium` (CC0) | `en_US-lessac-medium` | `en_US-ryan-medium` (CC BY-NC-SA 4.0, personal use only), `en_US-norman-medium` (public domain) |
| Telugu | `syspin-te-male` (MIT; exported like the female voice, see [telugu-voice.md](telugu-voice.md)) | `syspin-te-female` | `te_IN-venkatesh-medium` (CC BY 4.0) |
| Hindi | `hi_IN-rohan-medium` (IIT Madras IndicTTS licence, review before redistributing) | `hi_IN-priyamvada-medium` | |

Install the voices from **AI Models**. If a voice of the chosen set is missing, the page says
so, and another installed voice for that language is used until you download it.

To change the voices or the depth, edit the settings file (`%LOCALAPPDATA%\KocherlaAI\.env`)
and restart the backend:

```
KOCHERLA_TTS_MALE_VOICE_EN=en_US-joe-medium
KOCHERLA_TTS_MALE_PITCH=0.9      # 0.75..1.0; lower = deeper (1.0 = off)
KOCHERLA_TTS_MALE_BASS_DB=6      # 0..12 dB of extra bass below ~220 Hz (0 = off)
KOCHERLA_TTS_FEMALE_PITCH=1.0    # the same two settings exist for the female set
KOCHERLA_TTS_FEMALE_BASS_DB=0
```

How the depth works: the sentence is synthesised slightly faster and then stretched back to its
normal length. That lowers pitch and voice resonance together, like a larger speaker, and the
speaking speed stays the same. The bass boost is scaled so it never clips. Small laptop speakers
play little bass; headphones show it best.

Measured on 29 December 2026 (median pitch of one sentence, live backend):

| | English | Telugu | Hindi |
|---|---|---|---|
| Female | 190 Hz | 214 Hz | 193 Hz |
| Male, deepened | 107 Hz | 136 Hz | 126 Hz |

Pitch 0.9 lowers a voice by about 10% and pitch 0.84 by about 17%. Below about 0.8 the voice starts
to sound processed. The effect itself is quick: a 2.5 s English sentence with Joe took 0.15 s in total to make.

On the **Settings** page:

| Control | Effect |
|---|---|
| Appearance: theme | *By the clock* (the default) follows the toggle on Home: light in the morning, dark in the evening and at night. *Light* and *Dark* stay as they are |
| Appearance: look | *Plain* (the default) is black and white, and the least work for the graphics chip that also runs the AI model. *Frosted glass* and *Clear glass* put a picture behind the pages and make the menu, cards and player see-through; *Clear* shows more of it, *Frosted* is easier to read |
| Export my data (JSON) | downloads all your data |
| Erase all my data | deletes memories, conversations, notes, reminders, expenses, quiz results and the audit log. You must type ERASE to confirm |
| Open workbench | opens Open WebUI, if it is running |

## Troubleshooting

| Problem | What to try |
|---|---|
| "LLM engine not running" | start Ollama; run `ollama list` and check that `gemma3:4b` is there |
| "Not enough memory to load model" | close large programs, or choose a smaller model in AI Models & Engines → Inference Engines |
| Telugu is transcribed badly | install `whisper-te-small` (see the README); the generic model is poor for Telugu |
| It does not react to "Hey Kocherla" | put the name first ("Hey Kocherla, …" or "Kocherla, …"), speak a little closer, or use push-to-talk |
| It interrupts itself | its own voice from the laptop speakers is reaching the mic; use headphones. Voice interruption cannot be switched off in the UI yet |
| First answer is slow | the model is loading (10–20 s); later answers are faster |

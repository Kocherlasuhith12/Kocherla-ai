# Privacy policy

*Applies to KOCHERLA AI for Windows, version 0.x. Last updated 2027-01-01.*

KOCHERLA AI is designed so that your voice, conversations and personal information never
leave your computer.

## What is processed, and where

| Data | Where it is processed | Stored? |
|---|---|---|
| Microphone audio | in memory on your computer, only while the assistant is switched on | **No.** Audio is discarded after transcription |
| Transcribed speech and typed messages | on your computer, by the local speech and language models | Yes, in conversation history, in a local SQLite database |
| A web page you ask it to read | fetched from that website, read in memory on your computer; its text goes only to the local language model | **No.** Its text is forgotten with the conversation, at the latest when KOCHERLA closes. The conversation history keeps your question, the link and the answer; the local audit log keeps the link, or the site's name if you did not say the link |
| A file you attach to a question | read in memory on your computer; its text goes only to the local language model | **No.** The conversation history keeps your question, the file's name and the answer |
| Memories you ask it to keep | on your computer | Yes, until you delete them |
| Notes, reminders | on your computer | Yes, until you delete them |
| Expenses you tell it | on your computer | Yes, until you delete them |
| English words: which ones it told or asked you, and whether you were right | on your computer | Yes. What you say in the quiz or the pronunciation exercise is kept as text in the conversation history, never as sound |
| Battery level and the time of your reminders, for its alerts | on your computer | **No** |
| Which app is in front and when, for the unused apps of the system check | in memory on your computer, while KOCHERLA runs | **No.** Only the program's file and the time, never what its window shows. Apps that you let it close stand in the local audit log |
| Sounds in the room, for Sound Sense (off by default) | in memory on your computer, the last ten seconds | **No sound.** Kept are the times at which the doorbell or the cooker was heard (the last 500), a fingerprint of your doorbell, and three numbers for each look at the laptop's fan |
| The last weather forecast (five cities) and headlines, for when there is no internet | on your computer | Yes, until you erase your data |
| Actions performed (open app, move file, …) | on your computer | Yes, in the local audit log |
| Security events: refused connections (home-network address, kind of device), pairing history | on your computer | Yes, the last 1,000 events |
| Names of programs that used the camera or microphone | on your computer, from Windows' own list | Only if you turn this on (Security page, off by default) |

All of this is stored in `%LOCALAPPDATA%\KocherlaAI\data` on your computer.

## What is not done

- **No cloud processing.** No audio, text or memory is sent to any server. There is no
  fallback to a cloud AI service.
- **No account, analytics, telemetry or advertising.**
- **No background listening.** The microphone is used only after you press *Start assistant*,
  and a "Microphone on" indicator is shown the whole time, or while "Listen for Hey Kocherla in the
  background" is on (off by default; the pill at the top of the screen shows it). Until the wake
  phrase is heard, short sounds are checked locally and then discarded.
- **After you call it by name**, KOCHERLA stays awake. What is said near the microphone is then turned into
  text on your computer, may be answered, and is kept in your conversations, until you say "take rest"
  or turn the microphone off. It waits for its name again while the computer plays sound and during
  a phone call.
- **Sound Sense**, if you turn it on, keeps the microphone open as long as KOCHERLA is open. Sounds are compared on your
  computer and discarded; speech in them is not turned into text. "Sound Sense is listening" stands in the menu meanwhile.
- **No sharing or sale** of any data.

## When the internet is used

The internet is used only when **you** start a download:
- speech models, and the sound model of Sound Sense, from Hugging Face;
- LLMs through Ollama.

These requests contain only the name of the file being downloaded. Downloads are checked
against pinned checksums.

**YouTube and Spotify (when you ask).** "Play … on YouTube" or "… on Spotify" searches
in your own browser or the Spotify app. Your search words then go to YouTube or Spotify, under
their privacy policies, as if you had typed them yourself. KOCHERLA itself sends nothing to them.
To use the YouTube page, KOCHERLA reads its search box, the titles, the player's buttons and the address through Windows UI Automation,
only when a command needs them. To know whether YouTube is open, it looks at the titles of the open windows for the word "YouTube" when
you say something; other titles are not kept. The action history keeps what you asked for and the title of a video that was opened. When
you ask which videos are on the page, only the number is kept. A paired tablet can't have the page read out.
This can be turned off (`youtube_enabled`, see docs/actions.md).

**WhatsApp messages and contacts (when you ask).** Contacts you save (names, other names and phone
numbers) are stored only in the local database, and are included in export and erase. A message is
sent only after you confirm it, through your own WhatsApp Desktop app, and then travels under
WhatsApp's own terms and privacy policy, as if you had typed it. To send it, KOCHERLA reads only
the chat's typing box and the Send button through Windows UI Automation; it does not read your
chats or WhatsApp contacts. In the local action history, a sent message keeps the contact's name
and the message text, not the phone number; saving a contact by voice records the number you said.

**Gmail (when you ask).** "Open Gmail" opens mail.google.com in your own browser, which uses
your own Google sign-in. KOCHERLA sends nothing to Google and cannot read or send your mail. To
check that the page opened, it looks at the browser window's title and keeps only a yes/no; the
title, which can contain your email address, is not stored or logged. The same setting as
YouTube turns this off.

**Playing a YouTube video with your own key (optional; only in browsers such as Firefox, where KOCHERLA can't use the page).** If you
save a YouTube Data API key in Tools & Permissions, "play … on YouTube" there first sends the search words, your key, and the
region/language hint (India; Telugu, Hindi or English) to Google's YouTube Data API to find the
top video, then opens that video in your browser. Google's terms and privacy policy apply to
that request. The key is stored only in the local database and is never shown again or written
to the audit log. Without a key, nothing is sent by KOCHERLA; the search page opens as above.

**Web search (optional, off by default).** If you turn on "Web search" in Tools & Permissions,
asking KOCHERLA to search ("search the web for …", "… గురించి వెతుకు", "… खोजो") sends only the
search words. They go to **SerpApi** (which runs the search on Google) if you saved a SerpApi
key, then to **Brave Search** if you saved a Brave key, and to Wikipedia and DuckDuckGo's Instant
Answer API only when neither answers. SerpApi and Brave receive your own API key with the
search words, so they can link the searches to your account with them; see the privacy
policies on serpapi.com and brave.com. No voice, conversation or
other data is sent. With **Search automatically for current facts** on (the default while web
search is on), questions that clearly need current facts, such as rates, prices or results, are
sent the same way without the word "search". Questions about you or your own things (my,
నా, मेरा, notes, contacts) are never sent. Other questions stay on this computer. The results are
used once to answer and recorded in the local audit log. Turn off either switch at any time.

**Reading web pages (part of the "Web search" switch).** If you ask KOCHERLA to read a page, it is fetched straight from that
website. The website sees your internet address, as it does when you open the page yourself, and that a program is
reading which prefers English, Telugu or Hindi. It gets no cookies, no sign-ins and not your question. Wikipedia pages come from Wikipedia's API. If you ask for projects on GitHub, the words you search for go to
GitHub's public API, without an account. Lists are made on your computer: the programs that make them cannot reach the internet. KOCHERLA looks at the clipboard only when you ask about the
link you copied, and at the browser's address bar only when you ask about the page that is open. Don't ask it to read a private
one-time link (a sign-in or password-reset link): reading it can use it up.

**News headlines (optional, off by default).** If you turn on "News headlines" in Tools &
Permissions, asking for the news ("what's the news", "cricket news", "తాజా వార్తలు", "आज की खबरें")
fetches Google News' public RSS feed (news.google.com), or the BBC News feed if Google cannot be
reached. The request contains only the topic words, if you named one, and the language (English,
Telugu or Hindi, for India). The request names the app (KOCHERLA-AI) but carries no account, key,
voice or conversation. It reaches their servers from your internet address. Headline links in the
chat open in your browser only if you click them; the publisher's site then applies its own policy.

**Online music (optional, off by default).** If you turn on "Online music" in Music → Settings,
a song that is not in your own library is searched for on the Internet Archive (archive.org)
through its public API. The request contains only the song words and names the app
(KOCHERLA-AI); it carries no account, key, voice or conversation, and reaches their servers from
your internet address. Only songs with a Creative Commons or public-domain licence are used. If
"Downloads" is also on, the song file is downloaded from archive.org into your download folder,
with its licence; otherwise it is kept in a small local cache (the last 5 songs). Each download
is recorded in the local audit log. When nothing suitable is found there, YouTube opens in your
browser as described above. Your library, playlists, favourites and listening history never
leave the computer.

**Local actions** (music from your own folders, volume, apps, timers, routines) use no network at all. This is
checked by tests that block every non-local connection.

**Your Android phone (optional, off until you pair it).** With the KOCHERLA Companion app, your phone
and your computer talk directly over your home Wi-Fi, encrypted; nothing goes through a server. The
phone sends its battery, network and screen state, the names of its installed apps, and the result
of each command. If you allow "Say who is calling" in the app (Android calls this permission "Call
logs"), it also sends the number of a call that is ringing. Your computer keeps that number in memory
only while the phone rings, and does not write it to the audit log. The app does not read your call
history or contacts.

Two more things happen only if you allow them in Android's settings. **Notifications:** the phone sends new ones
while reading them aloud is on, and those in its notification shade when you ask. **The phone's screen:** it
sends the text of the open app, once, when you ask. One-time codes it recognises are blanked out on the phone, and password
fields are skipped. Your computer shows and speaks these texts and does not save them; the audit log holds
only how many there were, and the AI model never gets them. They are not read out on paired devices. Anyone near your
computer can hear or see them: say "stop reading my notifications" to end that.

**Answering a message:** if you say "reply …" and then yes, your words go to your phone, and the phone hands them to the
app the message came from, which sends them as its own message. That app's own rules apply from there. Your words are kept in
Conversations and the audit log like anything you say to KOCHERLA; the name of the person is not added. KOCHERLA never
sends a message without your yes.

**Finding your phone:** "where's my phone?" only tells the phone to ring. The app has no permission for your location
and sends none.

A number you ask KOCHERLA to call or
dial is recorded in the local audit log.

**Live weather (optional, off by default).** If you turn on "Live weather" in Tools &
Permissions, asking for the weather sends the city name to Open-Meteo's geocoding service and
the city's coordinates to its forecast service (open-meteo.com). Nothing else is sent: no
account, no API key, no voice, no conversation. Like every Open-Meteo request, it reaches their
servers from your internet address. Each lookup is recorded in the local audit log. The last
city you asked about is stored locally, so "weather" on its own means that city.

The optional Open WebUI workbench runs with its offline mode and telemetry turned off.

## Your controls

- **See and change:** the *Personal Memory*, *Conversations* and *Tools & Permissions* pages
  show what is stored, including the audit log. The *Security* page shows the security events, the
  pairing history and which keys are saved (never the keys themselves).
- **Switch off memory:** use the checkbox on the Personal Memory page.
- **Export:** *Settings → Export my data* downloads everything as JSON.
- **Erase:** *Settings → Erase all my data* permanently deletes memories, conversations, notes,
  reminders, expenses, quiz results, the audit log, the security events and pairing history, and music history, playlists, favourites, play counts and the saved
  queue (not your music files). Uninstalling and deleting the data folder removes everything
  else.

## Security

- The assistant's service only accepts connections from this computer (127.0.0.1). If you turn on
  iPad & phone access (off by default), devices you paired can also connect over your home network,
  encrypted.
- Other websites open in your browser cannot use it.
- Other programs need a per-install access key.
- Tools can only open allowed apps and approved folders.
- Sensitive actions require your confirmation. On the *Security* page you can block any kind of action,
  limit or disconnect a device, and stop all automation at once.
- Saved API keys and the Spotify sign-in are encrypted by Windows for your account. This does not
  protect them from a program that already runs under your own Windows account.

## Children

KOCHERLA AI is not directed at children under 13 and does not knowingly collect their data.
Because all data stays on the device, no data reaches the developer in any case.

## Contact

For questions, open an issue on the project's GitHub repository.

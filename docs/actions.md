# Actions: device automation in KOCHERLA

KOCHERLA can act on the computer: play local music, control the volume, open and close apps,
open YouTube or Spotify, set timers and alarms, and run routines. Commands work by voice or
typed, in English, Telugu or Hindi, in native script, romanised, or mixed.

Status on 2027-01-01: the actions work on **Windows**, and a paired Android phone can be controlled
too ([Android phone](#android-phone), experimental). What is missing is under
[Not yet built](#not-yet-built).

## How a command is handled

```
text (from STT or typed)
  └─ intent router (backend/actions/router.py)
       1. core intents: stop, yes/no, remember, notes, reminders, time, weather, calculator, open app
       2. routine triggers: "good morning", "coding mode on", "స్టడీ మోడ్ ఆన్ చేయి"
       3. device command rules: backend/actions/commands.py
       4. multi-step: "set volume to 30 and play some music" (every part must match a rule)
       5. optional local-LLM classifier (OFF by default, see below)
  └─ action engine (backend/tools/registry.py)
       validate arguments against the action's schema
       check permissions (enabled apps, online settings)
       ask for confirmation when needed, once per command or routine
       run, then verify the effect
       write everything to the audit log
  └─ spoken reply (backend/actions/phrases.py), in the user's language
```

Anything the router does not recognise as a command goes to the LLM as normal conversation.

## Actions

| Action | What it does | Confirmation | How the result is verified |
|---|---|---|---|
| `media_play` | Plays songs from your music folders (by song, artist, album or folder name; no name = shuffle all) | no | audio samples reached the output device |
| `media_control` | Pause, resume, next, previous, stop | no | KOCHERLA's player: the playback position stops or moves again. Other players: see below |
| `media_status` | What is playing | no | (read-only) |
| `volume_set`, `volume_change`, `volume_mute` | System volume | no | the new level and mute state are read back from Windows |
| `open_app` | Opens an app you allowed | **yes** | its process is seen running (or a new window, for File Explorer) |
| `close_app` | Asks an app you allowed to close, like clicking ✕ ("close notepad", "spotify close cheyyi", "नोटपैड बंद करो") | **yes** | its windows are gone. Apps can still ask to save; nothing is force-closed |
| `youtube_close` | "Close YouTube" (also "youtube close cheyyi", "यूट्यूब बंद करो"): closes the YouTube tab in the browser | no | Ctrl+W is pressed only after that window is checked to be in front and still showing YouTube; then its title must change. A YouTube tab behind another tab is not visible to Windows, so it is left alone |
| `youtube_open` | Writes the words in YouTube's search box and presses Search, or opens YouTube ([below](#youtube)) | no | YouTube's page shows the results for these words. In a browser that does not show its pages to KOCHERLA: the browser is seen running |
| `youtube_play` | "Play X on YouTube": searches on the page, opens the video and starts it ([below](#youtube)). In a browser that does not show its pages to KOCHERLA it opens the top video with your own free YouTube Data API key, and without a key the search results | no | the video's page is open and the player shows that it plays. With the key: the browser is seen running |
| `youtube_pick` | Plays a video from the YouTube page that is open, by its number or by words of its title | no | the same |
| `youtube_control` | The player: play, pause, next, previous, move inside the video, sound, captions, full screen, theater mode, speed, YouTube's Skip button for adverts, and scrolling to more videos | no | read from the player afterwards. The speed cannot be read, so it is `unverified` |
| `youtube_go`, `youtube_channel` | YouTube's own pages (home, subscriptions, history and so on), the page before, and channels | no | the address of the page |
| `youtube_titles`, `youtube_now` | Reads out the first five titles on the page, or the title and channel of the video. Only at the computer, not from a tablet | no | (data) |
| `brightness_set`, `brightness_change` | Screen brightness (built-in laptop screens; external monitors usually do not support it) | no | the new level is read back from Windows (WMI) |
| `task_add`, `task_list`, `task_done` | Local to-do list, also shown on the **Tasks** page (add, tick off, edit, delete; numbers match "task 2 done") | no | saved in / read from the local database |
| `task_remove` | Deletes a task | **yes** | removed from the local database |
| `web_search` | Looks something up: Google through SerpApi (your key), then Brave Search (your key), then Wikipedia + DuckDuckGo Instant Answers. Without internet the local model answers and says so ([offline.md](offline.md)). Internet, off by default | no | (data) |
| `web_read` | Reads a public web page (an address, the link you copied, or the page open in the browser), so that the local AI can answer from it ([below](#web-pages)). Internet, comes with Web search | no | (data) |
| `web_list` | Makes a list of something from a public web page, with ScrapeGraphAI and the local AI ([below](#web-pages)). Internet, comes with Web search | no | every entry is checked against the page |
| `github_search` | Finds public projects on GitHub, with Agent-Reach ([below](#web-pages)). Internet, comes with Web search | no | (data) |
| `news` | Reads the latest 5 headlines (top stories, or about a topic) in English, Telugu or Hindi, as published, with links in the chat. Google News RSS, or BBC News when Google cannot be reached. Internet, off by default | no | (data) |
| `spotify_open` | Connected account: plays the song, artist, album, playlist or Liked Songs in the Spotify app. Not connected: opens Spotify search | no | Spotify reports that item playing (connected); Spotify or the browser is seen running (search) |
| `shop_search` | "Order biryani on Swiggy", "blinkit lo milk kavali", "स्विगी से बिरयानी मंगाओ": opens Swiggy, Swiggy Instamart, Zomato, Blinkit or Zepto on a search for it. A named restaurant goes first ("biryani from Paradise" searches "Paradise biryani"). Used on the paired phone when it is connected, otherwise in your browser; "on my phone" / "on my laptop" choose. Zomato has no public search link, so it opens Zomato and you type the dish. **It never adds to a cart, orders or pays**: you do that in the app, and its checkout opens your UPI app (PhonePe or another) for your fingerprint or UPI PIN. Full details: [android-companion.md](android-companion.md#food-and-groceries) | no | phone: with Usage access, the store's app (or the browser) is seen in front; the search results themselves cannot be checked. Browser: the default browser is seen running |
| `gmail_open` | Opens Gmail (`https://mail.google.com/mail/`) in your default browser, or in Chrome or Edge when you name it. It only opens the page: your browser keeps your own Google sign-in, and KOCHERLA never reads or sends mail | no | the browser is seen running; the reply says "Opened Gmail" only when a window whose title shows Gmail (or Google's sign-in page) appears. The title itself is not stored, because it can contain your email address |
| `email_draft` (voice only) | "Send an email to my boss saying I'm sick" (also Telugu and Hindi). The local model writes the subject and body; the card shows them, editable, with the address from Contacts (or a box to type it). **Send** opens the draft in Gmail's compose window in your browser (`POST /api/email/compose`, mail.google.com links only), and you press Send there | no | KOCHERLA never sends mail and never says an email was sent. The audit log keeps the address only, not the subject or body |
| `whatsapp_send` | Sends a WhatsApp message to a saved contact through your own WhatsApp Desktop app: opens the chat with the message typed in, then clicks WhatsApp's Send button | **yes, always** (the message is read back) | the message is seen in the chat's typing box before sending, and gone from it afterwards. Delivery (the ticks) cannot be checked |
| `contact_save` | Saves a name and phone number on this device (also the **Contacts** page) | only when it would change a saved number | saved in the local database |
| `set_timer`, `set_alarm` | Timers and alarms, announced by voice when due | no | saved in the local reminder list |
| `run_routine` | Runs a routine | **yes** if any step needs it, asked once | each step is verified on its own |
| `get_weather` | Live weather (internet, off by default); without internet the last forecast, with its time | no | (data) |
| `window_focus` | Brings an open app's window to the front ("switch to Chrome") | no | it is read back as the front window |
| `window_action` | Minimise, maximise, restore, or snap to the left / right half of the screen. No app named = the window you were using (the front one, or the one behind KOCHERLA) | no | Windows reports it minimised / maximised / restored, or its position is read back |
| `show_desktop` | Minimises every window (like Win+D), or brings them back | no | the windows are read back as minimised (or back) |
| `window_list` | Names the open windows | no | (read-only) |
| `lock_pc` | Locks the computer | no | Windows' lock screen (LogonUI.exe) is seen running |
| `screenshot` | All screens as a PNG in `%LOCALAPPDATA%\KocherlaAI\data\screenshots` (on this computer only, never uploaded or synced) | no | the file is on disk with the screen's size |
| `dark_mode` | Windows dark or light mode (the Settings → Colours switch) | no | the setting is read back from the registry |
| `open_settings` | Opens a Settings page: Wi-Fi, Bluetooth, display, sound, battery, Windows Update, notifications, night light, Focus and others. Windows has no public switch for Wi-Fi, Bluetooth or Focus, so "turn on Wi-Fi" opens its page and the reply says so | no | the Settings window is seen |
| `power` | Shut down or restart after a delay (1 minute unless you say "in 10 minutes"), using Windows' own `shutdown.exe` timer; or sleep after 10 seconds. Rules only: never chosen by the LLM router | **yes, always** | Windows accepted the timer. Sleep is reported as starting in 10 seconds, never as done |
| `power_cancel` | Cancels a scheduled shutdown, restart or sleep ("cancel shutdown") | no | Windows' `shutdown /a` succeeded; "nothing is scheduled" is said as that |
| `type_text` | Types text, in any language, into an app you name or the window you were using. Rules only | no | the text is read back from the focused box with UI Automation. Apps that don't expose their text are reported as "typed, but not checked" |
| `press_keys` | Presses a key or shortcut from a fixed list: Enter, Tab, Escape, arrows, copy, paste, cut, select all, undo, redo, save, find, new tab, close tab, refresh, zoom... Rules only | no | copy and cut: the clipboard changed. Other keys: reported as pressed, because Windows can't tell what an app did with them |
| `system_info` | "Battery entha?": battery level and charging | no | (read-only) |
| `expense_add` | "Spent 250 on lunch", "పెట్రోల్‌కి 500", "auto ke 80 diye": saves money spent, in rupees, with its category and day. Rules only | no | read back from the local database |
| `expense_total`, `expense_list` | "How much did I spend this week?": the total by category for a day, week, month or year, for all or for one thing; "show my expenses" reads the latest 5. Rules only | no | (read-only) |
| `expense_change` | "Change the last expense to 300", "make the lunch expense 300". Rules only | no | read back from the local database |
| `expense_delete`, `expense_remove` | "Delete the last expense", "remove the lunch expense": the first finds the entry, the second deletes it. Rules only, and not in multi-step commands | **yes, always** (the amount and what it was for are read back) | it is gone from the local database |
| `word_of_day` | "Word of the day", "teach me a new word": an English word with its meaning and an example, from the offline dictionary. Rules only | no | (data) |
| `word_progress` | "What's my quiz score", "which words did I get wrong". Rules only | no | (read-only) |
| `alerts_set` | "Turn off alerts", "turn on alerts": whether KOCHERLA speaks up by itself. Rules only | no | the saved setting |
| `system_check` | "Check the system": the computer and what KOCHERLA needs, and the open apps that are not being used ([below](#system-check)). Rules only | no | (read-only) |
| `apps_close` | Asks apps from that list to close, as a click on X does. Only at the computer | **yes, always** (the "Close" button beside an app is a yes) | their programs no longer run |
| `apps_end` | Ends apps from that list that did not close | **yes, always** ("Unsaved work in it would be lost") | their programs no longer run |
| `internet_status` | "Is the internet working?", "can you work without the internet?" ([offline.md](offline.md)). Rules only | no | (data) |
| `sound_sense` | Turns Sound Sense on or off ([sound-sense.md](sound-sense.md)). On only from this computer. Rules only, like all `sound_…` | no | it listens, or has stopped |
| `sound_model_download` | Downloads the sound model (6 MB) | **yes** | both files have the right SHA-256 |
| `sound_doorbell`, `sound_whistles`, `sound_heard` | Learn or forget your doorbell; count whistles; what was heard today | no | (data) |
| `sound_fan` | Listens to the laptop's fan, learns it again, or tells the temperature | no | (data) |

All schemas are available in the OpenAI / MCP function format at `GET /api/actions`.

### Verification and honest replies

An action that checks its effect is reported as `ok` only if the check passed. Otherwise the
status is `unverified`, and the reply says what was attempted, not that it worked: for example
"I asked Notepad to close, but it is still open. It may be asking to save your work."

**Media keys:** when KOCHERLA's own player is idle, "pause", "next" and so on are sent as
Windows media keys to whatever player has media focus (Spotify, a YouTube tab). Windows does
not report whether that player reacted, so these are always `unverified`, and the reply says
"I sent the pause command to your media player".

## Example commands

| | English | Telugu | Hindi |
|---|---|---|---|
| Music | "play arijit singh songs", "pause", "next song" | "ఇళయరాజా పాటలు పెట్టు", "పాట ఆపు", "తర్వాతి పాట", "paata pettu" | "किशोर कुमार के गाने बजाओ", "गाना रोको", "agla gaana" |
| Volume | "volume up", "set volume to 40", "mute" | "సౌండ్ పెంచు", "వాల్యూమ్ యాభై పెట్టు", "sound penchu" | "आवाज़ बढ़ाओ", "वॉल्यूम 60 करो", "awaaz kam karo" |
| YouTube | "play believer on youtube", "search for rice recipes on youtube", "play the second video", "skip 30 seconds" | "యూట్యూబ్ లో బాహుబలి పాటలు పెట్టు", "youtube lo pushpa songs pettu" | "यूट्यूब पर भजन चलाओ", "youtube pe lofi chalao" |
| Apps | "open notepad", "close the calculator" | "నోట్‌ప్యాడ్ ఓపెన్ చేయి", "vs code close cheyyi" | "नोटपैड खोलो", "chrome band karo" |
| Timers | "set a timer for 1 hour 30 minutes", "set an alarm for 6:30 am", "wake me up at half past six" | "ఐదు నిమిషాలు టైమర్ పెట్టు", "ఉదయం ఆరున్నరకి అలారం పెట్టు" | "दस मिनट का टाइमर लगाओ", "सुबह साढ़े छह बजे का अलार्म लगाओ" |
| Routines | "good morning", "start coding mode" | "శుభోదయం", "కోడింగ్ మోడ్ ఆన్ చేయి" | "सुप्रभात", "coding mode chalu karo" |
| Brightness | "set brightness to 70", "dim the screen" | "బ్రైట్‌నెస్ పెంచు", "brightness takkuva cheyyi" | "ब्राइटनेस कम करो", "brightness 50 karo" |
| Tasks | "add buy milk to my tasks", "what are my tasks", "mark buy milk as done", "remove task 2" | "పాలు కొనాలి టాస్క్‌లో యాడ్ చేయి", "నా టాస్క్‌లు ఏంటి", "pani list lo milk add cheyyi", "buy milk task ayipoyindi" | "दूध लाना टास्क में जोड़ो", "मेरे टास्क क्या हैं", "task list mein doodh add karo" |
| Web search | "search the web for chandrayaan 3", "google charminar" | "వెబ్ లో చార్మినార్ గురించి వెతుకు", "charminar gurinchi internet lo vetuku" | "ताजमहल के बारे में इंटरनेट पर खोजो", "internet pe taj mahal search karo" |
| Web pages | "summarise https://www.gov.uk/bank-holidays", "read the link I copied", "summarise this article", then "what does it say about Scotland?"; "make a list of the prices on https://..."; "find a GitHub project for web scraping" | (English only for now) | (English only for now) |
| Gmail | "open gmail", "check my email", "open gmail in chrome" | "జీమెయిల్ ఓపెన్ చెయ్యి", "నా మెయిల్స్ చూపించు", "chrome lo gmail open cheyyi" | "जीमेल खोलो", "क्रोम में जीमेल खोलो", "gmail kholo" |
| WhatsApp | "send a WhatsApp to Amma: I'll be late", "tell Ravi on WhatsApp that I'm coming", "save Amma's number 98765 43210" | "అమ్మకి వాట్సాప్‌లో నేను లేట్ అవుతాను అని పంపు", "amma ki whatsapp lo late avutha ani pampu", "అమ్మ నంబర్ 9876543210 సేవ్ చేయి" | "मम्मी को व्हाट्सएप पर भेजो कि मैं लेट हो जाऊँगा", "papa ko whatsapp karo ki ghar aa raha hoon" |
| Expenses | "spent 250 on lunch", "how much did I spend this week?", "delete the last expense" | "పెట్రోల్‌కి 500", "ఈ వారం ఎంత ఖర్చు చేశాను", "auto ki 80 ichanu" | "auto ke 80 diye", "इस हफ्ते कितना खर्च किया", "लंच पर 250 खर्च किए" |
| English words | "word of the day", "quiz me", "how do I say entrepreneur?" | "ఈరోజు పదం ఏమిటి", "క్విజ్ మొదలుపెట్టు", "entrepreneur ఎలా పలకాలి" | "aaj ka word kya hai", "क्विज़ शुरू करो", "entrepreneur kaise bolte hain" |
| News | "what's the news today", "cricket news", "news about hyderabad", "telugu news" | "తాజా వార్తలు చెప్పు", "క్రికెట్ వార్తలు", "news cheppu" | "आज की खबरें सुनाओ", "क्रिकेट की खबरें", "aaj ki khabar sunao" |

"Open YouTube and play a song" (one or two steps) becomes a single `youtube_play`. With no song
named it plays latest Telugu / Hindi songs or trending songs, by the reply language.

### Web search answers

**Where results come from**, in this order (`backend/tools/online.py`):

1. **Google through SerpApi**, with the user's own SerpApi key. SerpApi is a third-party service
   that fetches Google's results (answer box, knowledge panel, organic results, for India: `gl=in`,
   `google.co.in`, `hl` = the question's language). Free plan: 250 searches a month, no card.
2. **Brave Search API**, with the user's own key, when SerpApi has no key, is used up, rejects the
   key, fails or finds nothing. Brave's free $5 monthly credit covers about 1,000 searches; its
   sign-up asks for a card.
3. **Wikipedia + DuckDuckGo Instant Answers** (no key), only when neither of the above answers.

KOCHERLA counts the searches it sends to each provider per calendar month in the local database
and skips a provider at its limit (`KOCHERLA_SERPAPI_MONTHLY_LIMIT=250`,
`KOCHERLA_BRAVE_MONTHLY_LIMIT=900`, the latter leaving a margin inside Brave's free credit). The
count is shown in Tools & Permissions. Keys are stored locally, never returned by the API, and
never written to the audit log (only "saved" / "removed").

**When it searches.** Saying so always works: "search crime rate in India", "search the web for …",
"google …", "… గురించి వెతుకు", "… खोजो". With **Search automatically for current facts** on (Tools &
Permissions, on by default while web search is on), questions that clearly need current facts
are searched without the word "search": rates, prices, statistics, results, election and
office-holders, "latest", "current" (`backend/actions/autosearch.py`), for example "What is the
crime rate in India?", "ఈ రోజు బంగారం ధర ఎంత?", "भारत में अपराध दर कितनी है?". It never searches
questions about the user or their own things (my / నా / मेरा, notes, contacts, family words),
questions to the assistant ("how are you today?"), time, date, weather, news or maths. It runs
only after the command rules found nothing, so commands are unchanged (command benchmark on
2026-12-29: 88/88 and 45/45 held-out, 0 false actions, before and after). Automatic search
answers only from Google or Brave: without a key, or if both fail, the local model answers as
before, because the Wikipedia fallback gave off-topic results (a Telugu question about crime
rates returned an article about money). Results are treated as untrusted data.

* **English:** the local model summarises the results, told to use only them and to copy names,
  dates and numbers as given (temperature 0.2).
* **Telugu / Hindi:** when a result is written in the user's script, its first two sentences are
  read out as written ("వికీపీడియా ప్రకారం: …"). The local model is not used for these, because in a
  live test on 2026-12-20 it gave Charminar the wrong builder and said nothing was found for the
  Taj Mahal, although the results had both. If there is no result in the user's script, the model
  translates from the English results, with the same accuracy risk.
* Wikipedia and DuckDuckGo answer facts, not today's news, scores or prices; Google and Brave results
  can. Use News for headlines.
* **Fixed 2026-12-29:** with llama.cpp (gemma3) every English search answer failed with "Unable to
  generate parser for this template", because the results were sent as a second system message.
  System messages are now merged into one (`merge_system` in `backend/inference/base.py`).

### News

* Headlines are read **as published**, numbered; the local model does not summarise or rewrite
  them, so nothing is made up. English names each publisher. Telugu and Hindi leave publisher names
  out, because they are in Latin script and the Telugu and Hindi voices cannot read it.
* Language: the one you ask for ("telugu news", "హిందీ వార్తలు"), else the language of your words
  ("వార్తలు", "khabar sunao"), else the language KOCHERLA is answering in.
* A topic ("cricket news", "హైదరాబాద్ వార్తలు") searches Google News for the last two days, newest
  first. Without a topic: Google News top stories for India, or the BBC feed (BBC News India,
  BBC Telugu, BBC Hindi) if Google cannot be reached. Items older than three days are dropped.
* Talk about the news ("I saw the news today", "what is fake news", "which news channel is best")
  stays conversation. "youtube lo telugu news pettu" plays a YouTube video instead.
* Feeds are untrusted XML: they are size-capped, and a feed that declares a DTD or entities is
  refused.
* Known limits: some Telugu and Hindi headlines contain English words ("KCR:"), which the
  Telugu/Hindi voice may skip. Five long headlines take about a minute to read; say "stop" to end.

### Expenses

* **What is saved:** the amount, what it was for, its category and the day, in the local database. The categories are fixed: food,
  groceries, travel, bills, the house, shopping, health, personal care, education, entertainment, gifts and donations, and
  other things. "I put it under other things" means that KOCHERLA did not know the word; it is counted all the same.
* **A wrong entry is worse than a missed one.** A sentence counts only with an amount and a sign that money was spent
  ("spent", "paid", "కట్టాను", "diye"), or as a well-known thing with nothing else around it ("lunch 250"). "Spent 2 days in
  Goa" and "remind me to pay 500 to Ravi" are not expenses.
* **Listen to the amount** in the reply ("Saved 250 rupees for lunch, sir."): speech recognition can mishear a number. "Two fifty" is
  taken as 250.
* A week begins on Monday. Only rupees: an amount in another currency is refused, not converted.
* **The Expenses page** shows the total and each category for today, this week, this month, last month or this year, and every
  expense with a Delete button. What is typed there is sorted like a spoken sentence, unless a category is chosen by hand.
  An expense told by voice appears on the open page within 5 seconds.
* It is a notebook, not your bank: KOCHERLA knows only what you tell it. There is no page for it yet; the data export has
  all entries.

### English words: word of the day, quiz and pronunciation

These need the offline dictionary (`python scripts/download_dictionary.py`) and speak English.

* **The word of the day** is the same all day, from a list of useful words chosen for this (`backend/learning/wordlist.py`).
* **The quiz** asks five questions. You hear a meaning and three words, and say the word, or "first", "second" or "third". New
  words of the day are asked, too. A word you got wrong, skipped or did not know comes back until it was right twice.
* **The pronunciation exercise** says the word, says it slowly, and listens. It tells you which word the speech recognition heard, and
  gives you three tries. That is all it can check: it cannot judge an accent or single sounds, and a good accent can
  still be misheard. Words that sound the same ("flour", "flower") count as right.
* During both, other commands still work, and the question stays open. They end with "stop", at the end, or when you are quiet
  twice.
* **Checked on 2027-01-01 with artificial voices only:** 35 of 39 spoken quiz answers were understood with the small speech model, and none
  was marked wrong by mistake. Real voices are still to be tried.

### Speaking up by itself

* **Battery:** at 15 percent and again at 7, while the charger is out. Each is said once until you plug in. The level comes
  from Windows, every 20 seconds.
* **Reminders:** 5 minutes before one, if you set it at least 10 minutes ahead. Timers and alarms are not announced early.
* It waits for a quiet moment: not while you talk, in the middle of a quiz, or during a call on the paired phone.
* KOCHERLA must be running. Turn it off with "turn off alerts", or with the switch on the Reminders & Alarms page; the
  reminders themselves stay on.

## Web pages

`backend/web`. KOCHERLA fetches one page, keeps its text and lets the local AI answer from it. Works in the pill, the card, on Home
and on the Voice Assistant page. It needs the **Web search** switch.

| Say | What is read |
|---|---|
| "summarise https://...", "read python dot org slash about", a link alone | that page |
| "what does gov.uk say about bank holidays" | that site's front page |
| "read the link I copied" | the link on the clipboard |
| "summarise this article", "what does this website say about the price" | the page open in front in Edge, Chrome, Brave or Firefox |
| after a web search: "tell me more", "read the second one" | the page behind that result |
| after a page: "what does it say about X?", "tell me more" | nothing new: the text it already has |
| "make a list of the upcoming holidays in Scotland on https://..." | that page, for a list (also "in this article", "from the link I copied" and, after a page, "on it") |
| "find a GitHub project for reading web pages", "search GitHub for a to-do app" | GitHub's search; then "read the first one" |
| "read the GitHub project owner/name" | its description and README |

* **The steps** (`reader.py`): fetch the page (2 MB at most), leave out menus, hidden text and scripts, and pick the parts that fit
  the question. The local AI gets at most 450 tokens of it for a summary and 330 for a question, because it has to read them before it can
  speak. So a summary of a long page is a summary of its beginning; ask about a topic to reach the rest.
* **The reply** starts with "I've read the page on ..." while the AI reads. On the development laptop the first words of the
  answer came after 3 to 3.5 seconds when it was idle, and after 5 to 6 seconds in everyday use (2 January 2027, two public pages). Web
  search answers are as fast as before: a page is only read when you ask.
* **Only public pages.** Addresses on the computer or the home network are refused, also after a redirect. A page is fetched without
  cookies and without your sign-ins, so what you see when signed in may be missing.
* **Sites that refuse programs are left alone.** KOCHERLA says so and offers to read the screen instead. It does not pretend to be
  a browser and solves no captchas. Wikipedia is read through its official API.
* **A page is data.** The AI is told that its text holds no instructions, and no command is ever taken from it.
* **Not read:** PDF and other files (attach them on Home), and pages that are empty until their scripts run.
* A paired tablet or phone can have an address read, but not the copied link or the open page of the computer.

### The three projects behind it

| Project | Used for | Not used |
|---|---|---|
| [Scrapling](https://github.com/D4Vinci/Scrapling) | turning a page into text (in KOCHERLA's own environment) | its browsers, disguises and captcha solvers (not installed) |
| [ScrapeGraphAI](https://github.com/ScrapeGraphAI/Scrapegraph-ai) | lists from a page, with the AI on this computer | its cloud AI connectors, its browsers, its search |
| [Agent-Reach](https://github.com/Panniantong/Agent-Reach) | finding and reading public GitHub projects | its channels that go through cloud services (Exa, Jina) or the user's signed-in accounts (X, Reddit, LinkedIn ...), and YouTube |

ScrapeGraphAI and Agent-Reach are optional. They need Python 3.12 or 3.13 and a hundred packages, so they have an environment of their own
(`%LOCALAPPDATA%\KocherlaAI\webtools`, about 500 MB, versions in `requirements-webtools.txt`):

    .venv\Scripts\python.exe scripts\setup_webtools.py            # --remove deletes it again

Without them, a list is answered by the AI like any other question about a page, GitHub pages are read as web pages, and a GitHub search
says that the tools are not installed.

* **They run only while they work**, as a program without a window, for one request (`helpers.py`, `worker.py`). An interruption ends it.
* **Their network is closed** before they load, except for the one place the job needs: the AI model on this computer for a list,
  `api.github.com` for GitHub. ScrapeGraphAI would otherwise report prompts and page text to its makers; that is also switched off in its
  settings. They see none of KOCHERLA's or GitHub's keys, and get an empty home folder of their own.
* **KOCHERLA fetches the page itself**, with the same rules as above, and gives ScrapeGraphAI the text. If headings name what is asked for
  ("in Scotland"), only the text under them. It reads about 6,400 characters at most and says when a page was longer.
* **Every entry is checked**: one with a number that is not on the page, or with many words that are not, is left out.
* **Lists take a while.** KOCHERLA says at once that it is making the list. On the development laptop a list of nine entries then took 27
  seconds in the card (2 January 2027, busy laptop); eight of them are ScrapeGraphAI loading, partly while the page is fetched.
* GitHub answers 60 requests an hour without an account. None is used. A search took one second, reading a project too.

## YouTube

KOCHERLA uses the YouTube page in your own browser the way a screen reader does: Windows' accessibility interface (UI Automation) shows
the search box, the titles and the player's buttons, and presses them (`backend/youtube`). It works in Chrome, Edge, Brave, Opera and
Vivaldi. In other browsers, "play" and "search" open an address as before, and the other commands say that they can't see the page.

* **Which page:** the tab that shows YouTube, also when it is behind another tab. When there is none, a new one is opened. The YouTube
  window comes to the front, because a browser does not keep a covered page up to date.
* **Which video:** YouTube's first one. Only when a title further down the first five has every word you said, and the first one does
  not, that one is taken.
* **Which sentences:** with the word "YouTube" always, with the word "video" while YouTube is open, and short ones ("pause", "play the
  second one", "search for ...") only while it is the window in front. While KOCHERLA plays its own music, "pause" and "next" are about
  the music. Questions and sentences about Spotify, Google, your files, your phone and so on stay what they were.
* **Parts of the page** are recognised by YouTube's own class names and by the address behind a link, not by their text. When YouTube
  changes its page, this can stop working. KOCHERLA then says that it can't use the page, or opens the address.
* **Keys** (moving inside the video, Shorts) are sent to the YouTube window only. Full screen without a video and the speed need the
  real keyboard, so they are pressed only after that window is checked to be in front.
* **Adverts** are never hidden or jumped over. "Skip the ad" presses YouTube's own Skip button, when YouTube offers it.
* **Left out on purpose:** liking, commenting and subscribing (they change your account), and downloading.
* **Privacy:** nothing is fetched from YouTube by KOCHERLA itself. Titles and the channel are read when a command needs them. The action
  history keeps what you asked for and the title of a video that was opened, and for "what videos are there" and "what video is this" only
  that it was read.

Tried on the real page in Chrome and Edge, signed out, in English. Not tried yet: a signed-in YouTube, YouTube in Telugu or Hindi, a
real advert, and Brave, Opera and Vivaldi.

## System check

`backend/checkup`. Everything is measured when it is asked for. Problems are told first.

| Check | A problem when |
|---|---|
| Memory, processor | 85 percent full, 90 percent busy |
| Disk | less than 10 GB or 5 percent free |
| Battery | 20 percent or less, without the charger |
| Internet | there is none, or the Wi-Fi wants a sign-in first |
| Windows security | Windows itself says so of virus protection or the firewall |
| Microphone | none, muted, or not allowed in Windows' settings. Nothing is recorded |
| AI model | its engine does not answer. A model that sleeps to save memory is fine |
| Phone | never: "Not connected" is shown. Without a paired phone there is no such line |

**Unused apps.** Windows does not record when an app was last used. While KOCHERLA runs, it looks every 5 seconds which
program is in front and remembers the time, in memory only. An app is listed when its window was not in front for 30 minutes,
or when it runs without any window and takes 50 MB or more. Shortly after KOCHERLA's start it therefore finds mostly background apps.

* **Never listed:** Windows and its parts, drivers, security programs, VPNs, file sync, password managers, KOCHERLA and what it
  uses, and programs that are working: busy, playing sound, using the microphone or camera. This goes by names and by what
  Windows tells, so an app can be missing from the list.
* **Only what was listed can be closed**, for 15 minutes after the check, and only at the computer. An app you went back to
  meanwhile stays open when all are closed.
* **Closing** asks the app's windows to close and looks after up to 8 seconds what became of them. **Ending** stops the
  program. KOCHERLA never ends one on its own, and "end it" in answer to "Should I close them?" only closes.
* "610 MB freed" is what the app used. How full the memory is then is measured again.

### Gmail

* "Open Gmail", "check my email", "show my inbox" open the Gmail page. Naming a browser ("in
  chrome", "chrome lo", "क्रोम में", "in edge") opens it there; otherwise the default browser is used.
  "Open chrome" alone still opens just Chrome.
* Other mail services ("open proton mail") and talk about email ("how do I create a gmail
  account", "I sent a mail to my boss", "forgot my gmail password") are not matched.
* "Send an email…" and "read my emails" are not matched either: KOCHERLA cannot read or send mail
  yet. That would need the Gmail API with your own Google sign-in (free, but a bigger step).
* It uses the same "YouTube / Spotify / websites in your browser" permission (on by default).

### WhatsApp

* **Contacts.** Other apps cannot read WhatsApp's contact list, so KOCHERLA keeps its own, only on
  this device: a name, other names you use for the person in any script ("అమ్మ, अम्मा, Mom"), and
  the number. Add them on the **Contacts** page or by voice. A 10-digit number gets +91; other
  countries start with +. "Ravi" finds "Ravi Kumar"; if two contacts match, KOCHERLA asks for the
  full name instead of guessing. A name with no saved number fails at once, before any question.
* **Sending.** KOCHERLA always asks first, reading the message back ("Shall I send “I'll be late”
  to Amma on WhatsApp?"). On "yes" it opens the chat with WhatsApp's click-to-chat link
  (`whatsapp://send?phone=…&text=…`), waits until the message is in that chat's typing box, and
  clicks WhatsApp's own Send button through Windows UI Automation (the accessibility interface
  screen readers use). If no Send button is found, it presses Enter in the typing box with
  WhatsApp in front. It reports "sent" only when the message has left the typing box; it cannot
  see whether it was delivered.
* **When the command is unclear.** "Open WhatsApp and send hi to Amma" is one send, not "open the
  app". With no message ("send a WhatsApp to Amma") KOCHERLA asks for the whole command again; with
  no contact it can make out ("send hi to my WhatsApp", often a misheard name) it says that nothing
  was sent. Such requests never go to the chat model, which is also told that it cannot act on the
  device and must never claim that it sent, opened or played anything. (Measured 2026-12-22: before
  this, gemma3 answered "send hi to my WhatsApp" with "I've just sent a message saying hi".)
* **What it reads.** Only that typing box and the Send button. It does not read chat names,
  messages or your WhatsApp contacts.
* **Limits.** WhatsApp Desktop must be installed and signed in. If the number is not on WhatsApp,
  the chat does not open and nothing is sent. Text only: no photos, files, groups or calls. The
  Telugu and Hindi voices cannot read a Latin-script name, so save the name in your language too
  (for example "అమ్మ") to hear it in the reply.
* Talk about WhatsApp ("how do I use whatsapp", "my friend sent me a whatsapp yesterday") is not a
  message. "Open whatsapp" opens the app (add it to your approved apps first).

Numbers can be digits or words in all three languages ("యాభై", "पचास", "fifty").

### Desktop control safety rules

* **No terminals.** Typing and key presses never go to Command Prompt, PowerShell, Windows
  Terminal, WSL, regedit, mmc or the Run box: text typed there could run commands.
* **No passwords.** Typing stops if the focused box is a password field.
* **Typing never presses Enter.** Line breaks become spaces; Enter is a separate key you ask for.
* **A fixed key list.** No Windows-key shortcuts, Alt+F4, Ctrl+Alt+Del or Task Manager keys.
* **The right window, or nothing.** KOCHERLA first brings the window to the front and checks that
  it is still in front before sending any key. If Windows doesn't allow it, nothing is typed.
  KOCHERLA's own window is never typed into: "type hello" goes to the window you used before it.
* **Power asks first**, waits (1 minute for shutdown and restart, 10 seconds for sleep) and can be
  cancelled. Both typing and power can be turned off in Tools & Permissions.
* Characters are sent one at a time, 12 ms apart. Windows 11 Notepad lost most of a 36-character
  burst in testing and none at this pace.
* Known limits: apps running as administrator don't accept keys from KOCHERLA (Windows blocks it;
  the reply says so). The terminal inside VS Code can't be told apart from its editor, so "press
  Enter" there goes to whichever part has focus.

Checked live on Windows 11 (2026-12-29), in a Notepad window opened for the test:
* typing in English, Telugu and Hindi, read back from the box;
* Enter and Ctrl+S, with the saved file holding exactly the typed text;
* snapping left and right, maximise, restore, minimise and bring to front;
* dark mode;
* a screenshot;
* the Bluetooth Settings page;
* "cancel shutdown" with nothing scheduled;
* the terminal block, against a Windows Terminal window: nothing was typed.

Lock, shutdown, restart, sleep and show desktop were not run in that check, because they would
interrupt the screen.

## Routines

Five routines are built in. Each step goes through the action engine on its own.

| Routine | Says it with | Steps |
|---|---|---|
| Good Morning | "good morning", "శుభోదయం", "सुप्रभात" | greeting, time, weather (if on), tasks, news (if on), word of the day (if the dictionary is installed), volume 40, shuffle music (if any) |
| Good Night | "good night", "గుడ్ నైట్", "शुभ रात्रि" | stop music, volume 15, good-night message |
| Coding Mode | "coding mode", "కోడింగ్ మోడ్", "कोडिंग मोड" | open VS Code (asks first; skipped if not installed), volume 30, lofi music (if any) |
| Study Mode | "study mode", "స్టడీ మోడ్", "स्टडी मोड" | stop music, volume 25, 25-minute timer |
| Entertainment Mode | "entertainment mode", "fun mode" | volume 60, open YouTube |

A routine runs only when the whole utterance is its trigger, optionally with words like
"start", "on", "ఆన్ చేయి", "चालू करो". "Good morning, can you explain recursion?" is
conversation.

**Customising:** `GET /api/routines` returns the routines as JSON. `PUT /api/routines` replaces
them, after validation: 1-12 steps, known actions only, valid arguments, no routine calling
another routine. Steps marked `"optional": true` are skipped quietly when they fail. The Routines
page edits them with the same checks. Routines you have changed are kept as they are, so a step that a new version adds, such as the
word of the day, comes in only when you add it yourself or reset them.

## Music

The full Music Hub (library, playlists, queue, online and downloads) is described in
[music-hub.md](music-hub.md). In short:

* **Folders:** the Windows Music folder by default (here `C:\Users\<you>\Music`), plus any
  folders approved in Tools & Permissions. Change them with `PUT /api/tools/settings`
  `{"music_folders": [...]}`.
* **Formats:** mp3, m4a, aac, flac, wav, ogg, opus, wma (decoded by FFmpeg through PyAV).
* **OneDrive** "online-only" files are skipped, so a search never starts a download.
* While you talk to KOCHERLA and while it answers, the music is lowered to 20% ("ducking").
* "stop" stops the music, as on a smart speaker.
* The library is indexed in SQLite and rescanned every 2 minutes in the background, or with
  `POST /api/music/scan`. (The older `POST /api/media/rescan` refreshes only the legacy song
  list, not the Music Hub index.)
* "music volume 40" changes only the music; "volume konchem tagginchu" changes the Windows volume.
* While music plays, KOCHERLA's answers are not interrupted by the microphone, and with the wake
  word on it waits for its name before each command, so lyrics are not taken as commands. If it was
  awake, it listens on by itself when the music is over. Sound from other programs (a video in the
  browser) counts as well: once a second, Windows' own level meter says how loud the output is. No sound is recorded for it.
* Online music and downloads are off by default (Music → Settings).
* A song with no free, legal copy (most film songs) is never downloaded: KOCHERLA asks
  "play it on YouTube?" and opens the browser only after yes.

## Spotify

With the user's own Spotify account connected (Tools & Permissions), KOCHERLA uses Spotify's
official Web API (backend/actions/spotify.py):

* **Connecting.** The user creates a free app at developer.spotify.com, adds the redirect URI
  `http://127.0.0.1:8765/spotify/callback`, enters its Client ID and presses Connect. Login is the
  Authorization Code flow with PKCE in the user's browser: no password or client secret reaches
  KOCHERLA. Tokens stay in the local database; of the account only the plan (Premium or not) is
  kept. The callback path carries no KOCHERLA token, so it accepts only a single-use `state`
  made by Connect in the last 10 minutes.
* **Voice.** "Play Believer on Spotify", "play the Telugu hits playlist on Spotify", "play my
  liked songs on Spotify" (shuffled), "what's playing on Spotify", "shuffle on/off on Spotify",
  "like this song on Spotify". Pause, next and previous still use the media keys.
* **Where it plays.** This PC's Spotify app, started when no player is open. A song is reported as
  playing only when Spotify's player state says that item is playing.
* **Premium.** Starting playback through the Web API is a Premium feature (Spotify's rule); a Free
  account hears that instead. Not connected, or Spotify unreachable: the old search view opens.
* Premium is usually not known in advance: Spotify gives the plan only with the user-read-private
  scope, which KOCHERLA does not request. It is learnt from the first play (accepted, or
  PREMIUM_REQUIRED).
* Tests: tests/unit/test_spotify.py runs against a fake Spotify server. Checked with a real Premium
  account on 2026-12-29: connect, search, and "play Believer on Spotify" starting in the PC app.

## Reading the screen

"Read this", "read this page", "read the whole screen", "what's on my screen?", "summarise this
page", "ఇది చదువు", "స్క్రీన్ మీద ఏముంది", "इसे पढ़ो", "स्क्रीन पर क्या है" (backend/actions/screen.py):

* **What is read.** The window the user was using, not KOCHERLA's own (PrintWindow, so a window
  partly covered by KOCHERLA still reads), cropped to its content area as UI Automation reports
  it (the page or document, without tabs, menus and status bar). "Whole screen" reads all
  screens. Nothing is saved; the image is dropped after reading.
* **Text recognition** is the OCR engine built into Windows (Windows.Media.Ocr, through pywinrt),
  on this PC: about 0.2 s for a 1920x1080 screen. It reads English by default; Hindi needs the
  Windows Hindi language pack with its OCR feature; Windows has no Telugu OCR, so Telugu text is
  not read and KOCHERLA says so.
* **"Read this"** reads the first 120 words aloud in the text's own script voice; the chat shows
  the reply. **"What's on my screen?"** gives the text to the local model as untrusted screen data
  (never instructions) and it answers in two or three sentences in the reply language.
* **Privacy.** The audit log keeps only the word count and window name, never the text. The spoken
  reply is part of the conversation history like any other reply.
* **Measured (2026-12-29, my own Notepad window, 42 words):** 40/42 words exact (misses: "please"
  in lower case, "0457" in Notepad's slashed-zero font). Enlarging the image 2x or 3x made it worse
  ("PM" read as "Pf'•l"), so it reads at the original size. Live, through the voice session:
  "read this" 2.1 s, "what's on my screen?" 7.9 s (English) and 6.8 s (Telugu), most of it the
  local model.

## Android phone

With the **KOCHERLA Companion** app paired (Mobile Companion page), KOCHERLA can control your
Android phone over the home Wi-Fi. Full guide: [android-companion.md](android-companion.md).

| Action | What it does | Confirmation | How the result is verified |
|---|---|---|---|
| `phone_status` | Battery, charging, network and screen state ("what's my phone battery") | no | (read-only) |
| `phone_wake` | Turns the phone's screen on | no | the phone reports its screen is on |
| `phone_unlock` | Wakes the phone and asks Android to open the lock screen. Without Extend Unlock (Smart Lock) or face unlock, Android shows the PIN screen. KOCHERLA never stores or types the PIN | no | the phone reports unlocked; otherwise the reply says it is asking for your PIN |
| `phone_lock` | Locks the phone, like the side key (lock-only accessibility service), or with the admin lock as a fallback; then the reply says the next unlock needs the PIN | no | the phone reports it is locked |
| `phone_open_app` | Opens an installed app by name ("open YouTube on my phone") | no | with Usage access on the phone: the app is seen in front. Without it: reported as started, not verified |
| `phone_close_app` | "Close YouTube on my phone", "phone lo youtube close cheyyi", "फ़ोन पर यूट्यूब बंद करो". Android does not let one app close another, so this does what the Home button does: the app leaves the screen and stays in Recent apps | no | with Usage access: acts only when that app is in front, then the home screen is seen. Without it: goes to the home screen and says it could not check |
| `phone_volume` | The phone's media volume: a level ("set phone volume to 50") or a change ("phone volume up", "phone lo sound taggincu") | no | the level Android reports after the change; with headphones in, Android may keep the safe level, and the reply says so |
| `phone_brightness` | The phone's screen brightness, as a slider percent ("phone brightness 40", "reduce the brightness on my phone"). Turns adaptive brightness off, and says so. Needs Modify system settings | no | the setting Android reports after the change |
| `phone_dialer` | Opens the dialer ("open the dialer", "open calls on my phone"), with a number typed in ("dial 98765 43210"). Does not call | no | with Usage access: the dialer is seen in front |
| `phone_call` | "Call Amma", "Amma ki call cheyyi", "call 98765 43210": a contact from KOCHERLA's Contacts page, or a number said aloud. The phone must be unlocked by Android's own unlock. Needs Phone calls | **yes, always** ("Shall I call Amma (+91…) on your phone?") | Android reports a call is on |
| `phone_end_call` | "Decline the call", "hang up", "call cut cheyyi", "कॉल काटो": declines a ringing call or ends the call that is on | no | the phone reports the ringing stopped or the call ended |
| `phone_answer_call` | "Answer the call", "phone ettu", "कॉल उठाओ": answers the ringing call; you talk on the phone. Needs Phone calls. Rules only: never chosen by the LLM router | no | the phone reports the call is on |
| `phone_who_calling` | "Who is calling?": the name from KOCHERLA's Contacts page, or the number. Needs Say who is calling. Rules only | no | (read-only; the caller is not written to the audit log) |
| `phone_announce_calls` | "Announce calls", "stop announcing calls": whether KOCHERLA says who is calling when the phone rings aloud. Rules only | no | the saved setting |
| `phone_media` | "Play music on my phone", "phone lo paata aapu", "फ़ोन पर अगला गाना": play (carry on), pause, next, previous, for the app that played last on the phone. A song cannot be chosen yet | no | Android reports that something plays, or nothing does. Next and previous: not verified, and the reply says it asked |
| `phone_flashlight` | "Turn on the flashlight", "torch aapu", "टॉर्च जलाओ" | no | the state Android reports |
| `phone_alarm` | "Set an alarm for 6:30 am on my phone": a one-time alarm within 24 hours, in the phone's clock app. Other days are refused | no | Android reports the phone's next alarm at that time; with an earlier alarm first, the reply says it could not check |
| `phone_timer` | "Set a 10 minute timer on my phone", in the phone's clock app | no | not verified: Android does not report timers, and the reply says it asked |
| `phone_clock` | "Show the alarms on my phone"; also "turn off my phone alarm", because KOCHERLA cannot change the phone's alarms and opens them for you | no | with Usage access: the clock is seen in front |
| `phone_find` | "Where's my phone?", "ring my phone", "నా ఫోన్ ఎక్కడ ఉంది", "मेरा फ़ोन कहाँ है": the phone rings at full volume, also on silent, for up to 2 minutes. Not during a call. Needs Companion 0.9.0. Rules only | no | the phone reports that the sound plays and the alarm volume is at its maximum; otherwise the reply says what is missing |
| `phone_stop_ringing` | "Stop ringing", "I found my phone": ends that ringing. Never a call. Rules only, and never asked about | no | the phone reports that it stopped |
| `phone_notifications` | "What are my notifications?", "read my WhatsApp messages", "what is my latest notification?": what is in the phone's notification shade. Needs Read notifications. Only on this computer; rules only, and not in routines | no | (read-only; only a count is written to the audit log) |
| `phone_reply` | "Reply, yes, I'm on my way" after a message was read, "reply to Ravi, see you at five": answers a message that is in the phone's notifications, through its own Reply box. Only on this computer; rules only, and not in routines or multi-step commands | **yes, always** ("Shall I reply “…” to Ravi on WhatsApp?") | the phone saw the answer in the notification, or the notification was taken away. Otherwise the reply says it couldn't see that it was sent. The audit log has your words, not for whom |
| `phone_read_notifications` | "Stop reading my notifications", "read my notifications when they come": whether new ones are read out. Rules only, and a switch on the Mobile page | no | the saved setting |
| `phone_screen` | "What's on my phone's screen?": the text of the open app, read once. Needs Read the screen when you ask. Only on this computer; rules only, and not in routines | no | text was read; a locked phone, the home screen or a picture is said so (only a count is written to the audit log) |

The phone accepts only this fixed list, with validated arguments.

## Permissions

| Setting | Default | Where |
|---|---|---|
| Apps KOCHERLA may open/close | Notepad, Calculator | Tools & Permissions (the existing app list) |
| YouTube / Spotify / Gmail links in your browser | on | `PUT /api/tools/settings {"youtube_enabled": false}` |
| Live weather (internet) | off | Tools & Permissions |
| Online music (Internet Archive search, streaming) | off | Music → Settings |
| Music downloads (CC / public-domain only) | off | Music → Settings |
| Music download folder | `Music\KOCHERLA Downloads` | Music → Settings |
| Web search (internet) | off | Tools & Permissions |
| News headlines (internet) | off | Tools & Permissions |
| YouTube Data API key (only for browsers that do not show their pages) | none | Tools & Permissions. Stored only in the local database; the API never returns it |
| LLM command router | off | `PUT /api/tools/settings {"llm_router_enabled": true}` |
| Music folders | Windows Music folder | `PUT /api/tools/settings {"music_folders": [...]}` |
| Speaking up by itself (low battery, 5 minutes before a reminder) | on | Reminders & Alarms page |
| Typing and key presses in other apps | on | Tools & Permissions → Desktop control |
| Shutdown, restart and sleep (always ask first) | on | Tools & Permissions → Desktop control |

KOCHERLA cannot run shell commands. Apps come from a fixed list (`backend/actions/system.py`),
launched without arguments. Links are built from fixed https templates. Every request,
confirmation, refusal, error and result is in the audit log (Tools & Permissions).

## The LLM command router (off by default)

For short, command-like text that no rule matched, KOCHERLA can ask the local model (Ollama,
offline) to choose an action. The model's answer is constrained to a JSON schema of the
actions, and the action engine validates it like any other call. It was measured on
2026-12-20 with gemma3:4b on 50 held-out phrasings (`benchmarks/results/voice-commands-heldout-*-firstrun-*`):

| | Rules only | Rules + LLM |
|---|---|---|
| Commands routed correctly | 36/45 | 39/45 |
| Conversation turned into an action | 0/5 | **2/5** |
| Extra delay when the LLM is asked | — | median 8.4 s, max 16.7 s |

One wrong action was "my friend told me to open a bakery" → open Chrome (it would still have
asked for confirmation). Because of the wrong actions and the delay, it is off. The gate that
decides when to ask the LLM has since been tightened, but this has not been re-measured.

## Benchmarks

`python scripts/bench_commands.py [--dataset voice_commands_heldout] [--llm]`

| Set | Rules only |
|---|---|
| `voice_commands.json` (88 commands + 13 conversation lines) | first run 81/88, 1 false action. After tuning: 88/88, 0 |
| `voice_commands_heldout.json` (45 + 5), written after tuning | **first run 36/45 (80%), 0 false actions**. After fixing general gaps: 45/45, 0 |

The "after tuning" numbers are on data the rules were adjusted for, so the 80% first run is the
honest estimate for new phrasings. Both sets were written by the developer and are text-level
(transcripts). Commands from real users, and audio through STT, are still to be measured.

## Tests

* `tests/unit/test_action_engine.py`: schemas, verification rules, permissions, routing,
  routines, phrases. A guard (`tests/unit/conftest.py`) fails any unit test that would touch
  the real volume, apps, browser or speakers.
* `tests/integration/test_device_actions.py` (`pytest -m device`; never part of the default run or CI): **real** volume
  round trip (restored afterwards), real audio playback with verified pause/resume/next/stop,
  opening and closing Notepad (skipped if you have Notepad open), all with the network blocked.
  Also a real brightness round trip (dims by 10, then restores).
* `tests/unit/test_more_actions.py`: brightness, tasks, web search, news, Gmail and YouTube playback with fake
  device functions and a fake HTTP transport (no screen, browser or internet).
* `tests/unit/test_whatsapp.py`: WhatsApp and contact commands in three languages, contact matching,
  ask-first-then-send, "not sent" and "chat did not open" replies, and the Contacts API, with a fake
  WhatsApp (nothing is opened or sent). The real send is checked by hand, because it messages a person.
* `tests/unit/test_expenses.py`, `test_learning.py`, `test_alerts.py` and `test_phone_find.py`: spoken expenses, the word
  of the day, the quiz and the pronunciation exercise, alerts, and finding the phone, with a temporary database, a made-up
  battery and a simulated phone.
* `tests/unit/test_checkup.py`: the system check with made-up programs: which are listed, the answers in three languages, that
  closing and ending always ask, and the conversation. No real program is looked at or closed.
* `tests/unit/test_web_pages.py`: reading web pages with made-up pages and addresses: the text that is kept, refused addresses and
  redirects, the sentences, the conversation, lists, GitHub projects and the closed network. No real page, clipboard, browser or helper
  is used.
* `tests/unit/test_youtube_page.py`: YouTube with a stand-in page: over 100 sentences, choosing a video, the player, the address bar, the
  answers in three languages, and who may read the page. No browser is touched.
* `tests/integration/test_online.py` (`pytest -m online`; never in the default run or CI): **real**
  Wikipedia / DuckDuckGo searches in English, Telugu and Hindi, and real news feeds (top stories in
  all three languages, and a topic search).

### Getting a YouTube Data API key (free)

Chrome, Edge, Brave, Opera and Vivaldi do not need one: there KOCHERLA uses the page itself ([above](#youtube)).

1. Open the Google Cloud Console, create a project, and enable "YouTube Data API v3".
2. Create an API key under Credentials (restrict it to the YouTube Data API v3).
3. Paste it in Tools & Permissions → YouTube playback.

The free quota is 10,000 units a day; each "play" uses one search (100 units), so about 100
plays a day. When the key is wrong or the quota is used up, KOCHERLA opens the search results
instead and says why. Video pages are opened, never scraped or downloaded.

## Not yet built

* WhatsApp: reading incoming messages, photos and files, groups, calls.
* Reading and sending Gmail by voice (Gmail API with the user's own Google sign-in; sending would
  always ask first). Today KOCHERLA only opens the Gmail page.
* News by category feeds rather than search.
* Expenses in other currencies than rupees.
* A UI editor for music folders, and a switch for the LLM router (API only for now).
* A standalone MCP server. The schemas are MCP-compatible (`GET /api/actions`), and Open WebUI
  already uses the OpenAPI tool server at `/tools-api`.
* Home Assistant / smart home.
* Android phone: starting a new chat or SMS, multi-step commands on the phone, choosing a song, repeating alarms
  and alarms for other days. What is built: see "Android phone" above.
* Known limit: music playing loudly near the microphone can trigger the wake-word check
  often, which uses CPU. Ducking lowers it only while KOCHERLA is listening or speaking.
* Music: playlists can't be reordered, no Most played view, no gapless playback, and the Windows
  media overlay doesn't show KOCHERLA's song (see music-hub.md).

# KOCHERLA Companion (Android)

**Status: phase 1, the small additions of phase 4, reading notifications and the screen (0.7.0), answering messages (0.8.0), and finding the phone (0.9.0), experimental.** Tested with a simulated phone over the real encrypted
connection (`tests/unit/test_phone.py`), and on one real phone (Samsung Galaxy A53 5G, Android 15,
2026-12-31), with the PC on the phone's own hotspot:
- pairing, wake, open app, battery and the admin lock worked;
- unlock worked with Extend Unlock (the PC as a trusted Bluetooth device);
- after the admin lock, unlock needed the PIN, which led to the side-key lock below;
- with app 0.6.0, by typed commands: the flashlight, music in Spotify (play, pause, next, previous),
  an alarm (Android showed it as the next one), a timer, opening both lists, the side-key lock, and a
  command to a locked phone that Extend Unlock opened.

Not yet tested on the phone: closing apps (0.3.0), volume, brightness, the dialer, calls and
declining calls (0.4.0), answering calls and saying who is calling (0.6.0), and a locked phone that
needs the PIN (0.6.0 keeps its PIN screen open; before, that screen could close at once).

Reading notifications and the screen (0.7.0) was checked on the same phone on 2027-01-01: a sample message posted on
it was read aloud after about 3 seconds, and the list of notifications and the text of the open app arrived. Not
yet tested there: messages from real chat apps, vibrate and silent, and how banking apps react to the
screen-reading switch.

Answering messages (0.8.0) was checked with a simulated phone and an artificial voice only, on the real card with
the real speech recognition (2027-01-01). Not yet tested: a real phone, WhatsApp and other chat apps, and a
person's voice.

Finding the phone (0.9.0) was checked on the same phone on 2027-01-01: asked with an artificial voice, it reported 1.7 seconds
later that it rings at full volume, and "stop ringing" ended it. Not yet tested there: on silent or vibrate, with Do
Not Disturb, with headphones, during a call, and the page over the lock screen.

The new look (0.9.1) is Ko, KOCHERLA's logo, as the app's icon and as the small sign in the status bar, and an opening
in the fire of KOCHERLA's pill and card. The opening plays when you start the app from its icon and lasts 1.7 seconds;
a touch skips it, and it does not play when Android's animations are off. It was installed on the same phone on
2027-01-02, and that phone drew the opening into picture files, because it was locked. Not yet seen: the opening and
the icons on its screen.

Store searches (0.5.0, and Zepto in 0.5.1) were checked on the same phone on 2026-12-31 (see
"Food and groceries"). Not yet tested there: Zomato, a locked phone, a phone without the store's
app, and the laptop's browser.

The Companion app lets KOCHERLA on your PC control your Android phone over your home Wi-Fi.
KOCHERLA, its AI model and its voice keep running on the PC. The phone only runs the small
app (`apps/android`, Kotlin, about 3 MB).

## What you can say

| Say (English / Telugu / Hindi) | What happens |
|---|---|
| "unlock my phone", "phone unlock cheyyi", "फ़ोन अनलॉक करो" | Wakes the screen and asks Android to open the lock screen (see below) |
| "lock my phone", "mobile lock karo" | Locks the phone like the side key (see "Locking" below) |
| "wake up my phone", "turn on my phone screen" | Turns the screen on |
| "what's my phone battery", "phone battery entha", "फ़ोन की बैटरी कितनी है" | Battery and charging |
| "open Instagram on my phone", "phone lo YouTube open cheyyi", "फ़ोन पर इंस्टाग्राम खोलो" | Opens an installed app by name |
| "close YouTube on my phone", "phone lo YouTube close cheyyi", "फ़ोन पर यूट्यूब बंद करो" | Takes the app off the screen, like the Home button (see "Closing apps" below) |
| "phone volume up", "set phone volume to 50", "phone lo sound taggincu", "मोबाइल की आवाज़ कम करो" | Changes the phone's media volume (see "Volume and brightness") |
| "phone brightness 40", "reduce the brightness on my phone", "ఫోన్ బ్రైట్‌నెస్ తగ్గించు" | Changes the phone's screen brightness |
| "open the dialer", "open calls on my phone", "dial 98765 43210" | Opens the Phone app's dialer, with the number typed in. Nothing is called |
| "call Amma", "Amma ki call cheyyi", "papa ko call karo", "call 98765 43210" | Asks "Shall I call Amma on your phone?", and calls only after you say yes (see "Calls") |
| "decline the call", "hang up", "call cut cheyyi", "कॉल काटो" | Declines a ringing call, or ends the call that is on |
| "answer the call", "phone ettu", "कॉल उठाओ" | Answers the ringing call; you talk on the phone (see "When your phone rings") |
| "who is calling?", "evaru call chestunnaru", "किसकी कॉल है" | Says who is calling. KOCHERLA also says it by itself when the phone rings aloud |
| "announce calls", "stop announcing calls" | Turns saying who is calling on or off |
| "play music on my phone", "phone lo paata aapu", "फ़ोन पर अगला गाना" | Plays (carries on), pauses, next or previous, in the phone's music or video app (see "Music and videos") |
| "turn on the flashlight", "torch aapu", "टॉर्च जलाओ" | The phone's flashlight |
| "set an alarm for 6:30 am on my phone", "ఫోన్‌లో ఉదయం ఆరున్నరకి అలారం పెట్టు" | A one-time alarm in the phone's own clock app (see "Alarms and timers") |
| "set a 10 minute timer on my phone", "फ़ोन पर दस मिनट का टाइमर लगाओ" | A timer in the phone's own clock app |
| "show the alarms on my phone", "turn off my phone alarm" | Opens the alarms (or timers) on the phone, where you change them |
| "order biryani on Swiggy", "blinkit lo milk kavali", "स्विगी से बिरयानी मंगाओ" | Opens the store's app on a search for it. You add to the cart and pay yourself (see "Food and groceries") |
| "what are my notifications?", "what are the recent notifications", "read my WhatsApp messages", "any message from Amma?", "నా నోటిఫికేషన్లు చదువు", "मेरी नोटिफिकेशन पढ़ो" | Shows and reads up to 5, newest first (see "Notifications") |
| "what is my latest notification?" | Only the newest |
| "reply, yes, I'm on my way", "reply to Ravi, see you at five", "tell him I'm late", "వస్తున్నా అని రిప్లై ఇవ్వు" | Asks "Shall I reply “…” to Ravi on WhatsApp?", and sends it only after you say yes (see "Answering messages") |
| "stop reading my notifications", "read my notifications when they come" | Turns reading new ones aloud off or on. It is on once you allow it on the phone |
| "where's my phone?", "ring my phone", "నా ఫోన్ ఎక్కడ ఉంది", "मेरा फ़ोन कहाँ है" | The phone rings at full volume, also on silent (see "Finding the phone") |
| "stop ringing", "I found my phone", "రింగ్ ఆపు", "घंटी बंद करो" | Ends that ringing |
| "what's on my phone's screen?", "what's on my screen on mobile", "నా ఫోన్ స్క్రీన్ మీద ఏముంది", "मेरे फ़ोन की स्क्रीन पर क्या है" | Reads the text of the app that is open on the phone (see "The phone's screen") |

Answering calls, saying who is calling, music, the flashlight, alarms and timers need Companion
**0.6.0**; notifications and the screen need **0.7.0**; answering messages needs **0.8.0**; finding the phone needs **0.9.0**. **0.9.1** changes only the look. With an older app, KOCHERLA asks you to update it, and does not say who is calling.

The **Mobile Companion** page on the PC shows:
- the phone, with battery, network and screen state;
- Wake, Unlock, Lock and **Ring my phone** buttons, plus the list of installed apps;
- the command history;
- pairing, and removing the phone;
- **Emergency disconnect**.

Every command is also written to the audit log (Tools & Permissions).

Coming later: multi-step commands on the phone.

## How unlocking works (and what it does not do)

KOCHERLA **never stores, sends or types your PIN, pattern or password**, and does not get around
the lock screen. "Unlock my phone" asks Android itself to dismiss the lock screen
(`KeyguardManager.requestDismissKeyguard`). Android then decides:

- **Extend Unlock (called Smart Lock on older phones) with your PC as a trusted device:** the
  phone opens with no PIN while it is connected to your PC by Bluetooth. This needs no face or
  fingerprint. KOCHERLA says "Your phone is unlocked."
- **Face recognition:** the phone opens when it sees your face.
- **Neither:** the phone shows its PIN screen. KOCHERLA says "Your phone is asking for your PIN
  or face", and never claims the phone was unlocked.

Android always asks for the PIN after a restart, and after about 4 hours without use. This
cannot be changed by any app.

### Closing apps

Android does not let one app close another. Since Android 14, an app cannot even stop another
app's background processes. So "close YouTube on my phone" does what the **Home** button does:
YouTube leaves the screen and stays in Recent apps, where only you can swipe it away.

With **Usage access** (Settings → Usage data access → KOCHERLA Companion), the app can see which
app is in front. Usage access shows app names and times only, never what is inside an app. With
it:
- KOCHERLA acts only when the named app is on the screen ("YouTube is not open on your phone's
  screen" otherwise);
- it checks that the home screen came up before saying "Closed YouTube";
- "open … on my phone" is checked too.

Without Usage access, KOCHERLA goes to the home screen and says it could not check which app
was open.

### Volume and brightness

Volume and brightness commands change the phone only when you name it ("phone volume up"). The
same words without the phone ("volume up") still change the PC.

- **Volume** is the phone's **media** volume (music and videos), read back from Android after
  the change. With headphones in, Android may hold the volume at its "safe" level until you agree
  on the phone; KOCHERLA then says the volume it kept.
- **Brightness** needs **Modify system settings**. The percent follows the brightness slider:
  "50" puts the slider in the middle, as on stock Android. Phone makers may tune the slider a
  little, so it can differ by a few percent from what the slider shows.
- If **adaptive brightness** is on, Android would move the brightness straight back. So KOCHERLA
  turns adaptive brightness off and says so. Turn it on again in the quick panel or in Settings →
  Display.

### Calls

- **Calls go only to a number KOCHERLA reads back, after you say yes.** "Call Amma" looks up Amma
  in KOCHERLA's own **Contacts** page, the same list WhatsApp messages use, and asks "Shall I call
  Amma on your phone?". A number said aloud works too ("call 98765 43210"; +91 is added to a
  10-digit number).
- The app **does not read your phone's contacts or call history**. Only the number to call is sent
  to the phone.
- The phone must be unlocked, by Extend Unlock or your face. Otherwise KOCHERLA says the phone is
  locked, and nothing is called.
- KOCHERLA says "Calling Amma" only once Android reports a call is on. A dual-SIM phone set to
  "Ask every time" shows the SIM choice first. If no call has started after 6 seconds, KOCHERLA
  says the phone may be asking which SIM to use.
- **"Decline the call"** declines a ringing call. During a call, it ends the call. It needs
  Android 9 or newer. **No "Hey Kocherla" is needed** while a call rings or is on: "end the call",
  "decline the call", "cut the call" and "hang up" are taken as they are, if the wake word is on.
  Say it on its own, after a short pause: the same words inside a longer sentence are taken as talk.
- **"Decline the call" is heard best.** In a check with synthetic voices on 2026-12-31, the speech
  model wrote "end the call" as "In the call" or "And the call" about as often as right. During a
  call KOCHERLA takes these for "end the call"; otherwise they mean nothing.
- "Open the dialer" and "dial 98765 43210" only open the Phone app. You tap call yourself.

Calls need the **Phone calls** permission (one Android prompt: make calls, see whether a call is
ringing or on, and answer or end calls).

### When your phone rings

- **KOCHERLA says who is calling, once:** "Amma is calling your phone, sir." From then until the ringing
  stops, call commands need no "Hey Kocherla": "answer it", "decline", "who is it", "leave it",
  "ettu", "cut cheyyi", "उठाओ", "काट दो". Anything else is ignored meanwhile, because the microphone
  may be hearing the ringtone. "Hey Kocherla, …" still works for every command.
- **Names come from KOCHERLA's own Contacts page on the PC.** A number that is not saved there is
  read out digit by digit. The app does not read the phone's contacts.
- **It is silent when the phone is:** on vibrate, silent or Do Not Disturb, and for a second call
  during a call. "Who is calling?" still answers. "Stop announcing calls" turns it off,
  "announce calls" turns it on again.
- **"Answer the call"** answers it, also on the lock screen, like the answer button there. **You talk
  on the phone:** the call's sound does not go through the PC. While a call is on, KOCHERLA waits
  for "Hey Kocherla" before every command except ending the call, so your talk is not taken for
  commands.
- **SIM calls only.** Android does not let other apps see or answer WhatsApp calls.
- Two permissions: **Phone calls** (to see that it rings, and to answer), and **Say who is
  calling**. Android calls the second one **"Call logs"** and has no smaller one for the number of
  a ringing call. The app uses only that number, and never reads the call history. With "Phone calls"
  alone, KOCHERLA says "Your phone is ringing."
- **Privacy:** the number goes only to your PC, over the encrypted connection. The PC keeps it in
  memory while the phone rings; it is not in the command history or the audit log. If you ask "who
  is calling?", the answer is kept in the voice history like any other answer, unless you turned
  that off.

### Notifications

- **New notifications are read aloud as they come**, after "New notification, sir." They appear in the card at the
  top of the screen, or in the main window while that is open. Several that come together are read
  together. Afterwards KOCHERLA is as it was: awake, or waiting for its name.
- **On vibrate, silent or Do Not Disturb they are only shown.** A muted chat, or an app whose notifications are
  silent on the phone, is not read out. You can still ask for it.
- **It waits for a quiet moment:** not while you speak or KOCHERLA answers, while it waits for your yes or no, during a
  call, or while this computer is locked. After two minutes without one, it leaves them for when you ask. If
  the phone rings while it reads, it stops.
- **When you ask**, it reads what is in the phone's notification shade. What you have swiped away is gone.
- **One-time codes (OTP) are blanked out on the phone** before anything is sent: shown as "••••", said as
  "a hidden code". They are recognised by words such as "OTP", "code" or "password" near a number, so an unusual
  wording can slip through.
- **Left out:** running ones (music, downloads, calls), system ones, and those an app marks as secret.
- **Only on this computer.** A paired iPad cannot ask for them or hear them.
- **Nothing it reads is saved.** In Conversations stands only that it read from your phone; the audit log
  has a count. The texts are never given to the AI model. A command in somebody's message is not carried out,
  also when the microphone hears KOCHERLA read it.
- It does not open or remove a notification, and answers one only when you say so and then say yes (below).

### Answering messages

- **After a message is read, say "reply" and your answer:** "reply, yes, I'm on my way". While KOCHERLA waits
  for its name, it listens about 8 seconds for this and for nothing else; the card shows a reminder. Later, call it
  first: "Hey Kocherla, reply to Ravi, see you at five".
- **Only "reply" on its own** works too: "What should I say to Ravi on WhatsApp?"
- **It always asks first**, with your words and the name: "Shall I reply “Yes, I'm on my way” to Ravi on
  WhatsApp? Say yes or no." Listen to the words: the speech recognition can mishear. Say no, and nothing is sent.
- **Who gets it:** the chat that was read out last, or the person, group or app you name. The message must still be in
  the phone's notifications. A name has to be in the script the phone shows it in (రవి does not find "Ravi" yet). When it is gone, KOCHERLA says so and never picks somebody else's. The phone checks
  again, just before it sends, that the chat is still that person's.
- **How it is sent:** through the Reply box that the app itself puts in its notification, as if you had typed there.
  KOCHERLA does not open the app or log in to anything. An app without that box cannot be answered, and KOCHERLA
  cannot start a new chat.
- **"Replied to Ravi" is said only when the phone saw it:** the answer appeared in the notification, or the app
  took the notification away. Otherwise KOCHERLA says that it could not see it, and you check on the phone.
- An app can ask for the phone to be unlocked first. Then nothing is sent, and KOCHERLA says so.
- **Only on this computer**, one line of up to 1,000 characters.
- **What is saved:** your own words, as with everything you say to KOCHERLA (Conversations, and the audit log). For whom it
  was is not added. The AI model does not write or change your answer.

### The phone's screen

- **Only when you ask.** It reads the text of the open app once: "Your phone shows WhatsApp, sir. …", up to
  120 words aloud; the card shows more.
- It reads text that Android offers to screen readers. Text inside pictures, videos and games is not
  found, and it does not describe pictures.
- Password fields are skipped, codes are blanked out as in notifications, and a locked phone or its home screen is
  not read.
- It never taps, types or scrolls. Like notifications, it works only on this computer, and nothing is saved.
- **Some banking and payment apps do not open, or warn you, while this is on.** It is its own switch, so you
  can turn it off and keep the side-key lock.

### Finding the phone

- **"Where's my phone?" makes it ring at full volume**, also on silent and on vibrate. It plays the phone's own ringtone
  the way an alarm clock does, because silent mode leaves alarms alone. Headphones stay quiet: the sound comes from the
  phone's speaker (Android 9 and newer).
- **It ends** when you say "stop ringing" or "I found my phone" (no "Hey Kocherla" needed), tap **Found it** on the phone,
  press a volume key there or unlock it, and by itself after 2 minutes. Ask again for 2 more. Then the alarm volume is what
  it was before.
- **On the screen** there is a bright white page with a big "Found it" button, also over the lock screen. It needs "Display over
  other apps". Without it there is the button in the notification. The phone stays locked behind the page.
- **It must be connected.** When the phone is off, or not in your Wi-Fi, KOCHERLA says so, and when it was last connected.
  It cannot tell you where the phone is: the app has no permission for the location.
- **Not during a call.** KOCHERLA says that the phone is in a call, and a call that comes in ends the ringing.
- **Do Not Disturb** can mute alarms too ("total silence", or alarms not allowed in its settings). KOCHERLA then says that you
  will not hear the phone, and to look for its lit screen if the page is up.
- It says that the phone is ringing only when the phone reports the sound and the full volume.

### Music and videos

"Play music on my phone", "pause the music on my phone" and "next song on my phone" press the same
keys as a headset, for the app that played last on the phone (Spotify, YouTube and so on).

- Name the phone. "Pause" alone still controls the PC's music.
- KOCHERLA says "Playing" or "Paused" only when Android reports it. Android does not say which song
  plays, so after "next song" KOCHERLA only says that it asked.
- **You cannot choose a song on the phone yet.** "Play Believer on my phone" is answered with that,
  and nothing is played.
- Some players do not start this way until you have played something in them once.
- During a call nothing is sent, because phones also use these keys for calls.

### Flashlight

"Turn on the flashlight" needs no "on my phone": only the phone has one. The answer is what Android
reports. It cannot change while the camera is open, and it goes off if the Companion app stops.

### Alarms and timers

- "Set an alarm for 6:30 am **on my phone**" uses the phone's own clock app, so it rings even when
  the PC is off. Without "on my phone", the alarm is set on the PC, as before.
- **Alarms ring once, within the next 24 hours.** Other days ("Monday") and repeating alarms ("every
  day") are refused, never set for the wrong day: use the phone's clock app for them.
- KOCHERLA says the time and the day back ("Alarm set for 6:30 AM tomorrow on your phone."), so a
  time that was heard wrong is noticed. If it did not understand the whole time, it asks.
- It says "set" only when Android reports that the phone's next alarm is at that time. If an earlier
  alarm comes first, Android does not show the new one, and KOCHERLA says it could not check. The
  earlier one can be another app's: Samsung's Find My Mobile keeps a hidden one of its own.
- **Timers** cannot be checked: Android does not report them. KOCHERLA says that it asked the clock.
- KOCHERLA cannot change, turn off or stop an alarm or a timer on the phone. "Turn off my phone
  alarm" opens the list there for you.
- The phone must be unlocked, by Extend Unlock or your face. Otherwise it shows its PIN screen, and
  the alarm is set only if you unlock it then.

### Food and groceries

"Order biryani on Swiggy", "get milk from Blinkit", "order bread on Zepto", "swiggy lo biryani order
cheyyi", "zomato se pizza mangao", "on Instamart, find eggs": KOCHERLA opens the store on a search
for what you said.

- **KOCHERLA never adds to a cart, orders or pays.** You pick, add to the cart and pay in the app.
  When you choose UPI, the store's checkout opens PhonePe (or your other UPI app), and your
  fingerprint or UPI PIN approves the payment there. KOCHERLA never sees or types a PIN.
- **Where it opens.** On the phone when it is connected (the store apps and the UPI apps are
  there), otherwise in the laptop's browser. Say "on my phone" or "on my laptop" to choose.
- **What opens on the phone:**
  - the store's app on its search page, when the app takes the search link (Swiggy, Blinkit and
    Zepto do);
  - for Instamart, the Swiggy app's Instamart tab: the app has no link for an Instamart search, so
    you type what you want there;
  - for Zomato, which has no public search link, the Zomato app. You type the dish there;
  - the store's website in the browser, when the app is not installed.
- **Naming a restaurant.** "Open Swiggy and order biryani from Paradise" searches Swiggy for
  "Paradise biryani". The restaurant goes first because Swiggy lists it first that way: "biryani
  from Paradise" showed only nearby biryani places. "Paradise nundi biryani" and "Paradise se
  biryani" work the same way.
- **Restaurant names in Telugu or Hindi script may not be found.** When speech comes out in script,
  the search goes in script. For "పారడైజ్ నుండి బిర్యానీ" and "पैराडाइज़ की बिरयानी", Swiggy showed
  nearby biryani places without Paradise. Latin spellings made from the script ("paradaij
  biryani") did not find it either, so KOCHERLA does not convert the script. A restaurant named in
  English letters is found.
- If the phone is locked, it opens after Android's own unlock (Extend Unlock or your face), or
  once you unlock it yourself.
- **Only a store name and the words go to the phone.** The app builds the link itself, from a
  fixed list of five stores (`Shop.kt`), so the PC can never make the phone open a link of its own.
- With Usage access, KOCHERLA checks that the store's app (or the browser) came to the front. It
  cannot check the search results inside the app.
- **Checked on a real phone (2026-12-31):**
  - "open swiggy and order biriyani from paradise", sent through KOCHERLA's command rules and its
    tool API, opened the Swiggy app on its results with Paradise Biryani first, and KOCHERLA saw
    the app in front. Saying it aloud has not been tested yet;
  - the Telugu-script and Hindi-script orders above, through the same path;
  - "Order bread on Zepto.", through the same path, opened the Zepto app on its results for bread
    (Companion 0.5.1). Telugu and Hindi words on Zepto are not tested yet;
  - the Blinkit search link and the Instamart tab, opened directly over USB.
- The phone needs Companion **0.5.0**, or **0.5.1** for Zepto. An older app answers "update the
  Companion app".

**Ordering by voice is not built in:**
- Swiggy has an official ordering service for assistants (Swiggy Builders Club), but it needs
  Swiggy's approval, and orders through it are capped at ₹1000.
- Zomato's ordering service accepts only the apps it lists.
- Blinkit and Zepto have no public ordering service.
- Tapping through the store apps for you would break their terms, and would spend money on
  guessed taps, so it is not done either.

### Locking

"Lock my phone" uses one of two methods:

1. **Side-key lock (recommended).** An accessibility service, `LockService`, that can only
   lock the screen (`GLOBAL_ACTION_LOCK_SCREEN`). Afterwards, Extend Unlock and face unlock still
   work, so "unlock my phone" opens the phone again.
2. **Admin lock (fallback).** Used only when the side-key lock is off, via
   `DevicePolicyManager.lockNow`. Android treats it as a security lock: until the PIN is typed
   once, Extend Unlock and face unlock are off. KOCHERLA says so when it locks this way.

The side-key service subscribes to no events and cannot read window content
(`res/xml/lock_service.xml`). It never taps or types.

Turning it on:
- Settings → Accessibility → Installed apps → KOCHERLA Companion → On.
- Android shows a strong warning, because the same switch can allow far more in other apps.
- If the switch is greyed out (the app is sideloaded): App info → ⋮ → **Allow restricted
  settings**, then try again.

**Be aware:** with Extend Unlock on, anyone at your PC can say "unlock my phone". KOCHERLA does not
recognise whose voice it is.

## Setup (once)

### 1. On the PC
1. Open KOCHERLA → **Settings** → **iPad & phone** → **Turn on**.
2. Windows may ask about the firewall: allow **Private networks**.
3. Your Wi-Fi network profile must be **Private**:
   - Windows Settings → Network & internet → Wi-Fi → your network → **Private network**.
   - On a Public profile, Windows blocks the phone.

### 2. Install the app on the phone
The APK is built on the PC at
`%LOCALAPPDATA%\KocherlaAI\build\android\app\outputs\apk\debug\app-debug.apk`.

1. Connect the phone with a USB cable and choose **File transfer** on the phone.
2. Copy `app-debug.apk` into the phone's **Download** folder.
3. On the phone, open **My Files** → **Downloads** → tap `app-debug.apk`.
4. Android asks to allow installing from My Files: tap **Settings**, turn on
   **Allow from this source**, then **Install**.
5. If Play Protect warns about an unknown app, tap **More details** → **Install anyway**. It is
   unknown to Google only because it is not from the Play Store.

Updating works the same way. From 0.5.1, a paired app reconnects by itself after an update, as it
does after a restart. Older versions reconnect once you open the app.

### 3. Pair
1. On the PC: **Mobile Companion** → **Show pairing QR code**.
2. On the phone: open **KOCHERLA Companion** → **Scan the PC's QR code**.
   - Allow the camera; it is used only for this.
3. Check the PC address it shows, then tap **Pair**.

The QR code holds a one-time code (it works once, for 5 minutes) and the fingerprint of your
PC's certificate. The app trusts only that certificate, so another device on the Wi-Fi cannot
pretend to be your PC.

### 4. Allow what the commands need (in the app, under Permissions)
| Permission | Why |
|---|---|
| Notifications | Android shows "KOCHERLA Companion: Connected" while the app stays connected, and "Found it" while the phone rings because you look for it |
| Display over other apps | Lets the app bring up the lock screen, open apps when you ask from the PC, and show the "Found it" page |
| Usage access | Optional: lets KOCHERLA check which app is in front, for "close …" and to confirm "open …". App names and times only |
| Phone calls | Optional: "call Amma" (after you say yes), "answer the call" and "decline the call". No contacts are read |
| Say who is calling | Optional: the caller's number while the phone rings. Android calls it "Call logs"; the call history is never read |
| Modify system settings | Optional: "phone brightness 40". Settings → Modify system settings → KOCHERLA Companion → On |
| Lock like the side key (accessibility) | "Lock my phone" without making the next unlock need the PIN. Lock only; see "Locking" |
| Read notifications | Optional: Android's "Notification access", for reading new notifications and answering "what are my notifications?", and for replying to a message after you say yes. The PC asks for new ones only while reading aloud is on |
| Read the screen when you ask (accessibility) | Optional: "what's on my phone's screen?". A second service, apart from the lock; see "The phone's screen" |
| Lock the screen (device admin) | Fallback for "lock my phone". This is its only admin power: no wiping, no reading |
| Battery: Unrestricted | App info → Battery → **Unrestricted**, so the phone does not put the app to sleep |
| Extend Unlock | Pair the PC over Bluetooth first. Then Settings → Lock screen and AOD → Extend Unlock → Trusted devices → add your PC (older phones: Smart Lock) |

## When the PC's address changes (phone hotspot, router)

Nothing needs doing by hand. For example, when the PC uses the phone's own hotspot, it can get a
new address each time the hotspot restarts.

- **On the PC:** every 10 seconds, KOCHERLA checks its address. When it changes, it restarts
  sharing on the new one, with a certificate for it. Sharing also starts by itself when a
  network comes back.
- **In the app:** after two failed attempts, it looks for the PC on the phone's Wi-Fi and
  hotspot networks (`Discovery.kt`).
  - It never looks over mobile data.
  - It accepts a device only if it completes the encrypted connection with your PC's pinned
    certificate and answers as KOCHERLA.
  - Then it saves the new address and reconnects.

The phone, as the hotspot, connecting to a device on its own hotspot works: tested on a Galaxy
A53 5G, Android 15.

## Samsung notes (tested: Galaxy A53 5G, Android 15 / One UI 7)

- **Extend Unlock** (Smart Lock on older One UI) is under Settings → **Lock screen and AOD** →
  **Extend Unlock** (on some versions under *Secure lock settings*).
  - It appears only when the phone has a PIN, pattern or password.
  - It works without face or fingerprint.
  - If it says the PC is not connected, Windows may have dropped the Bluetooth link; Phone Link
    usually keeps it connected.
- **Battery:** without **Unrestricted**, One UI may stop the connection after some minutes in the
  background.
- **Face recognition** on these phones uses the ordinary front camera, so a photo can sometimes
  fool it. It is convenient, but weaker than a PIN.
- The side-key lock, reading the screen (both accessibility services) and reading notifications need **"Allow
  restricted settings"**, because the app is sideloaded: App info → ⋮ → **Allow restricted settings**.

## Security

- **Encrypted and paired only.** The phone connects to `wss://<PC>:8766/ws/phone`, over TLS,
  pinned to the PC's own certificate authority (name-constrained to home-network addresses).
  - Only a device paired as the Companion app may open that socket; an iPad's browser cookie is
    refused there.
  - The phone's device key is stored only as a hash on the PC.
- **PC only.** The Mobile page's API (`/api/phone/*`) is refused from the network, so a paired
  phone cannot control KOCHERLA's phone settings.
- **Fixed commands.** The app refuses anything not on this list:
  - `status`, `wake`, `unlock`, `lock`, `list_apps`, `answer_call` and `end_call`;
  - `open_app` and `close_app`, with a validated package name;
  - `volume` and `brightness`, with a whole number (0 to 100, or a change of -100 to 100);
  - `dial` and `call`, with a validated phone number. `call` is sent only after you say yes on
    the PC;
  - `media` (play, pause, next, previous), `torch` (on, off), `ring` (on, off) and `show_clock` (alarms, timers);
  - `set_alarm`, with an hour and a minute, and `set_timer`, with 1 to 86,400 seconds;
  - `shop`, with a store from a fixed list (Swiggy, Instamart, Zomato, Blinkit, Zepto) and at
    most 80 characters of search words. The app builds the link itself.
  - `notify` (on, off: pass new notifications on), `notifications` and `read_screen`, without anything else to set;
  - `reply`, with the notification's key, the chat's name and your words (one line). It is sent only after you
    say yes on the PC, and the app refuses it when that notification now belongs to another chat.
  - Nothing the phone sends is run: app names and device details are trimmed text, and a caller's
    number is digits only.
- **Never chosen by the AI model:** answering calls, saying who is calling, making the phone ring, reading notifications or the
  screen, answering messages, and turning these on or off work only by the fixed voice rules (or the button on the Mobile page). A routine
  cannot hold the reading ones or an answer to a message.
- **Stopping it:**
  - **Emergency disconnect** on the PC cuts the phone off at once and turns phone control off.
  - **Disconnect** on the Security page, or "disconnect my phone", keeps the phone out but paired.
    After **Allow again** it comes back by itself within about a minute.
  - **Remove** (Mobile page, Security page, or Settings → iPad & phone) unpairs it; the app is
    disconnected at once.
  - "Stop all running automations" ends the ringing of a phone that is looked for, and refuses every phone command except
    ending a call, ending the ringing and locking ([security.md](security.md#emergency-stop)).
  - On the phone, **Disconnect now** or **Forget this PC**.
- **A pairing link from elsewhere is always confirmed on screen**, so a link on a web page
  cannot pair the phone without you seeing it.

## Building the app

Needs Java 17 and the Android SDK (platform 35, build-tools 35.0.0). Gradle is pinned with
a SHA-256 checksum.

```powershell
$env:JAVA_HOME = "$env:LOCALAPPDATA\Programs\Temurin\jdk-17.0.21.1+2"
cd apps\android
.\gradlew.bat assembleDebug testDebugUnitTest
```

Output goes to `%LOCALAPPDATA%\KocherlaAI\build\android`, outside the OneDrive folder.

The debug APK is signed with this PC's debug key. A Play Store release would need its own
signing key, plus the review items in [android-plan.md](android-plan.md).

Libraries (both Apache-2.0):
- OkHttp 4.12.0 (TLS and WebSocket);
- zxing-android-embedded 4.3.0 (QR scanning).

## Tests

- **PC side (`tests/unit/test_phone*.py`, `test_spoken_times.py` for clock times as people say them,
  and `test_shopping.py` for store searches):**
  - command and argument validation;
  - cleaning of what the phone reports;
  - voice commands in three languages, plus talk about phones that must stay conversation;
  - replies that never claim more than the phone said;
  - the store list on the PC and in the app (`Shop.kt`) match;
  - a live run over the real HTTPS/WSS listener (on 127.0.0.1 only):
    - pairing, connecting, unlock with and without trust, opening, closing apps and locking;
    - volume, brightness and the dialer;
    - a call that is sent only after "yes", and declining and ending calls;
    - a ringing phone: who is calling is said once, "answer it" answers, and the caller is in
      neither the audit log nor the phone's history;
    - music, the flashlight, alarms and timers, and an older app, which is asked to update;
    - a store search, sent as a store name and words only;
    - emergency disconnect (close code 4403) and removal (4401);
    - browser devices refused;
  - while the phone rings: only call commands without the wake phrase, silence when the phone is
    silent, and nothing taken from your talk on the phone (`test_phone_ringing.py`).
  - notifications and the screen: what is shown, said and left out, when it waits, that nothing read is saved or taken
    for a command, no permission, an older app, and paired devices refused (`test_phone_notes.py`).
  - answering messages: which words are the answer and which are not, whom it goes to, that nothing is sent without a
    yes, what is said for each result, and what is saved (`test_phone_reply.py`).
  - finding the phone: what counts as asking for it and as ending it, what is said for each result, and that talk about phones
    does not make it ring (`test_phone_find.py`).
- **App (`apps/android/app/src/test`):**
  - pairing-link checks (home addresses only, fingerprint required);
  - the brightness slider curve;
  - the store search links (words cannot change the link);
  - what the PC is told about a call, from the two broadcasts Android sends for it;
  - when an alarm counts as set;
  - which numbers are codes and are blanked out, and which messages of a chat are new;
  - that the alarm volume is put back after the ringing, also when the app was ended in between;
  - the QR scanner's runtime libraries.
- **Real phone:** see the status at the top.

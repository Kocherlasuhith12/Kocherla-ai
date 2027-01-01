# Security center

One place to see who is connected to KOCHERLA, what KOCHERLA may do and what was refused, and to stop
everything at once. Open the **Security** page on your computer, or ask by voice (English for now).

It protects KOCHERLA. It is not an antivirus, a firewall or a network monitor.

## What it sees, and what it does not

It sees only what reaches KOCHERLA:

- connections and refused requests at KOCHERLA's own two ports (8765 on this computer, 8766 on your
  home network when *iPad & phone* is on);
- the actions KOCHERLA is asked to do;
- which programs used the camera or microphone, **only if you turn that on**. The names come from
  the list Windows itself keeps (*Settings → Privacy & security*).

It does not watch your network, open your files, read other programs' data, or record what you type
or what is on your screen. It never collects or shows passwords. Everything it records stays in the
local database.

## Voice commands

| Say | What happens |
|---|---|
| "Show me all connected devices" | Names the devices that are connected, paired or kept out |
| "Has any unknown device attempted to connect?" | Says what was refused, how often and when |
| "Show my recent security activity" | The newest events of the last 7 days |
| "Disconnect this device" | On a paired device: that device. On the PC: the only one connected. **Asks first** |
| "Disconnect my phone", "disconnect Kitchen iPad" | The device with that name. **Asks first** |
| "Allow my phone again" | Lets it connect again. Only on the PC. **Asks first** |
| "Stop all running automations", "emergency stop" | The emergency stop, without a question |
| "Resume automations" | Turns automation back on. Only on the PC. **Asks first** |

These work by fixed rules. The AI model can never choose them.

## Emergency stop

It ends what is running, and refuses every new command, by voice, typing, routine, phone or another
program, until you turn automation back on:

- questions waiting for your "yes" are dropped;
- typing stops, and a routine does not go on to its next step;
- KOCHERLA's music stops, and its downloads are cancelled;
- a shutdown, restart or sleep that KOCHERLA planned is called off;
- KOCHERLA stops waiting for phone commands. One that the phone already received may still finish there;
- a phone that rings because of "where's my phone?" goes quiet.

It stays on after a restart. While it is on you can still talk with KOCHERLA, use notes, tasks and
reminders, pause music, end a call, and lock the PC or the phone. An app that is already open stays
open, and a message that was already sent stays sent. Alarms and reminders still go off, and buttons
you press yourself on the Music page still work.

## Devices

| Button | Effect |
|---|---|
| **Disconnect** | Closes its connections and keeps it out. It stays paired |
| **Allow again** | It may connect again. The Companion app comes back by itself within about a minute |
| **Remove** | Unpairs it. It needs a new code to come back |
| **close**, next to a connection | Closes only that one. The device may connect again |

Each paired browser has four permissions:

| Permission | Allows |
|---|---|
| Talk and type | using the assistant |
| Do things on this PC | opening apps, music, phone commands, email |
| Personal data | conversations, memories, notes, reminders, tasks, contacts and the audit log |
| Change settings | everything else that changes something |

A newly paired browser may do everything except **Change settings**. Devices paired before this
version keep what they had. Changing a permission closes the device's connections, so it takes effect
at once. The Companion app has no such permissions: it can use the phone connection and nothing else.

The Security page, pairing, and turning automation back on work only on the computer itself.

## What KOCHERLA may do

Every kind of action can be set to **Allow**, **Ask first** or **Block**: apps, windows and typing,
volume, files, messages, phone, music, internet, shopping and routines.

- These settings can only make KOCHERLA stricter. Calls, deleting and other sensitive actions ask
  first even when their kind is set to *Allow*.
- *Ask first* applies to voice, typing, routines and paired devices. A click on a button in the app on
  your own computer counts as your yes.
- The rule is checked again when you say "yes", in case it changed in between.

The buttons on the Music page and the *Emergency disconnect* of the phone act directly. These settings
do not cover them.

## Alerts

| Event | When |
|---|---|
| Unknown device | something that is not paired tried to connect over the home network |
| Wrong pairing code | a code that is wrong, used or older than 5 minutes |
| Odd request | a web address or origin that a normal KOCHERLA page never sends |
| Web page or program | a website in your browser, or a program without the local key, tried to use KOCHERLA |
| Many actions | 30 actions within a minute from one source |
| Many refusals | 8 refused actions within 10 minutes |
| New device | a device was paired |
| Camera or microphone | a program used one for the first time (off by default) |

Tries from the same place are counted as one event. The kind of device ("an iPhone") is what the
device says about itself, so it can be false. Removed and disconnected devices that try again are
listed without an alert. The last 1,000 events are kept.

**Policies** on the page: show alerts as a card, say them aloud (off), watch the camera and microphone
(off), and remove devices that were not used for 30, 60, 90 or 180 days (off).

## Keys and sign-ins

The YouTube, SerpApi and Brave keys and the Spotify sign-in are encrypted with Windows' own data
protection (DPAPI), tied to your Windows account.

- A copy of the database is useless on another computer or account. There, enter the keys again.
- It does **not** protect against a program that already runs under your Windows account: Windows
  decrypts for it too.
- Keys that an earlier version saved as plain text are encrypted at the first start, and the old copies
  are cleared from the database file. Backups made earlier still hold them. If you go back to an older
  version, enter the keys again.
- Keys are never shown, and are kept out of the audit log and the data export.
- **Remove** deletes KOCHERLA's copy. If a key may have leaked, also delete it at the service that gave
  it to you.
- **Replace** makes a new local key for other programs. Restart Open WebUI afterwards.

Device keys are stored only as hashes. The local key (`api_token`) is a plain file in your own data
folder, because other programs of yours need to read it.

## Audit log

*Tools & Permissions* lists every request with its result, and now also which paired device asked.
Refused actions are listed as *blocked*. Anything that looks like a key, token or password is left out.
*Erase all my data* also deletes the security events and the pairing history.

## For developers

| File | Purpose |
|---|---|
| `backend/security/center.py` | devices, permissions, stop, policies, events |
| `backend/security/guard.py`, `backend/lan/guard.py` | the guards of the two listeners; they report refusals |
| `backend/security/tools.py`, `intents.py`, `phrases.py` | the voice commands |
| `backend/security/secretbox.py` | DPAPI encryption, and hiding secrets in logs |
| `backend/tools/registry.py` | asks the center before every action |
| `backend/api/security_api.py` | the page's API ([api.md](api.md#security-apisecurity)) |

A new API route that changes something needs the **Change settings** permission unless
`needed_permission` in `backend/lan/guard.py` says otherwise; a test checks every route. A new tool
needs a category from `CATEGORIES` in `center.py`; a test checks that too.

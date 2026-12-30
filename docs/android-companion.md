# KOCHERLA Companion (Android)

**Status: phase 1, experimental.** Tested with a simulated phone over the real encrypted
connection (`tests/unit/test_phone.py`), and on one real phone (Samsung Galaxy A53 5G, Android 15,
2026-12-31), with the PC on the phone's own hotspot:
- pairing, wake, open app, battery and the admin lock worked;
- unlock worked with Extend Unlock (the PC as a trusted Bluetooth device);
- after the admin lock, unlock needed the PIN, which led to the side-key lock below.

The side-key lock (app 0.2.0) is not yet tested on the phone.

The Companion app lets KOCHERLA on your PC control your Android phone over your home Wi-Fi.
KOCHERLA, its AI model and its voice keep running on the PC. The phone only runs the small
app (`apps/android`, Kotlin, about 1.7 MB).

## What works in phase 1

| Say (English / Telugu / Hindi) | What happens |
|---|---|
| "unlock my phone", "phone unlock cheyyi", "फ़ोन अनलॉक करो" | Wakes the screen and asks Android to open the lock screen (see below) |
| "lock my phone", "mobile lock karo" | Locks the phone like the side key (see "Locking" below) |
| "wake up my phone", "turn on my phone screen" | Turns the screen on |
| "what's my phone battery", "phone battery entha", "फ़ोन की बैटरी कितनी है" | Battery and charging |
| "open Instagram on my phone", "phone lo YouTube open cheyyi", "फ़ोन पर इंस्टाग्राम खोलो" | Opens an installed app by name |

The **Mobile Companion** page on the PC shows:
- the phone, with battery, network and screen state;
- Wake, Unlock and Lock buttons, plus the list of installed apps;
- the command history;
- pairing, and removing the phone;
- **Emergency disconnect**.

Every command is also written to the audit log (Tools & Permissions).

Coming in later phases: notifications and replies (phase 2), reading the screen and multi-step
commands (phase 3), calls, media, volume, flashlight and alarms (phase 4).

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
| Notifications | Android shows "KOCHERLA Companion: Connected" while the app stays connected |
| Display over other apps | Lets the app bring up the lock screen and open apps when you ask from the PC |
| Lock like the side key (accessibility) | "Lock my phone" without making the next unlock need the PIN. Lock only; see "Locking" |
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
- The side-key lock (an accessibility service) needs **"Allow restricted settings"**, because the
  app is sideloaded: App info → ⋮ → **Allow restricted settings**. So will phase 2 (notifications)
  and phase 3 (screen reading).

## Security

- **Encrypted and paired only.** The phone connects to `wss://<PC>:8766/ws/phone`, over TLS,
  pinned to the PC's own certificate authority (name-constrained to home-network addresses).
  - Only a device paired as the Companion app may open that socket; an iPad's browser cookie is
    refused there.
  - The phone's device key is stored only as a hash on the PC.
- **PC only.** The Mobile page's API (`/api/phone/*`) is refused from the network, so a paired
  phone cannot control KOCHERLA's phone settings.
- **Fixed commands.** The PC sends only `status`, `wake`, `unlock`, `lock`, `list_apps` and
  `open_app` (with a validated package name), and the app refuses anything else.
  - Nothing the phone sends is run: app names and device details are trimmed text.
- **Stopping it:**
  - **Emergency disconnect** on the PC cuts the phone off at once and turns phone control off.
  - **Remove** (Mobile page, or Settings → iPad & phone) unpairs it; the app is disconnected
    within seconds.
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

- **PC side (`tests/unit/test_phone.py`):**
  - command and argument validation;
  - cleaning of what the phone reports;
  - voice commands in three languages, plus talk about phones that must stay conversation;
  - replies that never claim more than the phone said;
  - a live run over the real HTTPS/WSS listener (on 127.0.0.1 only):
    - pairing, connecting, unlock with and without trust, opening apps and locking;
    - emergency disconnect (close code 4403) and removal (4401);
    - browser devices refused.
- **App (`apps/android/app/src/test`):** pairing-link checks (home addresses only, fingerprint
  required).
- **Real phone:** not done yet.

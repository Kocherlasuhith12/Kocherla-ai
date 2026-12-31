# Using KOCHERLA AI from an iPad or phone

KOCHERLA keeps running on the PC: speech recognition, the AI model, voices and
actions all stay there. The iPad (or a phone) opens it in Safari over the home
Wi-Fi and works like a remote screen and microphone. Nothing is installed on the
iPad and nothing goes through the internet.

**Off by default.** Turn it on in *Settings → iPad & phone*.

## Setting it up

1. On the PC: *Settings → iPad & phone → Turn on*. The first time, Windows may
   ask whether to allow network access; allow it on **Private networks** only.
2. Press **Pair a device**. A QR code appears for 5 minutes.
3. On the iPad: scan it with the Camera app and open the link. Safari warns that
   the connection is not private (the PC's certificate is not from a public
   authority): tap *Show Details → visit this website*. Name the device and
   press **Pair**.
4. Typing works now. For **voice**, Safari must trust the PC once (the page after
   pairing walks through it):
   - *Download the certificate* → *Allow* → *Close*;
   - *Settings → Profile Downloaded → Install*;
   - *Settings → General → About → Certificate Trust Settings* → turn on
     **KOCHERLA AI home CA**.
5. Open KOCHERLA and bookmark the page.

## What works

| From the iPad | |
|---|---|
| Typing and voice, in English, Telugu and Hindi | yes (voice needs step 4) |
| Tasks, reminders, notes, routines, music, settings pages | yes |
| Commands that act on the computer ("open Notepad", "what's on my screen?", volume, Spotify) | yes, **on the PC** |
| Controlling iPad apps or reading the iPad's screen | no; iPadOS does not allow a web page to do that |

The iPad and the PC must be on the same network, and the PC must be on with
KOCHERLA running.

## Security

- A second listener, `https://<PC address>:8766`, runs only while sharing is on.
  The PC's own listener on `127.0.0.1:8765` is unchanged.
- Only paired devices get in. Pairing codes are random (128 bits), last 5
  minutes and work once; 20 wrong codes cancel the current code. Each device gets
  its own random key in a `Secure; HttpOnly; SameSite=Strict` cookie, and the
  database stores only its SHA-256 hash.
- The listener checks the Host header (DNS rebinding) and the Origin (other
  websites cannot use it).
- Turning sharing on and off, making pairing codes and removing devices only work
  on the PC, never from a paired device. Removing a device closes its open
  connections at once.
- What a paired device may do is set per device on the PC's **Security** page.
  A newly paired one may do everything except change settings. *Disconnect*
  there keeps a device out without unpairing it. See [security.md](security.md).
- The certificate authority is made on this PC and is **name-constrained** to
  private network addresses (10/8, 172.16/12, 192.168/16) and `.local` names.
  Even if its key were copied, it could not impersonate a real website on the
  iPad. The keys stay in `%LOCALAPPDATA%\KocherlaAI\data\lan`.
- Pairing, removing devices and turning sharing on or off are written to the
  action log.

## Troubleshooting

- **The iPad cannot open the page.** Check both are on the same Wi-Fi. In
  Windows, the network should be *Private* (Settings → Network & internet →
  Wi-Fi → your network). If Windows' firewall prompt was dismissed, allow
  KOCHERLA (or `python.exe` for a project checkout) on private networks in
  *Windows Security → Firewall → Allow an app*.
- **"This PC got a new network address."** The router gave the PC a new address.
  Press *Restart sharing*, then pair the iPad again: Safari keeps the pairing
  per address. To avoid this, reserve an address for the PC in the router.
- **The mic button does nothing on the iPad.** Finish step 4, reload the page,
  and allow the microphone when Safari asks.

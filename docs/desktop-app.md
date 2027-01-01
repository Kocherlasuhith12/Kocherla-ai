# Windows desktop app and installer (Tauri)

`apps/desktop/src-tauri` builds **KOCHERLA AI.exe**: a window you double-click instead of
starting the backend in a terminal and opening a browser. `scripts\build_installer.ps1` wraps it,
with a frozen copy of the backend, in a self-contained installer:
**`KOCHERLA AI_0.1.0_x64-setup.exe`**.

## What the window does

1. Shows the loading screen: Ko, KOCHERLA's logo, lights up in the fire of the pill and the card.
2. Checks whether KOCHERLA's backend already answers on `http://127.0.0.1:8765/health`.
   If not, starts one, with no console window, writing its output to
   `%LOCALAPPDATA%\KocherlaAI\logs\backend.log`:
   - **installed app:** the bundled `backend\kocherla-backend.exe`, working folder
     `%LOCALAPPDATA%\KocherlaAI`. The optional `.env` there holds `KOCHERLA_*` settings. A project
     checkout reads it too, so both use the same settings;
   - **development build:** `.venv\Scripts\python.exe -m backend` in the project folder, found from
     `KOCHERLA_HOME`, a `kocherla-home.txt` next to the program, or the folder it was built from.
     `KOCHERLA_HOME` also makes an installed app use a project folder instead.
3. When the backend answers, the fire opens into the interface the backend serves. With a backend
   that was already running, the interface opens at once.
4. When you close the window, stops the backend **if this app started it**. A backend you
   started yourself (for example the `--reload` dev server) keeps running.

If the backend cannot start (a crash, or no answer within 2 minutes), the loading screen says why
and where the log is.

### The logo and the loading screen

- Ko is in `src-tauri\icons` (the program, its window and the tray; below 48 px a simpler drawing)
  and in `public\favicon.svg` (the browser tab).
- The loading screen is `src-tauri\splash`. Its orb, ring and wave come from the same code as the
  pill's and the card's: `npm run splash` makes `fire.js` from `src\lib\fire.ts`. Run it after a
  change to `fire.ts`; `npm test` fails when the two draw differently.
- It also moves when Windows' animation effects are switched off.

## The installer

| | |
|---|---|
| File | `%LOCALAPPDATA%\KocherlaAI\build\tauri-target\release\bundle\nsis\KOCHERLA AI_0.1.0_x64-setup.exe` |
| Size | ~109 MB download, ~334 MB installed |
| Install | per user, no administrator rights; Start-menu entry; uninstaller |
| Contains | the window, Python 3.11 and the backend frozen with PyInstaller, its libraries (faster-whisper, CTranslate2, ONNX Runtime, Piper with espeak-ng data, PyAV, …) and the built interface |
| Does **not** contain | Ollama and its models; speech models and voices; llama.cpp and OpenVINO (optional engines, see `engines.md`) |

After installing on a new computer:

1. Install [Ollama](https://ollama.com) and run `ollama pull gemma3:4b` (needed for chat).
2. Open KOCHERLA AI → **Models** and download the speech models and voices you want
   (Whisper small/base, the English, Telugu and Hindi voices). They go to
   `%LOCALAPPDATA%\KocherlaAI\data\models`, with integrity checks. The Telugu- and Hindi-tuned
   Whisper models (`whisper-te-small`, `whisper-hi-small`) need the conversion script in a project
   checkout, so an installed-only setup uses Whisper small for those languages.

Your data (`%LOCALAPPDATA%\KocherlaAI\data`: conversations, memories, settings, models) is not
touched by installing, updating or uninstalling.

### Build it

Needs the project `.venv` (`requirements.txt` + `requirements-build.txt`), Node.js, Rust (MSVC)
and the WebView2 runtime (part of Windows 11).

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
powershell -ExecutionPolicy Bypass -File scripts\build_installer.ps1
```

The script builds the interface, freezes the backend (`packaging\kocherla-backend.spec`), runs the
frozen backend's `--self-check` (it imports every speech and device library and checks the VAD
model, Piper's espeak-ng data and the interface are inside), then runs
`tauri build` with `src-tauri\tauri.installer.conf.json` and the frozen backend added as a resource,
and prints the installer's SHA-256. Tauri downloads the free NSIS tool from GitHub the first time.

All build output (about 3 GB with the Rust build) goes to `%LOCALAPPDATA%\KocherlaAI\build`, or
to the folder given with `-BuildDir`, not to the project folder. The project lives in OneDrive on
the development laptop, and OneDrive was uploading the build output and slowing the computer down
(measured on 29 December 2026: about a third of the CPU).

`npm run tauri build` run by hand still makes the thin development window in
`apps\desktop\src-tauri\target`, which is inside the project folder. To keep it out of OneDrive,
set `CARGO_TARGET_DIR` first, for example
`$env:CARGO_TARGET_DIR="$env:LOCALAPPDATA\KocherlaAI\build\tauri-target"`.

## Security

The page runs exactly as it does in a browser. The app defines no Tauri commands and grants no
capabilities, so the page cannot call into Rust or the operating system through Tauri. All
requests go to the backend, which keeps its own protections (localhost only, origin checks,
access key for other programs). The loading screen is the only bundled page; the Rust side
only tells it when to leave, or writes an error message into it.

## Checked on 28 December 2026

- With the dev backend already running: the window opened, loaded the interface, and its API
  calls worked; closing the window left that backend running.
- With no backend running: the app started it (ready in 4 s, log written), the interface
  connected, and closing the window stopped the backend with no processes left over.
- A window launched from a background shell can open minimized; launched normally it opens
  at 1280 × 820, centred.

## Installer checked on 29 December 2026

- The installer was built with `scripts\build_installer.ps1`. The frozen backend's self-check passed.
- Silent install (`/S /D=<folder>`) into a scratch folder took 26 s, with 334 MB on disk.
- The installed backend was run from outside the project folder, on a spare port:
  - it served the interface;
  - it spoke a sentence in English, Telugu and Hindi, and Whisper transcribed each one back word for word;
  - it answered a chat through Ollama.
- The installed window opened and found the already-running dev backend, so it did not start a
  second one. Closing it left that backend running.
- Silent uninstall removed the program and the Start-menu entry and left the data folder alone.
- **Not yet checked:** the installed window starting its own bundled backend when none is running
  (the dev backend was in use during the test). The bundled backend itself was tested directly, as
  above. To check: close the "KOCHERLA backend" terminal, then open KOCHERLA AI from the Start menu.
- **Not yet checked:** a clean second computer.

## Loading screen checked on 2 January 2027

- With no backend running, filmed in the app's own window in the evening: it is dark from the first
  moment (no white flash), Ko lights up, and the fire opens into the interface, which shows 1 to 2
  seconds after the backend answers. The AI models load at that moment and can hold up the pictures
  for up to half a second; the motion then waits, and nothing of it is skipped.
- The program's own icon, the window's and the tray's are Ko.
- **Checked in a browser only:** the fire opening into the white page (by day), and the message of a
  start that failed.

## Licences

Tauri and its Rust libraries are MIT / Apache-2.0. PyInstaller's bootloader licence allows
bundling. **The installer contains piper-tts, which is GPL-3.0.** Distributing it together with
KOCHERLA's "All rights reserved" code raises a licence conflict. So the installer is for this
computer and personal use until the open licence questions in the README are settled (the
project's own licence, piper-tts under GPL-3.0, and the non-commercial English and Hindi voices,
which are downloaded separately and not bundled). Don't share it before then.

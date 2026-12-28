# Windows desktop app (Tauri)

`apps/desktop/src-tauri` builds **KOCHERLA AI.exe**: a window you double-click instead of
starting the backend in a terminal and opening a browser.

## What it does

1. Shows a splash screen.
2. Checks whether KOCHERLA's backend already answers on `http://127.0.0.1:8765/health`.
   If not, starts it (`.venv\Scripts\python.exe -m backend`, no console window). Its output
   goes to `%LOCALAPPDATA%\KocherlaAI\logs\backend.log`.
3. When the backend answers, opens the interface the backend serves (`apps/desktop/dist`).
4. When you close the window, stops the backend **if this app started it**. A backend you
   started yourself (for example the `--reload` dev server) keeps running.

If the backend cannot start (no Python environment, interface not built, a crash, or no answer
within 2 minutes), the splash screen says why and where the log is.

## What it is not

- **Not a self-contained installer.** The window is a thin shell (a few MB). It uses the project
  folder on this computer: the Python environment, the built interface, the downloaded speech
  models and Ollama. Python, the models and Ollama are not bundled.
- The project folder is found from, in order: the `KOCHERLA_HOME` environment variable, a
  `kocherla-home.txt` file next to the program containing the folder path, or the folder the
  app was built from.
- Ollama must be running for chat, as before.

## Security

The page runs exactly as it does in a browser. The app defines no Tauri commands and grants no
capabilities, so the page cannot call into Rust or the operating system through Tauri. All
requests go to the backend, which keeps its own protections (localhost only, origin checks,
access key for other programs). The splash screen is the only bundled page; the Rust side
only writes an error message into it.

## Build

Needs Rust (MSVC toolchain), the Visual Studio C++ build tools and the WebView2 runtime
(part of Windows 11). The first build downloads the Rust libraries once.

```powershell
cd apps\desktop
npm run build          # the interface the backend serves
npm run tauri build    # the program and an NSIS installer
```

Output:

- `apps\desktop\src-tauri\target\release\kocherla-desktop.exe`: the program; run it directly.
- `apps\desktop\src-tauri\target\release\bundle\nsis\KOCHERLA AI_0.1.0_x64-setup.exe`: an installer
  that adds a Start-menu entry. It installs only the shell, so it works on this computer, where
  the project folder is. To make it, Tauri first downloads the free NSIS tool from GitHub; on
  28 December 2026 that download timed out twice here, so the installer has not been built yet.
  The program above does not need it.

## Checked on 28 December 2026

- With the dev backend already running: the window opened, loaded the interface, and its API
  calls worked; closing the window left that backend running.
- With no backend running: the app started it (ready in 4 s, log written), the interface
  connected, and closing the window stopped the backend with no processes left over.
- A window launched from a background shell can open minimized; launched normally it opens
  at 1280 × 820, centred.

## Licences

Tauri and its Rust libraries are MIT / Apache-2.0. Before sharing an installer with anyone
else, settle the open licence questions in the README (the project's own licence, piper-tts
under GPL-3.0, and the non-commercial English and Hindi voices).

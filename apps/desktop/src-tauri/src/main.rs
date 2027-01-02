//! KOCHERLA AI desktop window.
//!
//! It starts the local backend (unless one is already running): the frozen kocherla-backend.exe
//! installed with the app, or, in a development build, `python -m backend` in the project folder.
//! It shows a splash screen until the backend answers on http://127.0.0.1:8765/health, then opens the
//! interface that the backend serves. The main page gets no Tauri API, so it runs exactly as it does
//! in a browser, behind the backend's own guard.
//!
//! A second window ("overlay": transparent, always on top, at the top centre of the screen) shows
//! the page's #overlay view: a small pill while it listens for "Hey Kocherla", a card with the
//! conversation when it is talking. Only that window, and only for pages from
//! http://127.0.0.1:8765, may call four commands (capabilities/overlay.json): size, show or hide
//! itself, report whether the main window is in view, open the main window, and say whether
//! background listening is on. Holding Ctrl+Alt is push-to-talk (watch_hold_to_talk). With background
//! listening on (a setting in Tools & Permissions, off by default), closing the main window hides
//! it to the tray instead of quitting; Quit in the tray menu ends the app.
//! When the app ends, a backend this app started is stopped; one started by hand is left alone.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::fs::{self, File};
use std::io::{Read, Write};
use std::net::{SocketAddr, TcpStream};
use std::path::PathBuf;
use std::process::{Child, Command, Stdio};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Mutex;
use std::time::{Duration, Instant};

use tauri::menu::{Menu, MenuItem};
use tauri::tray::{MouseButton, MouseButtonState, TrayIconBuilder, TrayIconEvent};
use tauri::window::Color;
use tauri::webview::PageLoadEvent;
use tauri::{AppHandle, Manager, RunEvent, WebviewUrl, WebviewWindow, WebviewWindowBuilder, WindowEvent};

const ADDR: &str = "127.0.0.1:8765";
const UI_URL: &str = "http://127.0.0.1:8765/";
const OVERLAY_URL: &str = "http://127.0.0.1:8765/#overlay";
const START_TIMEOUT: Duration = Duration::from_secs(120);
/// How long the splash screen's fire may take to open into the page. It needs 0.7 s, and longer when the computer
/// is busy; its address ends in #open when it is done (splash/splash.js, window.leave).
const LEAVE: Duration = Duration::from_millis(2500);
/// How long the main window has for its page before the overlay window is created.
const PAGE_FIRST: Duration = Duration::from_millis(1500);
/// The same for every window (WebView2 needs that). Tauri's defaults, plus: the assistant's voice may
/// play without a click (the overlay answers when no one has clicked it), and a hidden or covered
/// window keeps its timers and audio running, so the wake phrase is heard while it waits.
const BROWSER_ARGS: &str = "--disable-features=msWebOOUI,msPdfOOUI,msSmartScreenProtection \
--autoplay-policy=no-user-gesture-required --disable-background-timer-throttling \
--disable-renderer-backgrounding --disable-backgrounding-occluded-windows";

/// Background listening, as the overlay last reported the user's setting.
static BACKGROUND: AtomicBool = AtomicBool::new(false);

#[cfg(windows)]
const CREATE_NO_WINDOW: u32 = 0x0800_0000;

/// The backend process, if this app started it.
struct Backend(Mutex<Option<Child>>);

/// True when KOCHERLA's backend (not some other program) answers on the port.
fn backend_ready() -> bool {
    let addr: SocketAddr = ADDR.parse().expect("valid address");
    let Ok(mut s) = TcpStream::connect_timeout(&addr, Duration::from_millis(400)) else {
        return false;
    };
    let _ = s.set_read_timeout(Some(Duration::from_secs(2)));
    let req = format!("GET /health HTTP/1.1\r\nHost: {ADDR}\r\nConnection: close\r\n\r\n");
    if s.write_all(req.as_bytes()).is_err() {
        return false;
    }
    let mut body = String::new();
    let _ = s.read_to_string(&mut body);
    body.starts_with("HTTP/1.1 200") && body.contains("KOCHERLA AI")
}

/// The project folder: KOCHERLA_HOME, else a kocherla-home.txt next to the program, else the
/// folder this app was built from (apps/desktop/src-tauri -> the repository root).
fn project_root() -> PathBuf {
    if let Ok(p) = std::env::var("KOCHERLA_HOME") {
        return PathBuf::from(p);
    }
    if let Some(dir) = std::env::current_exe().ok().and_then(|e| e.parent().map(PathBuf::from)) {
        if let Ok(s) = fs::read_to_string(dir.join("kocherla-home.txt")) {
            return PathBuf::from(s.trim());
        }
    }
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("..").join("..").join("..")
}

fn log_path() -> PathBuf {
    let base = std::env::var("LOCALAPPDATA").map(PathBuf::from).unwrap_or_else(|_| std::env::temp_dir());
    base.join("KocherlaAI").join("logs").join("backend.log")
}

/// The sound of the opening: the user's own <data folder>\sounds\start.wav, if there is one and the sounds are
/// on (backend/effects.py: a file named "off" beside it turns them off). Windows plays it while the fire burns.
#[cfg(windows)]
fn play_start() {
    use std::os::windows::ffi::OsStrExt;
    let data = std::env::var_os("KOCHERLA_DATA_DIR").map(PathBuf::from).unwrap_or_else(|| {
        PathBuf::from(std::env::var_os("LOCALAPPDATA").unwrap_or_default()).join("KocherlaAI").join("data")
    });
    let file = data.join("sounds").join("start.wav");
    if !file.is_file() || file.with_file_name("off").exists() {
        return;
    }
    let path: Vec<u16> = file.as_os_str().encode_wide().chain(Some(0)).collect();
    std::thread::spawn(move || unsafe {
        PlaySoundW(path.as_ptr(), 0, 0x0002_0002); // SND_FILENAME | SND_NODEFAULT: returns when it has played
    });
}

#[cfg(windows)]
#[link(name = "winmm")]
extern "system" {
    fn PlaySoundW(sound: *const u16, module: isize, flags: u32) -> i32;
}

#[cfg(not(windows))]
fn play_start() {}

/// Which backend to start.
enum Launch {
    /// The frozen backend installed with the app (resources\backend\kocherla-backend.exe).
    Bundled(PathBuf),
    /// `.venv\Scripts\python.exe -m backend` in a project folder.
    Project(PathBuf),
}

/// True only for the installer build (scripts/build_installer.ps1 sets KOCHERLA_INSTALLER while
/// compiling). A development build must run the project's current code: the build folder can still
/// hold a frozen backend from an earlier installer build, which has an older interface and API.
const INSTALLER_BUILD: bool = option_env!("KOCHERLA_INSTALLER").is_some();

/// KOCHERLA_HOME (a project folder) wins, so a developer can point an installed app at their
/// checkout. Otherwise the bundled backend if this is an installer build, else the project folder.
fn choose_launch(resource_dir: Option<PathBuf>) -> Launch {
    if INSTALLER_BUILD && std::env::var_os("KOCHERLA_HOME").is_none() {
        if let Some(exe) = resource_dir.map(|d| d.join("backend").join("kocherla-backend.exe")) {
            if exe.exists() {
                return Launch::Bundled(exe);
            }
        }
    }
    Launch::Project(project_root())
}

fn start_backend(launch: &Launch) -> Result<Child, String> {
    let mut cmd = match launch {
        Launch::Bundled(exe) => {
            // Working folder: %LOCALAPPDATA%\KocherlaAI, where an optional .env with KOCHERLA_*
            // settings can live. Data stays in %LOCALAPPDATA%\KocherlaAI\data either way.
            let work = log_path().parent().and_then(|p| p.parent()).map(PathBuf::from)
                .unwrap_or_else(std::env::temp_dir);
            let _ = fs::create_dir_all(&work);
            let mut c = Command::new(exe);
            c.current_dir(work);
            c
        }
        Launch::Project(root) => {
            let python = root.join(".venv").join("Scripts").join("python.exe");
            if !python.exists() {
                return Err(format!(
                    "The Python environment was not found at {}. Run scripts\\start.ps1 -Setup once.",
                    python.display()
                ));
            }
            if !root.join("apps").join("desktop").join("dist").join("index.html").exists() {
                return Err("The interface has not been built yet. Run \"npm run build\" in apps\\desktop.".into());
            }
            let mut c = Command::new(python);
            c.args(["-m", "backend"]).current_dir(root);
            c
        }
    };
    let log = log_path();
    if let Some(dir) = log.parent() {
        let _ = fs::create_dir_all(dir);
    }
    let out = File::create(&log).map_err(|e| format!("Cannot write the log file {}: {e}", log.display()))?;
    let err = out.try_clone().map_err(|e| e.to_string())?;
    cmd.env("PYTHONIOENCODING", "utf-8")
        .stdin(Stdio::null())
        .stdout(out)
        .stderr(err);
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        cmd.creation_flags(CREATE_NO_WINDOW);
    }
    cmd.spawn().map_err(|e| format!("Could not start the backend: {e}"))
}

/// Stop the backend and anything it started (Windows: the whole process tree).
fn stop_backend(mut child: Child) {
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        let _ = Command::new("taskkill")
            .args(["/PID", &child.id().to_string(), "/T", "/F"])
            .creation_flags(CREATE_NO_WINDOW)
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .status();
    }
    let _ = child.kill();
    let _ = child.wait();
}

fn open_main_window(app: &AppHandle) {
    if let Some(w) = app.get_webview_window("main") {
        let _ = w.unminimize();
        let _ = w.show();
        let _ = w.set_focus();
    }
}

// -- commands for the overlay window only (see capabilities/overlay.json) ------------------------

#[cfg(windows)]
#[link(name = "user32")]
extern "system" {
    fn GetAsyncKeyState(vkey: i32) -> i16;
    fn ShowWindow(hwnd: isize, cmd: i32) -> i32;
}

/// Size the overlay to what its page shows and put it at the top centre of the main screen.
/// Showing it never takes the keyboard focus from the app you are using.
#[tauri::command]
fn overlay_layout(app: AppHandle, width: f64, height: f64, visible: bool) {
    let Some(w) = app.get_webview_window("overlay") else { return };
    if !visible || width < 1.0 || height < 1.0 {
        let _ = w.hide();
        return;
    }
    let (width, height) = (width.min(900.0), height.min(1000.0));
    if let Ok(Some(m)) = w.primary_monitor() {
        let scale = m.scale_factor();
        let (pw, ph) = ((width * scale).round() as i32, (height * scale).round() as i32);
        let x = m.position().x + (m.size().width as i32 - pw) / 2;
        let _ = w.set_size(tauri::PhysicalSize::new(pw as u32, ph as u32));
        let _ = w.set_position(tauri::PhysicalPosition::new(x, m.position().y));
    }
    let _ = w.set_always_on_top(true);
    if !w.is_visible().unwrap_or(false) {
        #[cfg(windows)]
        if let Ok(h) = w.hwnd() {
            unsafe { ShowWindow(h.0 as isize, 4) }; // SW_SHOWNOACTIVATE
            return;
        }
        let _ = w.show();
    }
}

#[cfg(windows)]
fn key_down(vk: i32) -> bool {
    unsafe { (GetAsyncKeyState(vk) as u16) & 0x8000 != 0 }
}

/// Hold Ctrl+Alt (and nothing else) for a moment to talk; let go to finish. Only those two keys
/// are watched; while they are down it checks whether any other key is too, so shortcuts such as
/// Ctrl+Alt+Del or AltGr letters never start it. Nothing is recorded or stored.
#[cfg(windows)]
fn watch_hold_to_talk(app: AppHandle) {
    const VK_SHIFT: i32 = 0x10;
    const VK_CONTROL: i32 = 0x11;
    const VK_MENU: i32 = 0x12;
    let other = || (0x01..=0xFE).filter(|vk| !matches!(*vk, VK_SHIFT | VK_CONTROL | VK_MENU | 0xA0..=0xA5)).any(key_down);
    let tell = |down: bool| {
        if let Some(w) = app.get_webview_window("overlay") {
            let _ = w.eval(&format!("window.__kocherlaPtt && window.__kocherlaPtt({down})"));
        }
    };
    let mut since: Option<Instant> = None;
    let mut active = false;
    loop {
        std::thread::sleep(Duration::from_millis(25));
        let mods = key_down(VK_CONTROL) && key_down(VK_MENU);
        if active {
            if !mods {
                active = false;
                tell(false);
            }
            continue;
        }
        if mods && !other() {
            if since.get_or_insert_with(Instant::now).elapsed() >= Duration::from_millis(350) {
                since = None;
                active = true;
                tell(true);
            }
        } else {
            since = None;
        }
    }
}

/// True when the main window is on screen (shown and not minimised).
#[tauri::command]
fn main_visible(app: AppHandle) -> bool {
    app.get_webview_window("main")
        .map(|w| w.is_visible().unwrap_or(true) && !w.is_minimized().unwrap_or(false))
        .unwrap_or(false)
}

/// "Close KOCHERLA" by voice: the backend flags it, the overlay sees it and calls this.
#[tauri::command]
fn quit_app(app: AppHandle) {
    app.exit(0);
}

#[tauri::command]
fn open_main(app: AppHandle) {
    open_main_window(&app);
}

#[tauri::command]
fn set_background(app: AppHandle, on: bool) {
    if BACKGROUND.swap(on, Ordering::SeqCst) != on {
        if let Some(tray) = app.tray_by_id("main") {
            let tip = if on { "KOCHERLA AI: listening for \"Hey Kocherla\"" } else { "KOCHERLA AI" };
            let _ = tray.set_tooltip(Some(tip));
        }
    }
}

/// The hidden overlay window (see overlay_layout), loading the page's #overlay view.
fn build_overlay(app: &AppHandle) -> tauri::Result<WebviewWindow> {
    WebviewWindowBuilder::new(app, "overlay", WebviewUrl::External(OVERLAY_URL.parse().expect("valid url")))
        .title("KOCHERLA AI overlay")
        .inner_size(200.0, 38.0)
        .position(0.0, 0.0)
        .decorations(false)
        .transparent(true)
        .shadow(false)
        .always_on_top(true)
        .skip_taskbar(true)
        .resizable(false)
        .visible(false)
        .focused(false)
        .additional_browser_args(BROWSER_ARGS)
        .build()
}

fn show_error(win: &WebviewWindow, text: &str) {
    let msg = serde_json::to_string(text).unwrap_or_else(|_| "\"KOCHERLA could not start.\"".into());
    // Said again for a while: when the start fails at once, the splash screen has not loaded yet.
    for _ in 0..10 {
        let _ = win.eval(&format!("window.showError && window.showError({msg})"));
        std::thread::sleep(Duration::from_millis(500));
    }
}

#[cfg(windows)]
#[link(name = "kernel32")]
extern "system" {
    fn CreateMutexW(attrs: *const core::ffi::c_void, owner: i32, name: *const u16) -> isize;
    fn GetLastError() -> u32;
    fn GetLocalTime(time: *mut [u16; 8]);
}

/// Whether the page comes up white (by day) or black, as its index.html works it out by the clock.
#[cfg(windows)]
fn daytime() -> bool {
    let mut time = [0u16; 8]; // SYSTEMTIME: its fifth field is the hour
    unsafe { GetLocalTime(&mut time) };
    (6..17).contains(&time[4])
}

#[cfg(not(windows))]
fn daytime() -> bool {
    false
}

#[cfg(windows)]
#[link(name = "user32")]
extern "system" {
    fn FindWindowW(class: *const u16, title: *const u16) -> isize;
    fn SetForegroundWindow(hwnd: isize) -> i32;
}

/// Only one KOCHERLA runs at a time: a second start would find the backend's port taken, talk to
/// the first copy's (possibly older) backend, and show a second overlay. If a copy is already
/// running, bring its window up and exit. The mutex lives as long as this process.
#[cfg(windows)]
fn already_running() -> bool {
    let wide = |s: &str| s.encode_utf16().chain(Some(0)).collect::<Vec<u16>>();
    let name = wide("Local\\KocherlaAI.Desktop.SingleInstance");
    unsafe {
        let h = CreateMutexW(core::ptr::null(), 0, name.as_ptr());
        let err = GetLastError();
        // 183 = ERROR_ALREADY_EXISTS. 5 = ERROR_ACCESS_DENIED: a copy started "as administrator"
        // owns the mutex and a normal copy may not open it, but it is running all the same.
        let running = (h != 0 && err == 183) || (h == 0 && err == 5);
        if !running {
            return false;
        }
        let title = wide("KOCHERLA AI");
        let hwnd = FindWindowW(core::ptr::null(), title.as_ptr());
        if hwnd != 0 {
            ShowWindow(hwnd, 9); // SW_RESTORE: shows it if hidden to the tray or minimised
            SetForegroundWindow(hwnd);
        }
    }
    true
}

#[cfg(not(windows))]
fn already_running() -> bool {
    false
}

fn main() {
    if already_running() {
        return;
    }
    tauri::Builder::default()
        .manage(Backend(Mutex::new(None)))
        .setup(|app| {
            let win = WebviewWindowBuilder::new(app, "main", WebviewUrl::App("index.html".into()))
                .title("KOCHERLA AI")
                .inner_size(1280.0, 820.0)
                .min_inner_size(900.0, 600.0)
                .prevent_overflow() // never larger than the screen without the taskbar
                .center()
                .background_color(Color(0, 0, 0, 255)) // as the splash screen: no white before it
                .additional_browser_args(BROWSER_ARGS)
                .on_page_load(|_, page| {
                    // the splash screen is there, and its fire begins
                    static OPENED: AtomicBool = AtomicBool::new(false);
                    if matches!(page.event(), PageLoadEvent::Finished) && !OPENED.swap(true, Ordering::Relaxed) {
                        play_start();
                    }
                })
                .build()?;

            let open = MenuItem::with_id(app, "open", "Open KOCHERLA", true, None::<&str>)?;
            let quit = MenuItem::with_id(app, "quit", "Quit KOCHERLA", true, None::<&str>)?;
            let menu = Menu::with_items(app, &[&open, &quit])?;
            let mut tray = TrayIconBuilder::with_id("main")
                .tooltip("KOCHERLA AI")
                .menu(&menu)
                .show_menu_on_left_click(false)
                .on_menu_event(|app, e| match e.id.as_ref() {
                    "open" => open_main_window(app),
                    "quit" => app.exit(0),
                    _ => {}
                })
                .on_tray_icon_event(|tray, e| {
                    if let TrayIconEvent::Click { button: MouseButton::Left, button_state: MouseButtonState::Up, .. } = e {
                        open_main_window(tray.app_handle());
                    }
                });
            if let Some(icon) = app.default_window_icon() {
                tray = tray.icon(icon.clone());
            }
            tray.build(app)?;
            #[cfg(windows)]
            {
                let h = app.handle().clone();
                std::thread::spawn(move || watch_hold_to_talk(h));
            }

            let handle = app.handle().clone();
            let launch = choose_launch(app.path().resource_dir().ok());
            std::thread::spawn(move || {
                let started = !backend_ready();
                if started {
                    match start_backend(&launch) {
                        Ok(child) => {
                            let state = handle.state::<Backend>();
                            *state.0.lock().unwrap() = Some(child);
                        }
                        Err(e) => return show_error(&win, &e),
                    }
                }
                let t0 = Instant::now();
                while !backend_ready() {
                    if started {
                        let state = handle.state::<Backend>();
                        let mut guard = state.0.lock().unwrap();
                        if let Some(Ok(Some(status))) = guard.as_mut().map(|c| c.try_wait()) {
                            guard.take();
                            return show_error(&win, &format!(
                                "The backend stopped ({status}). The log is at {}.", log_path().display()));
                        }
                    }
                    if t0.elapsed() > START_TIMEOUT {
                        return show_error(&win, &format!(
                            "The backend did not answer within 2 minutes. The log is at {}.", log_path().display()));
                    }
                    std::thread::sleep(Duration::from_millis(250));
                }
                let day = daytime();
                if started {
                    let _ = win.eval(&format!("window.leave && window.leave({day})"));
                    let t0 = Instant::now();
                    while t0.elapsed() < LEAVE && !win.url().is_ok_and(|u| u.fragment() == Some("open")) {
                        std::thread::sleep(Duration::from_millis(25));
                    }
                }
                let _ = win.set_background_color(Some(if day { Color(255, 255, 255, 255) } else { Color(10, 10, 10, 255) }));
                let _ = win.navigate(UI_URL.parse().expect("valid url"));
                // Creating a window holds up the other one's pictures, so the page comes first.
                std::thread::sleep(PAGE_FIRST);
                // The overlay is created only now, straight at its page: navigating a hidden
                // window that had loaded the splash screen did not always load the page.
                if let Err(e) = build_overlay(&handle) {
                    eprintln!("the overlay window could not be created: {e}");
                }
            });
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![overlay_layout, main_visible, open_main, set_background, quit_app])
        .on_window_event(|window, event| {
            if window.label() != "main" {
                return;
            }
            // Closing the window quits KOCHERLA (the backend and its speech servers stop with it).
            // To keep "Hey Kocherla" listening from anywhere, minimise the window instead.
            if let WindowEvent::CloseRequested { .. } = event {
                window.app_handle().exit(0);
            }
        })
        .build(tauri::generate_context!())
        .expect("error while building the KOCHERLA window")
        .run(|app, event| {
            if let RunEvent::Exit = event {
                let state = app.state::<Backend>();
                let child = state.0.lock().unwrap().take();
                if let Some(child) = child {
                    stop_backend(child);
                }
            }
        });
}

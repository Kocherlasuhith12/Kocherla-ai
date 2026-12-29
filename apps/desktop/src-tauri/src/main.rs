//! KOCHERLA AI desktop window.
//!
//! It starts the local backend (unless one is already running): the frozen kocherla-backend.exe
//! installed with the app, or, in a development build, `python -m backend` in the project folder.
//! It shows a splash screen until the backend answers on http://127.0.0.1:8765/health, then opens the
//! interface that the backend serves. The page gets no Tauri API: there are no commands and no
//! capabilities, so it runs exactly as it does in a browser, behind the backend's own guard.
//! When the window closes, a backend this app started is stopped; one started by hand is left alone.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::fs::{self, File};
use std::io::{Read, Write};
use std::net::{SocketAddr, TcpStream};
use std::path::PathBuf;
use std::process::{Child, Command, Stdio};
use std::sync::Mutex;
use std::time::{Duration, Instant};

use tauri::{Manager, RunEvent, WebviewUrl, WebviewWindow, WebviewWindowBuilder};

const ADDR: &str = "127.0.0.1:8765";
const UI_URL: &str = "http://127.0.0.1:8765/";
const START_TIMEOUT: Duration = Duration::from_secs(120);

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

/// Which backend to start.
enum Launch {
    /// The frozen backend installed with the app (resources\backend\kocherla-backend.exe).
    Bundled(PathBuf),
    /// `.venv\Scripts\python.exe -m backend` in a project folder.
    Project(PathBuf),
}

/// KOCHERLA_HOME (a project folder) wins, so a developer can point an installed app at their
/// checkout. Otherwise the bundled backend if this is an installed build, else the project folder.
fn choose_launch(resource_dir: Option<PathBuf>) -> Launch {
    if std::env::var_os("KOCHERLA_HOME").is_none() {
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

fn show_error(win: &WebviewWindow, text: &str) {
    let msg = serde_json::to_string(text).unwrap_or_else(|_| "\"KOCHERLA could not start.\"".into());
    let _ = win.eval(&format!("window.showError && window.showError({msg})"));
}

fn main() {
    tauri::Builder::default()
        .manage(Backend(Mutex::new(None)))
        .setup(|app| {
            let win = WebviewWindowBuilder::new(app, "main", WebviewUrl::App("index.html".into()))
                .title("KOCHERLA AI")
                .inner_size(1280.0, 820.0)
                .min_inner_size(900.0, 600.0)
                .center()
                .build()?;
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
                    std::thread::sleep(Duration::from_millis(500));
                }
                let _ = win.navigate(UI_URL.parse().expect("valid url"));
            });
            Ok(())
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

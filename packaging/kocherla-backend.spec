# PyInstaller spec for the self-contained backend. Build with scripts/build_installer.ps1
# (or: .venv\Scripts\pyinstaller packaging\kocherla-backend.spec --noconfirm).
#
# Output (via the script): %LOCALAPPDATA%\KocherlaAI\build\pyinstaller\dist\kocherla-backend\
# (one folder: kocherla-backend.exe + _internal).
# Bundled: Python, the backend, its Python libraries and the built interface (apps/desktop/dist).
# Not bundled: speech models and voices (downloaded from the Models page into
# %LOCALAPPDATA%\KocherlaAI\data\models), Ollama and its models, and the optional OpenVINO engine.
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_submodules

ROOT = Path(SPECPATH).resolve().parent  # noqa: F821 (SPECPATH is set by PyInstaller)
UI = ROOT / "apps" / "desktop" / "dist"
if not (UI / "index.html").exists():
    raise SystemExit("Build the interface first: npm run build in apps\\desktop")

datas = [(str(UI), "ui")]
binaries = []
hiddenimports = collect_submodules("backend") + collect_submodules("uvicorn")
for pkg in ("faster_whisper", "ctranslate2", "onnxruntime", "piper", "piper_tts", "sounddevice",
            "_sounddevice_data", "pycaw", "comtypes", "av", "tokenizers"):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h

a = Analysis(  # noqa: F821
    [str(ROOT / "packaging" / "backend_entry.py")],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["tkinter", "pytest", "pip", "setuptools", "IPython", "matplotlib",
              "openvino", "openvino_genai", "openvino_tokenizers", "torch", "transformers"],
    noarchive=False,
)
pyz = PYZ(a.pure)  # noqa: F821
exe = EXE(  # noqa: F821
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="kocherla-backend",
    console=True,  # the desktop window starts it hidden and writes its output to a log file
    upx=False,
    icon=str(ROOT / "apps" / "desktop" / "src-tauri" / "icons" / "icon.ico"),
)
coll = COLLECT(exe, a.binaries, a.datas, name="kocherla-backend", upx=False)  # noqa: F821

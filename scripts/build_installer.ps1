# Build the self-contained Windows installer: KOCHERLA AI_<version>_x64-setup.exe
#
#   powershell -ExecutionPolicy Bypass -File scripts\build_installer.ps1
#
# Steps: build the interface, freeze the Python backend with PyInstaller, check the frozen build
# imports every speech/device library, then let Tauri wrap the window and the backend in an NSIS
# installer. Needs: the project .venv (with requirements.txt + requirements-build.txt), Node.js,
# Rust (MSVC). Tauri downloads the free NSIS tool from GitHub the first time.
#
# NOT bundled (see docs/desktop-app.md): Ollama and its models, speech models and voices
# (downloaded from the Models page), and the optional OpenVINO / llama.cpp engines.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path $py)) { throw "No .venv found. Run scripts\start.ps1 -Setup first." }

Write-Host '== 1/4 interface' -ForegroundColor Cyan
Push-Location (Join-Path $root 'apps\desktop')
try { npm run build; if ($LASTEXITCODE) { throw 'npm run build failed' } } finally { Pop-Location }

Write-Host '== 2/4 frozen backend (PyInstaller)' -ForegroundColor Cyan
& $py -m PyInstaller (Join-Path $root 'packaging\kocherla-backend.spec') --noconfirm `
    --workpath (Join-Path $root 'build\pyinstaller\work') --distpath (Join-Path $root 'build\pyinstaller\dist')
if ($LASTEXITCODE) { throw 'PyInstaller failed' }

Write-Host '== 3/4 self-check' -ForegroundColor Cyan
& (Join-Path $root 'build\pyinstaller\dist\kocherla-backend\kocherla-backend.exe') --self-check
if ($LASTEXITCODE) { throw 'The frozen backend is missing something (see FAIL lines above)' }

Write-Host '== 4/4 window + installer (Tauri, NSIS)' -ForegroundColor Cyan
Push-Location (Join-Path $root 'apps\desktop')
try {
    npm run tauri build -- --config src-tauri/tauri.installer.conf.json
    if ($LASTEXITCODE) { throw 'tauri build failed' }
} finally { Pop-Location }

$setup = Get-ChildItem (Join-Path $root 'apps\desktop\src-tauri\target\release\bundle\nsis\*-setup.exe') |
    Sort-Object LastWriteTime | Select-Object -Last 1
$hash = (Get-FileHash $setup.FullName -Algorithm SHA256).Hash.ToLower()
Write-Host ("Installer: {0} ({1:N0} MB)`nSHA-256: {2}" -f $setup.FullName, ($setup.Length / 1MB), $hash) -ForegroundColor Green

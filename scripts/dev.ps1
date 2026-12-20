<#
.SYNOPSIS
  Development mode: backend with auto-reload on :8765 + Vite dev server with HMR on :5173.
#>
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
if (-not (Test-Path '.venv\Scripts\python.exe')) { & "$PSScriptRoot\start.ps1" -Setup -NoBrowser; exit }

$backend = Start-Process -PassThru -NoNewWindow '.\.venv\Scripts\python.exe' `
    '-m uvicorn backend.main:app --host 127.0.0.1 --port 8765 --reload --reload-dir backend'
try {
    Push-Location apps\desktop
    if (-not (Test-Path node_modules)) { npm install }
    Write-Host 'UI (dev) -> http://127.0.0.1:5173'
    npm run dev
} finally {
    Pop-Location
    Stop-Process -Id $backend.Id -ErrorAction SilentlyContinue
}

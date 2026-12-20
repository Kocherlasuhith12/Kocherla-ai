<#
.SYNOPSIS
  Start KOCHERLA AI: core service on http://127.0.0.1:8765 serving the built UI.
.PARAMETER Setup
  Create the Python venv, install dependencies and build the UI (needs internet once).
.PARAMETER NoBrowser
  Do not open the browser.
#>
param([switch]$Setup, [switch]$NoBrowser)
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

if ($Setup -or -not (Test-Path '.venv\Scripts\python.exe')) {
    Write-Host 'Creating Python environment...'
    python -m venv .venv
    .\.venv\Scripts\python.exe -m pip install --upgrade pip
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
}
if ($Setup -or -not (Test-Path 'apps\desktop\dist\index.html')) {
    Write-Host 'Building the desktop UI...'
    Push-Location apps\desktop
    npm ci
    npm run build
    Pop-Location
}

try {
    $v = Invoke-RestMethod 'http://127.0.0.1:11434/api/version' -TimeoutSec 2
    Write-Host "Ollama $($v.version) is running."
} catch {
    Write-Warning 'Ollama is not running. Start the Ollama app, or configure another local engine.'
}

if (-not $NoBrowser) {
    Start-Job { Start-Sleep 3; Start-Process 'http://127.0.0.1:8765' } | Out-Null
}
Write-Host 'KOCHERLA AI -> http://127.0.0.1:8765   (Ctrl+C to stop)'
.\.venv\Scripts\python.exe -m backend

<#
.SYNOPSIS
  Starts Open WebUI as KOCHERLA AI's local prototyping workbench.

.DESCRIPTION
  - Unmodified Open WebUI (Open WebUI License, branding kept) in its own venv
    under %LOCALAPPDATA%\KocherlaAI\openwebui (outside OneDrive).
  - Bound to 127.0.0.1:3000 only. Offline mode, telemetry and web search off.
  - Models:     Ollama directly + KOCHERLA /v1 (router, multilingual policy, memory)
  - Speech:     KOCHERLA offline Whisper/Piper via /v1/audio/* (Telugu/Hindi voices)
  - RAG:        embeddings from the local Ollama model (no download at start-up)
  - Tools:      KOCHERLA OpenAPI tool server (/tools-api), audited, confirmations in KOCHERLA
  Most of these are Open WebUI "PersistentConfig" values: they apply on the FIRST
  start; afterwards change them in Open WebUI's Admin Settings.

.PARAMETER Install
  Create the venv and install the pinned Open WebUI version (needs internet once, ~2.3 GB).
#>
param([switch]$Install, [int]$Port = 3000)
$ErrorActionPreference = 'Stop'

$Root = Join-Path $env:LOCALAPPDATA 'KocherlaAI\openwebui'
$Venv = Join-Path $Root '.venv'
$Data = Join-Path $Root 'data'
$KData = Join-Path $env:LOCALAPPDATA 'KocherlaAI\data'
$Version = '0.14.3'

if ($Install -or -not (Test-Path "$Venv\Scripts\open-webui.exe")) {
    Write-Host "Installing Open WebUI $Version into $Venv (one-time, needs internet)..."
    New-Item -ItemType Directory -Force $Root | Out-Null
    & python -m venv $Venv
    & "$Venv\Scripts\python.exe" -m pip install --upgrade pip
    & "$Venv\Scripts\python.exe" -m pip install "open-webui==$Version"
}

New-Item -ItemType Directory -Force $Data | Out-Null
$TokenFile = Join-Path $KData 'api_token'
if (-not (Test-Path $TokenFile)) { throw "Start KOCHERLA AI once first (scripts\dev.ps1) so it creates $TokenFile" }
$Token = (Get-Content $TokenFile -Raw).Trim()

$SecretFile = Join-Path $Data '.webui_secret_key'
if (-not (Test-Path $SecretFile)) {
    $bytes = New-Object byte[] 32; [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    [Convert]::ToBase64String($bytes) | Set-Content -NoNewline -Encoding ascii $SecretFile
}

$K = 'http://127.0.0.1:8765'
$envs = @{
    DATA_DIR                        = $Data
    WEBUI_SECRET_KEY                = (Get-Content $SecretFile -Raw).Trim()
    # privacy / offline
    OFFLINE_MODE                    = 'true'
    HF_HUB_OFFLINE                  = '1'
    HF_HUB_DISABLE_TELEMETRY        = '1'
    SCARF_NO_ANALYTICS              = 'true'
    DO_NOT_TRACK                    = 'true'
    ANONYMIZED_TELEMETRY            = 'false'
    ENABLE_WEB_SEARCH               = 'false'
    ENABLE_IMAGE_GENERATION         = 'false'
    ENABLE_COMMUNITY_SHARING        = 'false'
    ENABLE_VERSION_UPDATE_CHECK     = 'false'
    # Open WebUI defaults to '*', which would let any website read its data.
    CORS_ALLOW_ORIGIN               = "http://127.0.0.1:$Port;http://localhost:$Port"
    # models
    ENABLE_OLLAMA_API               = 'true'
    OLLAMA_BASE_URL                 = 'http://127.0.0.1:11434'
    ENABLE_OPENAI_API               = 'true'
    OPENAI_API_BASE_URLS            = "$K/v1"
    OPENAI_API_KEYS                 = $Token
    # RAG on local embeddings
    RAG_EMBEDDING_ENGINE            = 'ollama'
    RAG_EMBEDDING_MODEL             = 'nomic-embed-text'
    RAG_OLLAMA_BASE_URL             = 'http://127.0.0.1:11434'
    # speech through KOCHERLA's offline engines
    AUDIO_STT_ENGINE                = 'openai'
    AUDIO_STT_OPENAI_API_BASE_URL   = "$K/v1"
    AUDIO_STT_OPENAI_API_KEY        = $Token
    AUDIO_STT_MODEL                 = 'whisper-small'
    AUDIO_TTS_ENGINE                = 'openai'
    AUDIO_TTS_OPENAI_API_BASE_URL   = "$K/v1"
    AUDIO_TTS_OPENAI_API_KEY        = $Token
    AUDIO_TTS_MODEL                 = 'piper'
    AUDIO_TTS_VOICE                 = 'auto'
    # KOCHERLA tools (OpenAPI tool server)
    TOOL_SERVER_CONNECTIONS         = (ConvertTo-Json -Compress -Depth 5 @(@{
        url = "$K/tools-api"; path = 'openapi.json'; auth_type = 'bearer'; key = $Token; config = @{ enable = $true } }))
}
# NB: PowerShell variable names are case-insensitive; do not reuse $K as a loop variable.
foreach ($name in $envs.Keys) { Set-Item -Path "env:$name" -Value $envs[$name] }

try { Invoke-RestMethod "$K/health" -TimeoutSec 2 | Out-Null }
catch { Write-Warning "KOCHERLA AI is not running on $K; chat via 'kocherla-auto', speech and tools will be unavailable until it starts." }

Write-Host "Open WebUI -> http://127.0.0.1:$Port  (data: $Data)"
& "$Venv\Scripts\open-webui.exe" serve --host 127.0.0.1 --port $Port

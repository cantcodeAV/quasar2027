# VeriPlace: one-command setup and start for Windows.
# Run:   powershell -ExecutionPolicy Bypass -File .\start.ps1
# Reset: powershell -ExecutionPolicy Bypass -File .\start.ps1 -ResetDemo   (deletes and reseeds the demo database)
param([switch]$ResetDemo)

$ErrorActionPreference = 'Stop'
$Root = $PSScriptRoot
$Api = Join-Path $Root 'apps\api'
$Web = Join-Path $Root 'apps\web'

function Step([string]$Text) { Write-Host "`n== $Text" -ForegroundColor Cyan }
function Check([string]$What) { if ($LASTEXITCODE -ne 0) { throw "$What failed (exit code $LASTEXITCODE). See the messages above." } }
function PortInUse([int]$Port) {
    $client = New-Object System.Net.Sockets.TcpClient
    try { $client.Connect('127.0.0.1', $Port); return $true } catch { return $false } finally { $client.Close() }
}

Step 'Checking tools'
$tools = @{
    docker = 'Docker Desktop: https://www.docker.com/products/docker-desktop/'
    uv     = 'uv: https://docs.astral.sh/uv/getting-started/installation/'
    npm    = 'Node.js 20 or newer: https://nodejs.org/'
}
foreach ($name in $tools.Keys) {
    if (-not (Get-Command $name -ErrorAction SilentlyContinue)) { throw "Missing $($tools[$name])" }
}
# Continue: Windows PowerShell 5.1 treats warnings on stderr as failures under 'Stop'.
$ErrorActionPreference = 'Continue'
docker info *> $null
if ($LASTEXITCODE -ne 0) { throw 'Docker Desktop is installed but not running. Open it, wait until it is ready, then run this again.' }
foreach ($port in 8000, 3000) {
    if (PortInUse $port) { throw "Port $port is already in use. Close the program using it (perhaps an earlier VeriPlace window), then run this again." }
}

$envFile = Join-Path $Root '.env'
if (-not (Test-Path $envFile)) {
    Step 'Creating .env with a random secret'
    $bytes = New-Object byte[] 32
    [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    $secret = [BitConverter]::ToString($bytes).Replace('-', '').ToLower()
    $text = [IO.File]::ReadAllText((Join-Path $Root '.env.example')) -replace '(?m)^JWT_SECRET=.*$', "JWT_SECRET=$secret"
    [IO.File]::WriteAllText($envFile, $text)
}

Push-Location $Root
try {
    if ($ResetDemo) { Step 'Deleting the demo database'; docker compose down -v; Check 'Reset' }
    Step 'Starting PostgreSQL and Redis'
    docker compose up -d --wait; Check 'docker compose'
    Step 'Downloading the code sandbox images'
    docker pull python:3.12-alpine; Check 'Sandbox image download'
    docker pull node:22-alpine; Check 'Sandbox image download'

    Set-Location $Api
    Step 'Installing the API and preparing the demo data'
    uv sync; Check 'uv sync'
    uv run alembic upgrade head; Check 'Database migration'
    uv run python -m app.scripts.seed_demo; Check 'Demo data'

    Set-Location $Web
    Step 'Installing and building the web app (a few minutes the first time)'
    npm ci --no-fund --no-audit; Check 'npm ci'
    npm run build; Check 'Web build'
}
finally { Pop-Location }

Step 'Starting VeriPlace in two new windows'
# No --reload: on Windows it can stop the API from starting the code sandbox.
Start-Process powershell -WorkingDirectory $Api -ArgumentList '-NoExit', '-Command', 'uv run uvicorn app.main:app --port 8000'
Start-Process powershell -WorkingDirectory $Web -ArgumentList '-NoExit', '-Command', 'npm start'
$ready = $false
for ($i = 0; $i -lt 60 -and -not $ready; $i++) { Start-Sleep -Seconds 1; $ready = (PortInUse 8000) -and (PortInUse 3000) }
if (-not $ready) { throw 'VeriPlace did not start within a minute. Read the messages in the two new windows.' }
Start-Process 'http://localhost:3000'
Write-Host "`nVeriPlace is running at http://localhost:3000" -ForegroundColor Green
Write-Host 'To stop: close the two windows, then run: docker compose stop'

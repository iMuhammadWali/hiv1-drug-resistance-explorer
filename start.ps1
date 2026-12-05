# Starts the HIV-1 Drug Resistance Explorer: backend (FastAPI, port 8000) and
# frontend (Vite, port 5173), each in its own window, then opens the browser.
#
#     .\start.ps1             # set up anything missing, start both, open the browser
#     .\start.ps1 -NoBrowser  # same, without opening the browser
#     .\start.ps1 -Stop       # stop both servers
#
# First run sets up what is missing: backend\.venv with requirements.txt,
# frontend\node_modules, and frontend\.env.local. To stop, close the two
# windows or run .\start.ps1 -Stop.

param([switch]$NoBrowser, [switch]$Stop)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$backend = Join-Path $root 'backend'
$frontend = Join-Path $root 'frontend'
$python = Join-Path $backend '.venv\Scripts\python.exe'

function Test-Port([int]$port) {
    [bool](Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue)
}

function Wait-Url([string]$url, [string]$name) {
    for ($i = 0; $i -lt 180; $i++) {
        try {
            Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 2 | Out-Null
            Write-Host "  $name is up: $url" -ForegroundColor Green
            return
        } catch {
            Start-Sleep -Milliseconds 500
        }
    }
    throw "$name did not start within 90 seconds. Check its window for errors."
}

# Frees a port: stops the process listening on it and its child processes. A
# uvicorn --reload worker can outlive its parent and keep the socket, so the
# children of a parent that is already gone are stopped too.
function Stop-Port([int]$port) {
    for ($i = 0; $i -lt 10 -and (Test-Port $port); $i++) {
        foreach ($owner in (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue).OwningProcess | Select-Object -Unique) {
            Get-CimInstance Win32_Process -Filter "ParentProcessId=$owner" |
                ForEach-Object { taskkill /PID $_.ProcessId /T /F 2>$null | Out-Null }
            taskkill /PID $owner /T /F 2>$null | Out-Null
        }
        Start-Sleep -Milliseconds 500
    }
    if (Test-Port $port) { Write-Host "  port $port is still in use" -ForegroundColor Yellow }
    else { Write-Host "  port $port is free" -ForegroundColor Green }
}

if ($Stop) {
    Write-Host 'Stopping the servers...' -ForegroundColor Cyan
    Stop-Port 8000
    Stop-Port 5173
    # Close the two server windows this script opened.
    Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" |
        Where-Object { $_.CommandLine -match 'HIV-1 Explorer: (backend|frontend)' } |
        ForEach-Object { taskkill /PID $_.ProcessId /T /F 2>$null | Out-Null }
    return
}

# ---- one-time setup ---------------------------------------------------------

if (-not (Test-Path $python)) {
    Write-Host 'Creating backend\.venv and installing requirements...' -ForegroundColor Cyan
    python -m venv (Join-Path $backend '.venv')
    & $python -m pip install -r (Join-Path $backend 'requirements.txt')
    if ($LASTEXITCODE -ne 0) { throw 'pip install failed.' }
}

if (-not (Test-Path (Join-Path $frontend 'node_modules'))) {
    Write-Host 'Installing frontend packages (npm ci)...' -ForegroundColor Cyan
    Push-Location $frontend
    try {
        npm ci
        if ($LASTEXITCODE -ne 0) { throw 'npm ci failed. If it was a network error, run .\start.ps1 again.' }
    } finally {
        Pop-Location
    }
}

$envLocal = Join-Path $frontend '.env.local'
if (-not (Test-Path $envLocal)) {
    Copy-Item (Join-Path $frontend '.env.example') $envLocal
    Write-Host 'Created frontend\.env.local (points the UI at http://localhost:8000).' -ForegroundColor Cyan
}

# ---- start ------------------------------------------------------------------

if (Test-Port 8000) {
    Write-Host 'Port 8000 is already in use; assuming the backend is running.' -ForegroundColor Yellow
} else {
    Write-Host 'Starting backend on http://localhost:8000 ...' -ForegroundColor Cyan
    Start-Process powershell -WorkingDirectory $backend -ArgumentList @(
        '-NoExit', '-Command',
        "`$Host.UI.RawUI.WindowTitle = 'HIV-1 Explorer: backend'; & '$python' -m uvicorn app.main:app --reload --port 8000"
    )
}

if (Test-Port 5173) {
    Write-Host 'Port 5173 is already in use; assuming the frontend is running.' -ForegroundColor Yellow
} else {
    Write-Host 'Starting frontend on http://localhost:5173 ...' -ForegroundColor Cyan
    Start-Process powershell -WorkingDirectory $frontend -ArgumentList @(
        '-NoExit', '-Command',
        "`$Host.UI.RawUI.WindowTitle = 'HIV-1 Explorer: frontend'; npm run dev -- --port 5173 --strictPort"
    )
}

# 127.0.0.1, not localhost: uvicorn listens on IPv4 only, and Windows PowerShell
# tries localhost over IPv6 first, losing ~2 s per request before falling back.
Wait-Url 'http://127.0.0.1:8000/health' 'Backend'
Wait-Url 'http://localhost:5173' 'Frontend'

if (-not $NoBrowser) { Start-Process 'http://localhost:5173' }
Write-Host ''
Write-Host 'Running. Open http://localhost:5173 (API on http://localhost:8000).' -ForegroundColor Green
Write-Host 'To stop, close the two server windows.'

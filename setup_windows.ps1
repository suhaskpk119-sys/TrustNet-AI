$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot

Write-Host "`n=== TRUSTNET AI setup ===" -ForegroundColor Cyan
if (!(Test-Path -LiteralPath '.\app.py')) {
    throw "app.py was not found. Extract the ZIP and run this script from the TRUSTNET_AI_3D project folder."
}
if (!(Test-Path -LiteralPath '.\requirements.txt')) {
    throw "requirements.txt was not found in $PSScriptRoot. Please re-extract the complete project ZIP."
}

$pythonExe = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $pythonExe)) {
    Write-Host "Creating virtual environment (.venv)..." -ForegroundColor Cyan
    $created = $false
    if (Get-Command py -ErrorAction SilentlyContinue) {
        $available = (& py -0p 2>$null | Out-String)
        if ($available -match '3\.13') {
            & py -3.13 -m venv .venv
            $created = ($LASTEXITCODE -eq 0)
        } elseif ($available -match '3\.12') {
            & py -3.12 -m venv .venv
            $created = ($LASTEXITCODE -eq 0)
        }
    }
    if (!$created) {
        if (!(Get-Command python -ErrorAction SilentlyContinue)) {
            throw "Python 3.13 or 3.12 is required. Install Python 3.13 and reopen PowerShell."
        }
        & python -m venv .venv
        $created = ($LASTEXITCODE -eq 0)
    }
    if (!$created) { throw "Virtual environment creation failed. Install Python 3.13 and retry." }
}

$pythonVersion = (& $pythonExe -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')").Trim()
if ($pythonVersion -notin @('3.12', '3.13')) {
    throw "The existing .venv uses Python $pythonVersion. Delete the .venv folder, install Python 3.13, then rerun setup_windows.ps1."
}

Write-Host "Using Python $pythonVersion" -ForegroundColor Green
Write-Host "Installing project and PaySim ML dependencies..." -ForegroundColor Cyan
& $pythonExe -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw "pip upgrade failed." }
& $pythonExe -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed. Python 3.13 is recommended on Windows." }

if (!(Test-Path -LiteralPath '.\.env')) {
    $key = & $pythonExe -c "import secrets; print(secrets.token_hex(32))"
    if ($LASTEXITCODE -ne 0) { throw "Secret generation failed." }
    (Get-Content -LiteralPath '.\.env.example' -Raw).Replace('replace-with-a-long-random-secret', $key) | Set-Content -LiteralPath '.\.env' -Encoding ASCII
    Write-Host "Created .env from .env.example." -ForegroundColor Green
}

Write-Host "Preparing synthetic demo records..." -ForegroundColor Cyan
& $pythonExe .\seed_demo_data.py
if ($LASTEXITCODE -ne 0) { throw "Demo data setup failed." }

Set-Content -LiteralPath '.\.venv\trustnet-ready' -Value 'ready'
Write-Host "`nSetup complete. Starting TRUSTNET AI at http://127.0.0.1:5000 ..." -ForegroundColor Green
Write-Host "Keep this PowerShell window open. Press Ctrl+C to stop the server.`n" -ForegroundColor DarkGray
& $pythonExe .\app.py

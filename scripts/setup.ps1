# One-time local setup for running checks outside Docker.
# Usage (from the repo root): powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

Push-Location (Join-Path $root "services\api")
try {
    if (-not (Test-Path ".venv")) { py -3.12 -m venv .venv }
    .\.venv\Scripts\python -m pip install --upgrade pip
    .\.venv\Scripts\python -m pip install -r requirements-dev.lock
} finally { Pop-Location }

Push-Location (Join-Path $root "apps\web")
try { npm ci } finally { Pop-Location }

Push-Location (Join-Path $root "apps\extension")
try { npm ci } finally { Pop-Location }

Write-Host "Setup complete."

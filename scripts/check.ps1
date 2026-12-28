# Runs every M0 check: API lint, format, types, tests, OpenAPI drift; web lint, types, tests, build.
# Needs Postgres running: docker compose up -d db
# Usage (from the repo root): powershell -ExecutionPolicy Bypass -File scripts\check.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$failed = @()

function Invoke-Step([string]$name, [scriptblock]$block) {
    Write-Host ""
    Write-Host "==> $name" -ForegroundColor Cyan
    & $block
    if ($LASTEXITCODE -ne 0) {
        Write-Host "FAILED: $name" -ForegroundColor Red
        $script:failed += $name
    }
}

Push-Location (Join-Path $root "services\api")
try {
    $py = ".\.venv\Scripts\python"
    Invoke-Step "api: ruff lint" { & $py -m ruff check . }
    Invoke-Step "api: ruff format" { & $py -m ruff format --check . }
    Invoke-Step "api: mypy" { & $py -m mypy }
    Invoke-Step "api: pytest" { & $py -m pytest }
    Invoke-Step "api: export openapi" { & $py -m scripts.export_openapi }
} finally { Pop-Location }

Push-Location (Join-Path $root "apps\web")
try {
    Invoke-Step "web: generate api types" { npm run gen:api }
    Invoke-Step "web: eslint" { npm run lint }
    Invoke-Step "web: typecheck" { npm run typecheck }
    Invoke-Step "web: vitest" { npm test }
    Invoke-Step "web: build" { npm run build }
} finally { Pop-Location }

Push-Location (Join-Path $root "apps\extension")
try {
    Invoke-Step "extension: eslint" { npm run lint }
    Invoke-Step "extension: typecheck" { npm run typecheck }
    Invoke-Step "extension: vitest" { npm test }
    Invoke-Step "extension: package" { npm run zip }
    Invoke-Step "extension: check package" { py -3.12 ..\..\scripts\check_extension.py }
} finally { Pop-Location }

Push-Location $root
try {
    Invoke-Step "contract: generated files match committed ones" {
        git diff --exit-code -- services/api/openapi.json apps/web/src/lib/api/schema.ts
    }
} finally { Pop-Location }

Write-Host ""
if ($failed.Count -gt 0) {
    Write-Host "Checks failed: $($failed -join ', ')" -ForegroundColor Red
    exit 1
}
Write-Host "All checks passed." -ForegroundColor Green

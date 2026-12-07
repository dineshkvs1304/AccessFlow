
$ErrorActionPreference = "Stop"

Set-Location (Split-Path $PSScriptRoot -Parent)

$python = Join-Path $PWD ".venv\Scripts\python.exe"

if (-not (Test-Path $python)) {
    throw "Python virtual environment not found."
}

function Invoke-Check {
    param(
        [string]$Name,
        [scriptblock]$Command
    )

    Write-Host "`n=== $Name ===" -ForegroundColor Cyan

    & $Command

    if ($LASTEXITCODE -ne 0) {
        throw "$Name failed with exit code $LASTEXITCODE"
    }
}

Remove-Item Env:RUN_LIVE_WORKFLOW_TESTS -ErrorAction SilentlyContinue
Remove-Item Env:RUN_LIVE_MCP_TESTS -ErrorAction SilentlyContinue
Remove-Item Env:RUN_LIVE_PROVISIONING_TESTS -ErrorAction SilentlyContinue

Invoke-Check "Dependency verification" {
    & $python -m pip check
}

Invoke-Check "Python formatting" {
    & $python -m ruff format --check .
}

Invoke-Check "Python linting" {
    & $python -m ruff check .
}

Invoke-Check "Backend type checking" {
    & $python -m mypy app mcp_server
}

Invoke-Check "Evaluation type checking" {
    & $python -m mypy scripts/evaluate_agent.py tests/regression/test_agent_golden.py
}

Invoke-Check "Offline test suite" {
    & $python -m pytest
}

Invoke-Check "Golden agent evaluation" {
    & $python -m scripts.evaluate_agent --output reports/final-verification
}

Invoke-Check "Database migration verification" {
    & $python -m alembic check
}

Push-Location frontend

try {
    Invoke-Check "Frontend linting" {
        npm run lint
    }

    Invoke-Check "Frontend production build" {
        npm run build
    }
}
finally {
    Pop-Location
}

Write-Host "`nAll project quality checks passed." -ForegroundColor Green

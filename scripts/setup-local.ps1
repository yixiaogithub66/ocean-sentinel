param([switch]$SkipFrontend)
$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Push-Location $ProjectRoot
try {
    Push-Location (Join-Path $ProjectRoot 'backend')
    try { uv sync --frozen --quiet; if ($LASTEXITCODE) { throw 'Python dependency installation failed' } }
    finally { Pop-Location }
    $PythonExe = Join-Path $ProjectRoot 'backend/.venv/Scripts/python.exe'
    & $PythonExe scripts/local_database.py
    if ($LASTEXITCODE) { throw 'Database setup failed' }
    Push-Location (Join-Path $ProjectRoot 'backend')
    try { & $PythonExe -m alembic upgrade head; if ($LASTEXITCODE) { throw 'Database migration failed' } }
    finally { Pop-Location }
    & $PythonExe scripts/local_database.py --grant-views
    & $PythonExe scripts/bootstrap_user.py
    if ($LASTEXITCODE) { throw 'Administrator setup failed' }
    if (-not $SkipFrontend) {
        Push-Location (Join-Path $ProjectRoot 'frontend')
        try { npm.cmd ci; if ($LASTEXITCODE) { throw 'Frontend dependency installation failed' } }
        finally { Pop-Location }
    }
    Write-Host 'Setup complete. Set DEEPSEEK_API_KEY in .env and run scripts/start-local.ps1.'
} finally { Pop-Location }

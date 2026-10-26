$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$LocalDir = Join-Path $ProjectRoot '.local'
$PythonExe = Join-Path $ProjectRoot 'backend/.venv/Scripts/python.exe'
Push-Location $ProjectRoot
try {
    & $PythonExe scripts/local_database.py --grant-views
    if ($LASTEXITCODE) { throw 'Database startup failed' }
    $apiBusy = Get-NetTCPConnection -State Listen -LocalPort 8000 -ErrorAction SilentlyContinue
    if ($apiBusy) {
        $Health = Invoke-RestMethod 'http://127.0.0.1:8000/api/v1/health' -TimeoutSec 5
        if ($Health.service -ne 'ocean-sentinel') { throw 'Port 8000 belongs to a different service.' }
    } else {
        $ApiProcess = Start-Process -FilePath $PythonExe -ArgumentList @('-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8000') -WorkingDirectory (Join-Path $ProjectRoot 'backend') -RedirectStandardOutput (Join-Path $LocalDir 'api.stdout.log') -RedirectStandardError (Join-Path $LocalDir 'api.stderr.log') -WindowStyle Hidden -PassThru
        $ApiExecutable = (Get-CimInstance Win32_Process -Filter "ProcessId=$($ApiProcess.Id)").ExecutablePath
        @{ pid=$ApiProcess.Id; start_ticks=$ApiProcess.StartTime.ToUniversalTime().Ticks; executable=$ApiExecutable } | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $LocalDir 'api.process.json')
    }
    $webBusy = Get-NetTCPConnection -State Listen -LocalPort 5173 -ErrorAction SilentlyContinue
    if ($webBusy) {
        $WebResponse = Invoke-WebRequest 'http://127.0.0.1:5173/' -TimeoutSec 5
        if ($WebResponse.Content -notmatch '海温智测') { throw 'Port 5173 belongs to a different service.' }
    } else {
        $NodeExe = (Get-Command node).Source
        $ViteScript = '"' + (Join-Path $ProjectRoot 'frontend/node_modules/vite/bin/vite.js') + '"'
        $WebProcess = Start-Process -FilePath $NodeExe -ArgumentList @($ViteScript,'--host','127.0.0.1','--port','5173','--strictPort') -WorkingDirectory (Join-Path $ProjectRoot 'frontend') -RedirectStandardOutput (Join-Path $LocalDir 'web.stdout.log') -RedirectStandardError (Join-Path $LocalDir 'web.stderr.log') -WindowStyle Hidden -PassThru
        $WebExecutable = (Get-CimInstance Win32_Process -Filter "ProcessId=$($WebProcess.Id)").ExecutablePath
        @{ pid=$WebProcess.Id; start_ticks=$WebProcess.StartTime.ToUniversalTime().Ticks; executable=$WebExecutable } | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $LocalDir 'web.process.json')
    }
    $Ready = $false
    for ($Attempt = 0; $Attempt -lt 30; $Attempt++) {
        try {
            $Health = Invoke-RestMethod 'http://127.0.0.1:8000/api/v1/health' -TimeoutSec 2
            $WebResponse = Invoke-WebRequest 'http://127.0.0.1:5173/' -TimeoutSec 2
            if ($Health.service -eq 'ocean-sentinel' -and $Health.database -eq 'connected' -and $WebResponse.Content -match '海温智测') { $Ready = $true; break }
        } catch { }
        Start-Sleep -Milliseconds 500
    }
    if (-not $Ready) { throw 'Services did not become ready. Inspect .local/api.stderr.log and web.stderr.log.' }
    Write-Host '海温智测 http://127.0.0.1:5173 | API http://127.0.0.1:8000/docs'
    Write-Host 'Username: admin. Password is BOOTSTRAP_ADMIN_PASSWORD in .env.'
} finally { Pop-Location }

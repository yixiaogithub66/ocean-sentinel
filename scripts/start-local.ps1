$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$LocalDir = Join-Path $ProjectRoot '.local'
$PythonExe = Join-Path $ProjectRoot 'backend/.venv/Scripts/python.exe'
$ApiProcess = $null
$WebProcess = $null
$ViteConfig = Join-Path $ProjectRoot 'frontend/vite.config.ts'
if (-not (Test-Path -LiteralPath $ViteConfig)) { throw 'Frontend configuration is missing; restore the checkout before starting.' }

$ApiWorkers = '2'

function Test-WebGateway {
    $ProbeOutput = & $PythonExe (Join-Path $ProjectRoot 'scripts/check_web_gateway.py') --timeout 2
    if ($LASTEXITCODE -ne 0) { return $false }
    try { return ($ProbeOutput | ConvertFrom-Json).healthy -eq $true }
    catch { return $false }
}

Push-Location $ProjectRoot
try {
    & $PythonExe scripts/local_database.py --grant-views
    if ($LASTEXITCODE) { throw 'Database startup failed' }
    $apiBusy = Get-NetTCPConnection -State Listen -LocalPort 8000 -ErrorAction SilentlyContinue
    if ($apiBusy) {
        $Health = Invoke-RestMethod 'http://127.0.0.1:8000/api/v1/health' -TimeoutSec 5
        if ($Health.service -ne 'ocean-sentinel') { throw 'Port 8000 belongs to a different service.' }
        if (-not [bool]$Health.worker_jobs) { throw 'Port 8000 is running a legacy API process. Run scripts/stop-local.ps1 before restarting.' }
    } else {
        $ApiProcess = Start-Process -FilePath $PythonExe -ArgumentList @('-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8000','--workers',$ApiWorkers) -WorkingDirectory (Join-Path $ProjectRoot 'backend') -RedirectStandardOutput (Join-Path $LocalDir 'api.stdout.log') -RedirectStandardError (Join-Path $LocalDir 'api.stderr.log') -WindowStyle Hidden -PassThru
        $ApiExecutable = (Get-CimInstance Win32_Process -Filter "ProcessId=$($ApiProcess.Id)").ExecutablePath
        @{ pid=$ApiProcess.Id; start_ticks=$ApiProcess.StartTime.ToUniversalTime().Ticks; executable=$ApiExecutable } | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $LocalDir 'api.process.json')
    }
    $WorkerRecordFile = Join-Path $LocalDir 'worker.process.json'
    $WorkerRecord = $null
    if (Test-Path -LiteralPath $WorkerRecordFile) {
        $Saved = Get-Content -LiteralPath $WorkerRecordFile -Raw | ConvertFrom-Json
        $SavedProcess = Get-Process -Id ([int]$Saved.pid) -ErrorAction SilentlyContinue
        $SavedCim = Get-CimInstance Win32_Process -Filter "ProcessId=$([int]$Saved.pid)" -ErrorAction SilentlyContinue
        if ($SavedProcess -and $SavedCim -and $SavedProcess.StartTime.ToUniversalTime().Ticks -eq [long]$Saved.start_ticks -and $SavedCim.ExecutablePath -eq $Saved.executable) {
            $WorkerRecord = $Saved
        }
    }
    if ($null -eq $WorkerRecord) {
        $WorkerProcess = Start-Process -FilePath $PythonExe -ArgumentList @('-m','app.worker') -WorkingDirectory (Join-Path $ProjectRoot 'backend') -RedirectStandardOutput (Join-Path $LocalDir 'worker.stdout.log') -RedirectStandardError (Join-Path $LocalDir 'worker.stderr.log') -WindowStyle Hidden -PassThru
        $WorkerExecutable = (Get-CimInstance Win32_Process -Filter "ProcessId=$($WorkerProcess.Id)").ExecutablePath
        @{ pid=$WorkerProcess.Id; start_ticks=$WorkerProcess.StartTime.ToUniversalTime().Ticks; executable=$WorkerExecutable } | ConvertTo-Json | Set-Content -LiteralPath $WorkerRecordFile
    }
    $webBusy = Get-NetTCPConnection -State Listen -LocalPort 5173 -ErrorAction SilentlyContinue
    if ($webBusy) {
        $WebResponse = Invoke-WebRequest 'http://127.0.0.1:5173/' -TimeoutSec 5
        if ($WebResponse.Content -notmatch '海温智测') { throw 'Port 5173 belongs to a different service.' }
        if (-not (Test-WebGateway)) {
            # A running Vite can serve the app without its API proxy after a
            # checkout temporarily removes the auto-discovered config file.
            $RecordFile = Join-Path $LocalDir 'web.process.json'
            if (-not (Test-Path -LiteralPath $RecordFile)) { throw 'Web API proxy is unavailable; this script does not own the listener and will not stop it.' }
            $Record = Get-Content -LiteralPath $RecordFile -Raw | ConvertFrom-Json
            $ListenerPid = ($webBusy | Select-Object -First 1).OwningProcess
            $Listener = Get-CimInstance Win32_Process -Filter "ProcessId=$ListenerPid"
            $RuntimeProcess = Get-Process -Id $ListenerPid -ErrorAction Stop
            if ($ListenerPid -ne [int]$Record.pid -or $Listener.ExecutablePath -ne $Record.executable -or $RuntimeProcess.StartTime.ToUniversalTime().Ticks -ne [long]$Record.start_ticks) { throw 'Web API proxy is unavailable, but the listener identity changed; refusing to stop it.' }
            Stop-Process -Id $ListenerPid
            $RuntimeProcess.WaitForExit(5000) | Out-Null
            $webBusy = $null
            Write-Host 'Restarting the project frontend to restore its API proxy.'
        }
    }
    if (-not $webBusy) {
        $NodeExe = (Get-Command node).Source
        $ViteScript = '"' + (Join-Path $ProjectRoot 'frontend/node_modules/vite/bin/vite.js') + '"'
        $ConfigArgument = '"' + $ViteConfig + '"'
        $WebProcess = Start-Process -FilePath $NodeExe -ArgumentList @($ViteScript,'--config',$ConfigArgument,'--host','127.0.0.1','--port','5173','--strictPort') -WorkingDirectory (Join-Path $ProjectRoot 'frontend') -RedirectStandardOutput (Join-Path $LocalDir 'web.stdout.log') -RedirectStandardError (Join-Path $LocalDir 'web.stderr.log') -WindowStyle Hidden -PassThru
        $WebExecutable = (Get-CimInstance Win32_Process -Filter "ProcessId=$($WebProcess.Id)").ExecutablePath
        @{ pid=$WebProcess.Id; start_ticks=$WebProcess.StartTime.ToUniversalTime().Ticks; executable=$WebExecutable } | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $LocalDir 'web.process.json')
    }
    $Ready = $false
    for ($Attempt = 0; $Attempt -lt 30; $Attempt++) {
        try {
            $Health = Invoke-RestMethod 'http://127.0.0.1:8000/api/v1/health' -TimeoutSec 2
            $WebResponse = Invoke-WebRequest 'http://127.0.0.1:5173/' -TimeoutSec 2
            if ($Health.service -eq 'ocean-sentinel' -and $Health.database -eq 'connected' -and [bool]$Health.worker_jobs -and $WebResponse.Content -match '海温智测' -and (Test-WebGateway)) { $Ready = $true; break }
        } catch { }
        Start-Sleep -Milliseconds 500
    }
    if (-not $Ready) { throw 'Browser API gateway or login route is unavailable. Inspect .local/api.stderr.log and web.stderr.log.' }
    $WorkerRecord = Get-Content -LiteralPath (Join-Path $LocalDir 'worker.process.json') -Raw | ConvertFrom-Json
    if (-not (Get-Process -Id ([int]$WorkerRecord.pid) -ErrorAction SilentlyContinue)) {
        throw 'Worker process exited. Inspect .local/worker.stderr.log.'
    }
    # Windows venv python.exe can launch a child interpreter. Track the listener,
    # after proving it is the process we launched or its direct child.
    foreach ($Service in @(@{name='api';port=8000;launched=$ApiProcess},@{name='web';port=5173;launched=$WebProcess})) {
        if ($null -eq $Service.launched) { continue }
        $ListenerPid = (Get-NetTCPConnection -State Listen -LocalPort $Service.port | Select-Object -First 1).OwningProcess
        $Listener = Get-CimInstance Win32_Process -Filter "ProcessId=$ListenerPid"
        if ($ListenerPid -ne $Service.launched.Id -and $Listener.ParentProcessId -ne $Service.launched.Id) { throw 'Listener does not belong to the launched application.' }
        $ActualProcess = Get-Process -Id $ListenerPid
        $Launcher = Get-Process -Id $Service.launched.Id -ErrorAction Stop
        $LauncherCim = Get-CimInstance Win32_Process -Filter "ProcessId=$($Service.launched.Id)"
        @{
            pid=$ListenerPid
            start_ticks=$ActualProcess.StartTime.ToUniversalTime().Ticks
            executable=$Listener.ExecutablePath
            launcher_pid=$Service.launched.Id
            launcher_start_ticks=$Launcher.StartTime.ToUniversalTime().Ticks
            launcher_executable=$LauncherCim.ExecutablePath
        } | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $LocalDir "$($Service.name).process.json")
    }
    Write-Host '海温智测 http://127.0.0.1:5173 | API http://127.0.0.1:8000/docs'
    Write-Host 'Username: admin. Password is BOOTSTRAP_ADMIN_PASSWORD in .env.'
    Write-Host "Persistent worker jobs enabled; API workers: $ApiWorkers."
} finally { Pop-Location }

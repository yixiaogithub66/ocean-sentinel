param([switch]$IncludeDatabase)
$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
foreach ($ServiceName in @('api','web')) {
    $PidFile = Join-Path $ProjectRoot ".local/$ServiceName.process.json"
    if (Test-Path -LiteralPath $PidFile) {
        $Record = Get-Content -LiteralPath $PidFile -Raw | ConvertFrom-Json
        $ServicePid = [int]$Record.pid
        $ServiceProcess = Get-CimInstance Win32_Process -Filter "ProcessId=$ServicePid" -ErrorAction SilentlyContinue
        $RuntimeProcess = Get-Process -Id $ServicePid -ErrorAction SilentlyContinue
        # Match executable AND exact creation time, so PID reuse cannot stop another app.
        if ($ServiceProcess -and $RuntimeProcess -and $ServiceProcess.ExecutablePath -eq $Record.executable -and $RuntimeProcess.StartTime.ToUniversalTime().Ticks -eq [long]$Record.start_ticks) {
            Stop-Process -Id $ServicePid -ErrorAction SilentlyContinue
        }
        Remove-Item -LiteralPath $PidFile
    }
}
if ($IncludeDatabase) {
    & (Join-Path $ProjectRoot 'backend/.venv/Scripts/python.exe') (Join-Path $ProjectRoot 'scripts/local_database.py') --stop
}

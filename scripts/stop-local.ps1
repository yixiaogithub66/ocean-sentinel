param([switch]$IncludeDatabase)
$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot

function Get-DescendantPids([int[]]$Roots) {
    $known = [System.Collections.Generic.HashSet[int]]::new()
    $frontier = @()
    foreach ($root in $Roots) {
        if ($known.Add([int]$root)) { $frontier += [int]$root }
    }
    $descendants = @()
    while ($frontier.Count -gt 0) {
        $next = @()
        $children = Get-CimInstance Win32_Process | Where-Object { $frontier -contains [int]$_.ParentProcessId }
        foreach ($child in $children) {
            $childPid = [int]$child.ProcessId
            if ($known.Add($childPid)) {
                $descendants += $childPid
                $next += $childPid
            }
        }
        $frontier = $next
    }
    return $descendants
}

foreach ($ServiceName in @('api','web','worker')) {
    $PidFile = Join-Path $ProjectRoot ".local/$ServiceName.process.json"
    if (Test-Path -LiteralPath $PidFile) {
        $Record = Get-Content -LiteralPath $PidFile -Raw | ConvertFrom-Json
        $ServicePid = [int]$Record.pid
        $ServiceProcess = Get-CimInstance Win32_Process -Filter "ProcessId=$ServicePid" -ErrorAction SilentlyContinue
        $RuntimeProcess = Get-Process -Id $ServicePid -ErrorAction SilentlyContinue
        $Roots = @()
        # Match executable AND exact creation time, so PID reuse cannot stop another app.
        if ($ServiceProcess -and $RuntimeProcess -and $ServiceProcess.ExecutablePath -eq $Record.executable -and $RuntimeProcess.StartTime.ToUniversalTime().Ticks -eq [long]$Record.start_ticks) {
            $Roots += $ServicePid
        } elseif (-not $ServiceProcess -and -not $RuntimeProcess) {
            # Keep the recorded PID as a discovery root for orphaned child workers.
            $Roots += $ServicePid
        }
        if ($Record.PSObject.Properties.Name -contains 'launcher_pid') {
            $LauncherPid = [int]$Record.launcher_pid
            $LauncherProcess = Get-CimInstance Win32_Process -Filter "ProcessId=$LauncherPid" -ErrorAction SilentlyContinue
            $LauncherRuntime = Get-Process -Id $LauncherPid -ErrorAction SilentlyContinue
            if ($LauncherProcess -and $LauncherRuntime -and $LauncherProcess.ExecutablePath -eq $Record.launcher_executable -and $LauncherRuntime.StartTime.ToUniversalTime().Ticks -eq [long]$Record.launcher_start_ticks) {
                $Roots += $LauncherPid
            } elseif (-not $LauncherProcess -and -not $LauncherRuntime) {
                $Roots += $LauncherPid
            }
        }
        if ($Roots.Count -eq 0 -and $RuntimeProcess) {
            Write-Warning "Skipping $ServiceName process $ServicePid because its identity does not match the saved record."
            continue
        }
        $Descendants = Get-DescendantPids -Roots $Roots
        @($Descendants) + @($Roots) | Select-Object -Unique | ForEach-Object {
            Stop-Process -Id $_ -ErrorAction SilentlyContinue
        }
        Remove-Item -LiteralPath $PidFile
    }
}
if ($IncludeDatabase) {
    & (Join-Path $ProjectRoot 'backend/.venv/Scripts/python.exe') (Join-Path $ProjectRoot 'scripts/local_database.py') --stop
}

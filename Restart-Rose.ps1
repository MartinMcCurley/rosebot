# Restart only this checkout's verified Rosebot server, then reopen the app.
$ErrorActionPreference = 'Stop'
$rosePort = if ($env:ROSE_PORT) { [int]$env:ROSE_PORT } else { 8766 }
$roseUrl = "http://127.0.0.1:$rosePort"
$roseServerPath = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot 'RoseAI/ui/server.py')).Path
$roseListeners = @(Get-NetTCPConnection -LocalPort $rosePort -State Listen -ErrorAction SilentlyContinue)
if ($roseListeners.Count) {
    $roseIdentity = Invoke-RestMethod "$roseUrl/api/app" -TimeoutSec 5
    if ($roseIdentity.app -ne 'rosebot') { throw 'This port belongs to another app; nothing stopped.' }
    $roseStatus = Invoke-RestMethod "$roseUrl/api/status" -TimeoutSec 5
    if ($roseStatus.busy) { throw 'Rosebot is scanning. Wait for it to finish, then retry.' }
    $roseOwners = @($roseListeners.OwningProcess | Select-Object -Unique)
    if ($roseOwners.Count -ne 1) { throw 'Ambiguous server owner; nothing stopped.' }
    $roseProcess = Get-CimInstance Win32_Process -Filter "ProcessId = $($roseOwners[0])"
    $roseScriptPattern = '["\s]' + [regex]::Escape($roseServerPath) + '"?\s*$'
    if ($roseProcess.Name -notmatch '^pythonw?\.exe$' -or
        $roseProcess.CommandLine -notmatch $roseScriptPattern) {
        throw 'The listener is not this checkout''s Python server; nothing stopped.'
    }
    Stop-Process -Id $roseOwners[0]
    Wait-Process -Id $roseOwners[0] -Timeout 10 -ErrorAction SilentlyContinue
}
& (Join-Path $PSScriptRoot 'Start-Rose.ps1')

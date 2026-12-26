$ErrorActionPreference = 'Stop'
try {
    $rosePython = Get-Command pythonw.exe -ErrorAction SilentlyContinue
    if (-not $rosePython) { $rosePython = Get-Command python.exe -ErrorAction Stop }
    if (-not $env:ROSE_MANAGER_NAME) { $env:ROSE_MANAGER_NAME = 'No Marty No Party McCurley' }
    Start-Process -FilePath $rosePython.Source -ArgumentList ('"' + (Join-Path $PSScriptRoot 'RoseAI\ui\desktop.py') + '"') -WorkingDirectory $PSScriptRoot -WindowStyle Hidden
} catch {
    $roseShell = New-Object -ComObject WScript.Shell
    [void]$roseShell.Popup($_.Exception.Message, 0, 'Rosebot could not open', 0x10)
    throw
}

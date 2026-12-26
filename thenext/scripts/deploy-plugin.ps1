<#
.SYNOPSIS
  Deploy the M7 BepInEx plugin into a Football Manager 2026 install.

.DESCRIPTION
  Copies TheNext.Plugin.dll + TheNext.Engine.dll from the build output into
  <GameRoot>\BepInEx\plugins\TheNext\. Auto-discovers the FM26 folder from Steam's
  libraryfolders.vdf; pass -GameRoot to override. Requires that
  BepInExPack_FootballManager26 is already installed AND launched once (so BepInEx\core
  exists). Run `dotnet build TheNext.Engine.sln -c Release` first.

.EXAMPLE
  ./scripts/deploy-plugin.ps1
  ./scripts/deploy-plugin.ps1 -GameRoot "D:\SteamLibrary\steamapps\common\Football Manager 2026"
#>
param(
    [string]$GameRoot = $null,
    [string]$Configuration = "Release"
)
$ErrorActionPreference = "Stop"

function Find-FM26Root {
    $candidates = @()
    $libVdf = "C:\Program Files (x86)\Steam\steamapps\libraryfolders.vdf"
    if (Test-Path $libVdf) {
        Select-String -Path $libVdf -Pattern '"path"\s+"(.+?)"' | ForEach-Object {
            $candidates += ($_.Matches.Groups[1].Value -replace '\\\\', '\')
        }
    }
    $candidates += "C:\Program Files (x86)\Steam"
    foreach ($base in $candidates) {
        $p = Join-Path $base "steamapps\common\Football Manager 2026"
        if (Test-Path $p) { return $p }
    }
    return $null
}

if (-not $GameRoot) { $GameRoot = Find-FM26Root }
if (-not $GameRoot -or -not (Test-Path $GameRoot)) {
    throw "FM26 game root not found. Pass -GameRoot 'D:\...\Football Manager 2026'."
}
if (-not (Test-Path (Join-Path $GameRoot "BepInEx\core"))) {
    throw "BepInEx not installed in '$GameRoot'. Install BepInExPack_FootballManager26 and launch the game once first."
}

$pluginsDir = Join-Path $GameRoot "BepInEx\plugins\TheNext"
New-Item -ItemType Directory -Force -Path $pluginsDir | Out-Null

$buildDir = Join-Path $PSScriptRoot "..\engine-csharp\TheNext.Plugin\bin\$Configuration\net6.0"
foreach ($dll in @("TheNext.Plugin.dll", "TheNext.Engine.dll")) {
    $src = Join-Path $buildDir $dll
    if (-not (Test-Path $src)) {
        throw "Build output missing: $src. Run 'dotnet build engine-csharp\TheNext.Engine.sln -c $Configuration' first."
    }
    Copy-Item $src -Destination $pluginsDir -Force
    Write-Host "Copied $dll -> $pluginsDir"
}

Write-Host ""
Write-Host "Done. Launch FM26 and check <GameRoot>\BepInEx\LogOutput.log for:"
Write-Host "  [Info :   The Next] The Next v0.1.0 loaded."
Write-Host "  [Info :   The Next] Engine OK: Smoke Test CB -> Next Paolo Maldini (...)."

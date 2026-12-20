# Links the repo's Lua app into Assetto Corsa so edits in the repo are live in-game.
# Run from an elevated PowerShell (Program Files needs admin rights to write).
#   powershell -ExecutionPolicy Bypass -File scripts\install_lua_app.ps1
param(
  [string]$AcRoot = "C:\Program Files (x86)\Steam\steamapps\common\assettocorsa",
  [switch]$Copy   # copy files instead of creating a junction
)
$ErrorActionPreference = "Stop"
$src = Join-Path $PSScriptRoot "..\lua\ai_director" | Resolve-Path
$appsLua = Join-Path $AcRoot "apps\lua"
$dst = Join-Path $appsLua "ai_director"

if (-not (Test-Path $AcRoot)) { throw "AC root not found: $AcRoot" }
New-Item -ItemType Directory -Force -Path $appsLua | Out-Null

if (Test-Path $dst) {
  $item = Get-Item $dst -Force
  if ($item.LinkType -eq "Junction") { $item.Delete() }
  else { throw "$dst already exists and is not a junction. Remove or rename it first." }
}

if ($Copy) {
  Copy-Item -Recurse $src $dst
  Write-Host "Copied $src -> $dst"
} else {
  New-Item -ItemType Junction -Path $dst -Target $src | Out-Null
  Write-Host "Junction $dst -> $src"
}

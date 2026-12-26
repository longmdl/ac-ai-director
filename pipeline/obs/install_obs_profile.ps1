# Copies the AI_Director OBS profile + scene collection into your OBS config (current user) and points recordings at
# <project>\_files\obs. Close OBS first. Undo: -Uninstall (removes both folders/files it added).
param([string]$Project = '', [switch]$Uninstall)
$obs = Join-Path $env:APPDATA 'obs-studio\basic'
$prof = Join-Path $obs 'profiles\AI_Director'; $scn = Join-Path $obs 'scenes\AI_Director.json'
if ($Uninstall) { Remove-Item -Recurse -Force $prof -ErrorAction SilentlyContinue; Remove-Item -Force $scn -ErrorAction SilentlyContinue; 'removed'; exit }
if (Test-Path $prof) { Copy-Item -Recurse $prof ($prof + '.bak_' + (Get-Date -Format yyyyMMdd_HHmmss)) }
New-Item -ItemType Directory -Force $prof, (Split-Path $scn) | Out-Null
Copy-Item -Force (Join-Path $PSScriptRoot 'profiles\AI_Director\*') $prof
Copy-Item -Force (Join-Path $PSScriptRoot 'scenes\AI_Director.json') $scn
if ($Project) {
  $rec = (Join-Path (Resolve-Path $Project) '_files\obs') -replace '\\','/'
  New-Item -ItemType Directory -Force $rec | Out-Null
  $ini = Join-Path $prof 'basic.ini'; (Get-Content $ini) -replace '^RecFilePath=.*', "RecFilePath=$rec" | Set-Content $ini -Encoding UTF8
}
Select-String -Path (Join-Path $prof 'basic.ini') -Pattern 'RecFilePath'

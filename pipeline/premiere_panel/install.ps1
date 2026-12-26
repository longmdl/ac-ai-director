# Installs the SUM Bridge extension (starts by itself with Premiere, plus a manual panel) for Premiere Pro (current user only) and allows unsigned panels.
# Undo: delete %APPDATA%\Adobe\CEP\extensions\com.sum.prbridge and set PlayerDebugMode back to 0 (or delete it).
$src = Join-Path $PSScriptRoot 'com.sum.prbridge'
$jobs = Join-Path $PSScriptRoot 'jobs'
$dst = Join-Path $env:APPDATA 'Adobe\CEP\extensions\com.sum.prbridge'
New-Item -ItemType Directory -Force (Split-Path $dst) | Out-Null
Copy-Item -Recurse -Force $src (Split-Path $dst)
New-Item -ItemType Directory -Force $jobs | Out-Null
Set-Content -Path (Join-Path $dst 'jobs_dir.txt') -Value ((Resolve-Path $jobs).Path -replace '\\','/') -Encoding ASCII
foreach ($v in 9,10,11,12) { $k = "HKCU:\Software\Adobe\CSXS.$v"; if (-not (Test-Path $k)) { New-Item $k | Out-Null }; Set-ItemProperty $k PlayerDebugMode '1' }
Get-ChildItem $dst -Recurse | Select-Object FullName
Get-ItemProperty 'HKCU:\Software\Adobe\CSXS.11' | Select-Object PlayerDebugMode

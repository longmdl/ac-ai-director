# Installs the SUM house fonts (Alexandria, Inter, Roboto; OFL) for the current Windows user only, so Premiere
# can show the live captions/titles in the house style. No admin rights; nothing system-wide.
# Undo: run with -Uninstall (removes the same files and registry values).
param([switch]$Uninstall)
$src = Join-Path $PSScriptRoot "..\sum_style\fonts"
$dst = Join-Path $env:LOCALAPPDATA "Microsoft\Windows\Fonts"
$reg = "HKCU:\Software\Microsoft\Windows NT\CurrentVersion\Fonts"
New-Item -ItemType Directory -Force $dst | Out-Null
$names = @{ "Alexandria[wght].ttf" = "Alexandria (TrueType)"; "Inter[opsz,wght].ttf" = "Inter (TrueType)";
            "Roboto[wdth,wght].ttf" = "Roboto (TrueType)"; "Roboto-Italic[wdth,wght].ttf" = "Roboto Italic (TrueType)";
            "RobotoCondensed[wght].ttf" = "Roboto Condensed (TrueType)" }
foreach ($f in $names.Keys) {
    $p = Join-Path $dst $f
    if ($Uninstall) {
        Remove-ItemProperty -Path $reg -Name $names[$f] -ErrorAction SilentlyContinue
        Remove-Item -LiteralPath $p -ErrorAction SilentlyContinue
        "removed $f"
    } else {
        Copy-Item -LiteralPath (Join-Path $src $f) -Destination $p -Force
        New-ItemProperty -Path $reg -Name $names[$f] -Value $p -PropertyType String -Force | Out-Null
        "installed $f"
    }
}

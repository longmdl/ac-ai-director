# Removes the SUM Bridge panel and turns unsigned-panel loading back off (current user). Restart Premiere afterwards.
$dst = Join-Path $env:APPDATA 'Adobe\CEP\extensions\com.sum.prbridge'
Remove-Item -Recurse -Force $dst -ErrorAction SilentlyContinue
foreach ($v in 9,10,11,12) { $k = "HKCU:\Software\Adobe\CSXS.$v"; if (Test-Path $k) { Remove-ItemProperty $k PlayerDebugMode -ErrorAction SilentlyContinue } }
'SUM Bridge removed'

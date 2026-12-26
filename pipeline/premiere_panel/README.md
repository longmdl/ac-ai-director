# SUM Bridge (Premiere Pro CEP panel), installed 25 Dec 2026 with the user's approval

Lets the pipeline script Premiere Pro 2024 (which has no command-line scripting): the panel polls ONE fixed folder,
`pipeline\premiere_panel\jobs\`, runs each `*.jsx` there with ExtendScript, writes `<job>.out`
and renames the job to `.done`. It reads nothing else and opens no network connection.

- Source: `com.sum.prbridge\` (manifest + index.html). Installer: `install.ps1` (run in the user's terminal, not the agent shell:
  HKCU/%APPDATA% writes from the agent shell land in the app's private copy).
- Installed copy: `%APPDATA%\Adobe\CEP\extensions\com.sum.prbridge`.
- Setting: `HKCU\Software\Adobe\CSXS.9` .. `CSXS.12` `PlayerDebugMode = 1` (lets Premiere load unsigned panels).
- Open once in Premiere: Window > Extensions > SUM Bridge (Premiere then keeps it in the workspace).

## Undo
1. Delete `%APPDATA%\Adobe\CEP\extensions\com.sum.prbridge`.
2. Set `PlayerDebugMode` back to `0` (or delete the value) under `HKCU\Software\Adobe\CSXS.9` .. `CSXS.12`.
3. Restart Premiere.

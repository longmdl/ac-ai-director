# SUM Bridge: let an agent open and drive Premiere Pro, with no clicks

Premiere Pro has no command-line scripting. SUM Bridge is a small CEP extension that watches ONE folder, `jobs\`, runs each
`*.jsx` there with ExtendScript, writes `<job>.jsx.out` and renames the job to `<job>.done`. It opens no network connection.
Tested with Premiere Pro 2024 (24.0.3) on Windows 11.

## Install (once per PC)
```powershell
powershell -ExecutionPolicy Bypass -File pipeline\premiere_panel\install.ps1
```
Then restart Premiere. The user should run this in their own terminal: some agent apps redirect their `%APPDATA%` and registry
writes to a private copy that Premiere can't see. It copies the extension to `%APPDATA%\Adobe\CEP\extensions\com.sum.prbridge`
and sets `PlayerDebugMode = 1` under `HKCU\Software\Adobe\CSXS.9` to `CSXS.12`, which lets Premiere load unsigned extensions.
Run it again after moving the checkout.

## Use
```powershell
python pipeline\premiere_panel\premiere_ctl.py status                      # running? bridge alive? open projects? unsaved changes? queued jobs?
python pipeline\premiere_panel\premiere_ctl.py open "<full path>.prproj"   # starts Premiere if needed, opens the project (path optional)
python pipeline\premiere_panel\premiere_ctl.py run job.jsx --timeout 600   # starts Premiere if needed, runs the job, prints its result
python pipeline\premiere_panel\premiere_ctl.py close                       # closes normally; refuses if anything is unsaved
```
| Exit code | Meaning |
|---|---|
| 0 | ok |
| 1 | failed: job error, project not opened, bad arguments |
| 2 | Premiere is up but the bridge doesn't answer: a dialog is waiting, or a long job is running |
| 3 | Premiere is not running (`status`) |
| 4 | refused: unsaved changes, several projects open, or old jobs waiting |
| 5 | job timeout |

The first line of a job should decide what it does if the user has another project open. Build jobs must stop:
```js
for (var g = 0; g < app.projects.numProjects; g++) throw new Error("STOPPED, a project is open: " + app.projects[g].path);
```

## How it behaves
- The bundle has two extensions that share `watcher.js`: `com.sum.prbridge.auto` (invisible, starts with Premiere, takes jobs
  about 25 s after launch) and `com.sum.prbridge.panel` (Window > Extensions > SUM Bridge, a manual fallback).
- A job is claimed by renaming it to `<job>.jsx.running`, and `_watcher.lock` allows one job at a time, so no job runs twice.
  A `.running` file left after a crash is not run again: rename it to `.jsx` to retry.
- **A job left in `jobs\` runs as soon as anyone opens Premiere.** `premiere_ctl.py` refuses to start Premiere when old jobs are
  waiting, unless you add `--run-queued`.
- `premiere_ctl.py` never kills Premiere, never saves, and never answers a dialog (crash recovery, missing media, sign-in).
  On exit code 2, tell the user what the dialog says. The PC must be on, with the user signed in to Windows.
- Anything that can write to `jobs\` can run scripts inside Premiere, so keep that folder private to your Windows user.

## Undo
Run `uninstall.ps1` and restart Premiere. It deletes the installed extension and the `PlayerDebugMode` values. If you use other
unsigned extensions, delete only the `com.sum.prbridge` folder instead.

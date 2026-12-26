// Runs ExtendScript jobs that the AI Director pipeline drops into pipeline/premiere_panel/jobs/*.jsx (this one folder, no network).
// Used by the invisible auto-start extension (auto.html) and by the visible panel (index.html, manual fallback).
// A job is claimed with an atomic rename (<job>.jsx -> <job>.jsx.running) before it runs, so two watchers can never run the same job.
// _watcher.lock keeps two watchers from running different jobs at the same time. Result -> <job>.jsx.out, then <job>.done.
var fs = require('fs'), path = require('path');
// jobs folder: written by install.ps1 into jobs_dir.txt next to this file (pipeline/premiere_panel/jobs of your checkout)
var HERE = decodeURIComponent(window.location.pathname).replace(/^\/([A-Za-z]:)/, '$1').replace(/\/[^\/]*$/, ''), JOBS;
try { JOBS = fs.readFileSync(path.join(HERE, 'jobs_dir.txt'), 'utf8').trim(); } catch (e) { JOBS = path.join(HERE, 'jobs'); }
var LOCK = JOBS + '/_watcher.lock', STALE = 60000;
function startWatcher(who, show) {
  var busy = false, ready = false;
  function unlock() { try { fs.unlinkSync(LOCK); } catch (e) {} }
  function lock() {
    try { if (Date.now() - fs.statSync(LOCK).mtimeMs > STALE) unlock(); } catch (e) {}   // left by a Premiere that was closed mid-job
    try { fs.closeSync(fs.openSync(LOCK, 'wx')); return true; } catch (e) { return false; }
  }
  function tick() {
    if (busy) { try { var n = new Date(); fs.utimesSync(LOCK, n, n); } catch (e) {} return; }
    if (!ready) return;
    var f;
    try { f = fs.readdirSync(JOBS).filter(function (n) { return /\.jsx$/.test(n); }).sort()[0]; } catch (e) { show('no jobs folder'); return; }
    if (!f) { show('idle ' + new Date().toLocaleTimeString()); return; }
    if (!lock()) { show('another watcher is running a job'); return; }
    var p = path.join(JOBS, f).replace(/\\/g, '/'), run = p + '.running';
    try { fs.renameSync(p, run); } catch (e) { unlock(); return; }                      // already taken
    busy = true; show('running ' + f);
    window.__adobe_cep__.evalScript("try{ String($.evalFile('" + run + "')) }catch(e){ 'ERROR: '+e.toString()+' line '+e.line }", function (r) {
      finish(p, run, String(r), 0, function () { busy = false; unlock(); show('done ' + f + ' (' + who + ')'); });
    });
  }
  function finish(p, run, r, n, cb) {                                                   // a virus scanner can hold a new file for a moment: retry for 20 s
    try { fs.writeFileSync(p + '.out', r); fs.renameSync(run, p.replace(/\.jsx$/, '.done')); cb(); }
    catch (e) { if (n < 40) setTimeout(function () { finish(p, run, r, n + 1, cb); }, 500); else cb(); }
  }
  function probe() {                                                                    // wait until Premiere's scripting answers
    window.__adobe_cep__.evalScript('String(app.version)', function (r) { if (/^\d/.test(String(r))) ready = true; else setTimeout(probe, 3000); });
  }
  setTimeout(probe, 8000); setInterval(tick, 1000);
}

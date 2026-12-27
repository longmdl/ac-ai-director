"""Film every shot of a list and check each one.  python film_all.py <shots.json> [id ...]
Films a shot again when it fails, at most 3 times. Shots that already passed are skipped. Prints one line per shot; exit code 0 = every shot passed."""
import json, os, subprocess, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if __name__ == "__main__":
    spec = json.load(open(sys.argv[1])); ids = sys.argv[2:] or list(spec); res = R + "/takes/results.json"; done = json.load(open(res)) if os.path.exists(res) else {}
    for i in ids:
        if done.get(i, {}).get("ok") and done[i]["spec"] == spec[i] and not sys.argv[2:]: print("PASS ", i, "(already filmed)"); continue
        for n in range(1, 4):
            p = subprocess.run([sys.executable, "film_glide.py", i, sys.argv[1]], cwd=R + "/tools", capture_output=True, text=True, encoding="utf8", errors="replace"); txt = p.stdout + p.stderr
            open(f"{R}/takes/{i}_{n}.log", "w", encoding="utf8").write(txt); ok = p.returncode == 0 and f"PASS  {i}" in p.stdout; why = [l.strip() for l in txt.splitlines() if "FAIL" in l and l.strip() != f"FAIL  {i}"] or txt.strip().splitlines()[-1:]
            done[i] = dict(ok=ok, tries=n, spec=spec[i], why=[] if ok else why); json.dump(done, open(res, "w"), indent=1); print("PASS " if ok else "FAIL ", i, f"try {n}", *([] if ok else ["\n     " + w[:230] for w in why]), flush=True)
            if ok or "camera mod" in txt or "Unreadable" in txt: break
    bad = [i for i in ids if not done.get(i, {}).get("ok")]; print("ALL PASS" if not bad else "NOT DONE: " + ", ".join(bad)); sys.exit(1 if bad else 0)

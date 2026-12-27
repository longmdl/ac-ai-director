"""Record shots, measure each take (take_motion), re-record choppy or shaking ones, keep the best of <= 3 tries. -> qc/takes.json, qc/take_<id>.jpg. python scripts/rec_all.py [ids]"""
import sys, re, io, shutil, contextlib, record, take_motion, shake
from lib import *; import plan
TRIES=3; J="qc/takes.json"; R=json.load(open(J)) if os.path.exists(J) else {}
def temp():
    try: return int(subprocess.run(["nvidia-smi","--query-gpu=temperature.gpu","--format=csv,noheader"],capture_output=True,text=True).stdout.split()[0])
    except (OSError,ValueError,IndexError): return 0      # no NVIDIA GPU: not checked
FAIL=[]; os.makedirs("raw/tmp",exist_ok=True)
for i in sys.argv[1:] or [k for k in plan.S if k not in R]:
    best=None; n=0; errs=[]
    while n<TRIES:
        n+=1
        for _ in range(6):
            if temp()<88: break
            time.sleep(15)
        b=io.StringIO()
        try:
            with contextlib.redirect_stdout(b): record.rec(i)
        except (Exception,SystemExit) as e: errs.append(f"{type(e).__name__}: {str(e)[:160]}"); time.sleep(2); continue
        l=b.getvalue().strip(); open("qc/record.log","a",encoding="utf8").write(f"try {n} {l}\n")
        N,rep,run_,fps=take_motion.stats(f"raw/{i}.mkv"); step=int(re.search(r"max step (\d+)",l)[1]); db=float(re.search(r"audio (-?[\d.]+)",l)[1])
        t=dict(tries=n,frames=N,repeats=rep,longest_run=run_,fps=fps,max_step_ms=step,audio_db=db,focus=l.split("fg ")[-1])
        sh=shake.used(i); t["shake"]=dict(path=sh["path"]["ratio"],picture=sh["pixels"]["ratio"],car=sh["car"],bad=sh["bad"])
        k=(bool(sh["bad"]),run_,step>45,-fps)
        if best is None or k<best[0]:
            best=(k,t)
            for e in("mkv","wav","json"): shutil.move(f"raw/{i}.{e}",f"raw/tmp/{i}.{e}")
        if not best[1]["shake"]["bad"] and best[1]["longest_run"]<=1 and best[1]["max_step_ms"]<=45: break
    if best is None:
        print("FAILED",i,*errs,sep="\n  ",flush=True)
        if not R: sys.exit("The first take failed every time, so recording stopped here. Fix the problem above first")
        continue
    if best[1]["shake"]["bad"]:      # the same camera shakes every time: the camera has to change, not the take. The old take in raw/ is left as it was
        R.pop(i,None); json.dump(R,open(J,"w"),indent=1); print("SHAKES",i,"after",n,"tries (takes in raw/tmp):",*best[1]["shake"]["bad"],"-> make the camera in plan.py steady, then record again",sep="\n  ",flush=True); FAIL.append(i); continue
    for e in("mkv","wav","json"): shutil.move(f"raw/tmp/{i}.{e}",f"raw/{i}.{e}")
    R[i]=dict(best[1],tries_used=n,errors=errs); json.dump(R,open(J,"w"),indent=1)
    d=plan.S[i]["t1"]-plan.S[i]["t0"]
    subprocess.run(["ffmpeg","-v","error","-y","-i",f"raw/{i}.mkv","-vf",f"fps={6/d:.4f},crop=900:1600,scale=200:356,tile=6x1","-frames:v","1",f"qc/take_{i}.jpg"])
    print(i,"tries",n,{k:v for k,v in best[1].items() if k!="tries"},f"{temp()}C",errs or "",flush=True)
miss=[k for k in plan.S if k not in R]; print("recorded",len(plan.S)-len(miss),"of",len(plan.S),"takes; look at qc/take_<name>.jpg",*(["still missing:",miss] if miss else []),flush=True); sys.exit(1 if FAIL or (miss and not sys.argv[1:]) else 0)

"""Frame-locked QC gates over each shot + 3 stills each. python gates.py [ids]"""
import sys, json
from lib import *; import importlib; os.makedirs("qc",exist_ok=True); os.makedirs("stills",exist_ok=True); BAD=[]; plan=importlib.import_module(os.environ.get("PLAN","plan"))
ids=sys.argv[1:] or list(plan.S); K.focus_ac()
import edit
for i in ids:
    s=plan.S[i]; d=run(s,s["t0"],s["t1"],fps=20); r=d["report"]; json.dump(r,open(f"qc/{i}_gates.json","w")); b=edit.blocked(i,r)
    note=[f"{len(r['cam_spans'])} hidden moment(s) outside the used part" if r["cam_spans"] and not s.get("scene") and not b else "", "two cars touch: "+str(r["clip_t"][:2]) if r["CLIPCHECK"]!="PASS" else ""]
    print(f"{i:10}","FAIL: "+"; ".join(b) if b else "ok",*[n for n in note if n],flush=True); BAD+=[i] if b else []
    sheet([still(s,s["t0"]+(s["t1"]-s["t0"])*f,f"{i}_{n}")[0] for n,f in enumerate((.3,.5,.7))],f"qc/{i}.jpg",480)
print("camera gates:","all passed" if not BAD else f"FAILED for {BAD}: move those cameras in plan.py (docs/CAMERA_GUIDE.md)","- now LOOK at qc/<name>.jpg for every shot"); sys.exit(1 if BAD else 0)

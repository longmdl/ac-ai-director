"""Frame-locked QC gates over each shot + 3 stills each. python gates.py [ids]"""
import sys, json
from lib import *; import importlib; plan=importlib.import_module(os.environ.get("PLAN","plan"))
ids=sys.argv[1:] or list(plan.S); K.focus_ac()
for i in ids:
    s=plan.S[i]; d=run(s,s["t0"],s["t1"],fps=20); r=d["report"]
    json.dump(r,open(f"qc/{i}_gates.json","w"))
    print(i,{k:r[k] for k in("CLIPCHECK","CAMCHECK","EYECHECK","FLYCHECK","GROUNDCHECK_cm","FLOATCHECK_cm")},r["clip_t"][:2],r["cam_spans"][:4],r["fly_spans"][:3],flush=True)
    P=[still(s,s["t0"]+(s["t1"]-s["t0"])*f,f"{i}_{n}")[0] for n,f in enumerate((.08,.5,.95))]
    sheet(P,f"qc/{i}.jpg",600)

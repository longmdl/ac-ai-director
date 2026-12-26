"""stills at 3 points of each shot -> qc/scout_<id>.jpg ; python scout.py ids"""
import sys
from lib import *; import importlib; plan=importlib.import_module(os.environ.get("PLAN","plan"))
K.focus_ac()
for i in sys.argv[1:] or list(plan.S):
    s=plan.S[i]; P=[]
    for n,f in enumerate((.1,.55,.95)):
        P.append(still(s,s["t0"]+(s["t1"]-s["t0"])*f,f"{i}_{n}")[0])
    sheet(P,f"qc/scout_{i}.jpg",520); print(i,flush=True)

"""Race data for all cars: s along lap, lateral, speed, brake, total distance D, race position."""
import numpy as np, pickle, os, json
from tel import load, C, DT
import line as L
def build():
    R={}
    for i in range(len(C)):
        d=load(i); s,lat,ix=L.proj(d["p"])
        # unwrap lap distance
        ds=np.diff(s); ds[ds<-L.LEN/2]+=L.LEN; ds[ds>L.LEN/2]-=L.LEN
        D=np.concatenate([[s[0]],s[0]+np.cumsum(ds)])
        R[i]=dict(s=s.astype(np.float32),lat=lat.astype(np.float32),D=D.astype(np.float32),v=d["v"].astype(np.float32),brk=d["brk"].astype(np.float32),gas=d["gas"].astype(np.float32),
                  steer=d["steer"].astype(np.float32),lap=d["lap"],p=d["p"].astype(np.float32),cur=d["cur"])
    pickle.dump(R,open("data/race.pkl","wb"))
    return R
R=pickle.load(open("data/race.pkl","rb")) if os.path.exists("data/race.pkl") else build()

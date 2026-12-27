"""Brings the checked takes into the project: acc/takes/<id>.mp4 .json .wav -> raw/, and the logged car positions (60 per second) -> data/cars_60hz.npz.
Refuses a take that has not passed the smoothness check.   python scripts/use_takes.py"""
import json,os,sys,numpy as np
A="../../../acc/"      # this project is <repo>/projects/<name>/_files
sys.path.insert(0,A+"tools"); import glide_plan as G
S=json.load(open(A+"takes/shots.json")); RES=json.load(open(A+"takes/results.json")); d=np.load("data/cars_1hz.npz"); T,P=d["T"],d["P"]; out={}; Z=json.load(open('data/zshots.json'))
def rows(f,fov):
    r=np.radians(f["rot"]); p,y=r[0],r[1]; c=f["shown"]; look=[np.cos(p)*np.sin(y),np.sin(p),np.cos(p)*np.cos(y)]; up=[-np.sin(p)*np.sin(y),np.cos(p),-np.sin(p)*np.cos(y)]
    return [f["n"],f["t"],c[1]/100,c[2]/100,c[0]/100,*map(float,look),*map(float,up),fov]
for k,s in S.items():
    if not RES.get(k,{}).get("ok"): print("NOT USED, no PASS:",k); continue
    for e,o in (("mp4","mkv"),("wav","wav")):
        q=f"raw/{k}.{o}"
        if os.path.exists(q): os.remove(q)
        os.link(A+f"takes/{k}.{e}",q)
    j=json.load(open(A+f"takes/{k}.json")); j["timeline"]=[rows(f,s["fov"]) for f in j["frames"]]; json.dump(j,open(f"raw/{k}.json","w"))
    tr=G.track(A+f"logs/{s['csv']}.csv"); a,b=s["t0"]-3,s["t1"]+3
    for t0 in [int(s["t0"])+2]:
        for c in range(P.shape[1]):              # car numbers can differ between logs: the car at the same place at the same time
            x=P[t0,c,:2]/100; n,e=min(((n,np.hypot(np.interp(t0,q[0],q[1][:,2])-x[0],np.interp(t0,q[0],q[1][:,0])-x[1])) for n,q in tr.items()),key=lambda v:v[1])
            if e>1: continue
            if n==s['car']: Z[k]=dict(shot_type='drone_follow',car=c,t0=s['t0'],t1=s['t1'],params=dict(offset=s['offset'],aimOffset=[0,.5,s['ahead']],fov=s['fov']))
            t,X=tr[n]; m=(t>=a)&(t<=b); out.setdefault(c,[]).append(np.c_[t[m],X[m]])
json.dump(Z,open("data/zshots.json","w"),indent=1); np.savez("data/cars_60hz.npz",**{str(c):(lambda M:M[np.unique(np.round(M[:,0],3),return_index=True)[1]])(np.concatenate(v)) for c,v in out.items()}); print("raw/ ready:",len([k for k in S if RES.get(k,{}).get('ok')]),"of",len(S))

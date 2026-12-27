"""Car positions of the replay (1 per second, from the ACC scan log), as smooth curves. World axes as the camera log: metres, y up."""
import glob,json,os,numpy as np
from scipy.interpolate import CubicSpline
_c="data/cars_1hz.npz"
if not os.path.exists(_c):
    T=[];P=[]
    for l in open(max(glob.glob("../../../acc/logs/scan_*.jsonl"),key=os.path.getmtime)):
        if '"step":"row"' not in l: continue
        d=json.loads(l)["data"]
        if d["clock"]==d["s"]: T.append(d["s"]); P.append(d["c"])
    np.savez(_c,T=np.array(T),P=np.array(P,float))
_d=np.load(_c); T=_d["T"]; RAW=_d["P"]; LAP=4259.      # metres of one lap (Zandvoort): change it for another track

POS=np.stack([RAW[...,1],RAW[...,2],RAW[...,0]],-1)/100   # camera log axes = (UE y, z, x)
_s={}
def curve(c,T0):
    k=(c,int(T0)//60)
    if k not in _s:
        m=(T>=k[1]*60-20)&(T<=k[1]*60+100); _s[k]=(CubicSpline(T[m],POS[m][:,c]),CubicSpline(T[m],np.unwrap(RAW[m][:,c,4]*2*np.pi)/(2*np.pi)*LAP))
    return _s[k]
_f={int(k):v for k,v in np.load("data/cars_60hz.npz").items()} if os.path.exists("data/cars_60hz.npz") else {}
def at(c,t):
    """logged 60 times a second around the shots (exact); elsewhere the curve through one point per second"""
    F=_f.get(c)
    if F is not None:
        i=int(np.searchsorted(F[:,0],t))
        if 0<i<len(F) and F[i,0]-F[i-1,0]<.1: u=(t-F[i-1,0])/(F[i,0]-F[i-1,0]); return F[i-1,1:]*(1-u)+F[i,1:]*u
    return curve(c,t)[0](t)
def fwd(c,t):
    v=curve(c,t)[0](t,1); v[1]=0; return v/(np.linalg.norm(v)+1e-9)
def gap(front,back,t):
    """metres from the back car to the front car along the back car's way (centre to centre), minus = already past"""
    d=at(front,t)-at(back,t); a,b=curve(front,t)[1](t),curve(back,t)[1](t); return float((a-b+LAP/2)%LAP-LAP/2)

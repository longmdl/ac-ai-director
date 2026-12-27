"""Shot helpers: static world cams, frame-locked gates + stills, live OBS recording."""
import json, os, subprocess, sys, time, glob, ctypes, wave
import numpy as np
from ctl import call, mark, wait_event
import acd, keys as K
HERE=os.path.abspath(".")   # run from _files
W,H=2560,1600
def world(pos,look,fov,**k): return dict(shot_type="keyframe_path",params=dict(space="world",avoidOcclusion=False,keys=[dict(t=0,pos=list(pos),look=list(look),fov=fov),dict(t=60,pos=list(pos),look=list(look),fov=fov)],**k))
def run(sh,t0,t1,still=None,hold=1,settle=40,**kw):
    m=mark(); p=dict(id=sh.get("id","x")+str(m),shot_type=sh["shot_type"],params=sh.get("params",{}),car=sh["car"],t0=t0,t1=t1,fps=kw.pop("fps",60),hold=hold,settle=settle,overlay=False,still_path=still,desktop=3,**kw)
    call("shot_run",p); return wait_event("shot_done",m,timeout=900,pred=lambda d:d["id"]==p["id"])
def grab(path):
    """screen grab of the AC window (paused replay): CSP's own screenshots take ~15 s each and drop overlapping requests"""
    from PIL import ImageGrab
    ctypes.windll.shcore.SetProcessDpiAwareness(2) if not getattr(grab,"d",0) else None; grab.d=1
    h=K.find_ac()[0][0]; r=(ctypes.c_long*4)(); ctypes.windll.user32.GetWindowRect(h,r)
    assert ctypes.windll.user32.GetForegroundWindow()==h,"AC is not in front"
    ImageGrab.grab(bbox=tuple(r),all_screens=True).save(path); return tuple(r)
def frozen(sh,t):
    """a path camera held where it is at replay time t (a path runs from 1.8 s before the take, so a still would otherwise show its start)"""
    k=sh.get("params",{}).get("keys")
    if not k or "t0" not in sh: return sh
    x=t-sh["t0"]+1.8; T=[q["t"] for q in k]; f=lambda n,j: float(np.interp(x,T,[q[n][j] for q in k])); c=dict(pos=[f("pos",j) for j in range(3)],look=[f("look",j) for j in range(3)],fov=float(np.interp(x,T,[q["fov"] for q in k])))
    return dict(sh,params=dict(sh["params"],keys=[dict(t=0,**c),dict(t=60,**c)]))
def still(sh,t,name,crop=True):
    sh=frozen(sh,t)
    path=os.path.join(HERE,"stills",name+".jpg").replace("\\","/")
    d=run(sh,t-0.1,t); time.sleep(.25); grab(path); return path,d
def sheet(paths,out,h=800,crop=True):
    from PIL import Image
    ims=[]
    for p in paths:
        im=Image.open(p).convert("RGB")
        if crop: cw=int(im.height*9/16); im=im.crop(((im.width-cw)//2,0,(im.width+cw)//2,im.height))
        ims.append(im.resize((int(im.width*h/im.height),h)))
    S=Image.new("RGB",(sum(i.width+6 for i in ims),h)); x=0
    for i in ims: S.paste(i,(x,0)); x+=i.width+6
    S.save(out,quality=88)

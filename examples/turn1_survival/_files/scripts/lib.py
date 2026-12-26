"""Shot helpers: static world cams, frame-locked gates + stills, live OBS recording."""
import json, os, subprocess, sys, time, glob, ctypes, wave
import numpy as np
from ctl import call, mark, wait_event
import keys as K
HERE=os.path.abspath(".")   # run from _files
W,H=2560,1600
def world(pos,look,fov,**k): return dict(shot_type="keyframe_path",params=dict(space="world",avoidOcclusion=False,keys=[dict(t=0,pos=list(pos),look=list(look),fov=fov),dict(t=60,pos=list(pos),look=list(look),fov=fov)],**k))
def run(sh,t0,t1,still=None,hold=1,settle=40,**kw):
    m=mark(); p=dict(id=sh.get("id","x")+str(m),shot_type=sh["shot_type"],params=sh.get("params",{}),car=sh["car"],t0=t0,t1=t1,fps=kw.pop("fps",60),hold=hold,settle=settle,overlay=False,still_path=still,desktop=3,**kw)
    call("shot_run",p); return wait_event("shot_done",m,timeout=900,pred=lambda d:d["id"]==p["id"])
def still(sh,t,name,crop=True):
    path=os.path.join(HERE,"stills",name+".png").replace("\\","/")
    if os.path.exists(path): os.remove(path)
    d=run(sh,t-0.25,t,still=path)
    for _ in range(50):
        if os.path.exists(path): break
        time.sleep(.1)
    time.sleep(.3); return path,d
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

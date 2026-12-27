"""Compositor: raw/<take>.mkv -> seg/<clip>.mkv (1080x1920, 60 fps) with overlays.py + captions, and the clean/overlay/caption layers for Premiere.
  python scripts/comp.py [clips]      render (unchanged clips are skipped)      python scripts/comp.py stills 3 12.5   check single moments
  python scripts/comp.py qa           overlay QA on every frame (mandatory)"""
import sys, json, os, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import acd, kit, edit, fx, enc, proj, mapview
from kit import OW,OH,TOP,Cv,Cam,LT,BX,TNOW,LIVE,LIVE_TEXT,geom,caption
import overlays
from caps import CAPS
S=kit.S; OV=overlays.OV
LASTCLIP=edit.SHOTS[-1][0]; ENDCARD=overlays.ENDCARD
LUTC=[int(255*min(1,max(0,((i/255)**1.12-.5)*1.06+.49))) for i in range(256)]*3
def reader(i,ss=0,take=None):
    p=subprocess.Popen(["ffmpeg","-v","error","-ss",str(ss),"-i",f"raw/{take or edit.RAW[i]}.mkv","-f","rawvideo","-pix_fmt","rgb24","-"],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    last=None; W,H=kit.width(i),kit.H0
    while True:
        b=p.stdout.read(W*H*3)
        if len(b)==W*H*3: last=Image.frombytes("RGB",(W,H),b)
        yield last
SH={k:(a,b) for k,a,b in edit.SHOTS}
QA_LOG=[]
EVENTS=[]   # (t, kind, text) onsets of cards / arrow labels for the SFX track
_prev=set()
def _paste(dst,L):
    """paste an RGBA layer only where it has pixels (same result as a full-frame paste, a fraction of the work)"""
    bb=L.getbbox(alpha_only=True)
    if bb: c=L.crop(bb); dst.paste(c,bb[:2],c)
def base(i,im):
    """raw 2560x1600 frame -> 9:16 output frame (crop, Lanczos resize, grade); runs in the prefetch thread"""
    geom(i); return im.crop((int(kit.CX),TOP,int(kit.CX+kit.CW),kit.BOTY)).resize((OW,OH),Image.LANCZOS).point(LUTC)
def labels_check(clear=6):
    """on top of S.qa_check: arrow labels must not touch each other, a caption or a header; everything inside the canvas and y 160-1600"""
    q=[(k,b,x) for k,b,c,x in S.QA if k in ("label","styled")]; bad=[]
    for i in range(len(q)):
        k,b,x=q[i]
        if b[0]<0 or b[2]>OW or b[1]<160 or b[3]>1600: bad.append(("outside",x))
        for j in range(i+1,len(q)):
            if "label" in (k,q[j][0]) and S._inter(b,q[j][1],clear): bad.append(("label overlap",x,q[j][2]))
    return bad
def fix_tracks(im):
    """PIL writes semi-transparent bar tracks / graph lines straight into the RGBA layer, which punches holes in the panel (bright sky
    shows through as a full bar). Put the panel colour back under every pixel inside a bar box that is more transparent than its card."""
    cards={c:b for k,b,c,x in S.QA if k=="card"}
    for k,b,c,x in S.QA:
        if k!="bar" or c not in cards: continue
        cb=cards[c]; pa=im.getpixel((int(cb[0])+10,int((cb[1]+cb[3])/2)))[3]; bx_=(int(b[0])-1,int(b[1])-1,int(b[2])+2,int(b[3])+2); r=np.asarray(im.crop(bx_)).astype(float)
        al=r[...,3:]/255; P=pa/255; m=al<P-.01; oa=al+P*(1-al); col=(r[...,:3]*al+np.array(S.SURFACE)*P*(1-al))/np.maximum(oa,1e-6)
        out=np.where(m,np.concatenate([col,oa*255],2),r); im.paste(Image.fromarray(out.round().astype(np.uint8),"RGBA"),bx_[:2])
def render(i,t,T,im,cam,layers=False):
    """-> final frame; with layers=True also (clean footage, overlay RGBA, caption RGBA) for the Premiere project"""
    global _prev
    S.qa_reset(); geom(i); cam.at(T); f=im if im.size==(OW,OH) else base(i,im); cv=Cv(); cc=Cv()
    f=fx.apply(f,t)
    if ENDCARD is not None and t>=ENDCARD: f=S.endcard_bg(f,S.enter(t,ENDCARD)[0])
    k=edit.OVK.get(i,i); lt=Cv(); LT[0]=lt; bx=Cv(); BX[0]=bx; TNOW[0]=round(t,3)
    if k in OV: OV[k](cv,cam,t,T); fix_tracks(cv.im)
    LT[0]=BX[0]=None
    cur={(q[0],q[3] or "") for q in S.QA if q[0] in ("label","card")}
    cur={(a,b if a=="label" else str(sum(1 for q in S.QA if q[0]=="card"))) for a,b in cur}
    for e in cur-_prev: EVENTS.append((round(t,3),)+e)
    _prev=cur
    caption(cc,t)
    QA_LOG.extend((round(t,3),i)+tuple(map(str,v)) for v in S.qa_check()+labels_check())
    a,b=edit.MONTAGE; fl=Image.new("RGBA",(OW,OH),(0,0,0,0)); d=ImageDraw.Draw(fl)
    fade=max(0,(t-edit.END+.5)/.5)
    if fade: d.rectangle((0,0,OW,OH),fill=(0,0,0,int(255*fade)))
    out=f.copy(); _paste(out,cv.im); _paste(out,lt.im); _paste(out,cc.im); _paste(out,fl)
    cv.im.alpha_composite(bx.im if LIVE_TEXT else lt.im)   # live text: only the lime box is baked, the words are a Premiere text layer
    if not layers: return out
    clean=f.copy(); _paste(clean,fl)
    if fade:
        for L in (cv.im,cc.im): L.putalpha(L.getchannel("A").point(lambda v:int(v*(1-fade))))
    return out,clean,cv.im,cc.im
def frames(i):
    """frames() with decode + crop/resize/grade done ahead in a background thread (PIL releases the GIL there)"""
    import threading, queue
    q=queue.Queue(maxsize=8); END=object()
    def work():
        for t,T,im,cam in _frames(i): q.put((t,T,base(i,im),cam))
        q.put(END)
    threading.Thread(target=work,daemon=True).start()
    while True:
        x=q.get()
        if x is END: return
        yield x
_pl={}
def plate(k):
    """the empty road seen by the locked camera: the median of frames spread over the take"""
    if k not in _pl:
        j=json.load(open(f"raw/{k}.json")); n,w=j["n"],j.get("w",2560); fr=[]
        for x in np.linspace(.6,n/60-.3,9):
            b=subprocess.run(["ffmpeg","-v","error","-ss",f"{x:.3f}","-i",f"raw/{k}.mkv","-frames:v","1","-f","rawvideo","-pix_fmt","rgb24","-"],capture_output=True).stdout; fr.append(np.frombuffer(b,np.uint8).reshape(kit.H0,w,3))
        _pl[k]=np.median(np.stack(fr),0).astype(np.float32)
    return _pl[k]
def duo(im,im2,i,cam,T):
    """the comparison: the real pixels of the other pass's car (what differs from the empty road, close to its replay position) over this frame.
    Both takes come from the same locked camera, and both cars passed mapview.LEVEL at the same moment"""
    role,k=edit.DUO[i]; w=im.width; q,_=proj.px(cam.at(T).c,kit.at(kit.PASS[role][0],T-edit.DT[i]),w); x,y=q[0]; r=int(max(30,8.5*mapview.PXM/mapview.ZOOM)); x0,y0=int(x)-r,int(y)-r
    if x0<0 or y0<0 or x0+2*r>w or y0+2*r>kit.H0: return im
    a=np.asarray(im2.crop((x0,y0,x0+2*r,y0+2*r))).astype(np.float32); d=np.abs(a-plate(k)[y0:y0+2*r,x0:x0+2*r]).max(2)
    yy,xx=np.mgrid[-r:r,-r:r]; m=((d>16)&(xx**2+yy**2<(r-6)**2)).astype(np.uint8)*255
    m=Image.fromarray(m).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(1.2)); im=im.copy(); im.paste(Image.fromarray(a.astype(np.uint8)),(x0,y0),m); return im
def _frames(i):
    """real captured frames only, 1:1 at 60 fps; pieces = hard cuts over AC render hitches (edit.PIECES)"""
    o0,o1=SH[i]; cam=Cam(i); cam2=Cam(i); t0=edit.t0(i); F0=round(o0*60); F1=round(o1*60); f=F0; acc=o0
    for a,b in edit.pieces(i,o0,o1):
        acc+=b-a; fe=min(F1,round(acc*60)) if b<edit.pieces(i,o0,o1)[-1][1] else F1; A=reader(i,a); B=reader(i,edit.duo_start(i,a),edit.DUO[i][1]) if i in edit.DUO else None
        for k in range(fe-f):
            T=t0+a+k/60; im=next(A); yield (f+k)/60, T, duo(im,next(B),i,cam2,T) if B else im, cam
        f=fe
def raw_at(i,x):
    """out time x -> raw seconds"""
    o0,o1=SH[i]; r=x-o0
    for a,b in edit.pieces(i,o0,o1):
        if r<b-a: return a+r
        r-=b-a
    return b
def shot_key(i):
    """hash of everything a shot's render depends on: code, the edit/caption timeline, the raw take, LIVE_TEXT"""
    import hashlib; h=hashlib.sha1(open("lesson.json","rb").read())
    for f in ("comp.py","kit.py","overlays.py","timeline.py","words.py","fx.py","edit.py","caps.py","plan.py","facts.py","proj.py","race.py","line.py","tel.py","mapview.py"):
        f=os.path.join(os.path.dirname(os.path.abspath(__file__)),f)
        if os.path.exists(f): h.update(open(f,"rb").read())
    for f in sorted(os.listdir("data")) if os.path.isdir("data") else []:   # race.pkl, voice spans ... (size + mtime)
        st=os.stat(os.path.join("data",f)); h.update(f"{f}:{st.st_size}:{st.st_mtime_ns}".encode())
    h.update(open(S.__file__,"rb").read())
    h.update(repr(sorted((k,repr(v)) for k,v in vars(edit).items() if k.isupper())).encode()); h.update(repr(CAPS).encode())
    for f in [f"raw/{k}.{e}" for k in [edit.RAW[i]]+([edit.DUO[i][1]] if i in edit.DUO else []) for e in ("mkv","json")]: st=os.stat(f); h.update(f"{st.st_size}:{st.st_mtime_ns}".encode())
    h.update(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"enc.py"),"rb").read())
    h.update(f"{i}:{LIVE_TEXT}:{enc.name()}".encode()); return h.hexdigest()
def fresh(i):
    """True when seg + premiere layers + qa for shot i were rendered from exactly these inputs"""
    p=f"qc/key_{i}.txt"; outs=[f"seg/{i}.mkv",f"../premiere_media/footage/{i}.mp4",f"qc/qa_{i}.json"]
    return os.path.exists(p) and all(os.path.exists(o) for o in outs) and open(p).read()==shot_key(i)
def merge_live(ids=None):
    """qc/live_text.json = every shot's qc/live_<i>.json (its live-text spans, output seconds; t1 = end of the last frame).
    Rebuilt from the per-shot files each time, so re-rendering one shot never shifts the others."""
    old={}
    for k,a,b in edit.SHOTS:
        q=f"qc/live_{k}.json"
        if not os.path.exists(q): continue
        for d in json.load(open(q,encoding="utf8")):
            k2=tuple(d["key"]); o2=old.get(k2); old[k2]=[min(d["t0"],o2[0]),max(d["t1"],o2[1])] if o2 else [d["t0"],d["t1"]]
    json.dump([dict(key=list(k2),t0=v2[0],t1=round(v2[1]+1/60,3)) for k2,v2 in sorted(old.items(),key=lambda x:x[1][0])],open("qc/live_text.json","w",encoding="utf8"),ensure_ascii=False,indent=1)
def writable(ids):
    """stop before rendering if Premiere (or anything) holds an output open: ffmpeg would die part-way"""
    for i in ids:
        for o in (f"seg/{i}.mkv",f"../premiere_media/footage/{i}.mp4",f"../premiere_media/overlays/{i}.mov",f"../premiere_media/captions/{i}.mov"):
            if os.path.exists(o):
                try: open(o,"r+b").close()
                except OSError: sys.exit(f"comp: {o} is open in another program (close the project in Premiere first: it holds premiere_media)")
def render_shot(i):
    if os.path.exists(f"qc/key_{i}.txt"): os.remove(f"qc/key_{i}.txt")   # a render that dies part-way must not look fresh
    os.makedirs("../premiere_media/footage",exist_ok=True); os.makedirs("../premiere_media/overlays",exist_ok=True); os.makedirs("../premiere_media/captions",exist_ok=True)
    raw_in=["ffmpeg","-v","error","-y","-f","rawvideo","-s",f"{OW}x{OH}","-r","60"]
    if enc.name()=="x264":   # the old CPU encodes, unchanged (ENCODER=x264)
        vs=["-c:v","libx264","-preset","fast","-crf","15",*S.FFMPEG_TAGS,"-pix_fmt","yuv420p"]; vc=["-c:v","libx264","-preset","fast","-crf","16",*S.FFMPEG_TAGS,"-pix_fmt","yuv420p"]; nv_in=raw_in
    else:                    # NVENC (scripts/enc.py): same BT.709 conversion, H.264 on the GPU
        vs=enc.video_args("seg")+S.FFMPEG_TAGS+["-pix_fmt","yuv420p"]; vc=enc.video_args("footage")+S.FFMPEG_TAGS+["-pix_fmt","yuv420p"]; nv_in=[enc.ffmpeg()]+raw_in[1:]
    w=subprocess.Popen(nv_in+["-pix_fmt","rgb24","-i","-",*vs,f"seg/{i}.mkv"],stdin=subprocess.PIPE)
    wc=subprocess.Popen(nv_in+["-pix_fmt","rgb24","-i","-",*vc,f"../premiere_media/footage/{i}.mp4"],stdin=subprocess.PIPE)
    pr=["-c:v","prores_ks","-profile:v","4444","-pix_fmt","yuva444p10le","-vendor","apl0","-color_primaries","bt709","-color_trc","bt709","-colorspace","bt709"]
    wo=subprocess.Popen(raw_in+["-pix_fmt","rgba","-i","-",*pr,f"../premiere_media/overlays/{i}.mov"],stdin=subprocess.PIPE)
    wk=subprocess.Popen(raw_in+["-pix_fmt","rgba","-i","-",*pr,f"../premiere_media/captions/{i}.mov"],stdin=subprocess.PIPE); n=0
    for t,T,im,cam in frames(i):
        o,c,ov,cp=render(i,t,T,im,cam,True); w.stdin.write(o.tobytes()); wc.stdin.write(c.tobytes()); wo.stdin.write(ov.tobytes()); wk.stdin.write(cp.tobytes()); n+=1
    for p in (w,wc,wo,wk): p.stdin.close(); p.wait()
    print(i,n,"frames","QA fails",len(QA_LOG),flush=True)
    json.dump(EVENTS,open(f"qc/events_{i}.json","w",encoding="utf8"),ensure_ascii=False); EVENTS.clear()
    json.dump(QA_LOG,open(f"qc/qa_{i}.json","w",encoding="utf8"),ensure_ascii=False); QA_LOG.clear()
    if LIVE_TEXT:
        json.dump([dict(key=list(k2),t0=v2[0],t1=v2[1]) for k2,v2 in LIVE.items()],open(f"qc/live_{i}.json","w",encoding="utf8"),ensure_ascii=False); LIVE.clear()
    open(f"qc/key_{i}.txt","w").write(shot_key(i))
if __name__=="__main__":
    if sys.argv[1:2]==["qa"]:      # overlay QA gate on every output frame (overlays over a blank frame, no video decode)
        rep={}; tot=0
        for i,o0,o1 in edit.SHOTS:
            if sys.argv[2:] and i not in sys.argv[2:]: continue
            if os.environ.get("QA_FULL")!="1" and fresh(i):   # the render already ran qa_check on every frame of these exact inputs
                rep[i]=json.load(open(f"qc/qa_{i}.json",encoding="utf8")); tot+=round((o1-o0)*60); continue
            cam=Cam(i); bl=base(i,Image.new("RGB",(kit.width(i),kit.H0),(90,90,90)))          # the blank frame's 9:16 crop once per shot, not per frame
            for f in range(round(o0*60),round(o1*60),int(os.environ.get("QA_STEP","1"))):
                t=f/60; render(i,t,edit.t0(i)+raw_at(i,t),bl,cam); tot+=1
            rep[i]=list(QA_LOG); QA_LOG.clear()
        json.dump(rep,open("qc/qa_overlays.json","w",encoding="utf8"),ensure_ascii=False,indent=0)
        n=sum(len(v) for v in rep.values()); print("QA frames",tot,"fails",n)
        for i,v in rep.items():
            if v: print(i,len(v),v[0],v[-1])
        sys.exit(1 if n else 0)
    if sys.argv[1:2]==["stills"]:
        os.makedirs("stills_edit",exist_ok=True)
        for x in map(float,sys.argv[2:]):
            i=[k for k,a,b in edit.SHOTS if a<=x<b][0]; r=raw_at(i,x); im=next(reader(i,r))
            if i in edit.DUO: im=duo(im,next(reader(i,edit.duo_start(i,r),edit.DUO[i][1])),i,Cam(i),edit.t0(i)+r)
            render(i,x,edit.t0(i)+r,im,Cam(i)).save(f"stills_edit/{x:06.2f}.jpg",quality=88)
    elif sys.argv[1:2]==["--worker"]:
        for i in sys.argv[2:]: render_shot(i)
    else:
        os.makedirs("seg",exist_ok=True); os.makedirs("qc",exist_ok=True)
        ids=sys.argv[1:] or [k for k,a,b in edit.SHOTS]
        if os.environ.get("FORCE")!="1":
            skip=[i for i in ids if fresh(i)]; ids=[i for i in ids if i not in skip]
            if skip: print(f"cached (inputs unchanged, not re-rendered): {len(skip)} shots",flush=True)
        writable(ids); J=max(1,min(int(os.environ.get("JOBS","4")),max(1,len(ids))))
        if J==1:
            for i in ids: render_shot(i)
        else:   # longest shots first, spread over J worker processes (each runs its own encoders)
            dur={k:b-a for k,a,b in edit.SHOTS}; B=[[] for _ in range(J)]; L=[0.]*J
            for i in sorted(ids,key=lambda k:-dur[k]): j=L.index(min(L)); B[j].append(i); L[j]+=dur[i]
            P=[subprocess.Popen([sys.executable,os.path.abspath(__file__),"--worker",*b]) for b in B if b]
            if any(p.wait() for p in P): sys.exit("comp: a render worker failed")
        if LIVE_TEXT: merge_live()

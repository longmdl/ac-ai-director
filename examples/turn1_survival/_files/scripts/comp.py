"""raw/<id>.mkv -> seg/<id>.mkv (1080x1920 60 fps) with overlays + captions. python comp.py [ids] | stills t..."""
import sys, json, os, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import proj, edit, plan
from race import R, DT
from lap1 import act
from caps import CAPS
import fx, enc
import acd; import sum_style as S
S.TITLE_STYLE="classic"   # Turn 1 v1-v6 keep the outlined lime titles; new videos use the house title box (sum_style default)
W0,H0=2560,1600; OW,OH=1080,1920; TOP=40; CH=H0-TOP; CW=CH*9/16; CX=(W0-CW)/2; Z=OH/CH
BOT={"s07c_off":1488}   # per-shot bottom limit of the 9:16 crop (s07c take shows AC's replay bar below y 1490)
def geom(i):
    global CH,CW,CX,Z,BOTY
    BOTY=BOT.get(i,H0); CH=BOTY-TOP; CW=CH*9/16; CX=(W0-CW)/2; Z=OH/CH
F="C:/Windows/Fonts/"; _f={}
def font(n,s):
    return S.font({"k":"label","b":"cap","r":"body","n":"num"}[n],s)
LIME=S.LIME; WHITE=(255,255,255); BLACK=(0,0,0); RED=(255,59,48); GREY=(205,210,218); INK=(12,14,18)
def ease(u): u=max(0.,min(1.,u)); return 1-(1-u)**3
def pop(t,a,b=1e9): return ease((t-a)/.18) if a<=t<b else 0
def at(car,T,key="p"):
    a=R[car][key]; k=np.clip(T/DT,0,len(a)-2); i=int(k); return a[i]+(a[i+1]-a[i])*(k-i)
class Cv:
    def __init__(s): s.im=Image.new("RGBA",(OW,OH),(0,0,0,0)); s.d=ImageDraw.Draw(s.im)
    def panel(s,b,r=14,fill=INK,a=225): s.d.rounded_rectangle([int(x) for x in b],r,fill=fill+(int(a),))
    def text(s,xy,t,f,col=WHITE,a=255,anchor="la",**k): s.d.text(xy,t,font=f,fill=col+(int(a),),anchor=anchor,**k)
    def chip(s,cx,y,t,f,fg=BLACK,bg=LIME,a=1.,pad=22,anchor="m",a_bg=245):
        w=s.d.textlength(t,font=f); h=f.size*1.42; x=cx-w/2-pad if anchor=="m" else (cx if anchor=="l" else cx-w-2*pad)
        S.styled_text(s.im,(x+pad,y+h/2),t,f,LIME if bg==LIME else WHITE,alpha=a,anchor="lm"); return x,y,x+w+2*pad,y+h
def to_out(q): return (q-[CX,TOP])*Z
class Cam:
    def __init__(s,i): j=json.load(open(f"raw/{i}.json")); s.a=np.array([r[1:] for r in j["tl"]])
    def at(s,T):
        a=s.a; v=np.array([np.interp(T,a[:,0],a[:,c]) for c in range(1,11)]); s.c=proj.cam(v[:3],v[:3]+v[3:6],v[9],v[6:9]); return s
    def px(s,p): q,z=proj.px(s.c,p); return to_out(q),z
def tag(cv,cam,car,T,t,col,dy=-100,fg=BLACK,size=38,a=1.):
    p=at(car,T)+[0,1.0,0]; q,z=cam.px(p); x,y=q[0]
    if z[0]<0 or not(-60<x<OW+60 and 0<y<OH): return
    lc=S.MISTAKE if col==RED else S.TEXT1
    w=cv.d.textlength(t,font=S.font("ui5",30))/2+24; cx=min(max(x,w+16),OW-w-16)
    ly=y+dy
    if 1150<ly<1370: ly=1130 if ly<1260 else 1390      # keep clear of the lower-third caption band
    ly=min(max(ly,520),1440)
    cv.d.line([(x,y),(cx,ly+23 if ly<y else ly-23)],fill=lc+(int(255*a),),width=3); cv.d.ellipse((x-6,y-6,x+6,y+6),fill=lc+(int(255*a),))
    S.arrow_label(cv.im,cx,ly,t[:1]+t[1:].lower() if t.isupper() else t,a)
# live text (v6+): headers, the big title and end-card credits are drawn on their own layer (LT) and logged in LIVE,
# so the Premiere project can carry them as editable text instead of baked pixels (env LIVE_TEXT=1)
LIVE_TEXT=os.environ.get("LIVE_TEXT")=="1"; LIVE={}; LT=[None]; TNOW=[0.]
def live(kind,*key):
    k=(kind,)+tuple(key); v=LIVE.setdefault(k,[TNOW[0],TNOW[0]]); v[0]=min(v[0],TNOW[0]); v[1]=max(v[1],TNOW[0])
def head(cv,t,sub=None,u=1.,bg=LIME,fg=BLACK,y=170):
    if u<=0: return
    live("header",t,sub or "","lime" if bg==LIME else "white")
    S.header((LT[0] or cv).im,t,sub,u,y=300,big_color=LIME if bg==LIME else WHITE)
def caption(cv,t):
    for a,b,x in CAPS:
        if a<=t<b: S.caption(cv.im,x)
LOGO=Image.open(os.path.join(os.path.dirname(S.__file__),"sum_logo_full.png")).convert("RGBA"); LOGO=LOGO.crop(LOGO.getbbox())
def logo(cv,cx,cy,w,a=1.):
    l=LOGO.resize((w,int(LOGO.height*w/LOGO.width)),Image.LANCZOS)
    if a<1: l.putalpha(l.getchannel("A").point(lambda v:int(v*a)))
    cv.im.alpha_composite(l,(int(cx-w/2),int(cy-l.height/2)))
def bigtext(cv,lines,u,y,s):
    e=ease(u/.15)
    if e>0:
        live("title",*[l for l,c in lines])
        S.title((LT[0] or cv).im,[l for l,c in lines],e,y=y+s*.55,colors=[c for l,c in lines],scale=1.25-.25*e)
def pos_of(car,T):
    k=int(T/DT); o=sorted(act,key=lambda i:-R[i]["D"][k]); return o.index(car)+1
def mistake(cv,n,title,t,a): head(cv,f"LỖI {n}",title,pop(t,a),RED,WHITE)
def fix(cv,sub,t,a): head(cv,"CÁCH SỬA",sub,pop(t,a))
def speedcard(cv,T,car,y=880,t=None,a0=None):
    """telemetry: speed + brake (red) / throttle (green) bars, each bar on its own row under its label"""
    v=at(car,T,"v"); b=at(car,T,"brk"); g=at(car,T,"gas")
    S.Card(40,y,320).text("Tốc độ",24,500,S.TEXT2).figure(f"{v:3.0f}".strip(),64,S.TEXT1,"km/h",24).cols(
        S.Stack().text("Phanh",20,500,S.TEXT2).bar(b,S.BRAKE),S.Stack().text("Ga",20,500,S.TEXT2).bar(g,S.THROTTLE)).draw(cv.im)
# ------------------------------------------------ per-shot overlays (t = output s, T = replay s)
def o_s02(cv,cam,t,T): head(cv,"SHANGHAI · TURN 1","Vòng 1",pop(t,V[2]))
def o_s03(cv,cam,t,T):
    u,dy=S.enter(t,V[3]+.3)
    if u:
        k=min(1,max(0,(t-V[3]-1.2)/1.4)); n=int(round(36*ease(k)))
        S.statcard(cv.im,120,360,840,"F1 2022–2023 · chặng có va chạm ở vòng đầu",f"{n}/44",f"{round(100*n/44)}% trong 44 chặng",
                   u,dy,S.ACCENT,fig_size=160,bar=n/44)
def o_s04(cv,cam,t,T):
    cv.d.rectangle((0,0,OW,OH),fill=(0,0,0,int(120*ease((t-C('s04_title'))/.4))))
    a=edit.TITLE
    if t>a: bigtext(cv,[("4 LỖI SAI",WHITE),("Ở TURN 1",LIME)],t-a,560,150)
def o_s05(cv,cam,t,T):
    mistake(cv,1,"Weaving · lạng lách trước Turn 1",t,V[5])
    if T<64.6: tag(cv,cam,15,T,"ĐỔI LINE LIÊN TỤC",RED,fg=WHITE)
    elif T<66.4: tag(cv,cam,15,T,"CHẠM XE BÊN CẠNH",RED,fg=WHITE)
    else: tag(cv,cam,15,T,"KHÓ ĐOÁN",RED,fg=WHITE)
def o_s06(cv,cam,t,T):
    fix(cv,"Giữ đội hình, qua Turn 1 rồi mới tấn công",t,V[6])
    tag(cv,cam,13,T,"GIỮ LINE" if T<77.6 else "QUA TURN 1 RỒI TẤN CÔNG",LIME)
def o_s07a(cv,cam,t,T): mistake(cv,2,"Overtake quá quyết liệt",t,V[7])
def o_s07b(cv,cam,t,T):
    mistake(cv,2,"Overtake quá quyết liệt",t,-1)
    if 193.0<T<196.2: tag(cv,cam,15,T,"LAO VÀO PHÍA TRONG",RED,fg=WHITE)
def o_s07c(cv,cam,t,T):
    mistake(cv,2,"Overtake quá quyết liệt",t,-1); tag(cv,cam,15,T,"MẤT LÁI, RA NGOÀI",RED,fg=WHITE)
def o_s08a(cv,cam,t,T): fix(cv,"Kiên nhẫn, thoát cua tốt hơn",t,V[8]); tag(cv,cam,26,T,"BÁM SAU",LIME)
def o_s08b(cv,cam,t,T):
    fix(cv,"Kiên nhẫn, thoát cua tốt hơn",t,-1)
    tag(cv,cam,26,T,"VƯỢT TRÊN ĐƯỜNG THẲNG" if T>234.0 else "THOÁT CUA TỐT HƠN",LIME)
def brakecard(cv,t,a):
    u,dy=S.enter(t,a)
    if not u: return
    S.Card(96,488,888).text("Tốc độ lúc bắt đầu phanh, Turn 1",28,500,S.TEXT2).cols(
        S.Stack().text("Vòng 1",24,400,S.TEXT2).figure("213",80,S.TEXT1,"km/h",24),
        S.Stack().text("Vòng bay",24,400,S.TEXT2).figure("254",80,S.TEXT2,"km/h",24)).rule().text(
        "−41 km/h so với vòng bay · trung vị cả đoàn, số liệu từ replay",24,400,S.TEXT2).draw(cv.im,u,dy)
def o_s09a(cv,cam,t,T):
    mistake(cv,3,"Không phán đoán được điểm phanh",t,V[9]); brakecard(cv,t,V[9]+.8); speedcard(cv,T,14)
def o_s09b(cv,cam,t,T):
    mistake(cv,3,"Không phán đoán được điểm phanh",t,-1)
    u,dy=S.enter(t,C('s09b_hit'))
    if u:
        S.Card(540,488,None,"m").text("Vòng 1: điểm phanh của cả đoàn trải dài 75 m",28,500,S.TEXT1).draw(cv.im,u,dy)
    speedcard(cv,T,14)
    if T>70.3: tag(cv,cam,14,T,"PHANH TRỄ",RED,fg=WHITE)
def o_s09c(cv,cam,t,T):
    mistake(cv,3,"Không phán đoán được điểm phanh",t,-1)
    if 70.3<T<71.8: tag(cv,cam,23,T,"BỊ ỦN TỪ PHÍA SAU",RED,fg=WHITE)
def o_s10(cv,cam,t,T): fix(cv,"Tập xuất phát ở mỗi trường đua mới",t,V[10]); speedcard(cv,T,18); 
def o_s11(cv,cam,t,T):
    mistake(cv,4,"Quá sợ Turn 1",t,V[11])
    if T>70.6: tag(cv,cam,12,T,"DẠT HẲN RA NGOÀI",RED,fg=WHITE)
def o_s12(cv,cam,t,T):
    fix(cv,"Quan sát, chọn khe hở, dứt khoát",t,V[12]); tag(cv,cam,27,T,"CHỌN KHE HỞ",LIME)
def o_s13(cv,cam,t,T):
    head(cv,"GIỮ ĐƯỜNG CHẠY",None,pop(t,V[13])); tag(cv,cam,0,T,"GIỮ LINE",LIME)
    u,dy=S.enter(t,V[13]+.8); p0=10; p=pos_of(0,T)
    if u:
        ch=f"+{p0-p} so với xuất phát (P{p0})" if p<p0 else f"xuất phát P{p0}"
        S.statcard(cv.im,300,440,480,"Vị trí hiện tại",f"P{p}",ch,u,dy,S.TEXT1,S.ACCENT if p<p0 else S.TEXT2,96)
def o_s14(cv,cam,t,T):
    u,dy=S.enter(t,ENDCARD)
    if u:
        cr=("Footage: Assetto Corsa replay","Track: Shanghai International Circuit"); S.endcard(cv.im,LOGO,(),u,dy=dy)
        for n,c in enumerate(cr): live("credit",c); S.ptext((LT[0] or cv).im,(120,200+n*44+dy),c,28,400,S.TEXT2,u)
OV=dict(s02_bunch=o_s02,s03_stat=o_s03,s04_title=o_s04,s05_weave=o_s05,s06_hold=o_s06,s07a_follow=o_s07a,s07b_dive=o_s07b,s07c_off=o_s07c,
 s08a_tow=o_s08a,s08b_pass=o_s08b,s09a_speed=o_s09a,s09b_hit=o_s09b,s09c_again=o_s09c,s10_clean=o_s10,s11_wide=o_s11,s12_gap=o_s12,s13_hold=o_s13,s14_end=o_s14)
LUTC=[int(255*min(1,max(0,((i/255)**1.12-.5)*1.06+.49))) for i in range(256)]*3
def reader(i,ss=0):
    p=subprocess.Popen(["ffmpeg","-v","error","-ss",str(ss),"-i",f"raw/{i}.mkv","-f","rawvideo","-pix_fmt","rgb24","-"],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    last=None
    while True:
        b=p.stdout.read(W0*H0*3)
        if len(b)==W0*H0*3: last=Image.frombytes("RGB",(W0,H0),b)
        yield last
SH={k:(a,b) for k,a,b in edit.SHOTS}
QA_LOG=[]
V=edit.VO; C=edit.start
ENDCARD=[a for a,b,x in CAPS if x.startswith('Nếu thấy hay')][0]-.2
EVENTS=[]   # (t, kind, text) onsets of cards / arrow labels for the SFX track
_prev=set()
def _paste(dst,L):
    """paste an RGBA layer only where it has pixels (same result as a full-frame paste, a fraction of the work)"""
    bb=L.getbbox(alpha_only=True)
    if bb: c=L.crop(bb); dst.paste(c,bb[:2],c)
def base(i,im):
    """raw 2560x1600 frame -> 9:16 output frame (crop, Lanczos resize, grade); runs in the prefetch thread"""
    geom(i); return im.crop((int(CX),TOP,int(CX+CW),BOTY)).resize((OW,OH),Image.LANCZOS).point(LUTC)
def render(i,t,T,im,cam,layers=False):
    """-> final frame; with layers=True also (clean footage, overlay RGBA, caption RGBA) for the Premiere project"""
    global _prev
    S.qa_reset(); geom(i); cam.at(T); f=im if im.size==(OW,OH) else base(i,im); cv=Cv(); cc=Cv()
    f=fx.apply(f,t)
    if i=="s14_end" and t>=ENDCARD: f=S.endcard_bg(f,S.enter(t,ENDCARD)[0])
    k=edit.OVK.get(i,i); lt=Cv(); LT[0]=lt; TNOW[0]=round(t,3)
    if k in OV: OV[k](cv,cam,t,T)
    LT[0]=None
    cur={(q[0],q[3] or "") for q in S.QA if q[0] in ("label","card")}
    cur={(a,b if a=="label" else str(sum(1 for q in S.QA if q[0]=="card"))) for a,b in cur}
    for e in cur-_prev: EVENTS.append((round(t,3),)+e)
    _prev=cur
    caption(cc,t)
    QA_LOG.extend((round(t,3),i)+tuple(map(str,v)) for v in S.qa_check())
    a,b=edit.MONTAGE; fl=Image.new("RGBA",(OW,OH),(0,0,0,0)); d=ImageDraw.Draw(fl)
    if a<=t<b and t-a<.12: d.rectangle((0,0,OW,OH),fill=(255,255,255,int(160*(1-(t-a)/.12))))
    fade=max(0,(t-edit.END+.5)/.5)
    if fade: d.rectangle((0,0,OW,OH),fill=(0,0,0,int(255*fade)))
    out=f.copy(); _paste(out,cv.im); _paste(out,lt.im); _paste(out,cc.im); _paste(out,fl)
    if not LIVE_TEXT: cv.im.alpha_composite(lt.im)          # no live text: bake it into the overlay layer as before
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
def _frames(i):
    """real captured frames only, 1:1 at 60 fps; pieces = hard cuts over AC render hitches (edit.PIECES)"""
    o0,o1=SH[i]; cam=Cam(i); t0=edit.t0(i); F0=round(o0*60); F1=round(o1*60); f=F0; acc=o0
    for a,b in edit.pieces(i,o0,o1):
        acc+=b-a; fe=min(F1,round(acc*60)) if b<edit.pieces(i,o0,o1)[-1][1] else F1; A=reader(i,a)
        for k in range(fe-f): yield (f+k)/60, t0+a+k/60, next(A), cam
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
    import hashlib; h=hashlib.sha1()
    for f in ("comp.py","fx.py","edit.py","caps.py","plan.py","proj.py","race.py","lap1.py","line.py","tel.py"):
        f=os.path.join(os.path.dirname(os.path.abspath(__file__)),f)
        if os.path.exists(f): h.update(open(f,"rb").read())
    for f in sorted(os.listdir("data")) if os.path.isdir("data") else []:   # race.pkl, voice spans ... (size + mtime)
        st=os.stat(os.path.join("data",f)); h.update(f"{f}:{st.st_size}:{st.st_mtime_ns}".encode())
    h.update(open(S.__file__,"rb").read())
    h.update(repr(sorted((k,repr(v)) for k,v in vars(edit).items() if k.isupper())).encode()); h.update(repr(CAPS).encode())
    for e in ("mkv","json"): st=os.stat(f"raw/{i}.{e}"); h.update(f"{st.st_size}:{st.st_mtime_ns}".encode())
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
        blank=Image.new("RGB",(W0,H0),(90,90,90)); rep={}; tot=0
        for i,o0,o1 in edit.SHOTS:
            if sys.argv[2:] and i not in sys.argv[2:]: continue
            if os.environ.get("QA_FULL")!="1" and fresh(i):   # the render already ran qa_check on every frame of these exact inputs
                rep[i]=json.load(open(f"qc/qa_{i}.json",encoding="utf8")); tot+=round((o1-o0)*60); continue
            cam=Cam(i); bl=base(i,blank)          # the blank frame's 9:16 crop once per shot, not per frame
            for f in range(round(o0*60),round(o1*60),int(os.environ.get("QA_STEP","1"))):
                t=f/60; render(i,t,edit.t0(i)+raw_at(i,t),bl,cam); tot+=1
            rep[i]=list(QA_LOG); QA_LOG.clear()
        json.dump(rep,open("qc/qa_overlays.json","w"),ensure_ascii=False,indent=0)
        n=sum(len(v) for v in rep.values()); print("QA frames",tot,"fails",n)
        for i,v in rep.items():
            if v: print(i,len(v),v[0],v[-1])
        sys.exit(1 if n else 0)
    if sys.argv[1:2]==["stills"]:
        os.makedirs("stills_v3",exist_ok=True)
        for x in map(float,sys.argv[2:]):
            i=[k for k,a,b in edit.SHOTS if a<=x<b][0]; r=raw_at(i,x)
            render(i,x,edit.t0(i)+r,next(reader(i,r)),Cam(i)).save(f"stills_v3/{x:06.2f}.jpg",quality=88)
    elif sys.argv[1:2]==["--worker"]:
        for i in sys.argv[2:]: render_shot(i)
    else:
        os.makedirs("seg",exist_ok=True); os.makedirs("qc",exist_ok=True)
        ids=sys.argv[1:] or [k for k,a,b in edit.SHOTS]
        if os.environ.get("FORCE")!="1":
            skip=[i for i in ids if fresh(i)]; ids=[i for i in ids if i not in skip]
            if skip: print(f"cached (inputs unchanged, not re-rendered): {len(skip)} shots",flush=True)
        writable(ids); J=max(1,min(int(os.environ.get("JOBS","4")),len(ids)))
        if J==1:
            for i in ids: render_shot(i)
        else:   # longest shots first, spread over J worker processes (each runs its own encoders)
            dur={k:b-a for k,a,b in edit.SHOTS}; B=[[] for _ in range(J)]; L=[0.]*J
            for i in sorted(ids,key=lambda k:-dur[k]): j=L.index(min(L)); B[j].append(i); L[j]+=dur[i]
            P=[subprocess.Popen([sys.executable,os.path.abspath(__file__),"--worker",*b]) for b in B if b]
            if any(p.wait() for p in P): sys.exit("comp: a render worker failed")
        if LIVE_TEXT: merge_live()

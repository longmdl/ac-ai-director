"""Drawing kit for overlays.py: cards, lime title boxes, labels that follow a car, marks painted on the road, driven lines, the delta bar, the gap graph.
All looks come from sum_style (docs/SUM_STYLE_GUIDE.md); every card goes through its overlay QA."""
import sys, json, os
import numpy as np
from PIL import Image, ImageDraw
import acd, proj, edit, facts, mapview, line as L, sum_style as S
from race import R, DT
from facts import F, N, PASS, CORNER, IN, A, AP, Z, TURN, delta, gap, t_at, norm, dbrake, dgas
from caps import CAPS, when
from timeline import BOT
OW,OH=1080,1920; H0=1600; TOP=40          # TOP: the capture markers sit in the top 40 px of a take
def geom(i):
    """the 9:16 window of a take (its width depends on the screen shape: 2560 for 16:10, 2844 for 16:9)"""
    global W0,CH,CW,CX,Z_,BOTY
    W0=width(i); BOTY=BOT.get(i,H0); CH=BOTY-TOP; CW=CH*9/16; CX=(W0-CW)/2; Z_=OH/CH
_W={}
def width(i):
    k=edit.RAW[i]
    if not os.path.exists(f"raw/{k}.json"): raise SystemExit(f"take {k} is not recorded yet (stage: record)")
    if k not in _W: _W[k]=json.load(open(f"raw/{k}.json")).get("w",2560)
    return _W[k]
def at(car,T,key="p"):
    a=R[car][key]; k=np.clip(T/DT,0,len(a)-2); i=int(k); return a[i]+(a[i+1]-a[i])*(k-i)
class Cv:
    def __init__(s): s.im=Image.new("RGBA",(OW,OH),(0,0,0,0)); s.d=ImageDraw.Draw(s.im)
def to_out(q): return (q-[CX,TOP])*Z_
class Cam:
    def __init__(s,i): j=json.load(open(f"raw/{edit.RAW[i]}.json")); s.a=np.array([r[1:] for r in j["tl"]])
    def at(s,T):
        a=s.a; v=np.array([np.interp(T,a[:,0],a[:,c]) for c in range(1,11)]); s.pos=v[:3]; s.c=proj.cam(v[:3],v[:3]+v[3:6],v[9],v[6:9]); return s
    def px(s,p): q,z=proj.px(s.c,p,W0); return to_out(q),z
def tag(cv,cam,car,T,t,mistake=False,dy=-120,a=1.,h=1.0): point(cv,cam,at(car,T)+[0,h,0],t,mistake,dy,a)
def point(cv,cam,p,t,mistake=False,dy=-120,a=1.,dx=0):
    """pointer line + dot + label for a world point; the label stays clear of the caption band and the screen edges"""
    q,z=cam.px(p); x,y=q[0]
    if a<=0 or z[0]<1 or not(-20<x<OW+20 and 0<y<OH): return
    lc=S.MISTAKE if mistake else S.TEXT1; w=cv.d.textlength(t,font=S.font("ui5",30))/2+24; cx=min(max(x+dx,w+16),OW-w-16); ly=y+dy
    if 1130<ly<1390: ly=1110 if ly<1260 else 1410
    ly=min(max(ly,560),1500)
    cv.d.line([(x,y),(cx,ly+23 if ly<y else ly-23)],fill=lc+(int(255*a),),width=3); cv.d.ellipse((x-6,y-6,x+6,y+6),fill=lc+(int(255*a),)); S.arrow_label(cv.im,cx,ly,t,a)
def road(s,lat=0.):
    """world point on the road at lap distance s; lat -1..1 = outside edge..inside edge of the corner"""
    s=s%L.LEN; lat=lat*IN; i=int(np.argmin(abs(L.S-s))); d=L.FW[i]*(s-L.S[i]); return L.POS[i]+d+L.RT[i]*(lat*(L.SR[i] if lat>0 else L.SL[i]))
def poly(cv,cam,P,col,a,w=None):
    """world polyline (w = line width px) or filled polygon, clipped at the camera plane"""
    q,z=cam.px(np.array(P)); 
    if w is None:
        if (z>1).all(): lay=Image.new("RGBA",(OW,OH),(0,0,0,0)); ImageDraw.Draw(lay).polygon([tuple(map(float,v)) for v in q],fill=col+(int(a*255),)); cv.im.alpha_composite(lay)
        return
    run=[]
    for v,d in list(zip(q,z))+[(None,-1)]:
        if d>1 and -400<v[0]<OW+400 and -400<v[1]<OH+400: run.append(tuple(map(float,v)))
        else:
            if len(run)>1: cv.d.line(run,fill=col+(int(a*255),),width=w,joint="curve")
            run=[]
def mark(cv,cam,s,t,mistake=False,a=1.,side=-1,dy=-150,width=1.0,dx=0,hi=.96):
    """a stripe painted across the road at lap distance s + its label"""
    if a<=0: return
    poly(cv,cam,[road(s,-.96),road(s,hi),road(s+width,hi),road(s+width,-.96)],S.MISTAKE if mistake else S.TEXT1,.85*a)
    best=None                                   # pointer goes to the part of the stripe that is on screen, preferred side first
    for la in sorted(np.linspace(-.9,min(.9,hi),13),key=lambda v:abs(v-side*.8)):
        q,z=cam.px(road(s+width/2,la)); x,y=q[0]
        if z[0]>1 and 70<x<OW-70 and 60<y<1700: best=la; break
    if best is not None: point(cv,cam,road(s+width/2,best),t,mistake,dy,a,dx)
# ---- the locked view from above (map_cam): driven line behind the car, a ring around it, name tags and marks, all labels towards the inside of the corner
GOOD=S.ACCENT; BAD=S.MISTAKE; REF=S.TEXT1
def trail(cv,cam,car,T,T0,col,w=6,a=.9):
    """the line the car has really driven since replay time T0, ending at the car"""
    if T<=T0+.05: return
    P=np.array([at(car,x)+[0,.05,0] for x in np.append(np.arange(T0,T,.05),T)]); poly(cv,cam,P,(0,0,0),.35*a,w+5); poly(cv,cam,P,col,a,w)
def ring(cv,cam,car,T,col,rad=32):
    q,z=cam.px(at(car,T)); x,y=q[0]
    if -40<x<OW+40 and -40<y<OH+40: cv.d.ellipse((x-rad-2,y-rad-2,x+rad+2,y+rad+2),outline=(0,0,0,110),width=9); cv.d.ellipse((x-rad,y-rad,x+rad,y+rad),outline=col[:3]+(255,),width=5)
def lab(cv,p,c,t,col=REF,a=1.):
    """label centred at c with a pointer line to the screen point p"""
    if a<=0: return
    w=cv.d.textlength(t,font=S.font("ui5",30))/2+24; x=min(max(c[0],w+16),OW-w-16); y=min(max(c[1],560),1110); dx,dy=p[0]-x,p[1]-y
    e=(x+(w if dx>0 else -w),y) if abs(dx)>w and abs(dy)<60 else (min(max(p[0],x-w+20),x+w-20),y+(23 if dy>0 else -23))
    cv.d.line([tuple(p),e],fill=col[:3]+(int(255*a),),width=3); cv.d.ellipse((p[0]-6,p[1]-6,p[0]+6,p[1]+6),fill=col[:3]+(int(255*a),)); S.arrow_label(cv.im,x,y,t,a)
def _in(p,far,side=0,gap=(150,34)):
    v=np.array(mapview.MID)-p; v=v/max(1.,np.linalg.norm(v)); n=np.array([-v[1],v[0]]); return v,p+v*[far+40,far*.75]+n*side*np.array(gap)
def mtag(cv,cam,car,T,t,col,a=1.,side=0,far=170):
    """name tag of a car; side -1/+1 puts the tags of two cars next to each other"""
    p=cam.px(at(car,T))[0][0]
    if not(0<p[0]<OW and 0<p[1]<OH): return
    v,c=_in(p,far,side); lab(cv,[float(k) for k in p+v*34],[float(k) for k in c],t,col,a)
def stripe(cv,cam,s,t,col,a,far=150,away=None,width=.9):
    """a line painted across the road at lap distance s; its label sits `far` px towards the inside of the corner, pushed away from the mark at `away` metres"""
    if a<=0: return
    poly(cv,cam,[road(s,-.96),road(s,.96),road(s+width,.96),road(s+width,-.96)],col,.95*a); p=cam.px(road(s+width/2,.96))[0][0]; v,c=_in(p,far)
    if away is not None: d=p-cam.px(road(away+width/2,.96))[0][0]; c=c+d/max(1.,np.linalg.norm(d))*[130,34]
    lab(cv,[float(k) for k in p],[float(k) for k in c],t,col,a)
def seen(role,s,T): return fadeT(T,float(t_at(role,s)))     # fades in when that pass reaches that point of the lap
def fadeT(T,T0,d=.25): return S.ease_out((T-T0)/d)
# live text (Premiere): header/title words + end-card credits are logged; the lime box itself stays in the overlay layer (BX)
LIVE_TEXT=os.environ.get("LIVE_TEXT")=="1"; LIVE={}; LT=[None]; BX=[None]; TNOW=[0.]
def live(kind,*key):
    k=(kind,)+tuple(key); v=LIVE.setdefault(k,[TNOW[0],TNOW[0]]); v[0]=min(v[0],TNOW[0]); v[1]=max(v[1],TNOW[0])
def boxed(cv,kind,lines,t,a,y,size,sub=None):
    al,k=S.box_enter(t,a)
    if al<=0: return
    live(kind,*lines,*([sub or ""] if kind=="header" else [])); x0,y0,x1,y1=S.boxed_title(LT[0].im,lines,al,y=y,size=size,scale=k,sub=sub)
    bw,bh=(x1-x0)*k,(y1-y0)*k; box,(mx,my)=S.title_box(bw,bh)
    if al<1: box=box.copy(); box.putalpha(box.getchannel("A").point(lambda v:int(v*al)))
    BX[0].im.alpha_composite(box,(int(round(OW/2-bw/2-mx)),int(round(y-bh/2-my))))
def head(cv,t,a,big,sub=None): boxed(cv,"header",[big],t,a,300,110,sub)
def caption(cv,t):
    for a,b,x in CAPS:
        if a<=t<b: S.caption(cv.im,x)
LOGO=Image.open(acd.LOGO or os.path.join(os.path.dirname(S.__file__),"sum_logo_full.png")).convert("RGBA"); LOGO=LOGO.crop(LOGO.getbbox())
CY=230   # top edge of every data card
def card(t,a,label,fig,unit=None,change=None,col=S.TEXT1,w=600):
    u,dy=S.enter(t,a); c=S.Card(OW/2,CY,w,"m").text(label,28,500,S.TEXT2).figure(fig,96,col,unit,30)
    if change: c.text(change,28,400,S.TEXT2)
    return c,u,dy
def show(cv,*k,**kw): c,u,dy=card(*k,**kw); c.draw(cv.im,u,dy)
def two(cv,t,a,label,A,B,w=840):
    u,dy=S.enter(t,a); st=lambda q:S.Stack().text(q[0],26,400,S.TEXT2).figure(q[1],80,q[3] if len(q)>3 else S.TEXT1,q[2],26)
    S.Card(OW/2,CY,w,"m").text(label,28,500,S.TEXT2).cols(st(A),st(B)).draw(cv.im,u,dy)
def pill(cv,t,a,text): u,dy=S.enter(t,a); S.Card(OW/2,CY,None,"m").text(text,32,500,S.TEXT1).draw(cv.im,u,dy)
def telemetry(cv,t,a,T,car):
    u,dy=S.enter(t,a); v=at(car,T,"v")
    S.Card(OW/2,CY,480,"m").text("Tốc độ",26,500,S.TEXT2).figure(f"{v:.0f}",88,S.TEXT1,"km/h",28).cols(
        S.Stack().text("Phanh",24,500,S.TEXT2).bar(at(car,T,"brk"),S.BRAKE),S.Stack().text("Ga",24,500,S.TEXT2).bar(at(car,T,"gas"),S.THROTTLE)).draw(cv.im,u,dy)
def vn(v,n=1):
    """number the Vietnamese way with its sign: +0,3"""
    return ("+" if round(v,n)>0 else "−" if round(v,n)<0 else "")+f"{abs(v):.{n}f}".replace(".",",")
def dec(v): return 1 if abs(v)>=.15 else 2      # decimals for a gap in seconds
class Graph(S.Card):
    """card with one graph row: x = lap distance through the section, y = gap to the fastest pass (up = slower)"""
    PH=250; LANE=40; GUT=150
    def plot(s,upto,marks): s.rows.append(("plot",upto,marks)); return s
    def _h(s,r,w): return s.PH+s.LANE if r[0]=="plot" else super()._h(r,w)
    def draw(s,img,alpha=1.0,dy=0):
        if alpha<=0: return
        x,y,w=s.x-s.w/2,s.y+dy,s.w; h=s.height(w-2*S.PAD)+2*S.PAD; S._cid[0]+=1; cid=S._cid[0]; S.panel(img,(x,y,x+w,y+h),alpha); S.qa_add("card",(x,y,x+w,y+h),cid)
        y+=S.PAD; x+=S.PAD; w-=2*S.PAD; d=ImageDraw.Draw(img); R0=s.rows
        for r in R0:
            hh=s._h(r,w)
            if r[0]!="plot": s.rows=[r]; S.Stack.draw(s,img,x,y,w,alpha,cid); y+=hh+S.GAP; continue
            gx,gw=x+s.GUT,w-s.GUT; X=lambda q:gx+(q-A)/(Z-A)*gw; Y=lambda v:y+s.PH/2-v/GMAX*(s.PH/2); al=lambda c,f=1.:tuple(c[:3])+(int(255*alpha*f),)
            d.line([(gx,Y(0)),(gx+gw,Y(0))],fill=al(S.TEXT3),width=2)
            for q,txt,anc in r[2]:
                d.line([(X(q),y),(X(q),y+s.PH)],fill=al(S.TEXT3,.55),width=2); b=y+s.PH+34; d.text((X(q),b),txt,font=S.font("ui",24),fill=al(S.TEXT2),anchor=anc+"s"); S.qa_add("text",d.textbbox((X(q),b),txt,font=S.font("ui",24),anchor=anc+"s"),cid,txt)
            k=QS<=r[1]; P=[(X(q),Y(v)) for q,v in zip(QS[k],QD[k])]
            if len(P)>1: d.line(P,fill=al(S.MISTAKE),width=6,joint="curve")       # red: it is the loss of the pass with the mistake
            if P: px,py=P[-1]; d.ellipse((px-10,py-10,px+10,py+10),fill=al(S.TEXT1))
            for txt,yy in (("Chậm hơn",y+24),("Nhanh hơn",y+s.PH-6)): d.text((x,yy),txt,font=S.font("ui",24),fill=al(S.TEXT2),anchor="ls"); S.qa_add("text",d.textbbox((x,yy),txt,font=S.font("ui",24),anchor="ls"),cid,txt)
            S.qa_add("bar",(gx,y,gx+gw,y+s.PH),cid); S.qa_add("row",(x,y,x+w,y+hh),cid); y+=hh+S.GAP
        s.rows=R0
QS=np.arange(A,Z+1,3.); QD=delta("slow",QS); GMAX=max(.12,float(np.abs(QD).max())*1.15)
def graph(cv,t,a,upto,label="Xe vào nhanh thua lượt nhanh nhất"):
    """how much the slow pass loses to the best one, drawn up to lap distance `upto`. The label says WHOSE loss it is: the car in the picture may be the other one"""
    u,dy=S.enter(t,a); v=float(np.interp(upto,QS,QD))
    Graph(OW/2,CY,888,"m").text(label,28,500,S.TEXT2).figure(vn(v,2 if GMAX<.3 else 1),88,S.TEXT1,"giây",28).plot(upto,[(AP,"Apex","m"),(Z,"Cuối đoạn thẳng","r")]).draw(cv.im,u,dy)
GAPMAX=facts.gap_scale()
def delta_bar(cv,t,a,T,role,ref,label):
    """the house delta graphic: the pass in the picture against a named reference pass, at the place on the track where the car is now.
    Green to the right = ahead, red to the left = behind, the time difference beside it. label says what it is compared with"""
    u,dy=S.enter(t,a); S.delta_bar(cv.im,gap(role,ref,min(Z-1,max(A,dist(PASS[role][0],T)))),label,u,dy,CY,scale=GAPMAX)
def dist(car,T): return float(norm(at(car,T,"s")))
def fade(t,a,d=.25): return S.ease_out((t-a)/d)
def driven(role,s0=None,s1=None,lift=.05):
    """the line a car really drove, as world points on the road"""
    c=PASS[role][0]; s0=CORNER["turn"]-70 if s0 is None else s0; s1=CORNER["exit"]+85 if s1 is None else s1
    return np.array([at(c,float(t_at(role,s)))+[0,lift,0] for s in np.arange(s0,s1,2.)])
def lines(cv,cam,t,a,pairs):
    """draw driven lines from time a on: pairs = [(role, label, mistake?)]"""
    u=S.ease_out((t-a)/1.6)
    for role,label,bad in pairs:
        P=_DR.setdefault(role,driven(role)); n=max(2,int(u*len(P))); poly(cv,cam,P[:n],S.MISTAKE if bad else S.TEXT1,.95,7)
    for k,(role,label,bad) in enumerate(pairs):
        P=_DR[role]; i=min(int(u*len(P))-1,int((CORNER["apex" if not bad else "turn"]+20-CORNER["turn"]+70)/2)); point(cv,cam,P[max(0,i)],label,bad,-330 if bad else 300,S.ease_out((t-a-1.3)/.18),0 if bad else 120)
_DR={}
def endcard(cv,t,a,credits):
    u,dy=S.enter(t,a)
    if u:
        S.endcard(cv.im,LOGO,(),u,dy=dy)
        for n,c in enumerate(credits): live("credit",c); S.ptext(LT[0].im,(120,200+n*44+dy),c,28,400,S.TEXT2,u)
C=edit.start; V=edit.VO                         # C("c05") = when a clip starts, V[3] = when section 3 starts speaking

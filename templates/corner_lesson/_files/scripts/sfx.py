"""Editing SFX, synthesised here (no third-party samples, so no licence to clear):
whoosh on every section transition, hit on the title and section headers,
soft pop when a card or an arrow label appears. Never car sounds. -> sfx.wav (48 kHz stereo) + sfx_list.json"""
import acd, numpy as np, json, os, wave, edit, fx
os.makedirs("audio",exist_ok=True)
SR=48000; N=int(edit.END*SR); rng=np.random.default_rng(7)
def lp(x,fc):
    """time-varying 2-pole lowpass; fc array (Hz) per sample"""
    a=1-np.exp(-2*np.pi*np.asarray(fc)/SR); y=np.zeros_like(x); z1=z2=0.0
    for i in range(len(x)):
        z1+=a[i]*(x[i]-z1); z2+=a[i]*(z1-z2); y[i]=z2
    return y
def db(v): return 10**(v/20)
def whoosh(pre=.45,post=.32,big=False):
    n=int((pre+post)*SR); t=np.arange(n)/SR; c=pre
    env=np.where(t<c,(t/c)**2.2,np.exp(-(t-c)/(.09 if not big else .14)))
    fc=np.where(t<c,300+3700*(t/c)**2,800+3200*np.exp(-(t-c)/.08))
    x=lp(rng.standard_normal(n),fc)-0.6*lp(rng.standard_normal(n),fc*.25)
    x=x*env; x/=np.abs(x).max()+1e-9; pan=np.clip(t/(pre+post),0,1)          # sweeps left -> right with the whip
    return np.stack([x*np.cos(pan*np.pi/2),x*np.sin(pan*np.pi/2)],1)*1.3, c
def hit(sub=1.0):
    n=int(.9*SR); t=np.arange(n)/SR
    f=42+48*np.exp(-t/.07); ph=2*np.pi*np.cumsum(f)/SR; body=np.sin(ph)*np.exp(-t/.28)*sub
    click=lp(rng.standard_normal(n),np.full(n,3500.))*np.exp(-t/.012)*2.2
    snap=lp(rng.standard_normal(n),np.full(n,900.))*np.exp(-t/.06)*0.8
    x=body+click+snap; x/=np.abs(x).max(); return np.stack([x,x],1),0.0
def pop():
    n=int(.09*SR); t=np.arange(n)/SR; f=1900-700*np.minimum(t/.03,1); x=np.sin(2*np.pi*np.cumsum(f)/SR)*np.minimum(t/.002,1)*np.exp(-t/.028)
    x/=np.abs(x).max(); return np.stack([x,x],1),0.0
def riser(d=1.6):
    n=int(d*SR); t=np.arange(n)/SR; u=t/d
    x=lp(rng.standard_normal(n),400+6000*u**2)*u**2.5
    tone=np.sin(2*np.pi*np.cumsum(180+620*u**2)/SR)*u**3*.35
    y=x/np.abs(x).max()+tone; y/=np.abs(y).max(); return np.stack([y,y],1),d
out=np.zeros((N+SR,2)); LIST=[]
def place(snd,t,level,name):
    s,off=snd; p=int((t-off)*SR); a=max(0,-p); m=max(0,min(len(s),len(out)-p)-a)
    if m<=0: return
    out[p+a:p+a+m]+=s[a:a+m]*db(level); LIST.append(dict(t=round(t,3),sfx=name,level_dbfs=level))
for c,k in fx.TRANS: place(whoosh(big=k=="leak"),c,-11 if k=="leak" else -13,f"whoosh ({k} transition)")
LT=[(e["key"][0],e["t0"],e["key"][1]) for e in json.load(open("qc/live_text.json",encoding="utf8"))]      # titles, headers, end card as comp.py drew them
hits=[(t,f"hit: {k} {x}") for k,t,x in LT if k in ("title","header")]+[(t,"hit: end card") for t in sorted(t for k,t,x in LT if k=="credit")[:1]]
for t,nm in hits: place(hit(0.9),t,-12,nm)
busy=[c for c,k in fx.TRANS]+[t for t,n in hits]; last=-9
ev=[]
for i,a,b in edit.SHOTS:
    ev+=json.load(open(f"qc/events_{i}.json",encoding="utf8"))      # every shot must have its event log
ev.sort()
for t,kind,txt in ev:
    if any(abs(t-b)<.35 for b in busy) or t-last<.6 or t<.1: continue
    place(pop(),t,-24 if kind=="label" else -21,f"pop: {'arrow label '+txt if kind=='label' else 'card appears'}"); last=t
x=np.clip(out[:N],-1,1)
with wave.open("audio/sfx.wav","wb") as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x*32767).astype(np.int16).tobytes())
json.dump(sorted(LIST,key=lambda d:d["t"]),open("audio/sfx_list.json","w",encoding="utf8"),ensure_ascii=False,indent=0)
print("sfx events",len(LIST),"peak",round(20*np.log10(np.abs(x).max()),1))

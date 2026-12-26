"""v5 section transitions, matched to the SUM reference reels (directional whip smear; warm light-leak flash).
Pixel effects on the frames around a cut only: every frame stays the real captured frame at its own time
(no retiming, no blending of two shots, no extra frames)."""
import numpy as np, edit
from PIL import Image
W=0.15            # whip half-length (s) each side of the cut: 9 frames out + 9 frames in
LEAK=0.30         # light-leak half-length (s)
def _sections():
    out=[]
    for n in (2,4,5,7,9,11,13,14):          # intro->body, ->title, ->Lỗi 1, ->Lỗi 2, ->Lỗi 3, ->Lỗi 4, ->takeaway, ->end
        c=edit.SECT[n]; out.append((round(c,4),"leak" if n in (2,13) else "whip"))
    return out
TRANS=_sections()
def active(t):
    for c,k in TRANS:
        if abs(t-c)<=(LEAK if k=="leak" else W)+1e-9: return c,k
    return None
def _hblur(a,L):
    if L<2: return a
    L=int(L); p=np.pad(a,((0,0),(L,L),(0,0)),mode="edge").astype(np.float32); c=np.cumsum(p,axis=1)
    return ((c[:,2*L:]-c[:,:-2*L])/(2*L))[:, :a.shape[1]]
def apply(f,t):
    """f: PIL RGB footage frame at output time t -> PIL RGB with the transition effect"""
    a=active(t)
    if not a: return f
    c,k=a; u=(t-c)/(LEAK if k=="leak" else W); s=max(0.0,1-abs(u))          # 0 far .. 1 at the cut
    x=np.asarray(f).astype(np.float32); Wd=x.shape[1]
    if k=="whip" or k=="leak":
        e=s*s if k=="whip" else 0.6*s*s
        shift=int((-1 if u<0 else 1)*e*0.28*Wd)                                # outgoing leaves left, incoming arrives from the right
        if shift:                                                               # shift with mirrored edges (no wrap seam)
            idx=np.arange(Wd)+(shift if u<0 else -shift); idx=np.abs(idx); idx=np.where(idx>=Wd,2*Wd-2-idx,idx); x=x[:,idx]
        x=_hblur(x,e*90)
    if k=="leak":                                                               # warm orange->pink wash, brightest on the cut, plus a short white peak
        h,w=x.shape[:2]; yy,xx=np.mgrid[0:h:8,0:w:8]
        g=np.exp(-(((xx-w*0.8)/(w*0.7))**2+((yy-h*0.25)/(h*0.55))**2))
        g=np.asarray(Image.fromarray((g*255).astype(np.uint8)).resize((w,h),Image.BILINEAR)).astype(np.float32)/255
        col=np.array([255,140,60],np.float32)*(1-g[...,None])+np.array([255,110,170],np.float32)*g[...,None]
        al=(0.85*s*s)*(0.35+0.65*g)[...,None]
        x=x*(1-al)+col*al*1.0+ (x*al*0.4)
        x=x+255*max(0,(s-0.8)/0.2)*0.35
    return Image.fromarray(np.clip(x,0,255).astype(np.uint8))
if __name__=="__main__": print(TRANS)

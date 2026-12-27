"""Track geometry from the AI line of the project's track: positions, lap distance, edges."""
import struct, os, numpy as np, acd
A=acd.fast_lane()
if not os.path.isfile(A): raise SystemExit(f"track line not found: {A}\ncheck track= and layout= in project.ini, and ac_root (python pipeline/tools/doctor.py)")
b=open(A,"rb").read(); n=struct.unpack_from("<4i",b)[1]
P=np.frombuffer(b,np.dtype([("p","<f4",3),("l","<f4"),("id","<i4")]),n,16)
o=16+20*n; n2=struct.unpack_from("<i",b,o)[0]
X=np.frombuffer(b,np.dtype([("f","<f4",18)]),n2,o+4)["f"]
POS=P["p"].astype(float); S=P["l"].astype(float); SL=X[:,5].astype(float); SR=X[:,6].astype(float); LEN=S[-1]+np.linalg.norm(POS[-1]-POS[0])
FW=np.roll(POS,-1,0)-np.roll(POS,1,0); FW[:,1]=0; FW/=np.linalg.norm(FW,axis=1)[:,None]
RT=np.stack([-FW[:,2],0*FW[:,0],FW[:,0]],1)   # side vector; sign checked below
class _TT:
    def query(self,q):
        X=POS[:,[0,2]].astype(np.float32); K=20; Y=X[::K]; q=np.nan_to_num(q).astype(np.float32); o=np.empty(len(q),int); m=len(X)
        for a in range(0,len(q),4000):
            Q=q[a:a+4000]; j=((Q[:,None]-Y[None])**2).sum(2).argmin(1)*K
            I=(j[:,None]+np.arange(-K,K+1))%m; o[a:a+4000]=I[np.arange(len(Q)),((X[I]-Q[:,None])**2).sum(2).argmin(1)]
        return None,o
_T=_TT()
def proj(p):
    """-> s (m along lap), lateral offset (m, + along RT) from the AI line, index"""
    d,i=_T.query(p[:,[0,2]]); q=p-POS[i]; return S[i]+(q*FW[i]).sum(1), (q*RT[i]).sum(1), i
CUR=None
def curvature():
    """signed curvature (1/m) on the lap, smoothed over ~25 m; + = turning towards RT"""
    global CUR
    if CUR is None:
        h=np.unwrap(np.arctan2((np.roll(FW,-1,0)*RT).sum(1),(np.roll(FW,-1,0)*FW).sum(1))); ds=np.gradient(S); ds[ds<.05]=.05
        w=max(3,int(25/np.median(np.diff(S)))); k=np.hanning(w); k/=k.sum(); c=h/ds; CUR=np.convolve(np.pad(c,w,mode="wrap"),k,"same")[w:-w]
    return CUR

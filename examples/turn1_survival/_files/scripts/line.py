import struct, numpy as np
from scipy.spatial import cKDTree
import acd; A=acd.fast_lane()   # <AC root>/content/tracks/<track>/<layout>/ai/fast_lane.ai, from project.ini
b=open(A,"rb").read(); n=struct.unpack_from("<4i",b)[1]
P=np.frombuffer(b,np.dtype([("p","<f4",3),("l","<f4"),("id","<i4")]),n,16)
o=16+20*n; n2=struct.unpack_from("<i",b,o)[0]
X=np.frombuffer(b,np.dtype([("f","<f4",18)]),n2,o+4)["f"]
POS=P["p"].astype(float); S=P["l"].astype(float); SL=X[:,5].astype(float); SR=X[:,6].astype(float); LEN=S[-1]+np.linalg.norm(POS[-1]-POS[0])
FW=np.roll(POS,-1,0)-np.roll(POS,1,0); FW[:,1]=0; FW/=np.linalg.norm(FW,axis=1)[:,None]
RT=np.stack([-FW[:,2],0*FW[:,0],FW[:,0]],1)   # side vector; sign checked below
_T=cKDTree(POS[:,[0,2]])
def proj(p):
    """-> s (m along lap), lateral offset (m, + along RT) from the AI line, index"""
    d,i=_T.query(p[:,[0,2]]); q=p-POS[i]; return S[i]+(q*FW[i]).sum(1), (q*RT[i]).sum(1), i

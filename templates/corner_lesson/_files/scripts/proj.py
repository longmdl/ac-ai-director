import numpy as np
W,H=2560,1600
def cam(pos,look,fov,up=(0,1,0)):
    pos=np.array(pos,float); f=np.array(look,float)-pos; f/=np.linalg.norm(f); u=np.array(up,float); u-=f*u.dot(f); u/=np.linalg.norm(u)
    return pos,f,u,np.cross(u,f),fov
SGN=-1
def px(c,p,W=W):
    """world points (n,3) -> full-frame pixels (n,2), depth"""
    pos,f,u,r,fov=c; q=np.atleast_2d(p)-pos; z=q@f; k=(H/2)/np.tan(np.radians(fov)/2)
    return np.stack([W/2+SGN*k*(q@r)/z, H/2-k*(q@u)/z],1), z

from replay import *
import json
C=json.load(open("data/cars.json",encoding="utf8"))
def load(i):
    c=C[i]; p=f(c,0,"<f4",3).astype(float); n=len(p)
    R=raw(c)
    spd=np.gradient(p,DT,axis=0); s=np.linalg.norm(spd,axis=1)*3.6
    ker=np.hanning(9); ker/=ker.sum(); s=np.convolve(np.where(s>400,np.nan_to_num(0),s),ker,"same")
    return dict(p=p,v=s,gas=np.array(R[:,244])/255,brk=np.array(R[:,245])/255,gear=np.array(R[:,234]).astype(int),
        steer=f(c,212,"<f2").astype(float),lap=np.array(R[:,252]).astype(int),cur=f(c,220,"<u4").astype(int),
        last=f(c,224,"<u4").astype(int),best=f(c,228,"<u4").astype(int),t=np.arange(n)*DT, w=f(c,20,"<f4",12).reshape(n,4,3))

from lap1 import *
import sys
T0,T1=float(sys.argv[1]),float(sys.argv[2])
a,b=int(T0/DT),int(T1/DT)
P=np.stack([R[i]['p'][a:b] for i in act],1)   # n,cars,3
V=np.gradient(P,axis=0); hd=V[:,:,[0,2]]; hd/=np.linalg.norm(hd,axis=2,keepdims=True)+1e-9
ev=[]
for k in range(0,b-a,2):
    tree=cKDTree(P[k][:,[0,2]])
    for x,y in tree.query_pairs(5.0):
        d=P[k,y,[0,2]]-P[k,x,[0,2]]; f=hd[k,x]; lon=d@f; latd=d[0]*(-f[1])+d[1]*f[0]
        if abs(lon)<4.4 and abs(latd)<2.05: ev.append((round(t[a+k],2),act[x],act[y],round(float(lon),1),round(float(latd),1)))
# drift angle vs track dir, off track
out=[]
for j,i in enumerate(act):
    s=R[i]['s'][a:b]; lat=R[i]['lat'][a:b]
    idx=L._T.query(P[:,j][:,[0,2]])[1]
    fw=L.FW[idx][:,[0,2]]; ang=np.degrees(np.arccos(np.clip((hd[:,j]*fw).sum(1),-1,1)))
    v=R[i]['v'][a:b]
    sl,sr=L.SL[idx],L.SR[idx]
    off=(lat>sr+0.5)|(lat<-sl-0.5)
    for k in np.where(((ang>35)&(v>15))|off)[0][::10]:
        out.append((round(t[a+k],1),i,'ang',int(ang[k]),'off' if off[k] else '', round(float(lat[k]),1),round(float(sl[k]),1),round(float(sr[k]),1),round(float(s[k])),int(v[k])))
import collections
# cluster contacts
cl=collections.defaultdict(list)
for e in ev: cl[(e[1],e[2])].append(e[0])
print("CONTACT/OVERLAP pairs (time span, n):")
for (x,y),ts in sorted(cl.items(),key=lambda kv:kv[1][0]):
    print(f"  {x:2d}-{y:2d}  {ts[0]:7.2f}-{ts[-1]:7.2f}  n={len(ts)}  s={int(R[x]['s'][int(ts[0]/DT)])}")
print("SPIN/OFF samples:")
for o in out: print(" ",o)

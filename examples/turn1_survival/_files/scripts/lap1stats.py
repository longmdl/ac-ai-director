from lap1 import *
def posmap(T): return {i:n+1 for n,i in enumerate(pos_at(int(T/DT)))}
P60,P70,P95,P130=posmap(60),posmap(69),posmap(95),posmap(130)
print("car  grid  p@69 p@95 p@130 | run-to-T1 lat: range, reversals | lap1 brake s,v | flying brake s,v (median) | min v T1")
for i in grid:
    r=R[i]; a=int(58.3/DT); b=a+int(25/DT)
    seg=np.arange(a,b); s=r['s'][seg]
    run=seg[(s>200)&(s<455)&(r['D'][seg]<1000)]
    lat=r['lat'][run]
    from scipy.ndimage import uniform_filter1d
    ls=uniform_filter1d(lat.astype(float),15); dl=np.diff(ls); sg=np.sign(dl[np.abs(dl)>0.01]); rev=int((np.diff(sg)!=0).sum()) if len(sg) else 0
    lap1=seg[(s>380)&(s<700)&(r['D'][seg]<1200)]
    bk=lap1[r['brk'][lap1]>0.3]
    b1=(int(r['s'][bk[0]]),int(r['v'][bk[0]])) if len(bk) else None
    # flying laps: all later passes through s 380-700
    fl=[]
    t=np.arange(len(r['s']))*DT
    allk=np.where((r['s']>380)&(r['s']<700)&(r['brk']>0.3)&(t>200))[0]
    if len(allk):
        starts=allk[np.concatenate([[True],np.diff(allk)>300])]
        fl=[(r['s'][k],r['v'][k]) for k in starts]
    fm=(int(np.median([x[0] for x in fl])),int(np.median([x[1] for x in fl]))) if fl else None
    vmin=int(r['v'][lap1].min()) if len(lap1) else None
    print(f"{i:3d} {P60[i]:4d} {P70[i]:5d} {P95[i]:4d} {P130[i]:5d} | {np.ptp(lat) if len(lat) else 0:5.1f} {rev:3d} | {b1} | {fm} n={len(fl)} | {vmin}")

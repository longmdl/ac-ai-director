from lap1 import *
import pickle
# race order by D every 0.3 s from 60 s; record swaps between pairs with |gap| small
step=10; ks=np.arange(int(60/DT),N-1,step)
D=np.stack([R[i]['D'][ks] for i in act],1)
Ss=np.stack([R[i]['s'][ks] for i in act],1)
Pp=np.stack([R[i]['p'][ks] for i in act],1)
out=[]
for x in range(len(act)):
    for y in range(len(act)):
        if x==y: continue
        d=D[:,x]-D[:,y]   # x ahead of y if >0
        sw=np.where((d[:-1]<0)&(d[1:]>=0)&(np.abs(d[1:])<15))[0]   # x passes y
        for k in sw:
            # skip passes where y was stopped / far off
            vy=R[act[y]]['v'][ks[k]]; vx=R[act[x]]['v'][ks[k]]
            dist=np.linalg.norm(Pp[max(0,k-20):k+20,x]-Pp[max(0,k-20):k+20,y],axis=1).min()
            out.append((round(ks[k]*DT,1),act[x],act[y],int(Ss[k,x]),int(vx),int(vy),round(float(dist),1)))
out.sort()
pickle.dump(out,open("data/passes.pkl","wb"))
for o in out:
    if o[4]>40 and o[5]>40: print(o)

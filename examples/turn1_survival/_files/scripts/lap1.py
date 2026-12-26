from race import *
import line as L
from scipy.spatial import cKDTree
N=len(R[0]['s']); t=np.arange(N)*DT
k58=int(58/DT)
act=[i for i in R if R[i]['v'][k58:k58+int(30/DT)].max()>100 and 0<R[i]['s'][k58]<340]
grid=sorted(act,key=lambda i:-R[i]['s'][k58])
print("race cars",len(act)); print("grid (front first):",[(i,C[i]['driver'][:10],round(float(R[i]['s'][k58]))) for i in grid])
def pos_at(k):
    return sorted(act,key=lambda i:-R[i]['D'][k])

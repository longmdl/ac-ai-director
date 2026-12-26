"""Retake shots with stutter (AC max step > 45 ms or sync spread > 80 ms); keep the best of up to N takes."""
import sys, shutil, re, subprocess
def score(l):
    m=re.search(r"distinct (\d+)/(\d+) sync spread p5-95 (\d+) ms, AC max step (\d+)",l)
    return int(m[1])/int(m[2]) - max(0,int(m[4])-35)/100 - max(0,int(m[3])-50)/400
best={}
for l in open("qc/record.log",encoding="utf8"):
    if "distinct" in l: best[l.split()[0]]=(score(l),l.strip())
todo=[k for k,(s,l) in best.items() if score(l)<0.55 or int(re.search(r"max step (\d+)",l)[1])>45]
N=int(sys.argv[1]) if len(sys.argv)>1 else 3
print("retake",todo,flush=True)
for i in todo:
    for e in("mkv","wav","json"): shutil.copy(f"raw/{i}.{e}",f"raw/best_{i}.{e}")
    for n in range(N):
        l=subprocess.run([sys.executable,"record.py",i],capture_output=True,text=True,encoding="utf8").stdout.strip().splitlines()
        l=[x for x in l if "distinct" in x]
        if l and score(l[-1])>best[i][0]:
            best[i]=(score(l[-1]),l[-1])
            for e in("mkv","wav","json"): shutil.copy(f"raw/{i}.{e}",f"raw/best_{i}.{e}")
        if int(re.search(r"max step (\d+)",best[i][1])[1])<=40: break
    for e in("mkv","wav","json"): shutil.copyfile(f"raw/best_{i}.{e}",f"raw/{i}.{e}")
    print(best[i][1],flush=True)
print("DONE")

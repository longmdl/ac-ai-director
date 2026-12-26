"""Find AC hitches in a raw take from the video itself: frames identical to the previous one (full-res centre crop).
usage: python scripts/freeze.py <raw dir> <id> [a b]   -> prints frozen runs of >=3 frames (>=50 ms at 60 fps)"""
import sys, numpy as np, subprocess
d,i=sys.argv[1],sys.argv[2]; a=float(sys.argv[3]) if len(sys.argv)>3 else 0; b=float(sys.argv[4]) if len(sys.argv)>4 else 99
W,H=960,600
r=subprocess.run(["ffmpeg","-v","error","-ss",str(a+.25),"-t",str(b-a),"-i",f"{d}/{i}.mkv","-vf",f"crop=1280:800:640:400,scale={W}:{H},format=gray","-f","rawvideo","-"],capture_output=True).stdout
f=np.frombuffer(r,np.uint8).reshape(-1,H,W).astype(np.int16); dd=np.abs(np.diff(f,axis=0)).mean((1,2))
med=np.median(dd); runs=[]; k=0
for n,v in enumerate(list(dd)+[99]):
    if v<max(.02,med*.03): k+=1
    else:
        if k>=2: runs.append((round(a+(n-k)/60,2),k+1))
        k=0
print(i,"frames",len(f),"median diff",round(med,2),"frozen runs (t, frames)",runs)

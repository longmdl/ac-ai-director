"""Real-time OBS recording of shots (AC plays at 1x, its own sound). -> raw/<id>.mkv + raw/<id>.wav (0.25 s handles) + raw/<id>.json (pose per replay time)"""
import sys
from lib import *; import importlib; plan=importlib.import_module(os.environ.get("PLAN","plan"))
HANDLE=.25; GX,GY,GW,GH=map(int,os.environ.get("CAP_GEOM","0,0,2560,1600").split(","));   # game rect inside the OBS frame (letterboxed capture: CAP_GEOM=128,80,2304,1440; see docs/GRAPHICS_SETTINGS.md)
os.makedirs("raw",exist_ok=True)
def bits(f):
    row=f.mean(0); n=14; v=[row[int(GW*(i+.3)/n):int(GW*(i+.7)/n)].mean() for i in range(n)][::-1]   # quads run right to left
    return None if v[0]<128 else sum((x>128)<<i for i,x in enumerate(v[1:]))-1
def rec(i):
    s=plan.S[i]; K.focus_ac(); u=ctypes.windll.user32; u.SetCursorPos(u.GetSystemMetrics(0)//2,u.GetSystemMetrics(1)//3); time.sleep(.3)
    g=json.load(open(f"qc/{i}_gates.json")); assert all(g[k]=="PASS" for k in("CAMCHECK","EYECHECK","FLYCHECK")),(i,g)
    b=set(glob.glob("obs/*.mkv")); K.press(0x7C); time.sleep(1.5)
    d=run(s,s["t0"],s["t1"],marker=True,live=True,preroll=1.5); time.sleep(.7); K.press(0x7D); time.sleep(2.5)
    new=sorted(set(glob.glob("obs/*.mkv"))-b)
    if not new: raise SystemExit("OBS wrote no file")
    src=new[-1]; N=round((s["t1"]-s["t0"])*60)
    o=subprocess.run(["ffmpeg","-v","error","-i",src,"-vf",f"crop={GW}:20:{GX}:{GY+4},format=gray","-f","rawvideo","-"],capture_output=True).stdout
    fr=np.frombuffer(o,np.uint8).reshape(-1,20,GW); first={}
    for n,f in enumerate(fr):
        k=bits(f)
        if k is not None and 0<=k<N and k not in first: first[k]=n
    est=np.array([n/60-k/60 for k,n in first.items()]); t0=float(np.median(est))
    subprocess.run(["ffmpeg","-v","error","-y","-ss",f"{t0+.004:.4f}","-i",src,"-frames:v",str(N),"-vf",f"crop={GW}:{GH}:{GX}:{GY},scale=2560:1600:flags=lanczos","-an","-c:v","libx264","-preset","fast","-crf","13","-pix_fmt","yuv420p",f"raw/{i}.mkv"],check=True)
    subprocess.run(["ffmpeg","-v","error","-y","-ss",f"{t0-HANDLE:.4f}","-i",src,"-t",f"{N/60+2*HANDLE:.4f}","-vn","-ac","2","-ar","48000","-c:a","pcm_s16le",f"raw/{i}.wav"],check=True)
    json.dump(dict(t0=s["t0"],n=N,tl=d["timeline"]),open(f"raw/{i}.json","w")); os.remove(src)
    with wave.open(f"raw/{i}.wav") as w: a=np.frombuffer(w.readframes(10**9),np.int16)/32768
    tl=np.array([x[1] for x in d["timeline"]]); 
    print(i,f"distinct {len(first)}/{N} sync spread p5-95 {np.ptp(np.percentile(est,[5,95]))*1000:.0f} ms, AC max step {np.diff(tl).max()*1000:.0f} ms, audio {20*np.log10(a.std()+1e-9):.1f} dB, fg {K.fg()}",flush=True)
if __name__=="__main__":
    for i in sys.argv[1:] or list(plan.S): rec(i)

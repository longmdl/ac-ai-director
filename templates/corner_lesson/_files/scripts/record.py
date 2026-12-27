"""Real-time OBS recording of shots (AC plays at 1x, its own sound). -> raw/<id>.mkv + raw/<id>.wav (0.25 s handles) + raw/<id>.json (pose per replay time)"""
import sys
from lib import *; import importlib; plan=importlib.import_module(os.environ.get("PLAN","plan"))
HANDLE=.25; os.makedirs("raw",exist_ok=True)
def geometry(src):
    """where the game picture sits inside the OBS frame (x, y, w, h), measured from the black borders. CAP_GEOM=x,y,w,h overrides."""
    if os.environ.get("CAP_GEOM"): return tuple(map(int,os.environ["CAP_GEOM"].split(",")))
    w,h=map(int,subprocess.run(["ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=width,height","-of","csv=p=0",src],capture_output=True,text=True).stdout.strip().split(",")[:2])
    o=subprocess.run(["ffmpeg","-v","error","-ss","1","-i",src,"-vf","fps=4,format=gray","-frames:v","40","-f","rawvideo","-"],capture_output=True).stdout; m=np.frombuffer(o,np.uint8); m=m[:len(m)//(w*h)*w*h].reshape(-1,h,w)
    if not len(m): return 0,0,w,h
    m=m.max(0)>28; x=np.nonzero(m.mean(0)>.03)[0]; y=np.nonzero(m.mean(1)>.03)[0]
    if not len(x) or not len(y): raise SystemExit(f"the recording {src} is black: is OBS capturing acs.exe? (docs/OBS_SETUP.md)")
    L,R,T,B=int(x[0]),w-1-int(x[-1]),int(y[0]),h-1-int(y[-1]); L=R=min(L,R); T=B=min(T,B)          # the picture is centred; a dark edge on one side is not a border
    L,T=(L if L>6 else 0),(T if T>6 else 0); return L,T,(w-2*L)//2*2,(h-2*T)//2*2
def bits(f,GW):
    row=f.mean(0); n=14; v=[row[int(GW*(i+.3)/n):int(GW*(i+.7)/n)].mean() for i in range(n)][::-1]   # quads run right to left
    return None if v[0]<128 else sum((x>128)<<i for i,x in enumerate(v[1:]))-1
def rec(i):
    s=plan.S[i]; K.focus_ac(); u=ctypes.windll.user32; u.SetCursorPos(u.GetSystemMetrics(0)//2,u.GetSystemMetrics(1)//3); time.sleep(.3)
    g=json.load(open(f"qc/{i}_gates.json")) if os.path.exists(f"qc/{i}_gates.json") else sys.exit(f"{i}: run  python scripts/gates.py {i}  first"); import edit; bad=edit.blocked(i,g)
    if bad: raise SystemExit(f"{i}: camera gate failed in a part the edit uses ({'; '.join(bad)}): move the camera in plan.py and run gates.py {i} again")
    b=set(glob.glob("obs/*.mkv")); K.press(0x7C); time.sleep(1.5)
    d=run(s,s["t0"],s["t1"],marker=True,live=True,preroll=1.5); time.sleep(.7); K.press(0x7D); time.sleep(2.5)
    new=sorted(set(glob.glob("obs/*.mkv"))-b)
    if not new: raise SystemExit("OBS wrote no file into _files/obs: is OBS running with the AI_Director profile, and does its recording path point here? (python pipeline/tools/session.py start <project>)")
    src=new[-1]; GX,GY,GW,GH=geometry(src); OW=round(1600*GW/GH/2)*2; N=round((s["t1"]-s["t0"])*60)
    o=subprocess.run(["ffmpeg","-v","error","-i",src,"-vf",f"crop={GW}:20:{GX}:{GY+4},format=gray","-f","rawvideo","-"],capture_output=True).stdout
    fr=np.frombuffer(o,np.uint8).reshape(-1,20,GW); first={}
    for n,f in enumerate(fr):
        k=bits(f,GW)
        if k is not None and 0<=k<N and k not in first: first[k]=n
    if len(first)<N*.2: raise SystemExit(f"{i}: only {len(first)} of {N} frame markers were readable in {src} (kept). Check that OBS shows AC full picture with nothing on top, game area {GX},{GY},{GW},{GH}")
    est=np.array([n/60-k/60 for k,n in first.items()]); t0=float(np.median(est))
    subprocess.run(["ffmpeg","-v","error","-y","-ss",f"{t0+.004:.4f}","-i",src,"-frames:v",str(N),"-vf",f"crop={GW}:{GH}:{GX}:{GY},scale={OW}:1600:flags=lanczos","-an","-c:v","libx264","-preset","fast","-crf","13","-pix_fmt","yuv420p",f"raw/{i}.mkv"],check=True)
    subprocess.run(["ffmpeg","-v","error","-y","-ss",f"{t0-HANDLE:.4f}","-i",src,"-t",f"{N/60+2*HANDLE:.4f}","-vn","-ac","2","-ar","48000","-c:a","pcm_s16le",f"raw/{i}.wav"],check=True)
    json.dump(dict(t0=s["t0"],n=N,w=OW,car=s["car"],tl=d["timeline"]),open(f"raw/{i}.json","w")); os.remove(src)
    with wave.open(f"raw/{i}.wav") as w: a=np.frombuffer(w.readframes(10**9),np.int16)/32768
    tl=np.array([x[1] for x in d["timeline"]]); 
    print(i,f"distinct {len(first)}/{N} sync spread p5-95 {np.ptp(np.percentile(est,[5,95]))*1000:.0f} ms, AC max step {np.diff(tl).max()*1000:.0f} ms, audio {20*np.log10(a.std()+1e-9):.1f} dB, fg {K.fg()}",flush=True)
if __name__=="__main__":
    for i in sys.argv[1:] or list(plan.S): rec(i)

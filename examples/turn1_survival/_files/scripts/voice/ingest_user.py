"""Ingest the user's own voice-over: voice/user_raw/01.wav .. 14.wav (any audio format, one file per script line,
retakes allowed inside a file) -> voice/takes_user/L{n}_v1.wav + speech.json + stt/L{n}_v1.json.
Per file: transcribe (faster-whisper, word times) -> keep the LAST full read of the line (retakes before it are dropped)
-> cap pauses longer than 0.6 s to 0.6 s -> clean (high-pass 80 Hz, light FFT denoise, gentle compression, de-harsh)
-> loudness about -16.5 LUFS (limiter at -1.5 dBFS). Then run with VOICE_DIR=voice/takes_user: edit.py / caps.py / vo3.py / comp.py / sfx.py / mix3.py / deliver2.py.
usage: <voice-env python> voice/ingest_user.py [line numbers]"""
import os, sys, glob, json, subprocess, difflib, numpy as np
from faster_whisper import WhisperModel
HERE=os.path.abspath("voice"); ROOT=os.path.abspath(".")   # run from _files
RAW=os.environ.get("VO_RAW",os.path.join(HERE,"user_raw")); OUT=os.environ.get("VO_OUT",os.path.join(HERE,"takes_user")); os.makedirs(os.path.join(OUT,"stt"),exist_ok=True)
SC=[l.strip() for l in open(os.path.join(ROOT,"docs/script.txt"),encoding="utf8") if l.strip()]
SR=48000; m=WhisperModel("large-v3",device="cpu",compute_type="int8")
def norm(w): return "".join(ch for ch in w.lower() if ch.isalnum())
def rd(p): return np.frombuffer(subprocess.run(["ffmpeg","-v","error","-i",p,"-ac","1","-ar",str(SR),"-f","f32le","-"],capture_output=True).stdout,np.float32).copy()
def words(p):
    segs,_=m.transcribe(p,language="vi",word_timestamps=True,beam_size=5,vad_filter=True)
    return [dict(w=w.word.strip(),s=w.start,e=w.end) for s in segs for w in s.words]
sp=json.load(open(os.path.join(OUT,"speech.json"))) if os.path.exists(os.path.join(OUT,"speech.json")) else {}
want=[int(a) for a in sys.argv[1:]] or range(1,len(SC)+1)
for n in want:
    src=[p for p in glob.glob(os.path.join(RAW,f"{n:02d}.*"))+glob.glob(os.path.join(RAW,f"{n}.*"))]
    if not src: print("missing",n); continue
    x=rd(src[0]); W=words(src[0]); ref=[norm(w) for w in SC[n-1].split()]; got=[norm(w["w"]) for w in W]
    # last full read: the last place where the first 3 words of the line start a match that covers most of the line
    starts=[k for k in range(len(got)) if difflib.SequenceMatcher(None,got[k:k+3],ref[:3]).ratio()>.6] or [0]
    k0=starts[-1]
    for k in reversed(starts):
        r=difflib.SequenceMatcher(None,got[k:k+len(ref)+3],ref).ratio()
        if r>.75: k0=k; break
    seg=W[k0:]; a=max(0,int((seg[0]["s"]-.08)*SR)); b=min(len(x),int((seg[-1]["e"]+.25)*SR))
    keep=[(a,b)]; cut=[]
    for u,v in zip(seg,seg[1:]):                                   # cap long pauses at 0.6 s
        if v["s"]-u["e"]>.6: cut.append((int((u["e"]+.3)*SR),int((v["s"]-.3)*SR)))
    y=x[a:b]; off=a
    for c0,c1 in reversed(cut): y=np.concatenate([y[:c0-off],y[c1-off:]])
    os.makedirs(os.path.join(OUT,"raw"),exist_ok=True)                       # same edit, no processing (Premiere "raw voice" track)
    subprocess.run(["ffmpeg","-v","error","-y","-f","f32le","-ar",str(SR),"-ac","1","-i","-","-c:a","pcm_s16le",os.path.join(OUT,"raw",f"L{n}_v1.wav")],input=y.astype(np.float32).tobytes())
    if os.environ.get("RAW_ONLY"): print(n,"raw only"); continue
    tmp=os.path.join(OUT,f"_L{n}.f32"); y.astype(np.float32).tofile(tmp); dst=os.path.join(OUT,f"L{n}_v1.wav")
    af="highpass=f=80,afftdn=nr=10:nf=-50,deesser=i=0.4,acompressor=threshold=-22dB:ratio=3:attack=8:release=120:makeup=2,equalizer=f=6500:t=q:w=2:g=-2,loudnorm=I=-19:TP=-2:LRA=9"
    subprocess.run(["ffmpeg","-v","error","-y","-f","f32le","-ar",str(SR),"-ac","1","-i",tmp,"-af",af,"-ar",str(SR),dst]); os.remove(tmp)
    # then up to about -16.5 LUFS (where the Fish voice sat in the mix) with a -1.5 dBFS peak limiter
    I=float([l for l in subprocess.run(["ffmpeg","-hide_banner","-i",dst,"-af","ebur128","-f","null","-"],capture_output=True,text=True).stderr.splitlines() if l.strip().startswith("I:")][-1].split()[1])
    subprocess.run(["ffmpeg","-v","error","-y","-i",dst,"-af",f"volume={-16.5-I:.2f}dB,alimiter=limit=0.84:attack=3:release=60:level=disabled,aresample={SR}","-c:a","pcm_s16le",dst+".tmp.wav"]); os.replace(dst+".tmp.wav",dst)
    z=rd(dst); e=np.sqrt(np.convolve(z**2,np.ones(480)/480,"same")); idx=np.where(e>.01)[0]
    sp[str(n)]=[round(idx[0]/SR,3),round(idx[-1]/SR,3)]
    json.dump(words(dst),open(os.path.join(OUT,"stt",f"L{n}_v1.json"),"w",encoding="utf8"),ensure_ascii=False,default=float)
    print(n,"kept from word",k0,"of",len(W),"pauses capped",len(cut),"length",round(len(z)/SR,2))
json.dump(sp,open(os.path.join(OUT,"speech.json"),"w"))

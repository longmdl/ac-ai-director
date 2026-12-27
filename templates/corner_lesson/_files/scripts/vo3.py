"""narration track: each take of edit.VOICE_DIR (the user's cleaned voice, or Fish) placed at edit.VO -> voice.wav + voice_spans.json.
If VOICE_DIR/raw/ exists (user voice), the same edit unprocessed -> ../premiere_media/audio/voice_raw.wav (muted reference track)."""
import os
import acd, numpy as np, subprocess, wave, json, edit
if not edit.words.READY: raise SystemExit("no voice yet: make the clips first (docs/SCRIPT_GUIDE.md)")
os.makedirs("audio",exist_ok=True); os.makedirs("data",exist_ok=True)
SR=48000
def build(src,dst):
  N=int((edit.END+1)*SR); out=np.zeros((N,2)); spans={}
  for n,(on,off) in edit.SP.items():
    b=subprocess.run(["ffmpeg","-v","error","-i",f"{src}/L{n}_v1.wav","-ac","2","-ar",str(SR),"-f","f32le","-"],capture_output=True).stdout
    x=np.frombuffer(b,np.float32).reshape(-1,2).astype(float); a=int(max(0,on-.05)*SR); e=min(len(x),int((off+.2)*SR)); y=x[a:e].copy()
    f=int(.02*SR); y[:f]*=np.linspace(0,1,f)[:,None]; y[-f:]*=np.linspace(1,0,f)[:,None]
    p=int((edit.VO[n]-(on-a/SR))*SR); out[p:p+len(y)]+=y; spans[str(n)]=[edit.VO[n],round(edit.VO[n]+off-on,3)]   # take time `on` lands exactly at VO[n] (also when on<.05 clamps a to 0)
  with wave.open(dst,"wb") as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(out[:int(edit.END*SR)],-1,1)*32767).astype(np.int16).tobytes())
  return spans
def tame(p,ceil):
    """gentle peak limiter (5 ms look-ahead, 60 ms release) on the few loudest syllables, so the mix and the Premiere stems reach -16 LUFS without clipping"""
    subprocess.run(["ffmpeg","-v","error","-y","-i",p,"-af",f"apad=pad_dur=1,alimiter=limit={10**(ceil/20):.4f}:attack=5:release=60:level=false:latency=1","-t",str(edit.END),"-ar",str(SR),"audio/_v.wav"],check=True); os.replace("audio/_v.wav",p)
json.dump(build(edit.VOICE_DIR,"audio/voice.wav"),open("data/voice_spans.json","w")); tame("audio/voice.wav",-8.6); print("voice ok",edit.END)
if os.path.isdir(f"{edit.VOICE_DIR}/raw"):
    os.makedirs("../premiere_media/audio",exist_ok=True); build(f"{edit.VOICE_DIR}/raw","../premiere_media/audio/voice_raw.wav"); print("raw voice ok")

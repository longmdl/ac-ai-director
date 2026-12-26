"""final.mp4, cut15.mp4, captions.srt, 720p previews"""
import subprocess, sys, os, edit, numpy as np, wave, enc
from concurrent.futures import ThreadPoolExecutor
from caps import CAPS
ff=lambda *a:subprocess.run(["ffmpeg","-v","error","-y",*a],check=True)
NV=enc.name()=="nvenc"   # ENCODER=x264 keeps the old CPU encodes
fv=lambda *a:subprocess.run([enc.ffmpeg(),"-v","error","-y",*a],check=True)
open("seg/list.txt","w").write("".join(f"file '{i}.mkv'\n" for i,a,b in edit.SHOTS))
X=["-c:v","libx264","-preset","slow","-pix_fmt","yuv420p","-color_primaries","bt709","-color_trc","bt709","-colorspace","bt709","-movflags","+faststart","-c:a","aac","-b:a","256k"]
# MANDATORY gates (motion lint, voice QA / timeline lint) run while the final encodes into a temp file; nothing is delivered
# (the temp file is removed) unless both pass
G=[subprocess.Popen([sys.executable,"scripts/motion_lint.py"]),subprocess.Popen([sys.executable,"scripts/voice_qa.py","deliver"])]
TMP="seg/final_tmp.mp4"
XA=["-movflags","+faststart","-c:a","aac","-b:a","256k"]
try:
    if NV: fv("-f","concat","-safe","0","-i","seg/list.txt","-i","audio/mix.wav","-map","0:v","-map","1:a",*enc.video_args("final"),*XA,TMP)
    else: ff("-f","concat","-safe","0","-i","seg/list.txt","-i","audio/mix.wav","-map","0:v","-map","1:a","-crf","17","-maxrate","24M","-bufsize","48M",*X,TMP)
except subprocess.CalledProcessError: [g.wait() for g in G]; raise
lint,vqa=[g.wait() for g in G]
if lint or vqa:
    os.remove(TMP)
    sys.exit("deliver2: "+("motion lint failed (held/retimed frames, see qc/motion_lint.json)" if lint else "voice QA failed (see qc/voice_qa_deliver.json)")+", nothing delivered")
os.replace(TMP,"../final.mp4")
# 15 s cut: hook + montage, then the question and the title card (VO muted after "này?")
A=(0,edit.SECT[2]); B=(edit.VO[4]-.12,edit.TITLE+1.2); QEND=edit.QEND+.1   # question, then 1.2 s of the title card
SR=48000
def rd(p):
    with wave.open(p) as w: a=np.frombuffer(w.readframes(10**9),np.int16).reshape(-1,w.getnchannels())/32768; return a if a.shape[1]==2 else np.repeat(a,2,1)
bed=rd("audio/bed.wav"); vo=rd("audio/voice.wav")
def seg(a,b,vend=None):
    x=bed[int(a*SR):int(b*SR)].copy(); v=vo[int(a*SR):int(b*SR)].copy()
    if vend: k=int((vend-a)*SR); v[k:]=0; v[k-480:k]*=np.linspace(1,0,480)[:,None]
    env=np.convolve(np.abs(v[:,0]),np.ones(4800)/4800,"same"); duck=1-0.6*np.clip(env/0.03,0,1)
    return x*duck[:,None]+v
au=np.concatenate([seg(*A),seg(*B,QEND)])
with wave.open("seg/cut15.wav","wb") as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(au,-1,1)*32767).astype(np.int16).tobytes())
f=f"[0:v]trim={A[0]}:{A[1]},setpts=PTS-STARTPTS[v0];[0:v]trim={B[0]}:{B[1]},setpts=PTS-STARTPTS,fade=t=out:st={B[1]-B[0]-0.35:.2f}:d=0.35[v1];[v0][v1]concat=n=2:v=1:a=0[v];[1:a]loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[a]"
import os; os.makedirs("deliverables/previews",exist_ok=True)
prev=lambda n:fv("-i",f"{'../' if n=='final' else 'deliverables/'}{n}.mp4","-vf","scale=720:-2",*enc.video_args("preview"),"-movflags","+faststart","-c:a","aac","-b:a","128k",f"deliverables/previews/{n}_720p.mp4") if NV else ff("-i",f"{'../' if n=='final' else 'deliverables/'}{n}.mp4","-vf","scale=720:-2","-c:v","libx264","-crf","28","-maxrate","800k","-bufsize","1600k","-preset","slow","-pix_fmt","yuv420p","-movflags","+faststart","-c:a","aac","-b:a","128k",f"deliverables/previews/{n}_720p.mp4")
P=ThreadPoolExecutor(2); pf=P.submit(prev,"final")   # the final's preview encodes while cut15 is made
if NV: fv("-i","../final.mp4","-i","seg/cut15.wav","-filter_complex",f,"-map","[v]","-map","[a]",*enc.video_args("final"),*XA,"deliverables/cut15.mp4")
else: ff("-i","../final.mp4","-i","seg/cut15.wav","-filter_complex",f,"-map","[v]","-map","[a]","-crf","17","-r","60",*X,"deliverables/cut15.mp4")
ts=lambda t:f"{int(t//3600):02}:{int(t//60%60):02}:{int(t%60):02},{int(round(t%1*1000))%1000:03}"
open("deliverables/captions.srt","w",encoding="utf8").write("\n".join(f"{i+1}\n{ts(a)} --> {ts(min(b,CAPS[i+1][0]) if i+1<len(CAPS) else b)}\n{x.replace('|',chr(10))}\n" for i,(a,b,x) in enumerate(CAPS)))
prev("cut15"); pf.result()
print("done")

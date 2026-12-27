"""Finished files: ../final.mp4, deliverables/cut15.mp4 (15 s cut), deliverables/captions.srt, 720p previews.
The shot sense check, the motion lint and the voice QA run first and nothing is delivered while one fails."""
import acd, subprocess, sys, os, edit, numpy as np, wave, enc
from caps import CAPS
FF=enc.ffmpeg(); run=lambda *a:subprocess.run([FF,"-v","error","-y",*a],check=True)
AUD=["-movflags","+faststart","-c:a","aac","-b:a","256k"]; os.makedirs("deliverables/previews",exist_ok=True)
def main():
    miss=[i for i,a,b in edit.SHOTS if not os.path.exists(f"seg/{i}.mkv")]
    if miss: sys.exit(f"deliver: not rendered yet: {miss} (python scripts/comp.py)")
    if subprocess.run([sys.executable,os.path.join(acd.HOME,"pipeline","tools","shot_review.py"),".","status","final"]).returncode:
        sys.exit("deliver: this cut has no passing shot sense check. acd review <project> pack final, new sub-agent, check final (docs/SHOT_REVIEW.md)")
    open("seg/list.txt","w").write("".join(f"file '{i}.mkv'\n" for i,a,b in edit.SHOTS)); TMP="seg/final_tmp.mp4"
    G=[subprocess.Popen([sys.executable,"scripts/motion_lint.py"]),subprocess.Popen([sys.executable,"scripts/voice_qa.py","deliver"])]
    try: run("-f","concat","-safe","0","-i","seg/list.txt","-i","audio/mix.wav","-map","0:v","-map","1:a",*enc.video_args("final"),*AUD,TMP)
    finally: lint,vqa=[g.wait() for g in G]
    if lint or vqa:
        os.remove(TMP); sys.exit("deliver: "+("motion lint failed (qc/motion_lint.json)" if lint else "voice QA failed (qc/voice_qa_deliver.json)")+", nothing delivered")
    os.replace(TMP,"../final.mp4"); cut15(); prev=lambda n,src:run("-i",src,"-vf","scale=720:-2",*enc.video_args("preview"),"-movflags","+faststart","-c:a","aac","-b:a","128k",f"deliverables/previews/{n}_720p.mp4")
    prev("final","../final.mp4"); prev("cut15","deliverables/cut15.mp4")
    ts=lambda t:f"{int(t//3600):02}:{int(t//60%60):02}:{int(t%60):02},{int(round(t%1*1000))%1000:03}"
    open("deliverables/captions.srt","w",encoding="utf8").write("\n".join(f"{i+1}\n{ts(a)} --> {ts(min(b,CAPS[i+1][0]) if i+1<len(CAPS) else b)}\n{x.replace('|',chr(10))}\n" for i,(a,b,x) in enumerate(CAPS)))
    print("delivered ../final.mp4, deliverables/cut15.mp4, captions.srt, previews")
def cut15():
    """one continuous piece from the start up to timeline.CUT15 plus a short tail. The voice stops in a pause, and the tail is drawn again without the caption of the words that are cut."""
    import comp; from PIL import Image
    SR=48000; Q=edit.QMUTE; n=round(min(15,Q+1.0,edit.END)*60); L=n/60; F=.35; off=min([a for a,b,x in CAPS if a>=Q-.3]+[L]); A=min(n,int(off*60))
    def rd(p):
        with wave.open(p) as w: a=np.frombuffer(w.readframes(10**9),np.int16).reshape(-1,w.getnchannels())/32768; return a if a.shape[1]==2 else np.repeat(a,2,1)
    x=rd("audio/bed.wav")[:int(L*SR)].copy(); v=rd("audio/voice.wav")[:len(x)].copy(); k=int(Q*SR); v[k:]=0; v[k-480:k]*=np.linspace(1,0,480)[:,None]; x=x[:len(v)]
    y=x*(1-.6*np.clip(np.convolve(np.abs(v[:,0]),np.ones(4800)/4800,"same")/.03,0,1))[:,None]+v
    with wave.open("seg/cut15.wav","wb") as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(y,-1,1)*32767).astype(np.int16).tobytes())
    r=subprocess.Popen(["ffmpeg","-v","error","-i","../final.mp4","-frames:v",str(max(1,A)),"-f","rawvideo","-pix_fmt","rgb24","-"],stdout=subprocess.PIPE)
    w=subprocess.Popen([FF,"-v","error","-y","-f","rawvideo","-s","1080x1920","-r","60","-pix_fmt","rgb24","-i","-","-i","seg/cut15.wav","-map","0:v","-map","1:a","-af",f"afade=t=out:st={L-F:.2f}:d={F},loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000",*enc.video_args("final"),*comp.S.FFMPEG_TAGS,"-pix_fmt","yuv420p",*AUD,"deliverables/cut15.mp4"],stdin=subprocess.PIPE)
    B=1080*1920*3; k=0
    def put(im):
        nonlocal k
        u=max(0,(k/60-(L-F))/F)
        w.stdin.write((Image.blend(im,Image.new("RGB",im.size),min(1,u)) if u else im).tobytes()); k+=1
    while k<A: b=r.stdout.read(B); assert len(b)==B; put(Image.frombytes("RGB",(1080,1920),b))
    r.kill(); cap=comp.caption; comp.caption=lambda cv,t: cap(cv,t) if t<off else None
    for i,a,b in edit.SHOTS:
        if round(b*60)<=k or k>=n: continue
        for t,T,im,cam in comp.frames(i):
            if k>=n: break
            if round(t*60)>=k: put(comp.render(i,t,T,im,cam).convert("RGB"))
    comp.caption=cap; w.stdin.close()
    if w.wait() or comp.QA_LOG: sys.exit(f"15 s cut failed ({comp.QA_LOG[:2]})")
if __name__=="__main__": main(); sys.stdout.flush(); os._exit(0)      # _exit: a decoder thread may still be waiting on frames nobody needs

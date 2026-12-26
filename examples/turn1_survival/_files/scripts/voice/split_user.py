"""Split one long user voice-over recording into script lines: voice/user_raw/NN.wav (uncleaned, with a 0.3 s margin).
Transcribe with word times, align each script line in order; when a line was read more than once, keep the LAST good read
(that starts before the next line). Writes voice/user_raw/split.json for the report."""
import sys, os, json, subprocess, difflib
from faster_whisper import WhisperModel
HERE=os.path.abspath("voice"); ROOT=os.path.abspath("."); RAW=os.environ.get("VO_RAW",os.path.join(HERE,"user_raw")); os.makedirs(RAW,exist_ok=True)   # run from _files
src=sys.argv[1]; SC=[l.strip() for l in open(os.path.join(ROOT,"docs/script.txt"),encoding="utf8") if l.strip()]
NUM={"1":"một","2":"hai","3":"ba","4":"bốn","36":"ba mươi sáu","44":"bốn mươi bốn"}
def norm(w): return "".join(ch for ch in w.lower() if ch.isalnum())
m=WhisperModel("large-v3",device="cpu",compute_type="int8")
segs,_=m.transcribe(src,language="vi",word_timestamps=True,beam_size=5,vad_filter=False)   # VAD dropped the quieter opening lines
W=[dict(w=w.word.strip(),s=w.start,e=w.end) for s in segs for w in s.words]
json.dump(W,open(os.path.join(RAW,"source_words.json"),"w",encoding="utf8"),ensure_ascii=False,default=float)
G=[norm(w["w"]) for w in W]; G=["" if g in ("turn","tên","thân","trên","tuân","chênh") else g for g in G]
def refw(n): return [y for x in SC[n].replace("–"," ").split() for y in NUM.get(norm(x),norm(x)).split() if y and y!="turn"]
G=[g for g in G]; SKIP={"turn","tên","thân","trên","tuân","chênh"}
def cands(n,lo):
    R=refw(n); L=len(R); out=[]
    for k in range(lo,len(G)):
        if difflib.SequenceMatcher(None,G[k:k+2],R[:2]).ratio()<.5: continue
        win=G[k:k+L+4]; sm=difflib.SequenceMatcher(None,win,R); r=sm.ratio()
        if r>.55:
            blocks=[b for b in sm.get_matching_blocks() if b.size]; end=k+blocks[-1].a+blocks[-1].size-1
            out.append((k,end,round(r,2)))
    return out
cur=0; res=[]
for n in range(len(SC)):
    C=cands(n,cur)
    if not C: res.append(None); print("line",n+1,"NOT FOUND"); continue
    nxt=cands(n+1,C[0][0]+1) if n+1<len(SC) else []
    lim=nxt[0][0] if nxt else 10**9
    C=[c for c in C if c[0]<lim] or C[:1]
    L=len(refw(n)); grp=[]                                                   # candidates within half a line = the same read
    for c in C:
        if grp and c[0]-grp[-1][-1][0]<max(3,L//2): grp[-1].append(c)
        else: grp.append([c])
    reads=[max(g,key=lambda c:(c[2],-c[0])) for g in grp]                  # best-matching start of each read
    best=max(c[2] for c in reads); k,e,r=[c for c in reads if c[2]>=best-.12][-1]   # last good read
    C=reads
    res.append((k,e,r,len(C))); cur=e+1
out=[]
for n,x in enumerate(res):
    if not x: continue
    k,e,r,nc=x
    while k>0 and G[k-1]=="" and W[k]["s"]-W[k-1]["e"]<.6: k-=1        # keep a leading "turn" that the matcher blanked
    a=max(0,W[k]["s"]-.3); b=W[e]["e"]+.35
    subprocess.run(["ffmpeg","-v","error","-y","-ss",f"{a:.3f}","-to",f"{b:.3f}","-i",src,"-ac","1","-ar","48000",os.path.join(RAW,f"{n+1:02d}.wav")])
    out.append(dict(line=n+1,start=round(a,2),end=round(b,2),match=r,reads_found=nc,text=" ".join(w["w"] for w in W[k:e+1])))
    print(n+1,round(a,2),round(b,2),"match",r,"reads",nc)
json.dump(out,open(os.path.join(RAW,"split.json"),"w",encoding="utf8"),ensure_ascii=False,indent=1)

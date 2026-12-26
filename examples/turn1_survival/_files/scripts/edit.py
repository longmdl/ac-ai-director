"""v3 timeline, built from the narration. Each script line owns a section of clips; every clip is a list of
real-time raw pieces (raw seconds). No retiming anywhere: pieces are cut, never sped up, slowed or blended.
Clips named x.. are alternate camera takes of other real moments (from raw_v2_unused, copied into raw/)."""
import json
import os
VOICE_DIR=os.environ.get("VOICE_DIR","voice/takes_v6")   # v6: friend's read (cut_source.py); v5: voice/takes_user; Fish: voice/takes_v3   # voice/takes_user once the user's own recordings are ingested (voice/ingest_user.py)
STT_DIR=VOICE_DIR+"/stt"; SP={int(k):v for k,v in json.load(open(f"{VOICE_DIR}/speech.json")).items()}  # speech on/off in each take
LEAD=.2; GAP=.4; TAIL=.9; ALT_MIN=1.2
MONTAGE=(2.3,10.8)
SEC=[(1,[("s01_grid",[(0,2.3)]),("m1_tangle",[(0,1.4)]),("m2_spin9",[(0,1.6)]),("m3_lap8",[(0,1.4)]),("m4_spin16",[(0,1.3)]),("m5_lap8b",[(0,1.4)]),("m6_3_17",[(0,1.4)])]),
 (2,[("x02_pre",[(0.08,2.9)]),("s02_bunch",[(0,1.60),(2.45,4.40)])]),
 (3,[("x03_pre",[(0,2.43)]),("s03_stat",[(0,8.38)])]),
 (4,[("s04_title",[(0,7.58)]),("x04_post",[(4.19,7.37)])]),
 (5,[("s05_weave",[(0.55,11.16)]),("x05_post",[(4.4,7.1)]),("x05b_post",[(5.74,9.0)])]),
 (6,[("x06_pre",[(2.0,6.06)]),("s06_hold",[(0,5.54)])]),
 (7,[("s07a_follow",[(0,4.98)]),("s07b_dive",[(0,5.0)]),("s07c_off",[(0,4.9)]),("x07_replay",[(2.14,4.88)])]),
 (8,[("s08a_tow",[(0,4.38)]),("s08b_pass",[(0,4.28)]),("x08_replay",[(2.26,3.85)])]),
 (9,[("x09b_pre",[(2.28,3.85)]),("s09a_speed",[(0,1.80),(2.70,4.58)]),("s09b_hit",[(0,3.96)]),("s09c_again",[(0,3.57)]),("x09_post",[(5.4,7.37)])]),
 (10,[("x10_pre",[(1.22,3.59)]),("s10_clean",[(0.2,7.15)])]),
 (11,[("x11b_pre",[(2.16,3.34)]),("x11c_pre",[(0.57,1.37)]),("x11_pre",[(0,1.36)]),("s11_wide",[(0,8.0),(8.22,8.96)])]),
 (12,[("s12_gap",[(0,8.48)]),("x12a_post",[(1.67,2.97)]),("x12b_post",[(3.8,4.98)])]),
 (13,[("s13_hold",[(0,7.8)]),("x13_post",[(6.84,8.47)]),("x13b_post",[(3.99,5.2)]),("x13c_post",[(0.57,1.98)])]),
 (14,[("x14c_pre",[(2.3,3.17)]),("x14b_pre",[(0.07,1.46)]),("x14_pre",[(2.78,4.27)]),("s14_end",[(0,8.99)])])]
OVK={"x02_pre":"s02_bunch","x03_pre":"s03_stat","x04_post":"s04_title","x05_post":"s05_weave","x06_pre":"s06_hold",
     "x08_replay":"s08b_pass","x09_post":"s09c_again","x11_pre":"s11_wide","x13_post":"s13_hold","x14_pre":"s14_end",
     "x05b_post":"s05_weave","x07_replay":"s07c_off","x09b_pre":"s09a_speed","x10_pre":"s10_clean","x11b_pre":"s11_wide","x11c_pre":"s11_wide",
     "x12a_post":"s12_gap","x12b_post":"s12_gap","x13b_post":"s13_hold","x13c_post":"s13_hold","x14b_pre":"s14_end","x14c_pre":"s14_end"}
def _len(P): return sum(b-a for a,b in P)
SHOTS=[]; PIECES={}; VO={}; SECT={}
cut=0.0; vend=-1
for n,clips in SEC:
    sp=SP[n][1]-SP[n][0]
    if n==1: VO[1]=0.15; target=MONTAGE[1]
    else:
        VO[n]=round(max(cut+LEAD,vend+.3),3); target=VO[n]-cut+sp+(TAIL if n==14 else GAP-LEAD)
    main=[(i,P) for i,P in clips if not i.startswith("x")]; M=sum(_len(P) for i,P in main); out=[]
    need=target-M; alts=[i for i,P in clips if i.startswith("x")]; give={}
    for i in sorted(alts,key=lambda i:("_pre" not in i and "_post" not in i, alts.index(i))):   # fill shortfall alt by alt
        a,b=dict(clips)[i][0]
        if need<=0.05: break
        L=min(max(need,ALT_MIN),b-a); give[i]=L; need-=L
    for i,P in clips:
        if i.startswith("x"):
            if i not in give: continue
            a,b=P[0]; L=give[i]; P=[(b-L,b)] if "_pre" in i else [(a,a+L)]
        out.append([i,list(P)])
    excess=sum(_len(P) for i,P in out)-target
    if excess>0:                                   # trim the tail of the last main clip
        k=max(j for j,(i,P) in enumerate(out) if not i.startswith("x"))
        while excess>1e-6:                         # drop whole pieces past the cut, then shorten the last one
            a,b=out[k][1][-1]
            if b-a<=excess and len(out[k][1])>1: out[k][1].pop(); excess-=b-a
            else: out[k][1][-1]=(a,b-excess); excess=0
    SECT[n]=cut
    for i,P in out:
        L=_len(P); SHOTS.append((i,round(cut,4),round(cut+L,4))); PIECES[i]=P; cut+=L
    vend=VO[n]+sp
END=round(cut,3)
# title card lands right after the question in line 4 ("... này?"), whatever voice is used
_w=[w for w in json.load(open(f"{STT_DIR}/L4_v1.json",encoding="utf8")) if "?" in w["w"]]
def _pause_after(n,t):                       # whisper word ends come early: snap to the first real 60 ms pause in the take
    import numpy as np, subprocess
    x=np.frombuffer(subprocess.run(["ffmpeg","-v","error","-i",f"{VOICE_DIR}/L{n}_v1.wav","-ac","1","-ar","48000","-f","f32le","-"],capture_output=True).stdout,np.float32)
    e=20*np.log10(np.sqrt(np.add.reduceat(x[:len(x)//480*480]**2,np.arange(0,len(x)//480*480,480))/480)+1e-9)
    th=np.percentile(e[e>-150],10)+10; i=int((t-.05)*100)
    while i<len(e)-6 and not (e[i:i+6]<th).all(): i+=1
    return i/100
QEND=round(VO[4]+_pause_after(4,_w[0]["e"])-SP[4][0],3); TITLE=round(QEND+.18,3)
SKIP={}
def pieces(i,o0=None,o1=None): return PIECES[i]
def start(i): return [a for k,a,b in SHOTS if k==i][0]
def t0(i): return json.load(open(f"raw/{i}.json"))["t0"]
if __name__=="__main__":
    for n in VO: print(n,"VO",VO[n],"ends",round(VO[n]+SP[n][1]-SP[n][0],2),"sec cut",round(SECT[n],2))
    for s in SHOTS: print(s,[(round(a,2),round(b,2)) for a,b in PIECES[s[0]]])
    print("END",END)

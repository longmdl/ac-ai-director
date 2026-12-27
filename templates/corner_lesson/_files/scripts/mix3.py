"""AC's own sound per shot (crossfaded) + VO with ducking -> mix.wav at -16 LUFS. Montage louder, no VO there."""
from scipy.ndimage import minimum_filter1d, uniform_filter1d
import acd, numpy as np, wave, subprocess, re, json, edit, os, sys
MUSIC=acd.project("music"); DROP=float(acd.project("music_drop","0") or 0)      # project.ini: music = music/track.wav, music_drop = seconds into the track of its beat drop
MUSIC_ON=bool(MUSIC) and os.environ.get("MUSIC","1")=="1"                        # MUSIC=0 leaves the bed out
if MUSIC_ON and not os.path.isfile(MUSIC): sys.exit(f"music file not found: {MUSIC} (music= in project.ini; leave it empty for no music. docs/MUSIC.md)")
SR=48000; H=.25; N=int(edit.END*SR)
def rd(p):
    with wave.open(p) as w: a=np.frombuffer(w.readframes(10**9),np.int16).reshape(-1,w.getnchannels())/32768; return a if a.shape[1]==2 else np.repeat(a,2,1)
def wr(p,a):
    with wave.open(p,"wb") as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(a,-1,1)*32767).astype(np.int16).tobytes())
# AC level targets: with music -21/-27 dBFS (montage/rest); without music -19/-24 (sits higher where the music used to be)
bed=np.zeros((N+SR,2)); M0,M1=edit.SPINW; M0=M0 if M1>M0 else -9.; M1=M1 if M1>0 else -9.
for i,o0,o1 in edit.SHOTS:
    x=rd(f"raw/{edit.RAW[i]}.wav"); P=edit.pieces(i,o0,o1); L=int((o1-o0+2*H)*SR); a=np.zeros((L,2)); pos=0
    # raw wav has a 0.25 s handle (H) before raw t=0; pieces are joined with 10 ms crossfades at the hard cuts
    for n,(pa,pb) in enumerate(P):
        s0=int((pa+H-(H if n==0 else 0))*SR); ln=int(((pb-pa)+(H if n==0 else 0)+(H if n==len(P)-1 else 0))*SR); y=x[s0:s0+ln].copy()
        if n>0: c=int(.01*SR); y[:c]*=np.linspace(0,1,c)[:,None]
        if n<len(P)-1: c=int(.01*SR); y[-c:]*=np.linspace(1,0,c)[:,None]
        a[pos:pos+len(y)]+=y[:max(0,L-pos)]; pos+=len(y)
    rms=20*np.log10(a.std()+1e-9); tgt=(-21.5 if M0-.1<=o0<M1 else -27) if MUSIC_ON else (-19 if M0<=o0<M1 else -24); g=np.clip(tgt-rms,-6,18); a*=10**(g/20)
    n=int(2*H*SR); f=np.sin(np.linspace(0,np.pi/2,n))[:,None]; a[:n]*=f; a[-n:]*=f[::-1]
    s=int((o0-H)*SR); c=max(0,-s); bed[s+c:s+len(a)]+=a[c:][:len(bed)-s-c]; print(i,f"rms {rms:.1f} gain {g:+.1f}")
bed=bed[:N]
# loud fly-bys are held back under the narration: short-term level (0.3 s) of AC capped at CAP dBFS, gain smoothed over 0.25 s; the silent spin window is left alone
CAP=-27.0; w=int(.3*SR); e=np.sqrt(np.maximum(uniform_filter1d((bed**2).mean(1),w),0)+1e-12); gd=np.minimum(0,CAP-20*np.log10(e)); tt=np.arange(N)/SR; gd[(tt>M0-.05)&(tt<M1)]=0
gd=uniform_filter1d(minimum_filter1d(gd,int(.25*SR)),int(.25*SR)); gd[(tt>M0+.1)&(tt<M1-.15)]=0; gd=uniform_filter1d(gd,int(.06*SR)); bed*=(10**(gd/20))[:,None]; print("fly-by hold-back: max %.1f dB, active %.0f %% of the time"%(gd.min(),100*(gd<-.5).mean()))
ac=bed.copy()
# music bed: the drop lands on the big title; low under AC everywhere, ducked by the voice below
if MUSIC_ON:
    M_MON,M_REST=-25.0,-31.0; os.makedirs("audio",exist_ok=True); subprocess.run(["ffmpeg","-v","error","-y","-i",MUSIC,"-ac","2","-ar",str(SR),"-c:a","pcm_s16le","audio/_music.wav"],check=True)
    m=rd("audio/_music.wav"); off=int((DROP-edit.TITLE)*SR); m=m[off:] if off>=0 else np.vstack([np.zeros((-off,2)),m]); m=m[:N]; m=np.vstack([m,np.zeros((N-len(m),2))])
    ref=20*np.log10(m[int(2*SR):int(40*SR)].std()+1e-9); t=np.arange(N)/SR; tgt=np.where((t>=M0)&(t<M1),M_MON,M_REST)
    k=int(.4*SR); c=np.cumsum(np.pad(tgt,(k+1,k),mode="edge")); tgt=((c[2*k+1:]-c[:-2*k-1])/(2*k+1))[:N]
    m*=(10**((tgt-ref)/20))[:,None]; fi=int(.3*SR); m[:fi]*=np.linspace(0,1,fi)[:,None]; fo2=int(2*SR); m[-fo2:]*=np.linspace(1,0,fo2)[:,None]
else:
    m=np.zeros((N,2)); print("no music bed"); STALE="../premiere_media/audio/music.wav"
    if os.path.exists(STALE): os.replace(STALE,"audio/music_not_used.wav")
if MUSIC_ON: bed+=m
import os
sfx=rd("audio/sfx.wav")[:N] if os.path.exists("audio/sfx.wav") else np.zeros((N,2)); sfx=np.vstack([sfx,np.zeros((N-len(sfx),2))]); bed+=sfx   # editing SFX (sfx.py), ducked with the bed
# the ducking lets go while a line's last word fades out: hold AC + music down 9 dB until each line has really ended
hold=np.zeros(N)
for n,(a0,a1) in edit.SP.items(): e1=edit.VO[n]+a1-a0; hold[(tt>e1-.55)&(tt<e1+.02)]=-9
hold=(10**(uniform_filter1d(hold,int(.16*SR))/20))[:,None]; bed-=ac+m; ac=ac*hold; m=m*hold; bed+=ac+m
fo=int(.6*SR); ramp=np.linspace(1,0,fo)[:,None]
for z in (bed,ac,m,sfx): z[-fo:]*=ramp
wr("audio/bed.wav",bed)
G=("[0]aresample=48000[b];[1]aresample=48000,apad=whole_dur=%s,pan=stereo|c0=c0|c1=c0,asplit[v][k];"
   "[b][k]sidechaincompress=threshold=.025:ratio=8:attack=40:release=450[d];[d][v]amix=inputs=2:normalize=0:duration=first,"%edit.END)
run=lambda f,out:subprocess.run(["ffmpeg","-hide_banner","-y","-i","audio/bed.wav","-i","audio/voice.wav","-filter_complex",f]+out,capture_output=True,text=True,encoding="utf8").stderr
j=json.loads(re.search(r"\{[^{}]+\}",run(G+"loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json",["-f","null","-"])[-1500:])[0])
run(G+f"loudnorm=I=-16:TP=-1.5:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true,aresample=48000[o]",["-map","[o]","-t",str(edit.END),"audio/mix.wav"])
print(subprocess.run(["ffmpeg","-hide_banner","-i","audio/mix.wav","-af","ebur128=peak=true","-f","null","-"],capture_output=True,text=True,encoding="utf8").stderr[-420:])

# ---- stems for the Premiere project: same VO ducking and the same final gain, so AC + music + SFX + voice = mix.wav
os.makedirs("../premiere_media/audio",exist_ok=True)
run(G+"anull[o]",["-map","[o]","-t",str(edit.END),"audio/premix.wav"])
pm=rd("audio/premix.wav"); mx=rd("audio/mix.wav"); L=min(len(pm),len(mx)); g=float((pm[:L]*mx[:L]).sum()/((pm[:L]**2).sum()+1e-12)); print("stem gain",round(20*np.log10(g),2),"dB")
K="[1]aresample=48000,apad=whole_dur=%s,pan=stereo|c0=c0|c1=c0[k];[0]aresample=48000[b];[b][k]sidechaincompress=threshold=.025:ratio=8:attack=40:release=450,volume=%.6f[o]"%(edit.END,g)
for name,arr in (("ac_sound",ac),("sfx",sfx))+((("music",m),) if MUSIC_ON else ()):
    wr("qc/_stem.wav",arr); subprocess.run(["ffmpeg","-v","error","-y","-i","qc/_stem.wav","-i","audio/voice.wav","-filter_complex",K,"-map","[o]","-t",str(edit.END),f"../premiere_media/audio/{name}.wav"])
v=rd("audio/voice.wav")[:N]; v=np.repeat(v[:,:1],2,1)*g; wr("../premiere_media/audio/voice.wav",v)
SS=[rd(f"../premiere_media/audio/{n}.wav")[:N] for n in ("ac_sound","sfx","voice")+(("music",) if MUSIC_ON else ())]; L=min([len(x) for x in SS]+[len(mx)]); st=sum(x[:L] for x in SS)
print("stems vs mix residual dB",round(20*np.log10(np.std(st[:L]-mx[:L])/np.std(mx[:L])+1e-12),1))

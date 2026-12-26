"""AC's own sound per shot (crossfaded) + VO with ducking -> mix.wav at -16 LUFS. Montage louder, no VO there."""
import numpy as np, wave, subprocess, re, json, edit, os
MUSIC_ON=os.environ.get("MUSIC","0")=="1"   # v6: user asked for no background music (25 Dec 2026); MUSIC=1 brings the bed back
SR=48000; H=.25; N=int(edit.END*SR)
def rd(p):
    with wave.open(p) as w: a=np.frombuffer(w.readframes(10**9),np.int16).reshape(-1,w.getnchannels())/32768; return a if a.shape[1]==2 else np.repeat(a,2,1)
def wr(p,a):
    with wave.open(p,"wb") as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(a,-1,1)*32767).astype(np.int16).tobytes())
# AC level targets: with music -21/-27 dBFS (montage/rest); without music -19/-24 (sits higher where the music used to be)
bed=np.zeros((N+SR,2)); M0,M1=edit.MONTAGE
for i,o0,o1 in edit.SHOTS:
    x=rd(f"raw/{i}.wav"); P=edit.pieces(i,o0,o1); L=int((o1-o0+2*H)*SR); a=np.zeros((L,2)); pos=0
    # raw wav has a 0.25 s handle (H) before raw t=0; pieces are joined with 10 ms crossfades at the hard cuts
    for n,(pa,pb) in enumerate(P):
        s0=int((pa+H-(H if n==0 else 0))*SR); ln=int(((pb-pa)+(H if n==0 else 0)+(H if n==len(P)-1 else 0))*SR); y=x[s0:s0+ln].copy()
        if n>0: c=int(.01*SR); y[:c]*=np.linspace(0,1,c)[:,None]
        if n<len(P)-1: c=int(.01*SR); y[-c:]*=np.linspace(1,0,c)[:,None]
        a[pos:pos+len(y)]+=y[:max(0,L-pos)]; pos+=len(y)
    rms=20*np.log10(a.std()+1e-9); tgt=(-21 if M0<=o0<M1 else -27) if MUSIC_ON else (-19 if M0<=o0<M1 else -24); g=np.clip(tgt-rms,-6,18); a*=10**(g/20)
    n=int(2*H*SR); f=np.sin(np.linspace(0,np.pi/2,n))[:,None]; a[:n]*=f; a[-n:]*=f[::-1]
    s=int((o0-H)*SR); c=max(0,-s); bed[s+c:s+len(a)]+=a[c:][:len(bed)-s-c]; print(i,f"rms {rms:.1f} gain {g:+.1f}")
bed=bed[:N]; ac=bed.copy()
# music bed: Synthwave Goose "Blade Runner 2049" (official upload _gYjh863j4g), beat drop (16.53 s) on the montage flash (2.3 s); louder in the montage, under AC elsewhere; ducked by the VO below
MUSIC,MOFF,M_MON,M_REST="music/sg_br2049/br2049.wav",14.23,-22.0,-31.0
m=rd(MUSIC) if os.path.exists(MUSIC) else np.zeros((N+int(MOFF*SR),2)); m=m[int(MOFF*SR):]   # music is never in git[:N]; m=np.vstack([m,np.zeros((N-len(m),2))])
ref=20*np.log10(m[int(2*SR):int(40*SR)].std()+1e-9)
t=np.arange(N)/SR; tgt=np.where((t>=M0)&(t<M1),M_MON,M_REST)
k=int(.4*SR); c=np.cumsum(np.pad(tgt,(k+1,k),mode="edge")); tgt=((c[2*k+1:]-c[:-2*k-1])/(2*k+1))[:N]
m*=(10**((tgt-ref)/20))[:,None]; fi=int(.3*SR); m[:fi]*=np.linspace(0,1,fi)[:,None]; fo2=int(2*SR); m[-fo2:]*=np.linspace(1,0,fo2)[:,None]
print("music ref rms",round(ref,1))
if MUSIC_ON: bed+=m
else: m=np.zeros_like(m); print("no music bed")
import os
sfx=rd("audio/sfx.wav")[:N] if os.path.exists("audio/sfx.wav") else np.zeros((N,2)); sfx=np.vstack([sfx,np.zeros((N-len(sfx),2))]); bed+=sfx   # editing SFX (sfx.py), ducked with the bed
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

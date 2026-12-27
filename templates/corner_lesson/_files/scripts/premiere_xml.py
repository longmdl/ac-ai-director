"""Premiere Pro project as FCP7 XML (xmeml v4): File > Import in Premiere opens it as a sequence with
V1 footage (transitions baked, no text) / V2 cards, labels, headers (ProRes 4444 alpha) / V3 captions (alpha)
A1-2 cleaned voice / A3-4 raw voice (muted) / then AC sound, music, SFX (stems sum to the delivered mix), markers at every section and line."""
import acd, os, edit, fx, urllib.parse, html, shutil
NAME=acd.project("name","video"); TITLE=acd.project("title",NAME); VER=os.environ.get("VERSION") or acd.project("version","v1"); LIVE=os.path.exists("qc/live_text.json")   # live text: captions come from the SRT caption track, so the rendered V3 captions are a disabled backup
from caps import CAPS
FPS=60; ROOT=os.path.abspath("premiere_xml"); MEDIA=os.path.abspath("../premiere_media"); os.makedirs(ROOT,exist_ok=True)   # run from _files
def url(p): return "file://localhost/"+urllib.parse.quote(os.path.abspath(p).replace("\\","/"),safe="/:")
def rate(): return f"<rate><timebase>{FPS}</timebase><ntsc>FALSE</ntsc></rate>"
E=html.escape; fid=[0]; files={}
def fileel(p,dur,kind):
    if p in files: return f'<file id="{files[p]}"/>'
    fid[0]+=1; files[p]=f"file-{fid[0]}"; n=os.path.basename(p)
    med=(f"<video><samplecharacteristics>{rate()}<width>1080</width><height>1920</height></samplecharacteristics></video>" if kind=="v"
         else "<audio><samplecharacteristics><depth>16</depth><samplerate>48000</samplerate></samplecharacteristics><channelcount>2</channelcount></audio>")
    return f'<file id="{files[p]}"><name>{E(n)}</name><pathurl>{url(p)}</pathurl>{rate()}<duration>{dur}</duration><media>{med}</media></file>'
cid=[0]
def clip(name,p,start,end,kind,ch=None,alpha=False,on=True):
    cid[0]+=1; d=end-start
    st=(f"<sourcetrack><mediatype>audio</mediatype><trackindex>{ch}</trackindex></sourcetrack>"
        ) if kind=="a" else ""   # L/R routing comes from the sequence <outputs> groups + track outputchannelindex
    al="<alphatype>straight</alphatype>" if alpha else ""
    return (f'<clipitem id="clip-{cid[0]}"><name>{E(name)}</name><enabled>{'TRUE' if on else 'FALSE'}</enabled><duration>{d}</duration>{rate()}'
            f"<start>{start}</start><end>{end}</end><in>0</in><out>{d}</out>{al}{fileel(p,d,kind)}{st}</clipitem>")
V=[[],[],[],[]]   # V4 stays empty: premiere_build.jsx nests the "Live text" sequence there
for i,a,b in edit.SHOTS:
    s,e=round(a*FPS),round(b*FPS)
    V[0].append(clip(i,f"{MEDIA}/footage/{i}.mp4",s,e,"v"))
    V[1].append(clip(i+" overlays",f"{MEDIA}/overlays/{i}.mov",s,e,"v",alpha=True))
    V[2].append(clip(i+" captions (rendered backup)",f"{MEDIA}/captions/{i}.mov",s,e,"v",alpha=True,on=not LIVE))
END=round(edit.END*FPS); A=[]
STEMS=[("voice","voice (cleaned)",True)]+([("voice_raw","voice RAW, unprocessed (muted)",False)] if os.path.exists(f"{MEDIA}/audio/voice_raw.wav") else [])+[("ac_sound","AC sound",True),("sfx","SFX",True)]+([("music","music",True)] if os.path.exists(f"{MEDIA}/audio/music.wav") else [])
for nm,label,on in STEMS:
    for ch in (1,2): A.append(clip(f"{label} {'L' if ch==1 else 'R'}",f"{MEDIA}/audio/{nm}.wav",0,END,"a",ch,on=on))
names=["V1 footage","V2 cards + labels","V3 captions"]
vt="".join(f"<track>{''.join(t)}</track>" for t in V)
at="".join(f"<track>{c}<outputchannelindex>{1+k%2}</outputchannelindex></track>" for k,c in enumerate(A))   # L clip -> left out, R clip -> right out (else both play centred, +3 dB)
mk=[(round(c*FPS),f"transition: {k}") for c,k in fx.TRANS]+[(round(edit.VO[n]*FPS),f"line {n:02d}") for n in edit.VO]
mks="".join(f"<marker><name>{E(n)}</name><comment></comment><in>{f}</in><out>-1</out></marker>" for f,n in sorted(mk))
x=(f'<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n<xmeml version="4"><sequence id="sequence-1"><name>{E(TITLE)} {VER}</name>'
   f"<duration>{END}</duration>{rate()}<timecode>{rate()}<string>00:00:00:00</string><frame>0</frame><displayformat>NDF</displayformat></timecode>"
   f"<media><video><format><samplecharacteristics>{rate()}<width>1080</width><height>1920</height><pixelaspectratio>square</pixelaspectratio>"
   f"<fielddominance>none</fielddominance><colordepth>24</colordepth></samplecharacteristics></format>{vt}</video>"
   f"<audio><numOutputChannels>2</numOutputChannels><format><samplecharacteristics><depth>16</depth><samplerate>48000</samplerate></samplecharacteristics></format><outputs><group><index>1</index><numchannels>1</numchannels><downmix>0</downmix><channel><index>1</index></channel></group><group><index>2</index><numchannels>1</numchannels><downmix>0</downmix><channel><index>2</index></channel></group></outputs>{at}</audio></media>"
   f"{mks}</sequence></xmeml>\n")
shutil.copy("deliverables/captions.srt",f"{MEDIA}/captions.srt")
open(os.path.join(ROOT,f"{NAME}_{VER}.xml"),"w",encoding="utf8").write(x)
import xml.dom.minidom; xml.dom.minidom.parseString(x.encode())   # well-formed
miss=[p for p in files if not os.path.exists(p)]; print("clips",cid[0],"files",len(files),"missing",len(miss))

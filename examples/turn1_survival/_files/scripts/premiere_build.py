"""Write the SUM Bridge job that builds the native Premiere project at the folder root (Premiere is started if needed):
stops if any project is open, creates ../turn1_survival.prproj, imports premiere_xml/turn1_survival_<VER>.xml and
premiere_xml/live_text.prproj, nests the "Live text" sequence on V4 of the main sequence (any audio it brings is removed),
opens the main sequence, saves, and reports clip counts and offline media.
run from _files:  python scripts/premiere_build.py  -> ../../pipeline/premiere_panel/jobs/<name>.jsx is written by run_job.sh"""
import os, sys, subprocess, edit
# MANDATORY gate: the voice QA + timeline lint (incl. the Premiere XML) must pass before the project is built
if subprocess.run([sys.executable,"scripts/voice_qa.py","prebuild"]).returncode: sys.exit("premiere_build: voice QA failed, no build job written (see qc/voice_qa_prebuild.json)")
VER = os.environ.get("VERSION", "v6")
J = lambda p: os.path.abspath(p).replace("\\", "\\\\")
PROJ = J("../turn1_survival.prproj"); XML = J(f"premiere_xml/turn1_survival_{VER}.xml"); LIVE = J("premiere_xml/live_text.prproj")
js = f"""
var log=[]; function L(s){{log.push(s);}}
/* never saves, closes or changes the user's work: stops if any project is open */
for(var g=0;g<app.projects.numProjects;g++){{ if(app.projects[g].path) throw new Error("STOPPED, a project is open: "+app.projects[g].path); }}
var ok=app.newProject("{PROJ}"); L("newProject "+ok+" -> "+app.project.path);
var p=app.project;
p.importFiles(["{XML}"],true,p.rootItem,false);
p.importFiles(["{LIVE}"],true,p.rootItem,false);
var main=null, live=null;
for(var i=0;i<p.sequences.numSequences;i++){{ var s=p.sequences[i]; if(s.name=="Turn 1 survival {VER}") main=s; if(s.name.indexOf("Live text")==0) live=s; }}
L("main "+(main?main.name:"MISSING")+" / live "+(live?live.name:"MISSING"));
p.openSequence(main.sequenceID);
var item=live.projectItem;
var locked=[]; for(var a=0;a<main.audioTracks.numTracks;a++){{ try{{ main.audioTracks[a].setLocked(1); locked.push(a); }}catch(e){{}} }}
L("audio tracks locked during nest: "+locked.length);
main.videoTracks[3].overwriteClip(item, 0);
for(var a=0;a<locked.length;a++) main.audioTracks[locked[a]].setLocked(0);
for(var a=0;a<main.audioTracks.numTracks;a++){{ var tr=main.audioTracks[a];
  for(var j=tr.clips.numItems-1;j>=0;j--){{ var c=tr.clips[j]; if(c.name.indexOf("Live text")==0){{ c.remove(false,false); L("removed nested audio on A"+(a+1)); }} }} }}
var vt=[]; for(var t=0;t<main.videoTracks.numTracks;t++) vt.push("V"+(t+1)+":"+main.videoTracks[t].clips.numItems);
var at=[]; for(var t=0;t<main.audioTracks.numTracks;t++) at.push("A"+(t+1)+":"+main.audioTracks[t].clips.numItems);
L("video "+vt.join(" ")+" | audio "+at.join(" ")+" | end "+main.end/254016000000);
var off=0, tot=0; function walk(it){{ for(var i=0;i<it.children.numItems;i++){{ var c=it.children[i]; if(c.type==2) walk(c); else if(c.type==1){{ tot++; try{{ if(c.isOffline()) off++; }}catch(e){{}} }} }} }}
walk(p.rootItem); L("project items "+tot+" offline "+off);
// Premiere 24 centres each mono L/R stem clip (pan is not settable by XML import or ExtendScript), so L+R plays +3 dB hot:
// -3 dB on every stem clip restores the delivered mix level (checked: -16.0 LUFS, same as final.mp4).
var lv3=Math.pow(10,(-3-15)/20); for(var a=0;a<8&&a<main.audioTracks.numTracks;a++){{ var tr=main.audioTracks[a]; for(var j=0;j<tr.clips.numItems;j++) tr.clips[j].components[0].properties[1].setValue(lv3,true); }}
L("stem clips set to -3 dB");
p.save(); L("saved "+p.path);
log.join("\\n");
"""
out = os.path.abspath("premiere_xml/premiere_build.jsx"); open(out, "w", encoding="utf8").write(js); print(out)

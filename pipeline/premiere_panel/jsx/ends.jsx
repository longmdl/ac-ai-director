var s=app.project.activeSequence; var o=[]; var T=254016000000;
for(var t=0;t<s.videoTracks.numTracks;t++){var tr=s.videoTracks[t]; if(tr.clips.numItems) o.push("V"+(t+1)+" end "+tr.clips[tr.clips.numItems-1].end.ticks/T);}
for(var t=0;t<s.audioTracks.numTracks;t++){var tr=s.audioTracks[t]; if(tr.clips.numItems) o.push("A"+(t+1)+" end "+tr.clips[tr.clips.numItems-1].end.ticks/T);}
o.join(" | ");

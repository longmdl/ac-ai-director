// Premiere 24 places each mono L/R stem clip in the centre (no pan in ExtendScript or XML import),
// so L+R plays +3 dB hot. -3 dB on every stem clip restores the delivered mix level (stems are ~mono: L-R is -40 dB).
var s=app.project.activeSequence; var o=[]; var v=Math.pow(10,(-3-15)/20);
for(var a=0;a<8;a++){ var tr=s.audioTracks[a]; for(var j=0;j<tr.clips.numItems;j++){ var c=tr.clips[j];
  var lv=c.components[0].properties[1]; lv.setValue(v,true); o.push("A"+(a+1)+" "+c.name+" level "+lv.getValue()+" disabled "+c.disabled); } }
app.project.save(); o.join("\n");

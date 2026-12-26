var s=app.project.activeSequence; s.setInPoint(0); s.setOutPoint(s.end/254016000000);
var pre="C:\\Program Files\\Adobe\\Adobe Premiere Pro 2024\\MediaIO\\systempresets\\4E49434B_48323634\\00 - Match Source - High bitrate.epr";
var r=s.exportAsMediaDirect("C:\\Temp\\pr_export\\v6_full.mp4",pre,app.encoder.ENCODE_IN_TO_OUT); s.name+" | "+r;

var s=app.project.activeSequence; s.setInPoint(20); s.setOutPoint(50);
var pre="C:\\Program Files\\Adobe\\Adobe Premiere Pro 2024\\MediaIO\\systempresets\\4E49434B_48323634\\00 - Match Source - High bitrate.epr";
s.exportAsMediaDirect("C:\\Temp\\pr_export\\v6_part.mp4",pre,app.encoder.ENCODE_IN_TO_OUT);

var r=[]; for(var i=0;i<app.projects.numProjects;i++) r.push(app.projects[i].path);
var tgt=null; for(var i=0;i<app.projects.numProjects;i++) if(app.projects[i].path.indexOf("turn1_survival.prproj")>=0) tgt=app.projects[i];
app.openDocument("examples\\turn1_survival\\_files\\premiere_test\\scratch.prproj",true,true,true);
var c=tgt?tgt.closeDocument(1,0):"none"; "open: "+r.join(" ; ")+" | closed "+c+" | now "+app.project.path;

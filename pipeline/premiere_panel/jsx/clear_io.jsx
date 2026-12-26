var s=app.project.activeSequence; s.setInPoint(0); s.setOutPoint(s.end/254016000000); app.project.save(); "in "+s.getInPoint()+" out "+s.getOutPoint()+" saved "+app.project.path;

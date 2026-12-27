"""deliverables/thumbnail.jpg (1080x1920): one clean real frame + the lime title box, from THUMB in timeline.py.  python scripts/th.py"""
import acd, os, comp, edit, kit, timeline
i,s,title,sub=timeline.THUMB; r=edit.PIECES[i][0][0]+s
im=comp.base(i,next(comp.reader(i,r))).convert("RGBA"); kit.S.boxed_title(im,title,1.,y=430,size=150,sub=sub)
os.makedirs("deliverables",exist_ok=True); im.convert("RGB").save("deliverables/thumbnail.jpg",quality=93); print("deliverables/thumbnail.jpg")

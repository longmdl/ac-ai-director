"""docs/SHOTS_USED.md: which replay moment and which words belong to every clip.  python scripts/mkdoc.py"""
import acd, edit, facts; from caps import CAPS
R=[f"# {acd.project('title','video')}","",f"{edit.END:.1f} s, 1080x1920, 60 fps. {facts.CORNER['name']}, {facts.N} passes compared.","","| Video (s) | Clip | Take | Replay (s) | Words |","|---|---|---|---|---|"]
for i,a,b in edit.SHOTS: R.append(f"| {a:.2f}-{b:.2f} | {i} | {edit.RAW[i]} | {edit.t0(i)+edit.PIECES[i][0][0]:.2f} | {'; '.join(x.replace('|',' ') for p,q,x in CAPS if a<=(p+q)/2<b)} |")
open("docs/SHOTS_USED.md","w",encoding="utf8").write("\n".join(R)+"\n"); print("docs/SHOTS_USED.md")

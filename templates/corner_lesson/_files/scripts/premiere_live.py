"""Live (retypable) text for the Premiere project: captions, section headers, the big title and the end-card credits as
Essential Graphics text layers in the SUM house style, in ONE sequence "Live text" (premiere_xml/live_text.prproj).
premiere_build.jsx imports it into the main project and nests it on the top video track (double-click it to edit the text).
Layout follows sum_style exactly (same line breaks, sizes, colours, positions); positions are text baselines.
Sources: caps.CAPS (captions) and qc/live_text.json (headers/titles/credits logged by comp.py with LIVE_TEXT=1).
run from _files:  python scripts/premiere_live.py"""
import acd, sys, os, json, edit
import premiere_titles as P, sum_style as S
from PIL import ImageDraw, Image
from caps import CAPS
D = ImageDraw.Draw(Image.new("L", (1, 1)))
from overlays import CREDITS
FPS = 60; F = 1 / FPS
def base(kind, size, yc):               # PIL anchor "mm" centre -> baseline
    a, d = S.font(kind, size).getmetrics(); return yc + (a - d) / 2
def cap_item(a, b, text):
    parts = [p.strip() for p in text.split("|")]
    for size in (S.CAP_SIZE, 44, 42, 40):
        f = S.font("cap", size); lines = []
        for p in parts: lines += S._balanced(p, f, S.CAP_MAXW) if len(parts) == 1 else S.wrap(p, f, S.CAP_MAXW)
        if len(lines) <= 2: break
    lh = S.CAP_LH * size / S.CAP_SIZE; y0 = S.CAP_Y - lh * (len(lines) - 1) / 2
    return dict(text="\n".join(lines), t0=a, t1=b, y=base("cap", size, y0), font="Alexandria-Bold", size=size, fill=S.LIME,
                stroke_w=S.CAP_STROKE, shadow_off=5, shadow_blur=1, leading=lh - size * 1.2 if len(lines) > 1 else 0, kind="caption")
def box_items(lines, t0, t1, yc, size, sub=None):
    """the words of S.boxed_title (black on the lime box; the box itself is in the V2 overlay layer), same size + line positions"""
    s = size
    while s > 40 and max(D.textlength(l, font=S.font("title", s)) for l in lines) > 900 - 2 * S.BOX_PAD_X * s: s -= 4
    lh = s * 1.3; asc = S.font("title", s).getmetrics()[0]; th = lh * (len(lines) - 1) + asc * .78; ph = th + 2 * S.BOX_PAD_Y * s; y0 = yc - lh * (len(lines) - 1) / 2
    pw = max(max(D.textlength(l, font=S.font("title", s)) for l in lines) + 2 * S.BOX_PAD_X * s, ph * 1.6); SUBGAP = S._box_units(pw, ph)[4][1] + 40
    out = [dict(text=l, t0=t0, t1=t1, y=base("title", s, y0 + i * lh), font="Alexandria-Black", size=s, fill=S.BOX_INK, stroke=None, shadow=False, kind="title") for i, l in enumerate(lines)]
    if sub: out.append(dict(text=sub, t0=t0, t1=t1, y=base("titlesub", 46, yc + ph / 2 + SUBGAP), font="Alexandria-SemiBold", size=46, fill=S.WHITE, stroke_w=S.CAP_STROKE, shadow_off=5, shadow_blur=1, kind="header sub"))
    return out
items = [cap_item(a, b, x) for a, b, x in CAPS]
LT = json.load(open("qc/live_text.json", encoding="utf8"))
for e in LT:
    k, t0, t1 = e["key"], e["t0"], min(e["t1"], edit.END)   # comp logs the end card through its render handles: stop at END
    if k[0] == "header": items += box_items([k[1]], t0, t1, 300, 110, k[2])
    elif k[0] == "title": items += box_items(k[1:], t0, t1, 640, 130)
    elif k[0] == "credit":
        n = list(CREDITS).index(k[1]); a, d = S.font("ui", 28).getmetrics()
        items.append(dict(text=k[1], t0=t0, t1=min(t1, edit.END - .2), x=120, y=200 + n * 44 + a, font="Inter-Regular", size=28, fill=S.TEXT2, stroke=None, shadow=False, align=0, kind="credit"))
os.makedirs("premiere_xml", exist_ok=True)
n, tracks = P.make(os.path.abspath("premiere_xml/live_text.prproj"), items, name="Live text (double-click to edit)")
json.dump([{k: v for k, v in i.items() if not k.startswith("_")} for i in items], open("premiere_xml/live_text_items.json", "w", encoding="utf8"), ensure_ascii=False, indent=0)
print("live text items", n, "tracks", tracks, {k: sum(1 for i in items if i["kind"] == k) for k in {i["kind"] for i in items}})

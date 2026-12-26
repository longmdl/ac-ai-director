"""Live (retypable) text for the Premiere project: captions, section headers, the big title and the end-card credits as
Essential Graphics text layers in the SUM house style, in ONE sequence "Live text" (premiere_xml/live_text.prproj).
premiere_build.jsx imports it into the main project and nests it on the top video track (double-click it to edit the text).
Layout follows sum_style exactly (same line breaks, sizes, colours, positions); positions are text baselines.
Sources: caps.CAPS (captions) and qc/live_text.json (headers/titles/credits logged by comp.py with LIVE_TEXT=1).
run from _files:  python scripts/premiere_live.py"""
import sys, os, json, edit
import acd   # puts pipeline/premiere_panel and pipeline/sum_style on sys.path
import premiere_titles as P, sum_style as S
from PIL import ImageDraw, Image
from caps import CAPS
D = ImageDraw.Draw(Image.new("L", (1, 1)))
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
def title_items(lines, colors, t0, t1, yc, size=S.TITLE_SIZE):
    s = size
    while s > 60 and max(D.textlength(l, font=S.font("title", s)) for l in lines) > S.TITLE_MAXW: s -= 4
    lh = s * S.TITLE_LH; y0 = yc - lh * (len(lines) - 1) / 2; k = s / S.TITLE_SIZE; out = []
    for i, (l, c) in enumerate(zip(lines, colors)):
        out.append(dict(text=l, t0=t0, t1=t1, y=base("title", s, y0 + i * lh), font="Alexandria-Black", size=s, fill=c,
                        stroke_w=max(3, round(S.TITLE_STROKE * k)), shadow_off=round(10 * k), kind="title"))
    return out, y0 + lh * (len(lines) - .5)
items = [cap_item(a, b, x) for a, b, x in CAPS]
LT = json.load(open("qc/live_text.json", encoding="utf8"))
for e in LT:
    k, t0, t1 = e["key"], e["t0"], min(e["t1"] + F, edit.END)   # comp logs the end card through its render handles: stop at END
    if k[0] == "header":
        big, sub, col = k[1], k[2], k[3]
        its, bot = title_items([big], [S.LIME if col == "lime" else S.WHITE], t0, t1, 300, size=120); items += its
        if sub: items.append(dict(text=sub, t0=t0, t1=t1, y=base("titlesub", 46, bot + 36), font="Alexandria-SemiBold", size=46,
                                  fill=S.WHITE, stroke_w=S.CAP_STROKE, shadow_off=5, shadow_blur=1, kind="header sub"))
    elif k[0] == "title":            # o_s04: "4 LỖI SAI" white / "Ở TURN 1" lime, centred at 560 + 150*.55
        its, _ = title_items(k[1:], [S.WHITE, S.LIME][:len(k) - 1] if len(k) == 3 else [S.LIME] * (len(k) - 1), t0, t1, 560 + 150 * .55); items += its
    elif k[0] == "credit":
        n = ["Footage: Assetto Corsa replay", "Track: Shanghai International Circuit"].index(k[1]) if k[1].startswith(("Footage", "Track")) else 0
        a, d = S.font("ui", 28).getmetrics()
        items.append(dict(text=k[1], t0=t0, t1=t1, x=120, y=200 + n * 44 + a, font="Inter-Regular", size=28, fill=S.TEXT2,
                          stroke=None, shadow=False, align=0, kind="credit"))
os.makedirs("premiere_xml", exist_ok=True)
n, tracks = P.make(os.path.abspath("premiere_xml/live_text.prproj"), items, name="Live text (double-click to edit)")
json.dump([{k: v for k, v in i.items() if not k.startswith("_")} for i in items], open("premiere_xml/live_text_items.json", "w", encoding="utf8"), ensure_ascii=False, indent=0)
print("live text items", n, "tracks", tracks, {k: sum(1 for i in items if i["kind"] == k) for k in {i["kind"] for i in items}})

"""What appears on screen: YOURS TO EDIT. One small function per clip; OV at the bottom says which function runs on which clip.
Every function gets (cv, cam, t, T): the drawing layer, the camera, the time in the video, the time in the replay.
Building blocks (kit.py): show() one figure card, two() two figures side by side, pill() one line, telemetry() speed + pedals, graph() gap over the
corner, head() section title, boxed() big title, tag()/point() label with a pointer, mark() stripe on the road, lines() the driven lines, endcard().
Times: when(section, "word") = the moment that word is spoken, C("c05") = start of a clip, V[3] = start of section 3.
Numbers come from facts.py (F, N, dbrake, dgas): never type a number the replay does not say. Never name a driver who makes a mistake."""
import acd
from kit import *
slow, best = PASS["slow"][0], PASS["best"][0]
def o_rank(cv, cam, t, T): show(cv, t, when(1, "sớm") - .1, "Tới apex", vn(F["slow"]["d_apex"], dec(F["slow"]["d_apex"])), "giây", "sớm hơn lượt nhanh nhất")
def o_end_gap(cv, cam, t, T): show(cv, t, when(1, "chậm") - .1, "Cuối đoạn thẳng", vn(F["slow"]["d_end"], dec(F["slow"]["d_end"])), "giây", "chậm hơn lượt nhanh nhất")
def o_title(cv, cam, t, T): boxed(cv, "title", ["VÀO CHẬM,", "RA NHANH"], t, when(2, "vào") - .05, 640, 130)
def o_place(cv, cam, t, T): show(cv, t, C("c06") + .2, CORNER["track"] or "Khúc cua hôm nay", CORNER["name"], None, f"{N} lượt chạy qua", w=640)
def o_mistake(cv, cam, t, T): head(cv, t, V[3], "LỖI", "Vào cua quá nhanh")
def o_speeds(cv, cam, t, T): two(cv, t, when(3, "chạy") - .1, "Tốc độ lúc bẻ lái vào cua", ("Xe này", f"{F['slow']['v_turn']:.0f}", "km/h"), ("Lượt nhanh nhất", f"{F['best']['v_turn']:.0f}", "km/h", S.TEXT2))
def o_pedals(cv, cam, t, T): telemetry(cv, t, C("c10") + .1, T, slow)
def o_right(cv, cam, t, T): head(cv, t, V[4], "CÁCH CHẠY ĐÚNG", "Lượt nhanh nhất")
def o_gas(cv, cam, t, T):
    g = dgas("slow"); s = dist(best, T); a = fade(t, C("c12") + .1)
    if g >= 2:
        if s < F["slow"]["gas"] + 35:
            mark(cv, cam, F["best"]["gas"], "Lên ga ở đây", a=a, side=.3, dy=170, width=.7, hi=.2); mark(cv, cam, F["slow"]["gas"], "Xe kia lên ga", True, a=a, side=-1, dy=-190, width=.7, hi=.2)
        show(cv, t, when(4, "sớm", 1) - .1, "Lên ga sớm hơn", f"{g:.0f}", "m", "so với lượt vào cua quá nhanh")
def o_graph(cv, cam, t, T): graph(cv, t, C("c13") + .1, A + (Z - A) * min(1, max(0, (t - C("c13") - .3) / 2.2)))
def o_lines(cv, cam, t, T): lines(cv, cam, t, C("c14") + .2, [("slow", "Vào cua quá nhanh", True), ("best", "Lượt nhanh nhất", False)])
CREDITS = ("Footage: Assetto Corsa replay",) + ((f"Track: {CORNER['track']}",) if CORNER["track"] else ())
ENDCARD = when(5, "Nếu") - .1                     # None = no end card
def o_end(cv, cam, t, T): endcard(cv, t, ENDCARD, CREDITS)
OV = dict(c02=o_rank, c04=o_end_gap, c05=o_title, c06=o_place, c07=o_mistake, c08=o_speeds, c09=o_speeds, c09b=o_speeds, c10=o_pedals, c11=o_right, c12=o_gas, c13=o_graph, c14=o_lines, c15=o_end)

"""What appears on screen: YOURS TO EDIT. One small function per clip; OV at the bottom says which function runs on which clip.
Every function gets (cv, cam, t, T): the drawing layer, the camera, the time in the video, the time in the replay.
Building blocks (kit.py): show() one figure card, two() two figures side by side, pill() one line, telemetry() speed + pedals, delta_bar() live time
difference to another pass (the default for any delta), graph() the gap over the whole corner, head() section title, boxed() big title, tag()/point() label with a pointer, mark() stripe on the road, lines() the driven lines, endcard().
On the locked view from above (map_cam): trail() the driven line behind a car, ring() around it, mtag() its name, stripe() a mark on the road.
Times: when(section, "word") = the moment that word is spoken, C("c05") = start of a clip, V[3] = start of section 3.
Numbers come from facts.py (F, N, dbrake, dgas): never type a number the replay does not say. Never name a driver who makes a mistake."""
import acd
from kit import *
slow, best = PASS["slow"][0], PASS["best"][0]
def o_rank(cv, cam, t, T): show(cv, t, when(1, "sớm") - .1, "Tới apex", vn(F["slow"]["d_apex"], dec(F["slow"]["d_apex"])), "giây", "sớm hơn lượt nhanh nhất")
def o_end_gap(cv, cam, t, T): show(cv, t, when(1, "chậm") - .1, "Cuối đoạn thẳng", vn(F["slow"]["d_end"], dec(F["slow"]["d_end"])), "giây", "chậm hơn lượt nhanh nhất")
def o_title(cv, cam, t, T): boxed(cv, "title", ["VÀO CHẬM,", "RA NHANH"], t, when(2, "vào") - .05, 640, 130)
def o_place(cv, cam, t, T): show(cv, t, C("c04") + .2, CORNER["track"] or "Khúc cua hôm nay", CORNER["name"], None, f"{N} lượt chạy qua", w=640)
def o_mistake(cv, cam, t, T): head(cv, t, V[3], "LỖI", "Vào cua quá nhanh"); point(cv, cam, at(slow, T) + [0, .6, 0], "Chiếc xe lúc đầu", dy=-30, a=fade(t, C("c05") + .3), dx=280)
def start(role): return float(t_at(role, max(A + 2, CORNER["brake"] - 25)))     # where the drawn line behind a car begins
def o_slow_map(cv, cam, t, T):
    """the mistake from above, braking to exit in one shot"""
    trail(cv, cam, slow, T, start("slow"), BAD); ring(cv, cam, slow, T, BAD)
    k = when(3, "Vào") - .1; g = F["slow"]["gas"]; w = fade(t, k) if g and g > AP + 3 else 0
    stripe(cv, cam, TURN, "Bẻ lái", REF, seen("slow", TURN, T), 130); stripe(cv, cam, AP, "Apex", REF, seen("slow", AP, T) * (1 - (fade(t, k - .3) if g and g > AP + 3 else 0)), 130)      # gone before the next label comes
    if w:                                                            # the stretch where the car has to wait before the throttle
        poly(cv, cam, driven("slow", AP, g), (255, 255, 255), w, 16); stripe(cv, cam, AP + (g - AP) / 2, "Chờ xe chậm lại", REF, w, 130, away=g + 25, width=.1); stripe(cv, cam, g, "Giờ mới lên ga", BAD, fade(t, when(3, "rồi") - .1), 130, away=AP - 25)
    two(cv, t, when(3, "chạy") - .1, "Tốc độ lúc bẻ lái vào cua", ("Xe này", f"{F['slow']['v_turn']:.0f}", "km/h"), ("Lượt nhanh nhất", f"{F['best']['v_turn']:.0f}", "km/h", S.TEXT2))
def o_right(cv, cam, t, T):
    """the fastest pass on the same camera: title first, then the marks as the car reaches them"""
    k = when(4, "sớm", 1) - .1; g = dgas("slow") if F["slow"]["gas"] and F["best"]["gas"] else 0
    if t < k - .3 or g < 2: head(cv, t, V[4], "CÁCH CHẠY ĐÚNG", "Lượt nhanh nhất")
    trail(cv, cam, best, T, start("best"), GOOD); ring(cv, cam, best, T, GOOD)
    stripe(cv, cam, CORNER["brake"], "Phanh", REF, seen("best", CORNER["brake"], T), 130)
    if g >= 2:
        stripe(cv, cam, F["best"]["gas"], "Lên ga ở đây", GOOD, seen("best", F["best"]["gas"], T), 130, away=F["slow"]["gas"]); stripe(cv, cam, F["slow"]["gas"], "Xe kia lên ga", BAD, min(fade(t, k), seen("best", F["best"]["gas"], T)), 130, away=F["best"]["gas"])
        show(cv, t, k, "Lên ga sớm hơn", f"{g:.0f}", "m", "so với lượt vào cua quá nhanh")
def o_delta(cv, cam, t, T): delta_bar(cv, t, C("c08") + .1, T, "best", "slow", "So với xe vào cua quá nhanh"); point(cv, cam, at(best, T) + [0, .6, 0], "Lượt nhanh nhất", dy=-30, a=fade(t, C("c08") + .2), dx=280)
def o_compare(cv, cam, t, T):
    """both cars in one picture (DUO in timeline.py), level before the braking point"""
    T2 = T - edit.DT["c09"]; g = float(delta("slow", max(A + 5, min(dist(best, T), dist(slow, T2))))) - float(delta("slow", mapview.LEVEL)); k = round(g, 1)      # + = the slow entry is ahead
    trail(cv, cam, slow, T2, start("slow"), BAD); trail(cv, cam, best, T, start("best"), GOOD); ring(cv, cam, slow, T2, BAD, 28); ring(cv, cam, best, T, GOOD, 28)
    sd = -1 if g < 0 else 1; a = fade(t, C("c09") + .4); mtag(cv, cam, slow, T2, "Vào nhanh", BAD, a, sd, 140); mtag(cv, cam, best, T, "Vào chậm", GOOD, a, -sd, 140)
    u, dy = S.enter(t, C("c09") + .2); S.Card(OW / 2, CY, 600, "m").text("Đang dẫn trước", 28, 500, S.TEXT2).text("Vào nhanh" if k < 0 else "Vào chậm" if k > 0 else "Ngang nhau", 68, 600, BAD if k < 0 else GOOD if k > 0 else S.TEXT1).text(f"{abs(k):.1f} giây".replace(".", ",") if k else "chênh dưới 0,1 giây", 28, 400, S.TEXT2).draw(cv.im, u, dy)
CREDITS = ("Footage: Assetto Corsa replay",) + ((f"Track: {CORNER['track']}",) if CORNER["track"] else ())
ENDCARD = when(5, "Nếu") - .1                     # None = no end card
def o_end(cv, cam, t, T): endcard(cv, t, ENDCARD, CREDITS)
OV = dict(c01=o_rank, c02=o_end_gap, c03=o_title, c04=o_place, c05=o_mistake, c06=o_slow_map, c07=o_right, c08=o_delta, c09=o_compare, c10=o_end)

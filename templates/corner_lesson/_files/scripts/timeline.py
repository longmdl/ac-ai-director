"""The edit: YOURS TO EDIT. Each narration section = a list of clips (clip name, take from plan.py, start inside the take, cut point).
start:     seconds into the take, or place("best", metres, lead) = `lead` seconds before that pass reaches that point on the lap
cut point: a word of the section's script (the next clip starts on that word), ("word", 2) = its 2nd use, seconds from the first word,
           or None = until the section ends. Nothing is ever slowed down or sped up. Check with:  python scripts/edit.py"""
from facts import CORNER, AP, Z, TURN, t_at
def place(role, s, lead=1.): return ("T", float(t_at(role, s)) - lead)
def until(role, s, lead=0.): return ("E", float(t_at(role, s)) - lead)     # the clip ENDS at that moment: start the next clip with place() of the same moment, and the movement goes on without a jump
# few cuts: about 6 s per clip. One idea = one held clip; never cut between braking and the exit, never jump back inside an explanation; the teaching sections are seen from above
SEC = [
 (1, [("c01", "s1_chase", place("slow", CORNER["brake"], 1.2), "Vậy"), ("c02", "s1_end", place("slow", Z - 100, 2.4), None)]),
 (2, [("c03", "s2_pack", 1.2, "Hôm"), ("c04", "s2_air", .6, None)]),
 (3, [("c05", "s3_run", until("slow", CORNER["brake"], 1.), 2.5), ("c06", "s3_map", place("slow", CORNER["brake"], 1.), None)]),
 (4, [("c07", "s4_map", place("best", CORNER["brake"], 1.), "Nhờ"), ("c08", "s4_run", place("best", CORNER["exit"], .3), None)]),
 (5, [("c09", "s4_map", place("best", TURN, 1.2), "Nếu"), ("c10", "s5_hero", .6, None)]),
]
DUO = {"c09": ("slow", "s3_map")}      # both cars in one picture: the car of this other pass is added to the clip, level at mapview.LEVEL. Both takes must be map_cam
# what overlays.py draws on each clip, in plain words. Before filming, the shot sense check can only know this from here. Facts only, no reasons
SHOWS = dict(
    c01="card: how much earlier this car is at the apex than the fastest lap", c02="card: how much it has lost to the fastest lap at the end of the straight", c03="big title", c04="card: name of the corner, number of laps compared",
    c05="section title 'the mistake: too fast in'; label on the car: 'the car from the beginning'",
    c06="red ring around the same car and a red line behind it; marks on the road at turn-in and apex; card with both cars' turn-in speeds; then the stretch where it waits, and a red mark where it gets on the throttle",
    c07="section title 'the right way: the fastest lap'; green ring and line; marks on the road: where it brakes, where it gets on the throttle (green) and where the other car did (red); card with the metres between them",
    c08="label on the car: fastest lap; live delta bar: its time to the 'too fast in' car, red to the left = behind, green to the right = ahead, with the seconds", c09="both cars in the same picture, side by side from the same start, red 'fast in' and green 'slow in', each with its line; live card: who leads and by how much",
    c10="end card")
PAUSE = {}                  # {section: seconds of picture with no voice after it}, e.g. {1: 3.0} for a spin; AC's own sound comes up there
TITLE = (2, "vào")          # the big title lands on this word; the music drop lands here too
LEAK = (2, 5)               # sections that start with the warm light leak; every other section change is a whip
CUT15 = (2, 1)              # the 15 s cut ends after this caption: (section, number of the caption in it)
THUMB = ("c02", .6, ["VÀO CHẬM,", "RA NHANH"], "Tới apex sớm, mà vẫn chậm hơn")   # clip, seconds into it, title, line under it
BOT = {}                    # {clip: y} crop a clip above y (of 1600) if something is in the way at the bottom of the frame

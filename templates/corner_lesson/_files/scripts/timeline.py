"""The edit: YOURS TO EDIT. Each narration section = a list of clips (clip name, take from plan.py, start inside the take, cut point).
start:     seconds into the take, or place("best", metres, lead) = `lead` seconds before that pass reaches that point on the lap
cut point: a word of the section's script (the next clip starts on that word), ("word", 2) = its 2nd use, seconds from the first word,
           or None = until the section ends. Nothing is ever slowed down or sped up. Check with:  python scripts/edit.py"""
from facts import CORNER, AP, Z, TURN, t_at
def place(role, s, lead=1.): return ("T", float(t_at(role, s)) - lead)
# few cuts: about 6 s per clip. One idea = one held clip; never cut between braking and the exit; the teaching sections are seen from above
SEC = [
 (1, [("c01", "s1_chase", place("slow", CORNER["brake"], 1.2), "Vậy"), ("c02", "s1_end", place("slow", Z - 100, 2.4), None)]),
 (2, [("c03", "s2_pack", 1.2, "Hôm"), ("c04", "s2_air", .6, None)]),
 (3, [("c05", "s3_brake", place("slow", CORNER["brake"], .8), "Tới"), ("c06", "s3_map", place("slow", CORNER["brake"], 1.2), "Vào"), ("c06b", "s3_glide", place("slow", AP, 1.6), None)]),
 (4, [("c07", "s4_map", place("best", CORNER["brake"], 1.6), "Nhờ"), ("c08", "s4_run", place("best", CORNER["exit"], .3), None)]),
 (5, [("c09", "s4_map", place("best", TURN, 1.2), "Nếu"), ("c10", "s5_hero", .6, None)]),
]
DUO = {"c09": ("slow", "s3_map")}      # both cars in one picture: the car of this other pass is added to the clip, level at mapview.LEVEL. Both takes must be map_cam
PAUSE = {}                  # {section: seconds of picture with no voice after it}, e.g. {1: 3.0} for a spin; AC's own sound comes up there
TITLE = (2, "vào")          # the big title lands on this word; the music drop lands here too
LEAK = (2, 5)               # sections that start with the warm light leak; every other section change is a whip
CUT15 = (2, 1)              # the 15 s cut ends after this caption: (section, number of the caption in it)
THUMB = ("c02", .6, ["VÀO CHẬM,", "RA NHANH"], "Tới apex sớm, mà vẫn chậm hơn")   # clip, seconds into it, title, line under it
BOT = {}                    # {clip: y} crop a clip above y (of 1600) if something is in the way at the bottom of the frame

"""The edit: YOURS TO EDIT. Each narration section = a list of clips (clip name, take from plan.py, start inside the take, cut point).
start:     seconds into the take, or place("best", metres, lead) = `lead` seconds before that pass reaches that point on the lap
cut point: a word of the section's script (the next clip starts on that word), ("word", 2) = its 2nd use, seconds from the first word,
           or None = until the section ends. Nothing is ever slowed down or sped up. Check with:  python scripts/edit.py"""
from facts import CORNER, AP, Z, TURN, t_at
def place(role, s, lead=1.): return ("T", float(t_at(role, s)) - lead)
SEC = [
 (1, [("c01", "s1_chase", place("slow", TURN, 1.2), "Trong"), ("c02", "s1_apex", place("slow", AP, .6), "đây"), ("c03", "s1_exit", place("slow", AP, .7), "Vậy"), ("c04", "s1_end", place("slow", Z - 100, 2.4), None)]),
 (2, [("c05", "s2_pack", 1.2, "Hôm"), ("c06", "s2_air", .6, None)]),
 (3, [("c07", "s3_brake", place("slow", CORNER["brake"], 1.2), "Tới"), ("c08", "s1_top", place("slow", TURN, 1.0), "còn"), ("c09", "s4_brake", place("best", CORNER["brake"], 1.7), ("km/h", 2)), ("c09b", "s4_apex", place("best", AP, 1.2), "Vào"), ("c10", "s3_side", place("slow", AP, 1.2), None)]),
 (4, [("c11", "s4_high", place("best", CORNER["brake"], 1.3), "nên"), ("c12a", "s4_apex", place("best", AP, .3), "và"), ("c12", "s4_top", place("best", AP, .3), "Nhờ"), ("c13", "s4_exit", place("best", AP, .2), None)]),
 (5, [("c14", "s2_air", 5.4, "để"), ("c15", "s5_hero", .6, None)]),
]
PAUSE = {}                  # {section: seconds of picture with no voice after it}, e.g. {1: 3.0} for a spin; AC's own sound comes up there
TITLE = (2, "vào")          # the big title lands on this word; the music drop lands here too
LEAK = (2, 5)               # sections that start with the warm light leak; every other section change is a whip
CUT15 = (2, 1)              # the 15 s cut ends after this caption: (section, number of the caption in it)
THUMB = ("c02", .6, ["VÀO CHẬM,", "RA NHANH"], "Tới apex sớm, mà vẫn chậm hơn")   # clip, seconds into it, title, line under it
BOT = {}                    # {clip: y} crop a clip above y (of 1600) if something is in the way at the bottom of the frame

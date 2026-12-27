"""Captions, word for word from docs/captions.txt, timed from the spoken words.  python scripts/caps.py prints them"""
import edit, words
from words import N, CH, SC
CAPS = []; TW = {n: [(w, round(edit.VO[n] + a, 3), round(edit.VO[n] + b, 3)) for w, a, b in words.WT[n]] for n in SC}
for n, ch in CH.items():
    on, off = edit.SP[n]; idx = [words.chunk_span(n, j) for j in range(len(ch))]
    for z, (c, (i0, i1)) in enumerate(zip(ch, idx)):
        s = edit.VO[n] if z == 0 else TW[n][i0][1]; e = edit.VO[n] + off - on + .2 if z == len(ch) - 1 else TW[n][idx[z + 1][0]][1]; e = min(e, TW[n][i1][2] + .6)
        CAPS.append((round(s, 3), round(e, 3), c))
def when(n, w, k=0, end=False):
    """output time of the k-th use (0 = first) of a script word in section n"""
    x = words.find(n, w, k); return round(edit.VO[n] + (x[2] if end else x[1]), 3)
if __name__ == "__main__":
    for a, b, c in CAPS: print(f"{a:7.2f} {b - a:5.2f} s", c, "<<< on screen very briefly" if b - a < .6 else "")
    print(len(CAPS), "captions ok")

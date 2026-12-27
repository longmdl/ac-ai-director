"""The script, its captions and when every word is spoken.
docs/script.txt    numbered sections ("01. Title"), one spoken phrase per line; [lines in brackets] are notes, not spoken
docs/captions.txt  the same words cut into captions, | = line break (made from the script if missing; edit it freely, it must stay word for word)
python scripts/words.py [--new]   checks them (--new makes docs/captions.txt again from the script)"""
import re, os, sys, json, difflib, unicodedata, acd
VOICE_DIR = os.environ.get("VOICE_DIR") or acd.project("voice_dir", "voice/clips"); STT_DIR = VOICE_DIR + "/stt"
def sections(p="docs/script.txt"):
    S = {}; n = None
    if not os.path.exists(p): raise SystemExit(f"{p} is missing (python scripts/starter.py writes a first version)")
    for l in open(p, encoding="utf-8-sig"):
        l = l.strip()
        if re.match(r"\d\d\. ", l): n = int(l[:2]); S[n] = []
        elif l and not l.startswith("[") and n is not None: S[n].append(l)
    return S
def titles(p="docs/script.txt"): return {int(l[:2]): l[3:].strip() for l in open(p, encoding="utf-8-sig") if re.match(r"\d\d\. ", l)}
def _two(t, limit=30):
    if len(t) <= limit: return t
    w = t.split(); return min((" ".join(w[:i]) + "|" + " ".join(w[i:]) for i in range(1, len(w))), key=lambda x: abs(len(x.split("|")[0]) - len(x.split("|")[1])) + (0 if x.split("|")[0][-1] in ",.:" else 3))
def chunk(line, most=56):
    """captions of one script line: at most two lines of about 30 letters each"""
    if len(line) <= most: return [_two(line)]
    w = line.split(); i = min(range(1, len(w)), key=lambda i: abs(len(" ".join(w[:i])) - len(line) / 2) - (9 if w[i - 1][-1] in ",.:;?!" else 0))
    return chunk(" ".join(w[:i])) + chunk(" ".join(w[i:]))
def write_captions(p="docs/captions.txt"):
    T = titles(); open(p, "w", encoding="utf8").write("\n".join(f"{n:02}. {T[n]}\n" + "\n".join(c for l in ls for c in chunk(l)) + "\n" for n, ls in sections().items()))
SC = {n: " ".join(" ".join(v).split()) for n, v in sections().items()}
if not os.path.exists("docs/captions.txt") or "--new" in sys.argv[1:]: write_captions()
CH = sections("docs/captions.txt")
for n in SC:
    a, b = SC[n].split(), " ".join(CH.get(n, [])).replace("|", " ").split()
    if a != b:
        i = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
        raise SystemExit(f"docs/captions.txt section {n:02} does not match docs/script.txt near: \"{' '.join(a[max(0, i - 3):i + 3])}\"  (python scripts/words.py --new makes it again)")
if set(CH) != set(SC): raise SystemExit("docs/captions.txt and docs/script.txt have different sections")
N = lambda w: re.sub(r"[^a-z0-9]", "", "".join(c for c in unicodedata.normalize("NFD", w.lower().replace("đ", "d")) if unicodedata.category(c) != "Mn"))
READY = os.path.exists(f"{VOICE_DIR}/speech.json")
SP = {int(k): v for k, v in json.load(open(f"{VOICE_DIR}/speech.json")).items()} if READY else {n: [.13, .13 + len(SC[n]) / 14.5] for n in SC}   # no voice yet: a guess, so the edit can be drafted
if READY and set(SP) != set(SC): raise SystemExit("the voice clips and docs/script.txt have different sections: make the voice again (docs/SCRIPT_GUIDE.md)")
def _align(n):
    """every script word of section n: (word, start, end) in seconds from its first word"""
    on, off = SP[n]; sw = SC[n].split(); a = [N(w) for w in sw]; at = [None] * len(a)
    if READY:
        W = json.load(open(f"{STT_DIR}/L{n}_v1.json", encoding="utf8"))
        for i, j, k in difflib.SequenceMatcher(None, a, [N(w["w"]) for w in W], autojunk=False).get_matching_blocks():
            for m in range(k): at[i + m] = (W[j + m]["s"], W[j + m]["e"])
    known = [-1] + [i for i, x in enumerate(at) if x] + [len(at)]      # words the transcript writes differently: spread between their neighbours
    for p, r in zip(known, known[1:]):
        t0 = on if p < 0 else at[p][1]; t1 = off if r == len(at) else at[r][0]
        for i in range(p + 1, r): u = (t1 - t0) / (r - p - 1); at[i] = (t0 + u * (i - p - 1), t0 + u * (i - p))
    return [(sw[i], round(at[i][0] - on, 3), round(at[i][1] - on, 3)) for i in range(len(sw))]
WT = {n: _align(n) for n in SC}
def find(n, w, k=0):
    b = lambda x: x.strip("\"'“”.,:;?!…()"); h = [x for x in WT[n] if b(x[0]) == b(w)] or [x for x in WT[n] if N(x[0]) == N(w)]   # exact spelling first ("Vào" is not "vào")
    if len(h) <= k: raise SystemExit(f"the word \"{w}\"{f' (use {k + 1})' if k else ''} is not in section {n:02} of docs/script.txt")
    return h[k]
def chunk_span(n, j):
    """(first word index, last word index) of caption j (0 = first) of section n"""
    k = sum(len(c.replace("|", " ").split()) for c in CH[n][:j]); return k, k + len(CH[n][j].replace("|", " ").split()) - 1
if __name__ == "__main__": print(len(SC), "sections,", sum(len(c) for c in CH.values()), "captions, word for word ok;", "timed from the voice" if READY else "no voice yet, times are guesses")

"""Vietnamese spelling of numbers and units for the AI voice (captions keep the digits).  python scripts/spell.py  -> docs/tts_text.txt from docs/script.txt"""
import re
D = "không một hai ba bốn năm sáu bảy tám chín".split()
def _u3(n, lead=False):
    h, t, u = n // 100, n // 10 % 10, n % 10; o = []
    if h or lead: o += [D[h], "trăm"]
    if t == 0:
        if u: o += (["lẻ"] if (h or lead) else []) + [D[u]]
    else:
        o += ["mười"] if t == 1 else [D[t], "mươi"]
        if u: o.append("mốt" if u == 1 and t > 1 else "lăm" if u == 5 else D[u])
    return " ".join(o)
def number(n):
    if n == 0: return D[0]
    k, r = divmod(n, 1000)
    if k == 0: return _u3(r)
    return (number(k) + " nghìn" + (" " + _u3(r, True) if r else ""))
def say(t):
    t = re.sub(r"km/h", "ki lô mét trên giờ", t); t = re.sub(r"(\d)\s*%", r"\1 phần trăm", t); t = re.sub(r"(\d)\s*m\b", r"\1 mét", t)
    t = re.sub(r"(\d+)[,.](\d{1,2})(?!\d)", lambda m: number(int(m[1])) + " phẩy " + " ".join(D[int(c)] for c in m[2]), t); return re.sub(r"\d+", lambda m: number(int(m[0])), t)
def convert(src="docs/script.txt", dst="docs/tts_text.txt"):
    L = open(src, encoding="utf-8-sig").read().splitlines(); open(dst, "w", encoding="utf8").write("\n".join(l if re.match(r"\d\d\. ", l) or l.startswith("[") else say(l) for l in L) + "\n")
if __name__ == "__main__": import acd; convert(); print("wrote docs/tts_text.txt: read it through, and spell anything the voice says wrong the way it sounds")

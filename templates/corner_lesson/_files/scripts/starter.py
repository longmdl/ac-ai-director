"""First draft of the script, filled with this lesson's real numbers:  python scripts/starter.py [--force]
Writes docs/script.txt, docs/tts_text.txt (numbers spelled out for the AI voice) and docs/captions.txt. Then make it your own (docs/SCRIPT_GUIDE.md);
if you change the words that timeline.py and overlays.py point at, change them there too."""
import os, sys, acd, facts as X, spell
vn = lambda v, n=1: f"{abs(v):.{n}f}".replace(".", ",")
def build():
    f, C = X.F, X.CORNER; s, b = f["slow"], f["best"]; g = X.dgas("slow") if s["gas"] and b["gas"] else 0; dv = s["v_turn"] - b["v_turn"]
    if dv < 3: raise SystemExit(f"the slow pass turned in only {dv:.0f} km/h faster, so \"came in too fast\" would not be true: choose another pass (passes.py --slow N)")
    where = f"ở {C['track']}" if C.get("track") else "của khúc cua này"
    return f"""01. Mở đầu
Anh em nhìn thử chiếc này nhé.
Trong {X.N} lượt|qua khúc cua này,
đây là chiếc tới apex|sớm hơn cả lượt nhanh nhất.
Vậy mà tới cuối đoạn thẳng, / nó lại chậm hơn {vn(s['d_end'], 1 if abs(s['d_end']) >= .15 else 2)} giây.

02. Vào đề
Câu "vào chậm, ra nhanh" / chắc anh em mình|ai cũng từng nghe rồi ha.
Hôm nay cùng mình mở số liệu|{where} / ra xem cho rõ nhé.

03. Lỗi: vào cua quá nhanh
Lỗi ở đây|là vào cua quá nhanh.
Tới lúc bẻ lái,|xe này còn chạy {s['v_turn']:.0f} km/h,
còn lượt nhanh nhất|chỉ {b['v_turn']:.0f} km/h.
Vào nhanh quá / thì phải chờ xe chậm lại|rồi mới lên ga được.

04. Cách chạy đúng
Lượt nhanh nhất|vào cua chậm hơn một chút,
nên xe xoay xong sớm, / và lên ga {f'sớm hơn {g:.0f} mét' if g >= 2 else 'được dứt khoát hơn'}.
Nhờ vậy mà cả đoạn thẳng phía sau,|xe luôn chạy nhanh hơn.

05. Kết
Lần tới gặp cua chậm, / anh em cứ kiên nhẫn|một chút lúc vào,
để dành phần nhanh|cho lúc ra nhé.
Nếu thấy hay,|hãy nhớ theo dõi / {acd.CHANNEL}. / Chào mọi người!
"""
if __name__ == "__main__":
    if os.path.exists("docs/script.txt") and open("docs/script.txt", encoding="utf8").read().strip() and "--force" not in sys.argv[1:]: raise SystemExit("docs/script.txt already has text; --force replaces it")
    t = build(); os.makedirs("docs", exist_ok=True); w = lambda p, x: open(p, "w", encoding="utf8").write(x)      # | = line break, / = next caption: only in captions.txt
    w("docs/script.txt", t.replace(" / ", " ").replace("|", " ")); w("docs/captions.txt", t.replace(" / ", "\n")); spell.convert(); sys.argv = ["x"]; import words
    print(open("docs/script.txt", encoding="utf8").read()); print("wrote docs/script.txt, docs/tts_text.txt, docs/captions.txt")

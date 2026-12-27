"""House style: caption colour/position constants and the overlay QA gate."""
from PIL import Image
import sum_style as S

def test_house_constants():
    assert S.LIME == (209, 221, 41) and S.CAP_Y == 1260
    assert "bt709" in " ".join(S.FFMPEG_TAGS)

def test_caption_renders_lime_text():
    img = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    S.caption(img, "Turn 1 survival")
    px = [p for p in img.getdata() if p[3] == 255 and p[:3] == S.LIME]
    assert len(px) > 500

def test_qa_gate_flags_overlap():
    S.qa_reset()
    S.qa_add("card", (0, 0, 600, 400), "c1")
    S.qa_add("text", (40, 40, 400, 100), "c1", "one")
    S.qa_add("text", (40, 80, 400, 140), "c1", "two")      # overlaps "one"
    assert any(b[0] == "overlap" for b in S.qa_check())
    S.qa_reset()
    S.qa_add("card", (0, 0, 600, 400), "c1")
    S.qa_add("card", (100, 100, 700, 500), "c2")          # cards overlap
    assert any(b[0] == "card/card" for b in S.qa_check())
    S.qa_reset()
    S.qa_add("card", (0, 0, 600, 400), "c1")
    S.qa_add("text", (40, 40, 400, 100), "c1", "one")
    S.qa_add("text", (40, 200, 400, 260), "c1", "two")
    assert not S.qa_check()

def test_delta_bar_direction_colour_and_number():
    """iRacing's way round: ahead of the reference = green to the right with a minus time, behind = red to the left with a plus time"""
    def draw(v, scale=None):
        im = Image.new("RGBA", (1080, 600), (0, 0, 0, 0)); S.qa_reset(); S.delta_bar(im, v, "So với lượt nhanh nhất", y=100, scale=scale); assert not S.qa_check()
        b = next(q[1] for q in S.QA if q[0] == "bar"); mid, row = (b[0] + b[2]) / 2, int((b[1] + b[3]) / 2)
        x = {c: [i for i in range(int(b[0]) + 2, int(b[2]) - 2) if im.getpixel((i, row))[:3] == c] for c in (S.GAIN, S.LOSS)}
        return x[S.GAIN], x[S.LOSS], mid, (b[2] - b[0]) / 2, next(q[3] for q in S.QA if q[0] == "text" and q[3][-1].isdigit())
    g, r, mid, half, t = draw(-.25); assert g and not r and min(g) >= mid and abs(max(g) - mid - half / 2) < 3 and t == "−0,25"
    g, r, mid, half, t = draw(.25); assert r and not g and max(r) <= mid and abs(mid - min(r) - half / 2) < 3 and t == "+0,25"
    g, r, *_, t = draw(.004); assert not g and not r and t == "0,00"
    g, r, mid, half, t = draw(3.); assert t == "+3,00" and mid - min(r) <= half                    # longer than the scale: the bar is full, the number goes on
    assert abs(len(draw(-.25, 1.)[0]) - half / 4) < 4

def test_delta_curve_has_no_lag():
    import numpy as np
    s = np.arange(0, 1000, 1.5); t_ref = s / 50; d = .4 / (1 + np.exp(-(s - 500) / 15)); rng = np.random.default_rng(1)
    f = S.delta_curve(s, t_ref + d + rng.normal(0, .002, len(s)), s, t_ref, 100, 900); q = np.arange(110, 890, 1.); y = np.array([f(x) for x in q])
    assert abs(y - np.interp(q, s, d)).max() < .02 and abs(q[np.argmin(abs(y - .2))] - 500) < 3 and f(100) == 0 and np.abs(np.diff(y, 2)).max() < .0008
    ahead = S.delta_curve(s, s / 60, s, s / 50, 100, 900); assert ahead(900) < ahead(500) < 0

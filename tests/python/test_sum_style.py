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

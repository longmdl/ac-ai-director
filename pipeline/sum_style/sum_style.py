"""Saigon United Motorsport (SUM) text style for 1080x1920 shorts.

Measured from the 5 SUM reference reels (see ../SUM_STYLE_GUIDE.md).
Import from any video script:

    import acd   # project scripts: puts <repo>/pipeline/sum_style on sys.path
    import sum_style as S
    S.caption(img, "Trung bình một lobby online", alpha=1)    # PIL RGBA canvas 1080x1920
    S.title(img, ["SLIP", "STREAM"])
    S.label(img, x, y, "GIỮ LINE")
    S.endcard(img, bg_frame, caption_text)

All functions draw onto a PIL RGBA image in place. Sizes are in px at 1080x1920.
"""
import os
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
FD = os.path.join(HERE, "fonts")

# ---- palette -------------------------------------------------------------
LIME = (209, 221, 41)      # #D1DD29  caption/title fill: interior-pixel median of all 5 reels decoded as BT.709
                           # (encode with bt709 matrix + tags, see FFMPEG_TAGS, or phones show it greener)
BLACK = (0, 0, 0)          # stroke + hard shadow
WHITE = (255, 255, 255)    # secondary text (credits, sub-lines, mistake labels)
RED = (255, 59, 48)        # accent only for "mistake" pointers (not in refs, kept from our own overlays)
DIM = 0.45                 # end-card background brightness

# ---- layout (1080x1920) --------------------------------------------------
W, H = 1080, 1920
CAP_Y = 1260               # caption block centre: lower third (65.6 %), above TikTok/Reels bottom UI (bottom 22 % = y>1500)
CAP_SIZE = 46              # Alexandria Bold (house font for captions)
CAP_LH = 58                # line pitch
CAP_MAXW = 780             # x 150..930: clear of the right-hand button column (x > 950)
CAP_STROKE = 3
CAP_SHADOW = (3, 4)
TITLE_SIZE = 200           # Inter Black, ALL CAPS, 1-2 words per line
TITLE_LH = 1.1
TITLE_STROKE = 8
TITLE_SHADOW = (7, 8)
TITLE_Y = 760              # centre of the big title block
TITLE_MAXW = 960
SAFE_TOP, SAFE_BOTTOM = 160, 1600   # keep text out of TikTok UI

_cache = {}

# ffmpeg output args so the RGB values above are what phones display (BT.709, tagged)
FFMPEG_TAGS = ["-vf", "scale=out_color_matrix=bt709:out_range=tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]


def font(kind, size):
    """kind: cap (Alexandria Bold, captions), sub (Roboto Bold), title (Inter Black), label (Roboto Black),
    italic (Roboto Light Italic), num (Inter Black, tabular stat numbers), body (Roboto Medium)."""
    key = (kind, size)
    if key not in _cache:
        file, var = {
            "cap": ("Alexandria[wght].ttf", b"Bold"),
            "sub": ("Roboto[wdth,wght].ttf", b"Bold"),
            "body": ("Roboto[wdth,wght].ttf", b"Medium"),
            "label": ("Roboto[wdth,wght].ttf", b"Black"),
            "title": ("Alexandria[wght].ttf", b"Black"),
            "titlesub": ("Alexandria[wght].ttf", b"SemiBold"),
            "ui": ("Inter[opsz,wght].ttf", b"Regular"),
            "ui5": ("Inter[opsz,wght].ttf", b"Medium"),
            "ui6": ("Inter[opsz,wght].ttf", b"SemiBold"),
            "num": ("Inter[opsz,wght].ttf", b"Black"),
            "italic": ("Roboto-Italic[wdth,wght].ttf", b"Light Italic"),
        }[kind]
        f = ImageFont.truetype(os.path.join(FD, file), size)
        f.set_variation_by_name(var)
        _cache[key] = f
    return _cache[key]


def _a(c, a):
    return tuple(c[:3]) + (int(255 * max(0, min(1, a))),)


_SH_CACHE = {}


def styled_text(img, xy, text, f, fill=LIME, stroke=CAP_STROKE, shadow=CAP_SHADOW,
                alpha=1.0, anchor="mm", soft=0.8):
    """SUM text treatment: black outline + hard black drop shadow (slightly soft)."""
    if alpha <= 0:
        return
    x, y = xy
    if shadow:
        # Fast path (same pixels): draw + blur the shadow on a small padded tile around the text instead of the full
        # 1080x1920 canvas, and reuse the tile while text/size/alpha/sub-pixel position stay the same.
        sx, sy = x + shadow[0], y + shadow[1]; ix, iy = int(sx // 1), int(sy // 1)
        key = (text, id(f), anchor, stroke, round(alpha, 4), soft, round(sx - ix, 4), round(sy - iy, 4))
        hit = _SH_CACHE.get(key)
        if hit is None:
            bb = ImageDraw.Draw(img).textbbox((sx - ix, sy - iy), text, font=f, anchor=anchor, stroke_width=stroke)
            P = 8; ox, oy = int(bb[0] // 1) - P, int(bb[1] // 1) - P
            sh = Image.new("RGBA", (int(bb[2] - bb[0]) + 2 * P + 2, int(bb[3] - bb[1]) + 2 * P + 2), (0, 0, 0, 0))
            ImageDraw.Draw(sh).text((sx - ix - ox, sy - iy - oy), text, font=f, anchor=anchor,
                                    fill=_a(BLACK, alpha), stroke_width=stroke, stroke_fill=_a(BLACK, alpha))
            if soft:
                sh = sh.filter(ImageFilter.GaussianBlur(soft))
            if len(_SH_CACHE) > 4000: _SH_CACHE.clear()
            hit = _SH_CACHE[key] = (sh, ox, oy)
        sh, ox, oy = hit; dx, dy = ix + ox, iy + oy
        cx0, cy0 = max(0, -dx), max(0, -dy); cx1, cy1 = min(sh.width, img.width - dx), min(sh.height, img.height - dy)
        if cx1 > cx0 and cy1 > cy0:
            img.alpha_composite(sh, (dx + cx0, dy + cy0), (cx0, cy0, cx1, cy1))
    ImageDraw.Draw(img).text((x, y), text, font=f, anchor=anchor, fill=_a(fill, alpha),
                             stroke_width=stroke, stroke_fill=_a(BLACK, alpha))
    if alpha > .05: qa_add("styled", ImageDraw.Draw(img).textbbox((x, y), text, font=f, anchor=anchor, stroke_width=stroke), None, text)


def wrap(text, f, maxw):
    d = ImageDraw.Draw(Image.new("L", (1, 1)))
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    return lines


def _balanced(text, f, maxw):
    """1-2 lines, split where the two lines are closest in width (no one-word orphans)"""
    d = ImageDraw.Draw(Image.new("L", (1, 1))); w = text.split()
    if d.textlength(text, font=f) <= maxw or len(w) < 2: return [text]
    best = None
    for k in range(1, len(w)):
        a, b = " ".join(w[:k]), " ".join(w[k:]); m = max(d.textlength(a, font=f), d.textlength(b, font=f))
        if best is None or m < best[0]: best = (m, [a, b])
    return best[1] if best[0] <= maxw else wrap(text, f, maxw)


def caption(img, text, alpha=1.0, y=CAP_Y, color=LIME):
    """Sentence-chunk caption: Alexandria Bold 46 (down to 40 to avoid a third line), yellow #D1DD29,
    lower third (block centred at y=1260), no box. '|' forces a line break."""
    parts = [p.strip() for p in text.split("|")]
    for size in (CAP_SIZE, 44, 42, 40):
        f = font("cap", size); lines = []
        for p in parts:
            lines += _balanced(p, f, CAP_MAXW) if len(parts) == 1 else wrap(p, f, CAP_MAXW)
        if len(lines) <= 2: break
    lh = CAP_LH * size / CAP_SIZE
    y0 = y - lh * (len(lines) - 1) / 2
    for i, l in enumerate(lines):
        styled_text(img, (W / 2, y0 + i * lh), l, f, color, alpha=alpha)


def title(img, lines, alpha=1.0, y=TITLE_Y, size=TITLE_SIZE, colors=None, scale=1.0, note=None):
    """Keyword title: Inter Black ALL CAPS, lime, thick outline + hard shadow, centred.
    lines: list of str. colors: optional per-line colour list. scale: pop factor (1 = rest).
    note: optional small lime line above (Roboto Bold 34), like '(tùy từng phiên bản)'.
    With TITLE_STYLE == "box" (the default) the title is drawn in the house title box instead (boxed_title)."""
    if TITLE_STYLE == "box":
        r = boxed_title(img, lines, alpha, y=y, size=min(size, 150), scale=scale)
        if note: styled_text(img, (W / 2, r[1] - 40), note, font("sub", 34), LIME, alpha=alpha)
        return r[1], r[3]
    d = ImageDraw.Draw(img)
    s = size
    while s > 60 and max(d.textlength(l, font=font("title", s)) for l in lines) > TITLE_MAXW:
        s -= 4
    s = max(20, int(s * scale))
    f = font("title", s)
    lh = s * TITLE_LH
    y0 = y - lh * (len(lines) - 1) / 2
    k = s / TITLE_SIZE
    if note:
        styled_text(img, (W / 2, y0 - lh / 2 - 30), note, font("sub", 34), LIME, alpha=alpha)
    for i, l in enumerate(lines):
        c = colors[i] if colors else LIME
        styled_text(img, (W / 2, y0 + i * lh), l, f, c, stroke=max(3, round(TITLE_STROKE * k)),
                    shadow=(round(TITLE_SHADOW[0] * k), round(TITLE_SHADOW[1] * k)), alpha=alpha, soft=0)
    return y0 - lh / 2, y0 + lh * (len(lines) - .5)


def header(img, big, sub=None, alpha=1.0, y=300, big_color=LIME, size=120):
    """Section header in the top third: keyword title + optional Roboto Bold sub-line (white).
    With TITLE_STYLE == "box" (the default): the keyword in the title box, the sub-line in white below it."""
    if TITLE_STYLE == "box":
        boxed_title(img, [big], alpha, y=y, size=min(size, 110), sub=sub); return
    top, bot = title(img, [big], alpha, y=y, size=size, colors=[big_color])
    if sub:
        styled_text(img, (W / 2, bot + 36), sub, font("titlesub", 46), WHITE, alpha=alpha)


def label(img, x, y, text, color=LIME, alpha=1.0, size=40, anchor="mm"):
    """On-footage label (car tags): Roboto Black, outline + shadow, no box."""
    styled_text(img, (x, y), text, font("label", size), color, stroke=3, shadow=(3, 4), alpha=alpha, anchor=anchor)


def credit(img, text, alpha=1.0, xy=(24, 24)):
    """Source credit (e.g. 'Initial D - First Stage'): Roboto Light Italic 26, white, top-left of the picture."""
    ImageDraw.Draw(img).text(xy, text, font=font("italic", 26), fill=_a(WHITE, .9 * alpha), anchor="la")


# ---- overlay design system (panels, telemetry, stat cards, arrow labels, end card) -------------
# Rules (see SUM_STYLE_GUIDE.md "Overlay design rules"): 4 px grid, padding 24 (cards) / 12x8 (labels),
# one graphite ramp, hairline borders 8 %, no gradients/glows/coloured shadows, 3 text roles, weights 400/500/600,
# sentence case, no italics, tabular numbers, radii 14 outer / 8 inner, quiet motion (fade + 8 px rise, ease-out cubic 180 ms).
SURFACE = (22, 23, 26)          # panel fill
SURFACE_A = 0.88
TRACK = (255, 255, 255, 26)     # bar tracks / dividers (10 %)
BORDER = (255, 255, 255, 20)    # hairline (8 %)
TEXT1 = (242, 242, 239)         # primary
TEXT2 = (176, 179, 184)         # secondary
TEXT3 = (122, 125, 131)         # muted
ACCENT = LIME                   # the one accent, used rarely (key figure / progress)
MISTAKE = (232, 72, 60)         # pointer line colour for mistakes (lines only, never text)
GRID, PAD, R_OUT, R_IN = 4, 24, 14, 8
RISE, ENTER_S = 8, 0.18


def ease_out(u):
    u = max(0.0, min(1.0, u)); return 1 - (1 - u) ** 3


def enter(t, start):
    """quiet entrance: (alpha, dy). One curve everywhere."""
    if t < start: return 0.0, RISE
    e = ease_out((t - start) / ENTER_S); return e, (1 - e) * RISE


def g4(v):
    return int(round(v / GRID) * GRID)


def panel(img, box, alpha=1.0, r=R_OUT, fill=SURFACE, fa=SURFACE_A, border=True):
    if alpha <= 0: return
    x0, y0, x1, y1 = [int(v) for v in box]
    d = ImageDraw.Draw(img)
    # tile the size of the box (+1 px) instead of a full-canvas layer: same pixels, far less work
    tx, ty = max(0, x0), max(0, y0); tw, th = min(img.width, x1 + 2) - tx, min(img.height, y1 + 2) - ty
    if tw <= 0 or th <= 0: return
    lay = Image.new("RGBA", (tw, th), (0, 0, 0, 0)); g = ImageDraw.Draw(lay)
    g.rounded_rectangle((x0 - tx, y0 - ty, x1 - tx, y1 - ty), r, fill=fill + (int(255 * fa * alpha),),
                        outline=(BORDER[:3] + (int(BORDER[3] * alpha),)) if border else None, width=1)
    img.alpha_composite(lay, (tx, ty))


def ptext(img, xy, text, size=28, weight=400, color=TEXT1, alpha=1.0, anchor="la"):
    f = font({400: "ui", 500: "ui5", 600: "ui6"}[weight], size)
    ImageDraw.Draw(img).text(xy, text, font=f, fill=_a(color, alpha), anchor=anchor)
    return ImageDraw.Draw(img).textlength(text, font=f)


def tnum(img, xy, text, size=64, weight=600, color=TEXT1, alpha=1.0, anchor="ls"):
    """tabular figures: every digit in a cell as wide as '0' (no raqm on this machine for the tnum feature)."""
    f = font({400: "ui", 500: "ui5", 600: "ui6"}[weight], size); d = ImageDraw.Draw(img)
    cw = d.textlength("0", font=f)
    ws = [cw if ch.isdigit() else d.textlength(ch, font=f) for ch in text]; tw = sum(ws)
    x, y = xy
    if anchor[0] == "m": x -= tw / 2
    elif anchor[0] == "r": x -= tw
    va = anchor[1]
    for ch, w in zip(text, ws):
        cx = x + w / 2
        d.text((cx, y), ch, font=f, fill=_a(color, alpha), anchor="m" + va)
        x += w
    return tw


# ---- card layout: rows stacked with ONE gap, same padding on all sides; boxes logged for the QA gate ----
GAP = 16                         # the one gap between stacked elements inside every card
BRAKE = (226, 76, 64)            # telemetry: brake = red (toned to the graphite palette)
THROTTLE = (72, 196, 110)        # telemetry: throttle / gas = green
BAR_H = 8
GAIN, LOSS = THROTTLE, BRAKE     # delta bar: ahead of the reference = green, behind = red
DELTA_SCALE = 0.5                # seconds at a full half of the delta bar; the same in every shot, so bars can be compared
DELTA_H, DELTA_NUM = 28, 56      # bar height, size of the time difference beside it
QA = []                          # [(kind, box, card_id, text)] for the current frame
_cid = [0]


def qa_reset():
    QA.clear()


def qa_add(kind, box, cid=None, text=None):
    QA.append((kind, tuple(float(v) for v in box), cid, text))


def _metrics(size, weight, ref):
    f = font({400: "ui", 500: "ui5", 600: "ui6"}[weight], size)
    asc = -f.getbbox(ref, anchor="ls")[1]; desc = max(0, f.getbbox(ref, anchor="ls")[3])
    return f, asc, desc


class Stack:
    """vertical stack of rows: text, figure (+unit), bar, rule, cols. All rows separated by GAP."""
    def __init__(s): s.rows = []
    def text(s, t, size=28, weight=400, color=TEXT2): s.rows.append(("text", t, size, weight, color)); return s
    def figure(s, t, size=88, color=TEXT1, unit=None, usize=28): s.rows.append(("fig", t, size, color, unit, usize)); return s
    def bar(s, frac, color, track=True): s.rows.append(("bar", max(0.0, min(1.0, frac)), color, track)); return s
    def delta(s, v, scale=None): s.rows.append(("delta", float(v), scale or DELTA_SCALE)); return s
    def rule(s): s.rows.append(("rule",)); return s
    def cols(s, *stacks): s.rows.append(("cols", stacks)); return s

    def _lines(s, r, w):
        """ink-tight metrics: top of the first line's highest glyph, bottom of the last line's lowest glyph,
        so the visible gap between any two rows is exactly GAP"""
        f = font({400: "ui", 500: "ui5", 600: "ui6"}[r[3]], r[2]); L = wrap(r[1], f, w)
        return f, -f.getbbox(L[0], anchor="ls")[1], max(0, f.getbbox(L[-1], anchor="ls")[3]), L

    def _h(s, r, w):
        k = r[0]
        if k == "text":
            f, asc, desc, L = s._lines(r, w); return asc + desc + (len(L) - 1) * round(r[2] * 1.3)
        if k == "fig":
            f, asc, desc = _metrics(r[2], 600, r[1]); return asc + desc
        if k == "bar": return BAR_H
        if k == "rule": return 1
        if k == "delta": return max(DELTA_H, _metrics(DELTA_NUM, 600, "0")[1])
        cw = (w - GAP * (len(r[1]) - 1)) / len(r[1]); return max(st.height(cw) for st in r[1])

    def height(s, w):
        return sum(s._h(r, w) for r in s.rows) + GAP * (len(s.rows) - 1)

    def draw(s, img, x, y, w, alpha, cid):
        d = ImageDraw.Draw(img)
        for r in s.rows:
            h = s._h(r, w); k = r[0]
            if k == "text":
                f, asc, desc, L = s._lines(r, w)
                for n, l in enumerate(L):
                    b = y + asc + n * round(r[2] * 1.3)
                    d.text((x, b), l, font=f, fill=_a(r[4], alpha), anchor="ls")
                    qa_add("text", d.textbbox((x, b), l, font=f, anchor="ls"), cid, l)
            elif k == "fig":
                f, asc, desc = _metrics(r[2], 600, r[1])
                tw = tnum(img, (x, y + asc), r[1], r[2], 600, r[3], alpha, "ls")
                qa_add("text", (x, y, x + tw, y + asc + desc), cid, r[1])
                if r[4]:
                    uf = font("ui", r[5]); ux = x + tw + 12
                    d.text((ux, y + asc), r[4], font=uf, fill=_a(TEXT2, alpha), anchor="ls")
                    qa_add("text", d.textbbox((ux, y + asc), r[4], font=uf, anchor="ls"), cid, r[4])
            elif k == "bar":
                if r[3]: d.rounded_rectangle((x, y, x + w, y + BAR_H), BAR_H // 2, fill=(255, 255, 255, int(26 * alpha)))
                if r[1] > .005: d.rounded_rectangle((x, y, x + max(BAR_H, w * r[1]), y + BAR_H), BAR_H // 2, fill=_a(r[2], alpha))
                qa_add("bar", (x, y, x + w, y + BAR_H), cid)
            elif k == "delta":   # zero in the middle; ahead of the reference = green to the right, behind = red to the left; number in a fixed column
                txt, col = delta_text(r[1]); f, asc, desc = _metrics(DELTA_NUM, 600, "0"); nw = tnum(Image.new("RGBA", (1, 1)), (0, 0), "−0,00", DELTA_NUM)
                bw = int(w - nw - 2 * GAP); by = round(y + (h - DELTA_H) / 2); q = 4; t = Image.new("RGBA", (bw * q, DELTA_H * q), (0, 0, 0, 0)); g = ImageDraw.Draw(t); mid = bw * q / 2
                n = max(-1.0, min(1.0, -r[1] / r[2])) * mid
                if col is not TEXT1: g.rectangle((min(mid, mid + n), 0, max(mid, mid + n), DELTA_H * q), fill=col + (255,))
                m = Image.new("L", t.size, 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, bw * q - 1, DELTA_H * q - 1), R_IN * q, fill=255)
                base = Image.new("RGBA", t.size, (0, 0, 0, 0)); base.paste((255, 255, 255, 26), (0, 0), m); fl = Image.new("RGBA", t.size, (0, 0, 0, 0)); fl.paste(t, (0, 0), m); base.alpha_composite(fl)
                base = base.resize((bw, DELTA_H), Image.BOX); base.putalpha(base.getchannel("A").point(lambda z: int(z * alpha))); img.alpha_composite(base, (int(x), by))
                c = int(x + bw / 2); d.rectangle((c - 1, by - 4, c + 1, by + DELTA_H + 3), fill=_a(TEXT1, alpha)); qa_add("bar", (x, by, x + bw, by + DELTA_H), cid)
                tw = tnum(img, (x + w, y + (h + asc) / 2), txt, DELTA_NUM, 600, col, alpha, "rs"); qa_add("text", (x + w - tw, y + (h - asc) / 2, x + w, y + (h + asc) / 2), cid, txt)
            elif k == "rule":  # hairline divider
                d.line([(x, y), (x + w, y)], fill=(255, 255, 255, int(26 * alpha)), width=1); qa_add("bar", (x, y, x + w, y + 1), cid)
            else:
                n = len(r[1]); cw = (w - GAP * (n - 1)) / n
                for c, st in enumerate(r[1]): st.draw(img, x + c * (cw + GAP), y, cw, alpha, cid)
            qa_add("row", (x, y, x + w, y + h), cid)
            y += h + GAP


class Card(Stack):
    """graphite card: content stack with PAD on every side. w=None -> hug the widest row (single-row pills)."""
    def __init__(s, x, y, w, anchor="l"):
        super().__init__(); s.x, s.y, s.w, s.anchor = x, y, w, anchor

    def draw(s, img, alpha=1.0, dy=0):
        if alpha <= 0: return None
        w = s.w
        if w is None:   # hug: width of the single text row
            r = s.rows[0]; f = font({400: "ui", 500: "ui5", 600: "ui6"}[r[3]], r[2]); w = ImageDraw.Draw(img).textlength(r[1], font=f) + 2 * PAD
        x = s.x - (w / 2 if s.anchor == "m" else 0); y = s.y + dy
        h = s.height(w - 2 * PAD) + 2 * PAD
        _cid[0] += 1; cid = _cid[0]
        panel(img, (x, y, x + w, y + h), alpha)
        qa_add("card", (x, y, x + w, y + h), cid)
        Stack.draw(s, img, x + PAD, y + PAD, w - 2 * PAD, alpha, cid)
        return x, y, x + w, y + h


def _inter(a, b, c=0):
    return a[0] - c < b[2] and b[0] - c < a[2] and a[1] - c < b[3] and b[1] - c < a[3]


def qa_check(clear=8):
    """Overlay QA gate for one frame. Fails when, with `clear` px clearance:
    - two elements of a card overlap (text/text, text/bar, bar/bar), or a text spills out of its row box,
    - an element is closer than `clear` to its card edge,
    - padding differs between sides (top/bottom/left) or the gaps between rows differ (> 1 px),
    - a card overlaps another card, or any caption/header/label text overlaps a card."""
    bad = []
    cards = {cid: b for k, b, cid, t in QA if k == "card"}
    for cid, cb in cards.items():
        el = [(k, b, t) for k, b, c, t in QA if c == cid and k in ("text", "bar")]
        rows = sorted([b for k, b, c, t in QA if c == cid and k == "row"], key=lambda b: (b[1], b[0]))
        for i in range(len(el)):
            for j in range(i + 1, len(el)):
                if _inter(el[i][1], el[j][1], clear if "text" in (el[i][0], el[j][0]) else 0):
                    bad.append(("overlap", el[i][2] or el[i][0], el[j][2] or el[j][0]))
        for k, b, t in el:
            if b[0] < cb[0] + clear or b[1] < cb[1] + clear or b[2] > cb[2] - clear or b[3] > cb[3] - clear:
                bad.append(("edge", t or k))
        if rows:
            top = rows[0][1] - cb[1]; bot = cb[3] - max(r[3] for r in rows); left = min(r[0] for r in rows) - cb[0]
            if max(top, bot, left) - min(top, bot, left) > 1: bad.append(("padding", round(top), round(bot), round(left)))
            col0 = [r for r in rows if abs(r[0] - rows[0][0]) < .5 and r[2] - r[0] > (cb[2] - cb[0]) * .6]
            gaps = [round(b[1] - a[3], 1) for a, b in zip(col0, col0[1:])]
            if gaps and max(gaps) - min(gaps) > 1: bad.append(("gaps", gaps))
    ids = list(cards)
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            if _inter(cards[ids[i]], cards[ids[j]], clear): bad.append(("card/card", ids[i], ids[j]))
    for k, b, c, t in QA:
        if k in ("styled", "label"):
            for cid, cb in cards.items():
                if _inter(b, cb, clear): bad.append((k + "/card", t))
    return bad


def statcard(img, x, y, w, label, figure, change=None, alpha=1.0, dy=0, fig_color=TEXT1, change_color=TEXT2, fig_size=88, bar=None, bar_color=None):
    """stat card = label + big figure + change (what it compares to) [+ bar on its own last row]."""
    c = Card(x, y, w).text(label, 28, 500, TEXT2).figure(figure, fig_size, fig_color)
    if change: c.text(change, 28, 400, change_color)
    if bar is not None: c.bar(bar, bar_color or ACCENT)
    return c.draw(img, alpha, dy)


def delta_text(v):
    """('−0,32', green) = ahead of the reference, ('+0,32', red) = behind, ('0,00', white) = level"""
    v = round(float(v), 2); return ("+" if v > 0 else "−" if v < 0 else "") + f"{abs(v):.2f}".replace(".", ","), LOSS if v > 0 else GAIN if v < 0 else TEXT1


def delta_bar(img, v, ref, alpha=1.0, dy=0, y=230, w=760, scale=None):
    """the house delta graphic (iRacing style). v = seconds to the reference pass at the same place on the track, minus = ahead. ref = what it is compared with"""
    return Card(W / 2, y, w, "m").text(ref, 28, 500, TEXT2).delta(v, scale).draw(img, alpha, dy)


def delta_curve(s, t, s_ref, t_ref, start, end, smooth=24):
    """time difference of one pass to a reference pass along the track, 0 at `start`. s = lap distance (rising), t = seconds, from the replay.
    Smoothed over `smooth` metres to both sides of each point, so it has no lag. -> function(distance) -> seconds, + = behind"""
    import numpy as np
    q = np.arange(start, end + 1.0); d = np.interp(q, s, t) - np.interp(q, s_ref, t_ref); d -= d[0]; n = int(min(smooth, len(q) // 4))
    if n > 1: k = np.hanning(2 * n + 3)[1:-1]; k /= k.sum(); d = np.convolve(np.r_[2 * d[0] - d[n:0:-1], d, 2 * d[-1] - d[-2:-n - 2:-1]], k, "valid"); d -= d[0]
    return lambda x: float(np.interp(x, q, d))


def arrow_label(img, x, y, text, alpha=1.0, size=30):
    """car pointer label: one style for all — off-white Inter Medium on a graphite box."""
    if alpha <= 0: return
    f = font("ui5", size); d = ImageDraw.Draw(img)
    w = d.textlength(text, font=f); px, py = 12, 8; h = size + 2 * py
    x0 = x - w / 2 - px; y0 = y - h / 2
    panel(img, (x0, y0, x0 + w + 2 * px, y0 + h), alpha, r=R_IN, fa=0.9)
    d.text((x, y + 1), text, font=f, fill=_a(TEXT1, alpha), anchor="mm")
    qa_add("label", (x0, y0, x0 + w + 2 * px, y0 + h), None, text)
    return x0, y0, x0 + w + 2 * px, y0 + h


def _icon(kind, d):
    im = Image.new("RGBA", (d, d), (0, 0, 0, 0)); g = ImageDraw.Draw(im)
    if kind == "tiktok":
        g.ellipse((0, 0, d - 1, d - 1), fill=(0, 0, 0, 255))
        sym = ImageFont.truetype("seguisym.ttf", int(d * .6))
        for dx, dy, c in ((-4, -3, (37, 244, 238)), (4, 3, (254, 44, 85)), (0, 0, (255, 255, 255))):
            g.text((d / 2 + dx, d / 2 + dy), "♪", font=sym, fill=c + (255,), anchor="mm")
    elif kind == "facebook":
        g.ellipse((0, 0, d - 1, d - 1), fill=(59, 89, 152, 255))
        g.text((d / 2 + d * .04, d / 2 + d * .08), "f", font=font("ui6", int(d * .78)), fill=(255, 255, 255, 255), anchor="mm")
    else:
        g.ellipse((0, 0, d - 1, d - 1), fill=(255, 0, 0, 255))
        w, h = d * .5, d * .36
        g.rounded_rectangle((d / 2 - w / 2, d / 2 - h / 2, d / 2 + w / 2, d / 2 + h / 2), int(d * .08), fill=(255, 255, 255, 255))
        g.polygon([(d / 2 - d * .07, d / 2 - d * .1), (d / 2 - d * .07, d / 2 + d * .1), (d / 2 + d * .11, d / 2)], fill=(255, 0, 0, 255))
    return im


def endcard(img, logo, credits=(), alpha=1.0, logo_w=760, logo_y=640, icons_y=1000, dy=0):
    """end card over the blurred/dimmed last shot: credits (Inter, secondary), logo, social row; caption stays in its lower-third place."""
    if alpha <= 0: return
    for i, c in enumerate(credits):
        ptext(img, (120, 200 + i * 44 + dy), c, 28, 400, TEXT2, alpha)
    l = logo.resize((logo_w, int(logo.height * logo_w / logo.width)), Image.LANCZOS)
    if alpha < 1: l.putalpha(l.getchannel("A").point(lambda v: int(v * alpha)))
    img.alpha_composite(l, (int(W / 2 - logo_w / 2), int(logo_y - l.height / 2 + dy)))
    for k, cx in zip(("tiktok", "facebook", "youtube"), (300, 540, 780)):
        ic = _icon(k, 168)
        if alpha < 1: ic.putalpha(ic.getchannel("A").point(lambda v: int(v * alpha)))
        img.alpha_composite(ic, (int(cx - 84), int(icons_y - 84 + dy)))


def endcard_bg(frame, alpha=1.0):
    """Blur + darken a full frame for the end card (refs: heavy blur, ~45 % brightness)."""
    b = frame.convert("RGB").filter(ImageFilter.GaussianBlur(18))
    b = Image.eval(b, lambda v: int(v * DIM))
    return Image.blend(frame.convert("RGB"), b, alpha)


# ---- Title / highlight box (house default for titles and highlight cards from 26 Dec 2026) ---------------------------
# Redrawn from the user's reference (docs/title_box_ref/reference.jpg, 1280 x 475, measured): a lime panel with the
# top-left and bottom-right corners cut (115 x 100 px at 1237 x 433), and a black outline of the same shape offset by
# (+34, +37), stroke 7, round caps. The outline is broken: on the top edge 3 dashes, a gap holding 6 short diagonal
# hatch strokes, then a last dash running into the right side; on the bottom edge two short dashes and a long one running
# into the bottom-right cut. Left side + top-left cut are solid. Positions are fractions of the width, so it scales.
TITLE_STYLE = "box"          # "box" (default) or "classic" (outlined lime text, used by Turn 1 v1-v6)
BOX_FILL = LIME              # unified with the caption yellow #D1DD29 (the reference measures #D6DE26)
BOX_INK = BLACK
_BOX_CACHE = {}
_REF_W, _REF_H = 1237, 433


def _box_units(w, h):
    """(unit, chamfer x, chamfer y, stroke, (offset x, offset y)) for a w x h panel"""
    u = (w * h / (_REF_W * _REF_H)) ** 0.5
    cy = 0.231 * h; cx = min(cy / 0.87, 0.093 * w); cy = 0.87 * cx            # keep the reference cut angle
    return u, cx, cy, max(2.5, 7 * u), (max(8.0, 34 * u), max(8.0, 37 * u))


def _chamfer(x, y, w, h, cx, cy):
    return [(x + cx, y), (x + w, y), (x + w, y + h - cy), (x + w - cx, y + h), (x, y + h), (x, y + cy)]


def _box_strokes(w, h):
    """outline polylines [[(x, y), ...]] relative to the outline's top-left (same size as the panel)"""
    u, cx, cy, s, _ = _box_units(w, h)
    X = lambda f: f * w
    out = [[(X(.1730), h), (0, h), (0, cy), (cx, 0), (max(X(.1876), cx + 4 * u), 0)],   # bottom dash, left side, cut, top dash
           [(X(.2220), 0), (X(.3646), 0)], [(X(.3937), 0), (X(.6540), 0)],               # top dashes
           [(X(.8601), 0), (w, 0), (w, h - cy), (w - cx, h), (X(.3444), h)],              # top dash, right side, cut, bottom
           [(X(.2094), h), (X(.3120), h)]]                                                # bottom dash
    for k in range(6):                                                                    # hatch cluster in the top gap
        xm = X(.6948) + k * 29.6 * u
        out.append([(xm - 12 * u, 13 * u), (xm + 12 * u, -13 * u)])
    return out


def title_box(w, h, fill=None, ink=None):
    """RGBA image of the box for a w x h panel (antialiased; cached). Returns (img, (px, py)): the panel's top-left inside
    the image. The image is larger than the panel: the outline is offset down/right."""
    fill = fill or BOX_FILL; ink = ink or BOX_INK
    key = (round(w), round(h), fill, ink)
    if key in _BOX_CACHE: return _BOX_CACHE[key]
    u, cx, cy, s, (ox, oy) = _box_units(w, h)
    m = s + 16 * u + 2                                    # margin: stroke + hatch overhang
    SS = 3
    iw, ih = int(w + ox + 2 * m + 1), int(h + oy + 2 * m + 1)
    im = Image.new("RGBA", (iw * SS, ih * SS), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
    dr.polygon([((m + x) * SS, (m + y) * SS) for x, y in _chamfer(0, 0, w, h, cx, cy)], fill=fill + (255,))
    r = s * SS / 2; wd = int(round(s * SS))
    for pl in _box_strokes(w, h):
        pts = [((m + ox + x) * SS, (m + oy + y) * SS) for x, y in pl]
        dr.line(pts, fill=ink + (255,), width=wd, joint="curve")
        for p in (pts[0], pts[-1]): dr.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=ink + (255,))   # round caps
    im = im.resize((iw, ih), Image.LANCZOS)
    _BOX_CACHE[key] = (im, (m, m))
    if len(_BOX_CACHE) > 64: _BOX_CACHE.pop(next(iter(_BOX_CACHE)))
    return im, (m, m)


def title_box_svg(w=_REF_W, h=_REF_H, fill=None, ink=None):
    """the same box as a scalable SVG string"""
    fill = fill or BOX_FILL; ink = ink or BOX_INK
    u, cx, cy, s, (ox, oy) = _box_units(w, h); m = s + 16 * u + 2
    hexc = lambda c: "#%02X%02X%02X" % c
    pts = " ".join(f"{m + x:.1f},{m + y:.1f}" for x, y in _chamfer(0, 0, w, h, cx, cy))
    lines = "\n".join('  <polyline points="' + " ".join(f"{m + ox + x:.1f},{m + oy + y:.1f}" for x, y in pl) + '"/>' for pl in _box_strokes(w, h))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w + ox + 2 * m:.0f}" height="{h + oy + 2 * m:.0f}" '
            f'viewBox="0 0 {w + ox + 2 * m:.1f} {h + oy + 2 * m:.1f}">\n <polygon points="{pts}" fill="{hexc(fill)}"/>\n'
            f' <g stroke="{hexc(ink)}" stroke-width="{s:.1f}" stroke-linecap="round" stroke-linejoin="round" fill="none">\n{lines}\n </g>\n</svg>\n')


def box_enter(t, start, dur=ENTER_S):
    """entrance of a boxed title: (alpha, scale), one ease-out curve, 0.92 -> 1 over ENTER_S"""
    if t < start: return 0.0, 0.92
    e = ease_out((t - start) / dur); return e, 0.92 + 0.08 * e


BOX_PAD_Y = 0.42                 # panel padding, in units of the text size
BOX_PAD_X = 0.75


def boxed_title(img, lines, alpha=1.0, y=TITLE_Y, size=150, scale=1.0, maxw=900, sub=None, sub_color=WHITE, x=None):
    """Title / highlight card in the box: black Alexandria Black ALL CAPS centred in the lime panel, optional white sub-line
    below the box. scale (box_enter) scales the whole card about its centre. Registers the card and its text for qa_check.
    Returns the panel box (x0, y0, x1, y1) at rest."""
    x = W / 2 if x is None else x
    d = ImageDraw.Draw(img)
    s = size
    while s > 40 and max(d.textlength(l, font=font("title", s)) for l in lines) > maxw - 2 * BOX_PAD_X * s:
        s -= 4
    f = font("title", s); lh = s * 1.3        # room for Vietnamese capital diacritics (Ỗ, Ở) between lines
    tw = max(d.textlength(l, font=f) for l in lines)
    asc, desc = f.getmetrics()
    th = lh * (len(lines) - 1) + asc * 0.78                # caps height block (ALL CAPS: no descenders)
    pw, ph = tw + 2 * BOX_PAD_X * s, th + 2 * BOX_PAD_Y * s
    pw = max(pw, ph * 1.6)
    k = scale
    bw, bh = pw * k, ph * k
    x0, y0 = x - bw / 2, y - bh / 2
    if alpha > 0.01:
        box, (mx, my) = title_box(bw, bh)
        if alpha < 1:
            box = box.copy(); box.putalpha(box.getchannel("A").point(lambda v: int(v * alpha)))
        img.alpha_composite(box, (int(round(x0 - mx)), int(round(y0 - my)))) if img.mode == "RGBA" else img.paste(box, (int(round(x0 - mx)), int(round(y0 - my))), box)
        fk = font("title", max(8, int(round(s * k)))); lk = lh * k
        ty = y - (lh * (len(lines) - 1)) * k / 2
        for i, l in enumerate(lines):
            d.text((x, ty + i * lk), l, font=fk, fill=BOX_INK + (int(255 * alpha),), anchor="mm")
    cid = ("box", lines[0]); rx0, ry0 = x - pw / 2, y - ph / 2
    if alpha > .05:
        qa_add("card", (rx0, ry0, rx0 + pw, ry0 + ph), cid)
        ty = y - lh * (len(lines) - 1) / 2
        for i, l in enumerate(lines):
            b = d.textbbox((x, ty + i * lh), l, font=f, anchor="mm"); qa_add("text", b, cid, l)
    if sub:
        oy = _box_units(pw, ph)[4][1]
        styled_text(img, (x, ry0 + ph + oy + 40), sub, font("titlesub", 46), sub_color, alpha=alpha)
    return rx0, ry0, rx0 + pw, ry0 + ph

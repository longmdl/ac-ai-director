"""Write a small Premiere project (.prproj) holding ONE sequence of live, editable text graphics (Essential Graphics text
layers), built from the Premiere-made sequence inside Premiere's own "Basic Title" template. Each text item becomes its own
graphic clip: the clip's object graph is cloned with fresh ids, its text document (UTF-16 JSON, base64) is set to our text,
font, size, fill, stroke and shadow, and its Position / start / end are set. Overlapping items go on extra video tracks.
Import the .prproj into the main project (File > Import, or app.project.importFiles), then the sequence can be nested on
top of the edit; double-click it to retype any text, or select a clip and use Essential Graphics > Edit.

make(path, items, w=1080, h=1920, fps=60, name="Live text")
item = dict(text, t0, t1, x=540, y=<baseline of first line, px>, font="Alexandria-Bold", size=46, fill=(r,g,b),
            stroke=(0,0,0) or None, stroke_w=3, shadow=True, shadow_off=5, shadow_blur=0, shadow_op=100, leading=0, tracking=0)"""
import zipfile, gzip, io, re, uuid, base64, json, struct, os
HERE = os.path.dirname(os.path.abspath(__file__))
import acd_core; BASE = acd_core.basic_title_mogrt()   # Premiere's own Essential Graphics/Basic Title.mogrt (Adobe's file, read from your install)
TPS = 254016000000            # Premiere ticks per second
HOUR = 3600 * TPS             # graphic media in-point (Premiere puts synthetic media at 01:00:00:00)

def rgb(c): r, g, b = c; return (r << 16) | (g << 8) | b          # text colours are stored as 0xRRGGBB

def text_blob(text, font="Alexandria-Bold", size=46, fill=(209, 221, 41), stroke=(0, 0, 0), stroke_w=3, shadow=True,
              shadow_off=5, shadow_blur=0, shadow_op=100, leading=0, tracking=0, align=2, **_):
    sv = lambda v: {"mParamValues": [[0, v]]}
    d = {"mTextParam": {"mAlignment": align, "mDefaultRun": [], "mHeight": 0, "mHindiDigits": False, "mIndic": False,
         "mIsVerticalText": False, "mLeading": leading, "mLigatures": False, "mRTL": False, "mShadowAngle": 127,
         "mShadowBlur": shadow_blur, "mShadowColor": 0, "mShadowOffset": shadow_off, "mShadowOpacity": shadow_op, "mShadowSize": 0,
         "mShadowVisible": bool(shadow),
         "mStyleSheet": {"mBaselineOption": sv(0), "mBaselineShift": sv(0), "mCapsOption": sv(0), "mFauxBold": sv(False),
            "mFauxItalic": sv(False), "mFillColor": sv(rgb(fill)), "mFillOverStroke": sv(True), "mFillVisible": sv(True),
            "mFontName": sv(font), "mFontSize": sv(size), "mKerning": sv(0), "mStrokeColor": sv(rgb(stroke or (0, 0, 0))),
            "mStrokeVisible": sv(bool(stroke) and stroke_w > 0), "mStrokeWidth": sv(stroke_w), "mText": text.replace("\n", "\r"),
            "mTracking": sv(tracking), "mTsumi": sv(0)}, "mTabWidth": 400, "mWidth": 0}, "mVersion": 1}
    s = json.dumps(d, ensure_ascii=False, separators=(",", ":")).encode("utf-16-le")
    return base64.b64encode(struct.pack("<Q", len(s)) + s).decode()

def _load():
    z = zipfile.ZipFile(BASE); inner = zipfile.ZipFile(io.BytesIO(z.read("project.prgraphic")))
    return gzip.decompress(inner.read(inner.namelist()[0])).decode("utf8")

OBJ = re.compile(r'\n\t<(\w+) (ObjectID|ObjectUID)="([^"]+)"[^>]*>.*?\n\t</\1>', re.S)
REF = re.compile(r'Object(?:U)?Ref="([^"]+)"')

def make(path, items, w=1080, h=1920, fps=60, name="Live text"):
    x = _load()
    objs = {m.group(3): (m.group(1), m.group(0)) for m in OBJ.finditer(x)}
    refs = {k: set(REF.findall(v[1])) for k, v in objs.items()}
    item0 = [k for k, v in objs.items() if v[0] == "VideoClipTrackItem"][0]
    track0 = [k for k, v in objs.items() if v[0] == "VideoClipTrack"][0]
    # objects that belong to the template's one graphic clip (nothing outside points into them)
    C, st = set(), [item0]
    while st:
        a = st.pop()
        if a in C or a not in objs: continue
        C.add(a); st += list(refs[a])
    assert not any(c in refs[k] for k in objs if k not in C for c in C - {item0}), "template clip shares objects"
    nid = [max(int(k) for k in objs if k.isdigit()) + 1]
    fr = round(TPS / fps); snap = lambda s: int(round(s * fps)) * fr
    new_objs = []; tracks = {}           # track index -> [track item ids]
    # lay items on tracks: first track whose last item ends before this one starts
    ends = []
    for it in sorted(items, key=lambda i: i["t0"]):
        k = next((j for j, e in enumerate(ends) if e <= it["t0"] + 1e-6), None)
        if k is None: ends.append(0); k = len(ends) - 1
        ends[k] = it["t1"]; it["_track"] = k
    for it in items:
        idmap = {}
        for o in C:
            if o.isdigit(): idmap[o] = str(nid[0]); nid[0] += 1
            else: idmap[o] = str(uuid.uuid4())
        t0, t1 = snap(it["t0"]), snap(it["t1"]); dur = t1 - t0
        for o in C:
            tag, body = objs[o]
            body = re.sub(r'(Object(?:ID|UID|Ref|URef)=")([^"]+)(")', lambda m: m.group(1) + idmap.get(m.group(2), m.group(2)) + m.group(3), body)
            body = re.sub(r"<ClipID>[^<]+</ClipID>", lambda m: f"<ClipID>{uuid.uuid4()}</ClipID>", body)
            body = body.replace("0,0,1920,1080", f"0,0,{w},{h}").replace("10594584000", str(fr))
            if tag == "VideoClipTrackItem":
                body = re.sub(r"<Start>\d+</Start>", f"<Start>{t0}</Start>", body); body = re.sub(r"<End>\d+</End>", f"<End>{t1}</End>", body)
            if tag == "VideoClip" and "<InPoint>9" in body:     # the track item's own clip: source range = the item's duration
                body = re.sub(r"<InPoint>\d+</InPoint>", f"<InPoint>{HOUR}</InPoint>", body); body = re.sub(r"<OutPoint>\d+</OutPoint>", f"<OutPoint>{HOUR + dur}</OutPoint>", body)
            if tag == "ArbVideoComponentParam" and "m\x00T" not in body:
                def rep(m):
                    b = base64.b64decode(m.group(2))
                    return m.group(0) if b"m\x00T\x00e\x00x\x00t\x00P" not in b[:40] else f'Encoding="base64" BinaryHash="{uuid.uuid4()}">{text_blob(**it)}<'
                body = re.sub(r'Encoding="base64" BinaryHash="([^"]+)">([^<]+)<', rep, body)
            if tag == "PointComponentParam" and "<Name>Position</Name>" in body:
                body = re.sub(r"<StartKeyframe>(-?\d+),[^,]+,[^,]+,", lambda m: f"<StartKeyframe>{m.group(1)},{it.get('x', w / 2) / w:.6f},{it['y'] / h:.6f},", body)
            if tag == "VideoFilterComponent":
                body = re.sub(r"<InstanceName>[^<]*</InstanceName>", "<InstanceName>" + it["text"].split("\n")[0][:60].replace("&", "&amp;").replace("<", "&lt;") + "</InstanceName>", body)
            new_objs.append(body)
        tracks.setdefault(it["_track"], []).append((t0, idmap[item0]))
    # video tracks: reuse the template track for track 0, clone it for the others
    tag, tbody = objs[track0]; track_uids = []; tr_bodies = []
    for k in range(max(tracks) + 1):
        uid = track0 if k == 0 else str(uuid.uuid4()); track_uids.append(uid)
        b = tbody if k == 0 else tbody.replace(f'ObjectUID="{track0}"', f'ObjectUID="{uid}"')
        b = re.sub(r"<Index>\d+</Index>", f"<Index>{k}</Index>", b); b = re.sub(r"<ID>\d+</ID>", f"<ID>{k + 1}</ID>", b, count=1)
        ti = "".join(f'\n\t\t\t\t\t<TrackItem Index="{n}" ObjectRef="{r}"/>' for n, (s, r) in enumerate(sorted(tracks.get(k, []), key=lambda q: q[0])))
        b = re.sub(r"<TrackItems Version=\"1\">.*?</TrackItems>", f'<TrackItems Version="1">{ti}\n\t\t\t\t</TrackItems>', b, flags=re.S)
        tr_bodies.append(b)
    # rebuild the document: drop the template clip objects and track, add ours
    for o in C: x = x.replace(objs[o][1], "")
    x = x.replace(tbody, "".join(tr_bodies))
    x = x.replace("</PremiereData>", "".join(new_objs) + "\n</PremiereData>")
    tl = "".join(f'\n\t\t\t\t<Track Index="{k}" ObjectURef="{u}"/>' for k, u in enumerate(track_uids))
    x = re.sub(r'(<VideoTrackGroup [^>]*>\s*<TrackGroup Version="1">\s*<Tracks Version="1">).*?(</Tracks>)', lambda m: m.group(1) + tl + "\n\t\t\t" + m.group(2), x, flags=re.S)
    x = re.sub(r'(<VideoTrackGroup .*?<NextTrackID>)\d+(</NextTrackID>)', lambda m: f"{m.group(1)}{len(track_uids) + 1}{m.group(2)}", x, flags=re.S)
    end = max(snap(i["t1"]) for i in items)
    x = x.replace("1250160912000", str(end)).replace("0,0,1920,1080", f"0,0,{w},{h}").replace("10594584000", str(fr))
    x = x.replace("<Name>Proxy Sequence</Name>", f"<Name>{name}</Name>").replace("<ClipName>Proxy Sequence</ClipName>", f"<ClipName>{name}</ClipName>")
    open(path, "wb").write(gzip.compress(x.encode("utf8")))
    return len(items), len(track_uids)

"""Make a Premiere Motion Graphics template (.mogrt) holding ONE styled text layer, from Premiere's own Basic Title template:
the text document inside it is UTF-16 JSON (base64) -> we set the text, font, size, fill, stroke and shadow, then re-zip.
In Premiere the clip stays a normal editable graphic: retype it or restyle it in Essential Graphics.
make(path, text, font="Alexandria-Bold", size=46, fill=(209,221,41), stroke=(0,0,0), stroke_w=3, shadow=True, ...)"""
import zipfile, gzip, io, re, base64, json, struct, uuid, os
import sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); import acd_core; BASE = acd_core.basic_title_mogrt()
def _col(rgb): r, g, b = rgb; return (b << 16) | (g << 8) | r      # Premiere stores colours as 0xBBGGRR
def _blob(text, font, size, fill, stroke, stroke_w, shadow, shadow_off, shadow_blur, shadow_op, leading, tracking, align):
    d = {"mTextParam": {"mAlignment": align, "mDefaultRun": [], "mHeight": 0, "mHindiDigits": False, "mIndic": False, "mIsVerticalText": False,
         "mLeading": leading, "mLigatures": False, "mRTL": False, "mShadowAngle": 135, "mShadowBlur": shadow_blur, "mShadowColor": 0,
         "mShadowOffset": shadow_off, "mShadowOpacity": shadow_op, "mShadowSize": 0, "mShadowVisible": bool(shadow),
         "mStyleSheet": {"mBaselineOption": {"mParamValues": [[0, 0]]}, "mBaselineShift": {"mParamValues": [[0, 0]]}, "mCapsOption": {"mParamValues": [[0, 0]]},
            "mFauxBold": {"mParamValues": [[0, False]]}, "mFauxItalic": {"mParamValues": [[0, False]]}, "mFillColor": {"mParamValues": [[0, _col(fill)]]},
            "mFillOverStroke": {"mParamValues": [[0, True]]}, "mFillVisible": {"mParamValues": [[0, True]]}, "mFontName": {"mParamValues": [[0, font]]},
            "mFontSize": {"mParamValues": [[0, size]]}, "mKerning": {"mParamValues": [[0, 0]]}, "mStrokeColor": {"mParamValues": [[0, _col(stroke or (0, 0, 0))]]},
            "mStrokeVisible": {"mParamValues": [[0, bool(stroke) and stroke_w > 0]]}, "mStrokeWidth": {"mParamValues": [[0, stroke_w]]}, "mText": text.replace("\n", "\r"),
            "mTracking": {"mParamValues": [[0, tracking]]}, "mTsumi": {"mParamValues": [[0, 0]]}}, "mTabWidth": 400, "mWidth": 0}, "mVersion": 1}
    s = json.dumps(d, ensure_ascii=False, separators=(",", ":")).encode("utf-16-le")
    return base64.b64encode(struct.pack("<Q", len(s)) + s).decode()
def make(path, text, font="Alexandria-Bold", size=46, fill=(209, 221, 41), stroke=(0, 0, 0), stroke_w=3, shadow=True, shadow_off=5,
         shadow_blur=0, shadow_op=100, leading=0, tracking=0, align=2, name=None):
    src = zipfile.ZipFile(BASE); inner = zipfile.ZipFile(io.BytesIO(src.read("project.prgraphic"))); pn = inner.namelist()[0]
    x = gzip.decompress(inner.read(pn)).decode("utf8"); blob = _blob(text, font, size, fill, stroke, stroke_w, shadow, shadow_off, shadow_blur, shadow_op, leading, tracking, align)
    n = [0]
    def rep(m):
        b = base64.b64decode(m.group(2))
        if b"m\x00T\x00e\x00x\x00t\x00P" not in b[:40]: return m.group(0)
        n[0] += 1; return f'Encoding="base64" BinaryHash="{uuid.uuid4()}">{blob}<'
    x = re.sub(r'Encoding="base64" BinaryHash="([^"]+)">([^<]+)<', rep, x); assert n[0] >= 1, "no text layer found"
    bi = io.BytesIO(); zi = zipfile.ZipFile(bi, "w", zipfile.ZIP_DEFLATED); zi.writestr(pn, gzip.compress(x.encode("utf8"))); zi.close()
    dj = json.loads(src.read("definition.json")); nm = name or text.split("\n")[0][:40]
    dj["capsuleName"] = nm; dj["capsuleNameLocalized"] = {"strDB": [{"localeString": "en_US", "str": nm}]}; dj["capsuleID"] = str(uuid.uuid4())
    out = zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED)
    out.writestr("definition.json", json.dumps(dj)); out.writestr("project.prgraphic", bi.getvalue()); out.writestr("thumb.png", src.read("thumb.png")); out.close()
    return n[0]
if __name__ == "__main__":
    import sys; print(make(sys.argv[1], sys.argv[2]))

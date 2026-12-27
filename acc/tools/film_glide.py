"""Film one smooth chase shot.  python film_glide.py <id> <spec.json>
spec: {id: {csv, car, t0, t1, offset:[right,up,forward], ahead, fov}} -> takes/<id>.mkv, .json (camera and cars of every drawn frame, sync)"""
import glob, json, os, shutil, subprocess, sys, time
import numpy as np
import acc_rec as A, glide_plan as G
sys.path.insert(0, os.path.join(A.ROOT, "smooth_check")); import smooth_check as S; from paths import FF      # an ffmpeg whose NVENC fits the installed driver
R = A.ROOT
# OBS records the middle 1216 x 1600 (all a 9:16 picture needs): the whole 2560 at 120 per second is too much for the encoder
PRE, POST = .3, .25        # handles, inside the sync marks
def one_per_frame(src, dst, claps, t0, t1):
    """OBS samples at 120 per second, the game draws 60: every drawn picture is in the recording once, twice or three times. Keeps each one exactly
    once, in order, at 60 per second, from t0 - PRE to t1 + POST. Nothing is slowed, sped up or made up. -> raw picture numbers, repeats of each"""
    f = A.small(src); y = A.sync(f, claps, 120); a, b = [int(round((t + y["offset"]) * 120)) for t in (t0 - PRE, t1 + POST)]
    step = np.r_[99, np.abs(np.diff(f, axis=0)).mean((1, 2))]; keep = np.nonzero(step > max(.5, .15 * np.median(step[step > 1])))[0]; run = np.diff(np.r_[keep, len(f)]); m = (keep >= a) & (keep < b); keep, run = keep[m], run[m]; use = set(keep.tolist())
    want = round((t1 - t0 + PRE + POST) * 60)
    if abs(len(keep) - want) > 2: raise SystemExit(f"FAIL {len(keep)} different pictures, {want} expected: OBS lost pictures (encoder overloaded?) or the game stood still. Film again")
    size = 2560 * 1600 * 3 // 2; r = subprocess.Popen(["ffmpeg", "-v", "error", "-hwaccel", "cuda", "-i", src, "-map", "0:v", "-fps_mode", "passthrough", "-frames:v", str(b), "-vf", "pad=2560:1600:672:0,format=nv12", "-f", "rawvideo", "-pix_fmt", "nv12", "-"], stdout=subprocess.PIPE, bufsize=size)
    tags = ["-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]
    w = subprocess.Popen([FF, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "nv12", "-s", "2560x1600", "-r", "60", *tags, "-i", "-", "-c:v", "h264_nvenc", "-preset", "p4", "-rc", "constqp", "-qp", "15", "-bf", "0", "-g", "60", *tags, "-movflags", "+faststart", dst], stdin=subprocess.PIPE, bufsize=size)
    n = 0
    while len(q := r.stdout.read(size)) == size:
        if n in use: w.stdin.write(q)
        n += 1
    w.stdin.close(); r.wait()
    if w.wait() or n < b: raise SystemExit(f"one_per_frame: {n} pictures read, {b} expected")
    return keep, run, y
def finish(rid, d):
    out = f"{R}/takes/{rid}"; s = d["spec"]; keep, run, y = one_per_frame(out + "_120.mkv", out + ".mp4", d["report"]["claps"], s["t0"], s["t1"])
    d["raw_sync"] = y; d["raw_frames"] = keep.tolist(); d["repeats"] = run.tolist()
    lag, corr = S.align(out + ".mp4", d, PRE); d["sync"] = dict(offset=PRE - s["t0"] + lag / 60, lag_frames=lag, match=corr)
    json.dump(d, open(out + ".json", "w")); a = keep[int(round((PRE + lag / 60) * 60))] / 120
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{a:.4f}", "-i", out + "_120.mkv", "-t", str(s["t1"] - s["t0"]), "-vn", "-c:a", "pcm_s16le", out + ".wav"], check=True)      # the sound of the shot, from its first picture
    print(rid, "pictures", len(keep), "expected", round((s["t1"] - s["t0"] + PRE + POST) * 60), "| repeats", np.bincount(run).tolist(), "| picture against log", lag, f"frames, match {corr:.3f}")
def film(rid, s):
    if not A.focus(): raise SystemExit("ACC is not in front: " + A.front_exe())
    # car numbers and names change from one start of ACC to the next: the car is the one that stands where the log says, at the start of the shot
    A.call("pause", dict(paused=True)); A.call("replay_seek", dict(t=int(s["t0"]))); time.sleep(1.5); tl, P = G.track(f"{R}/logs/{s['csv']}.csv")[s["car"]]; w = np.arange(int(s["t0"]) - .3, int(s["t0"]) + 1, 1 / 60); X = np.stack([np.interp(w, tl, P[:, i]) for i in range(3)], 1)
    c = sorted((float(np.linalg.norm(X - np.array(c["position"]), axis=1).min()), c["index"], c["driver"]) for c in A.call("list_cars")["cars"]); now = c[0][1]
    kind = next(q["actor"] for q in json.load(open(f"{R}/logs/{s['csv']}.json"))["cars"] if q["car"] == s["car"]).split("_C_")[0]
    if c[0][0] > 1.5 or not c[0][2].startswith(kind): raise SystemExit(f"FAIL the car of the log is not where it should be (nearest {c[0][0]:.1f} m, {c[0][2]}): is this the same replay? Make a new log")
    p = G.plan(G.track(f"{R}/logs/{s['csv']}.csv"), s["car"], s["t0"], s["t1"], s["offset"], s["ahead"], s["fov"], s.get("sec", .45), s.get("turn", .7), sharp=s.get("sharp", False))
    A.call("frame_rate", dict(fps=60)); p["car"] = now; shot = dict(shot_type="glide", car=now, t0=s["t0"], t1=s["t1"], params=p); fr = R + "/logs/frames_last.jsonl"
    if os.path.exists(fr): os.remove(fr)
    had = set(glob.glob(R + "/obs/*.mkv")); A.press(0x7C); time.sleep(1.5)
    try: d = A.run_shot(rid, shot)
    finally: time.sleep(.5); A.press(0x7D); time.sleep(3)
    new = sorted(set(glob.glob(R + "/obs/*.mkv")) - had)
    if not new: raise SystemExit("OBS wrote no file")
    out = f"{R}/takes/{rid}"; shutil.move(new[-1], out + "_120.mkv")
    for _ in range(20):
        if os.path.exists(fr): break
        time.sleep(.25)
    d["frames"] = [json.loads(l) for l in open(fr)]; d["spec"] = s; d["shot"] = shot
    json.dump(d, open(out + ".json", "w")); finish(rid, d); return S.show(rid, S.check(out + ".mp4", out + ".json"))
if __name__ == "__main__": sys.exit(0 if film(sys.argv[1], json.load(open(sys.argv[2]))[sys.argv[1]]) else 1)

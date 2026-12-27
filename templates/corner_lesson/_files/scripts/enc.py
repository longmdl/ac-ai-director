"""Video encoder choice for comp.py / deliver2.py.

ENCODER=nvenc (default) encodes H.264 on the NVIDIA GPU (NVENC); ENCODER=x264 uses the CPU encoder with the old settings.
NVENC needs an ffmpeg whose NVENC API matches the installed NVIDIA driver. The ffmpeg on PATH is tried first; if it refuses
(e.g. "Driver does not support the required nvenc API version": ffmpeg 8+/9 builds need driver 610+), set FFMPEG_NVENC to an
ffmpeg.exe that works (an ffmpeg 7.x build works with older drivers). With no working NVENC it falls back to x264 and says so.

Measured on turn1_survival v6 (RTX 3070 laptop): final.mp4 x264 slow crf17 192 s, 43.28 dB / SSIM 0.9864 vs the segments;
h264_nvenc p7 cq19 60 s, 43.07 dB / SSIM 0.9853 (docs/BENCHMARK.md).
-fps_mode passthrough is needed with ffmpeg 7: without it the concat of the segments gains one duplicated frame (no retiming:
every frame is passed through 1:1)."""
import os, subprocess, functools

CANDIDATES = [os.environ.get("FFMPEG_NVENC"), "ffmpeg",
              r"C:\Program Files\Streamlabs OBS\resources\app.asar.unpacked\node_modules\obs-studio-node\ffmpeg.exe"]


@functools.lru_cache(None)
def nvenc_ffmpeg():
    """path of an ffmpeg that can open h264_nvenc here, or None"""
    if os.environ.get("ENCODER", "nvenc") == "x264": return None
    for c in CANDIDATES:
        if not c or (c != "ffmpeg" and not os.path.exists(c)): continue
        r = subprocess.run([c, "-v", "error", "-f", "lavfi", "-i", "color=s=256x256:r=60", "-frames:v", "2", "-c:v", "h264_nvenc", "-f", "null", "-"],
                           capture_output=True, text=True)
        if r.returncode == 0 and "nvenc" not in r.stderr.lower(): return c
    print("enc: no ffmpeg with working NVENC found (set FFMPEG_NVENC, or update the NVIDIA driver); using x264", flush=True)
    return None


def ffmpeg():
    """binary for a command that uses video_args()"""
    return nvenc_ffmpeg() or "ffmpeg"


def name():
    return "nvenc" if nvenc_ffmpeg() else "x264"


TAGS = ["-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-pix_fmt", "yuv420p"]


def video_args(kind):
    """encoder arguments for one output kind:
    seg      intermediate segment (concatenated into final.mp4)
    footage  clean footage for Premiere
    final    final.mp4 / cut15.mp4
    preview  720p preview (< 20 MB)"""
    if nvenc_ffmpeg():
        hq = ["-c:v", "h264_nvenc", "-tune", "hq", "-rc", "vbr", "-b:v", "0", "-spatial-aq", "1", "-temporal-aq", "1",
              "-bf", "3", "-b_ref_mode", "middle", "-rc-lookahead", "32", "-fps_mode", "passthrough"]
        return {"seg": hq + ["-preset", "p5", "-cq", "15"],
                "footage": hq + ["-preset", "p5", "-cq", "16"],
                "final": hq + ["-preset", "p7", "-cq", "19", "-maxrate", "24M", "-bufsize", "48M"],
                "preview": hq + ["-preset", "p7", "-cq", "28", "-maxrate", "800k", "-bufsize", "1600k"]}[kind] + TAGS
    return {"seg": ["-c:v", "libx264", "-preset", "fast", "-crf", "15"],
            "footage": ["-c:v", "libx264", "-preset", "fast", "-crf", "16"],
            "final": ["-c:v", "libx264", "-preset", "slow", "-crf", "17", "-maxrate", "24M", "-bufsize", "48M"],
            "preview": ["-c:v", "libx264", "-preset", "slow", "-crf", "28", "-maxrate", "800k", "-bufsize", "1600k"]}[kind] + TAGS

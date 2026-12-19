"""Shared helpers for the mgd scripts: config, paths, ffmpeg frame pipes, json/npz io."""
import json, os, re, subprocess, sys, time, unicodedata
from fractions import Fraction
from pathlib import Path
import numpy as np

import mva_config

SKILL = mva_config.SKILL
CFG = mva_config.load()                      # config.json, then this PC's config.local.json (see mva_config.py)
ROOT = Path(CFG["root"])
WORK = ROOT / CFG.get("work", ".mva")
KNOW = ROOT / CFG.get("knowledge", "Knowledge")
MODELS = WORK / "models"


def know_file(name):
    """A knowledge-base file to read: this PC's Knowledge folder, else the snapshot packed with the skill."""
    return mva_config.know_file(name, CFG)


def packed(name):
    """A file that may travel with the skill (assets/<name>), or None."""
    p = SKILL / "assets" / name
    return p if p.exists() else None
# heavy caches stay on the data drive, never in the user profile
os.environ.setdefault("TORCH_HOME", str(MODELS / "torch"))
os.environ.setdefault("TESSDATA_PREFIX", str(MODELS / "tessdata"))
os.environ.setdefault("HF_HOME", str(MODELS / "hf"))        # Whisper weights (about 1.5 GB)

VIDEO_EXT = (".mp4", ".mov", ".webm", ".mkv", ".m4v")


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)


def slugify(s, n=40):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-").lower()
    return s[:n].strip("-") or "video"


def parse_name(path):
    """'2025-09-02 - Title ｜ Brand [ytid].mp4' -> date, title, brand, ytid, slug."""
    stem = Path(path).stem
    m = re.match(r"^(\d{4}-\d{2}-\d{2})\s*-\s*(.*)$", stem)
    date, rest = (m.group(1), m.group(2)) if m else ("", stem)
    m = re.search(r"\[([A-Za-z0-9_-]{6,})\]\s*$", rest)
    ytid = m.group(1) if m else ""
    if m:
        rest = rest[: m.start()].strip()
    parts = re.split(r"\s*[｜|]\s*", rest)
    title = parts[0].strip()
    brand = parts[-1].strip() if len(parts) > 1 else ""
    slug = "_".join(x for x in [date, slugify(brand or title), ytid] if x)
    return {"date": date, "title": title, "brand": brand, "ytid": ytid, "slug": slug, "name": stem}


def probe(path):
    r = run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)])
    j = json.loads(r.stdout)
    v = next(s for s in j["streams"] if s["codec_type"] == "video")
    a = next((s for s in j["streams"] if s["codec_type"] == "audio"), None)
    fps = Fraction(v.get("avg_frame_rate") or v["r_frame_rate"])
    if fps == 0:
        fps = Fraction(v["r_frame_rate"])
    dur = float(j["format"]["duration"])
    out = {
        "width": int(v["width"]), "height": int(v["height"]), "fps": float(fps), "fps_frac": f"{fps.numerator}/{fps.denominator}",
        "duration": dur, "frames_est": int(v.get("nb_frames") or round(dur * float(fps))),
        "vcodec": v.get("codec_name"), "profile": v.get("profile"), "pix_fmt": v.get("pix_fmt"),
        "color_space": v.get("color_space"), "color_primaries": v.get("color_primaries"), "color_transfer": v.get("color_transfer"),
        "v_bitrate": int(v.get("bit_rate") or 0), "bitrate": int(j["format"].get("bit_rate") or 0),
        "size_bytes": int(j["format"].get("size") or 0),
        "aspect": _aspect(int(v["width"]), int(v["height"])),
        "audio": None if a is None else {"codec": a.get("codec_name"), "sample_rate": int(a.get("sample_rate") or 0),
                                         "channels": int(a.get("channels") or 0), "bitrate": int(a.get("bit_rate") or 0)},
    }
    return out


def _aspect(w, h):
    r = w / h
    for name, v in (("16:9", 16 / 9), ("9:16", 9 / 16), ("1:1", 1.0), ("4:5", 0.8), ("4:3", 4 / 3), ("21:9", 21 / 9)):
        if abs(r - v) < 0.02:
            return name
    return f"{r:.3f}:1"


def sized(w, h, target_h):
    """Even width/height at target_h keeping the aspect ratio."""
    th = min(target_h, h)
    tw = int(round(w * th / h / 2) * 2)
    return tw, int(th // 2 * 2)


def frames(path, w, h, pix="bgr24", flags="area"):
    """Decode every frame once, in order, scaled to w x h. Frame i is at i / fps."""
    ch = 1 if pix == "gray" else 3
    cmd = ["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:v:0", "-vf", f"scale={w}:{h}:flags={flags}",
           "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", pix, "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=1 << 24)   # stopping early makes ffmpeg complain
    size = w * h * ch
    try:
        while True:
            buf = p.stdout.read(size)
            if len(buf) < size:
                break
            a = np.frombuffer(buf, np.uint8)
            yield a.reshape(h, w) if ch == 1 else a.reshape(h, w, 3)
    finally:
        p.stdout.close()
        p.wait()


def audio(path, sr=44100, mono=False):
    """Decode audio to float32 [-1, 1], shape (n, channels). Returns None when there is no audio."""
    ch = 1 if mono else 2
    cmd = ["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:a:0", "-ac", str(ch), "-ar", str(sr), "-f", "f32le", "-"]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0 or not r.stdout:
        return None
    return np.frombuffer(r.stdout, np.float32).reshape(-1, ch).copy()


def jdump(path, obj):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(str(path) + ".tmp")                     # written whole, then swapped in: a stopped run cannot leave half a file
    tmp.write_text(json.dumps(obj, indent=1, ensure_ascii=False, default=_np), encoding="utf-8")
    os.replace(tmp, path)


def jload(path, default=None):
    p = Path(path)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def _np(o):
    if isinstance(o, (np.floating,)):
        return round(float(o), 5)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, Path):
        return str(o)
    raise TypeError(type(o))


def r(x, n=3):
    return None if x is None else round(float(x), n)


def tc(frame, fps):
    """Frame -> 'm:ss.ff' label."""
    s = frame / fps
    return f"{int(s // 60)}:{s % 60:05.2f}"


def runs(mask):
    """[(start, end_inclusive)] of True runs in a boolean array."""
    m = np.asarray(mask, bool)
    if not m.any():
        return []
    d = np.diff(np.concatenate(([0], m.astype(np.int8), [0])))
    return list(zip(np.where(d == 1)[0].tolist(), (np.where(d == -1)[0] - 1).tolist()))


def smooth(x, k):
    if k <= 1:
        return np.asarray(x, float)
    w = np.hanning(k + 2)[1:-1]
    return np.convolve(np.asarray(x, float), w / w.sum(), mode="same")

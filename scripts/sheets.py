"""Labelled contact sheets, the one-page timeline, and loop clips.

Sheets follow reanimate's sheet.ts (every frame carries its frame number and time, compare mode puts reference,
clone and diff side by side) but are drawn with Pillow, so no browser is needed."""
import subprocess
from pathlib import Path
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
from mva_common import tc, sized

BG = (17, 17, 17)


def _font(size):
    for name in ("consola.ttf", "arial.ttf", "DejaVuSansMono.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


def grab(path, idxs, info, height=None):
    """Exact frames by index in one decode per 80 frames asked. Returns {index: BGR array}."""
    idxs = sorted(set(int(i) for i in idxs if i >= 0))
    w, h = sized(info["width"], info["height"], height or info["height"])
    out = {}
    for k in range(0, len(idxs), 80):
        chunk = idxs[k:k + 80]
        sel = "+".join(f"eq(n\\,{i})" for i in chunk)
        cmd = ["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:v:0", "-vf", f"select='{sel}',scale={w}:{h}:flags=area",
               "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
        buf = subprocess.run(cmd, capture_output=True).stdout
        size = w * h * 3
        for j, i in enumerate(chunk):
            if (j + 1) * size <= len(buf):
                out[i] = np.frombuffer(buf[j * size:(j + 1) * size], np.uint8).reshape(h, w, 3)
    return out


def sheet(items, out, cols=6, width=300, title=None, quality=82):
    """items: [(BGR frame, label)] -> one image, each frame labelled underneath."""
    if not items:
        return None
    f0 = items[0][0]
    th = int(round(f0.shape[0] * width / f0.shape[1]))
    lab = 18; pad = 6; head = 26 if title else 0
    rows = (len(items) + cols - 1) // cols
    im = Image.new("RGB", (pad + cols * (width + pad), head + pad + rows * (th + lab + pad)), BG)
    d = ImageDraw.Draw(im); f = _font(13)
    if title:
        d.text((pad, 5), title, fill=(255, 255, 255), font=_font(15))
    for k, (fr, label) in enumerate(items):
        x = pad + (k % cols) * (width + pad); y = head + pad + (k // cols) * (th + lab + pad)
        small = cv2.resize(fr, (width, th), interpolation=cv2.INTER_AREA)
        im.paste(Image.fromarray(cv2.cvtColor(small, cv2.COLOR_BGR2RGB)), (x, y))
        d.text((x + 2, y + th + 2), label, fill=(154, 205, 255), font=f)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    im.save(out, quality=quality)
    return str(out)


def filmstrip(path, info, fps, start, end, out, every=1, cols=6, width=300, title=None, crop=None, mark=None):
    """Every `every`-th frame of [start, end] on one sheet. crop = (x, y, w, h) in source pixels. mark = {frame: text}."""
    idxs = list(range(int(start), int(end) + 1, max(1, int(every))))
    fr = grab(path, idxs, info, height=min(info["height"], 540) if crop is None else None)
    items = []
    for i in idxs:
        if i not in fr:
            continue
        f = fr[i]
        if crop is not None:
            x, y, w, h = [int(v) for v in crop]
            f = f[max(0, y):y + h, max(0, x):x + w]
        lab = f"#{i} {tc(i, fps)}" + (f"  {mark[i]}" if mark and i in mark else "")
        items.append((f, lab))
    return sheet(items, out, cols=cols, width=width, title=title)


def compare_sheet(ref, clone, out, labels, diff=None, width=420, title="reference | clone | diff"):
    """Side by side rows (reanimate's compare mode). ref/clone/diff: lists of BGR frames."""
    items = []
    for k in range(min(len(ref), len(clone))):
        items.append((ref[k], labels[k] + "  ref")); items.append((clone[k], "clone"))
        if diff is not None:
            items.append((diff[k], "diff"))
    return sheet(items, out, cols=3 if diff is not None else 2, width=width, title=title)


def timeline(a, sh, fps, out, audio=None, title=""):
    """One picture of the whole video: activity, brightness, camera zoom, loudness, beats, cuts, sound hits and words."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    n = len(a["act"]); t = np.arange(n) / fps
    rows = 4 if audio else 3
    fig, ax = plt.subplots(rows, 1, figsize=(max(14, n / fps / 3), 2.3 * rows), sharex=True)
    ax[0].fill_between(t, a["act"], color="#4c9be8", lw=0, label="activity (change per frame)")
    ax[0].plot(t, a["resid"], color="#f2a33a", lw=0.7, label="activity after camera compensation")
    ax[0].set_yscale("symlog", linthresh=0.005); ax[0].set_ylim(0, max(0.05, float(a["act"].max()) * 1.2))
    for tr in sh["transitions"]:
        ax[0].axvspan(tr["a"] / fps, max(tr["b"], tr["a"] + 1) / fps, color="#e8504c", alpha=0.25)
        ax[0].text(tr["a"] / fps, ax[0].get_ylim()[1] * 0.55, tr["type_guess"], rotation=90, fontsize=6, va="top")
    for e in sh["events"]:
        ax[0].axvline(e["frame"] / fps, color="#222", lw=0.4, alpha=0.5, ymax=0.12)
    for h in sh["holds"]:
        ax[0].axvspan(h["start"] / fps, h["end"] / fps, color="#3bb273" if not h["dead"] else "#999", alpha=0.12)
    ax[0].legend(loc="upper right", fontsize=7); ax[0].set_ylabel("motion")
    ax[1].plot(t, a["lum"], color="#555", label="brightness"); ax[1].plot(t, a["sat"], color="#c459c9", lw=0.8, label="saturation")
    ax[1].imshow(a["border"][None, :, ::-1].astype(np.uint8), aspect="auto", extent=[0, n / fps, -0.12, -0.02])
    ax[1].set_ylim(-0.12, 1); ax[1].legend(loc="upper right", fontsize=7); ax[1].set_ylabel("light / colour\n(strip = background)")
    z = np.exp(np.cumsum(np.log(np.maximum(a["scale"], 1e-6)) * (a["inl"] > 0.5)))
    ax[2].plot(t, z, color="#2a7", label="camera zoom (cumulative)"); ax[2].plot(t, 1 + np.cumsum(a["dx"] * (a["inl"] > 0.5)), color="#27a", lw=0.8, label="pan x")
    for c in sh["camera_moves"]:
        ax[2].axvspan(c["start"] / fps, c["end"] / fps, color="#2a7", alpha=0.12)
    ax[2].legend(loc="upper right", fontsize=7); ax[2].set_ylabel("camera")
    if audio:
        ta = np.arange(len(audio["rms_db"])) * audio["hop_s"]
        ax[3].plot(ta, audio["rms_db"], color="#444", lw=0.7, label="mix level (dB)")
        if audio.get("vo_db") is not None:
            ax[3].plot(ta[:len(audio["vo_db"])], audio["vo_db"], color="#e8504c", lw=0.7, label="voice")
        if audio.get("music_db") is not None:
            ax[3].plot(ta[:len(audio["music_db"])], audio["music_db"], color="#4c9be8", lw=0.7, label="music")
        lo, hi = -60, 0
        for b in audio.get("beats", []):
            ax[3].axvline(b, color="#999", lw=0.3, ymax=0.08)
        for s in audio.get("sfx", []):
            ax[3].axvline(s["t"], color="#f2a33a", lw=0.9, ymin=0.85)
        for w in audio.get("words", []):
            ax[3].text(w["start"], lo + 3, w["word"].strip(), rotation=90, fontsize=5, va="bottom")
        ax[3].set_ylim(lo, hi); ax[3].legend(loc="upper right", fontsize=7); ax[3].set_ylabel("sound")
    ax[-1].set_xlabel("seconds"); ax[-1].set_xlim(0, n / fps)
    ax[-1].xaxis.set_major_locator(plt.MultipleLocator(5 if n / fps > 30 else 1)); ax[-1].xaxis.set_minor_locator(plt.MultipleLocator(1))
    fig.suptitle(title, fontsize=10); fig.tight_layout()
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=110); plt.close(fig)
    return str(out)


def clip(path, start_s, end_s, out, height=360, gif=False):
    """Short loop clip of one move or transition."""
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-ss", f"{max(0, start_s):.3f}", "-i", str(path), "-t", f"{max(0.2, end_s - start_s):.3f}", "-an"]
    cmd += ["-vf", f"fps=12,scale=-2:{height}:flags=lanczos"] if gif else ["-vf", f"scale=-2:{height}", "-c:v", "libx264", "-crf", "26", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
    subprocess.run(cmd + [str(out)], capture_output=True)
    return str(out)

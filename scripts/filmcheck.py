"""filmcheck.py: is the film alive and whole? Measured on every frame, with the limits of the approved Google Translate film.

Movement (share of the picture that changes, at 25 fps), still frames, frozen stretches, black frames, sudden jumps, loudness;
and, when there is an After Effects version, every one of its frames against the film (match in dB).
"""
import re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np


def _raw(v, vf, shape):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(v), "-vf", vf, "-f", "rawvideo", "-"], capture_output=True).stdout
    return np.frombuffer(r, np.uint8).reshape(-1, *shape).astype(np.int16)


def _size(v):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height,r_frame_rate", "-of", "csv=p=0", str(v)], capture_output=True, text=True).stdout.strip().split(",")
    a, b = r[2].split("/"); return int(r[0]), int(r[1]), float(a) / float(b)


def _runs(mask, least):
    out = []; i = 0
    while i < len(mask):
        j = i
        while j < len(mask) and mask[j]: j += 1
        if j - i >= least: out.append((i, j))
        i = max(j, i + 1)
    return out


def measure(v):
    """[(what, value, limit text, ok)] for one video."""
    w, h, fps = _size(v); sw, sh = (240, round(240 * h / w / 2) * 2) if w >= h else (round(240 * w / h / 2) * 2, 240)
    with ThreadPoolExecutor(3) as ex:
        A = ex.submit(_raw, v, f"fps=25,scale={sw}:{sh},format=rgb24", (sh, sw, 3)); G = ex.submit(_raw, v, f"scale={sw}:{sh},format=gray", (sh, sw))
        S = ex.submit(subprocess.run, ["ffmpeg", "-hide_banner", "-nostats", "-i", str(v), "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True, errors="replace")
        a, g, s = A.result(), G.result(), S.result().stderr
    area = (np.abs(np.diff(a, axis=0)).max(-1) > 12).mean((1, 2)) * 100; m = np.abs(np.diff(g, axis=0)).mean((1, 2))
    med = float(np.median(area)); still = float(np.mean(area < .1) * 100); black = int((g.reshape(len(g), -1).max(1) < 20).sum())
    k = 60 / fps                                                   # the jump limit was set on 60 frames a second
    j = [round((i + 1) / fps, 2) for i in range(1, len(m) - 1) if m[i] > 6 * k and m[i] > 2.6 * max(m[i - 1], m[i + 1])]
    fr = [(round(x / fps, 2), round(y / fps, 2)) for x, y in _runs(m < .02, max(3, round(fps * .5)))]
    out = [("Picture moving in a typical frame", f"{med:.1f} %", "3 % or more", med >= 3), ("Frames where almost nothing moves", f"{still:.0f} %", "under 10 %", still < 10),
           ("Frozen for half a second or more", str(fr) if fr else "none", "none (a held end card is fine)", not fr), ("Black frames", str(black), "0", black == 0),
           ("Sudden jumps (seconds)", str(j) if j else "none", "none", not j)]
    L = re.findall(r"I:\s+(-?[\d.]+) LUFS", s); P = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", s)
    if L: out.append(("Loudness", f"{L[-1]} LUFS, peak {P[-1]} dBFS", "about -16, peak under -1", abs(float(L[-1]) + 16) <= 2 and float(P[-1]) < -1))
    else: out.append(("Loudness", "no sound", "about -16", False))
    return out


def compare(film, ae, work):
    """Every After Effects frame against the film."""
    w, h, fps = _size(film); s = "960:-2" if w >= h else "-2:960"; work.mkdir(exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(ae.resolve()), "-i", str(film.resolve()), "-filter_complex", f"[0:v]settb=1/60,setpts=N,scale={s},format=gbrp[a];[1:v]settb=1/60,setpts=N,scale={s},format=gbrp[b];[a][b]psnr=stats_file=psnr_all.txt", "-f", "null", "-"], cwd=work)
    v = np.array([60 if x == "inf" else float(x) for x in re.findall(r"psnr_avg:(\S+)", (work / "psnr_all.txt").read_text())]); low = _runs(v < 25, 1)
    sh = None
    if low:
        fr = sorted(sorted((x + int(np.argmin(v[x:y])) for x, y in low), key=lambda f: v[f])[:8]); sel = "+".join(f"eq(n\\,{f})" for f in fr); n = len(fr); t = "640:-2" if w >= h else "-2:640"; sh = work / "weak.jpg"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(ae), "-i", str(film), "-filter_complex", f"[0:v]select='{sel}',scale={t}[a];[1:v]select='{sel}',scale={t}[b];[a][b]vstack,tile={min(4, n)}x{-(-n // 4)}:padding=6", "-frames:v", "1", "-fps_mode", "passthrough", "-q:v", "3", str(sh)])
    return [("Typical match with the film", f"{np.median(v):.0f} dB", "28 or more", float(np.median(v)) >= 28), ("Frames clearly different (under 25 dB)", f"{int((v < 25).sum())} of {len(v)}", "under 5 %, only inside fast moves", (v < 25).mean() < .05),
            ("Weakest frame", f"{v.min():.0f} dB at {int(v.argmin()) / fps:.2f} s", "18 or more", v.min() >= 18)], [(round(x / fps, 2), round(y / fps, 2)) for x, y in low], sh


def report(proj, film, ae=None):
    proj = Path(proj); md = [f"# Film check: {proj.name}", ""]; bad = 0
    with ThreadPoolExecutor(3) as ex:
        F = ex.submit(measure, film); A = ex.submit(measure, ae) if ae else None; C = ex.submit(compare, Path(film), Path(ae), proj / "build") if ae else None
        parts = [("The film", F.result())] + ([("After Effects version", A.result()), ("After Effects against the film", C.result()[0])] if ae else [])
    for title, rows in parts:
        md += [f"## {title}", "", "| Check | Result | Limit | |", "|---|---|---|---|"] + [f"| {a} | {b} | {c} | {'ok' if ok else 'LOOK'} |" for a, b, c, ok in rows] + [""]; bad += sum(not r[3] for r in rows)
    if ae and C.result()[1]: md += [f"Moments under 25 dB (from, to, seconds): {C.result()[1]}", f"Look at them: {C.result()[2]} (top: After Effects, bottom: film)", ""]
    md.append("Everything is within its limit." if not bad else f"{bad} value(s) outside the limit: look, then fix or say why it is right.")
    md.append("Measured only. Nobody has watched it play or heard the sound."); (proj / "verify").mkdir(exist_ok=True)
    (proj / "verify/film_check.md").write_text("\n".join(md) + "\n", encoding="utf-8"); print("\n".join(md)); return bad


if __name__ == "__main__":
    report(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]) if len(sys.argv) > 3 else None)
"""On-screen text: what it says, how big it is, when it is readable, how it comes in, and counters.

OCR runs on settled key frames at full resolution (Tesseract). Timing comes from following each line's box through
every frame of the low-resolution grey copy that pass 1 keeps. Typeface names are not detected here: size, weight
class, case, colour and contrast are measured, the typeface is for the reader of the sheets to judge."""
import os, re, shutil, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, cv2
from mva_common import MODELS, r, log
import easing

LANG_MAP = {"hy": "hye", "ru": "rus", "de": "deu", "fr": "fra", "es": "spa", "it": "ita", "uk": "ukr", "ar": "ara"}
TESSDATA = MODELS / "tessdata"
NUM_RE = re.compile(r"^[\$€£]?\s?\d[\d.,\s]*\s?(%|k|K|m|M|x|\+|h|s|ms)?$")


def setup_langs(langs=("eng", "osd", "hye", "rus", "deu", "fra")):
    """Tesseract ships with English only. Copy that and fetch the small 'fast' models for the other languages once."""
    TESSDATA.mkdir(parents=True, exist_ok=True)
    src = Path(r"C:\Program Files\Tesseract-OCR\tessdata")
    got = []
    for l in langs:
        dst = TESSDATA / f"{l}.traineddata"
        if not dst.exists():
            if (src / dst.name).exists():
                shutil.copy(src / dst.name, dst)
            else:
                try:
                    urllib.request.urlretrieve(f"https://github.com/tesseract-ocr/tessdata_fast/raw/main/{l}.traineddata", dst)
                except Exception as ex:
                    log("  could not fetch OCR language", l, repr(ex)[:80])
                    continue
        got.append(l)
    return got


def have_langs():
    return {p.stem for p in TESSDATA.glob("*.traineddata")} if TESSDATA.exists() else {"eng"}


OCR_JOBS = max(2, (os.cpu_count() or 4) - 2)


def _tess():
    import pytesseract
    os.environ.setdefault("OMP_THREAD_LIMIT", "1")
    if not shutil.which("tesseract"):
        exe = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
        if exe.exists():
            pytesseract.pytesseract.tesseract_cmd = str(exe)
    return pytesseract


def ocr(img, lang="eng", psm=11):
    """Lines of text on one frame: [{text, box (x, y, w, h px), conf, words: [{text, box}]}]."""
    pt = _tess()
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    if g.mean() < 110:
        g = 255 - g                                        # Tesseract reads dark-on-light best
    cfg = f"--psm {psm}"                                   # models are found through TESSDATA_PREFIX (set in mva_common)
    try:
        d = pt.image_to_data(g, lang=lang, config=cfg, output_type=pt.Output.DICT)
    except Exception as ex:
        log("  ocr failed:", repr(ex)[:100])
        return []
    lines = {}
    for i, t in enumerate(d["text"]):
        t = t.strip()
        try:
            conf = float(d["conf"][i])
        except ValueError:
            conf = -1
        if not t or conf < 55 or not re.search(r"\w", t) or d["height"][i] < 10:
            continue
        key = (d["block_num"][i], d["par_num"][i], d["line_num"][i])
        lines.setdefault(key, []).append({"text": t, "box": [d["left"][i], d["top"][i], d["width"][i], d["height"][i]], "conf": conf})
    out = []
    for ws in lines.values():
        ws.sort(key=lambda w: w["box"][0])
        x0 = min(w["box"][0] for w in ws); y0 = min(w["box"][1] for w in ws)
        x1 = max(w["box"][0] + w["box"][2] for w in ws); y1 = max(w["box"][1] + w["box"][3] for w in ws)
        text = " ".join(w["text"] for w in ws)
        if len(re.sub(r"\W", "", text)) < 2:
            continue
        out.append({"text": text, "box": [x0, y0, x1 - x0, y1 - y0], "conf": float(np.mean([w["conf"] for w in ws])), "words": ws})
    return out


def pick_keyframes(sh, n, fps, cap=60):
    """Settled frames: the end of each hold (most text is in and readable there) and the end of each shot."""
    c = {}
    for h in sorted(sh["holds"], key=lambda h: -h["dur_s"]):
        c[max(h["start"], h["end"] - 1)] = h["dur_s"]
        if h["dur_s"] > 2.5:
            c[(h["start"] + h["end"]) // 2] = h["dur_s"] / 2
    for s in sh["segments"]:
        c.setdefault(max(s["start"], s["end"] - 2), 0.2)
    if len(c) < 4:                                          # nothing ever settles: sample evenly
        for i in range(int(fps), n, int(1.5 * fps)):
            c.setdefault(i, 0.1)
    keys = sorted(sorted(c, key=lambda k_: -c[k_])[:cap])
    return [k_ for i, k_ in enumerate(keys) if i == 0 or k_ - keys[i - 1] >= 3]


def _norm(t):
    return re.sub(r"[^a-z0-9а-яё\u0530-\u058f]", "", t.lower())


def _iou(a, b):
    x0, y0 = max(a[0], b[0]), max(a[1], b[1]); x1, y1 = min(a[0] + a[2], b[0] + b[2]), min(a[1] + a[3], b[1] + b[3])
    inter = max(0, x1 - x0) * max(0, y1 - y0)
    return inter / float(a[2] * a[3] + b[2] * b[3] - inter + 1e-6)


def _ncc(a, b):
    a = a.astype(np.float32) - a.mean(); b = b.astype(np.float32) - b.mean()
    d = float(np.sqrt((a * a).sum() * (b * b).sum()))
    return 0.0 if d < 1e-3 else float((a * b).sum() / d)


def _style(img, box):
    """Colour, contrast and weight class of one line from its full-resolution crop."""
    from color import hexc, contrast
    x, y, w, h = box
    crop = img[max(0, y - 2):y + h + 2, max(0, x - 2):x + w + 2]
    if crop.size == 0:
        return {}
    g = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    _, bw = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    ink = bw > 0
    if ink.mean() > 0.5:
        ink = ~ink
    if ink.sum() < 10:
        return {}
    fg = np.median(crop[ink], axis=0); bg = np.median(crop[~ink], axis=0)
    dist = cv2.distanceTransform(ink.astype(np.uint8), cv2.DIST_L2, 3)
    stroke = 2 * float(np.percentile(dist[ink], 80))
    ratio = stroke / max(h, 1)
    weight = "light" if ratio < 0.085 else "regular" if ratio < 0.135 else "medium / semibold" if ratio < 0.185 else "bold"
    return {"colour": hexc(fg), "on": hexc(bg), "contrast": r(contrast(fg, bg), 1), "stroke_to_height": r(ratio), "weight_class": weight}


def analyse(frames_full, keys, gray, info, sh, fps, lang="eng", video=None):
    """frames_full: {frame index: BGR full-res key frame}. gray: (n, h, w) uint8 low-res copy of every frame."""
    H, W = info["height"], info["width"]
    n, gh, gw = gray.shape
    with ThreadPoolExecutor(OCR_JOBS) as ex:
        res = list(ex.map(lambda k_: (k_, ocr(frames_full[k_], lang)), [k_ for k_ in keys if k_ in frames_full]))
    cuts = sorted(sh["cuts"])
    uniq = []
    for k_, lines in res:
        for ln in lines:
            hit = next((u for u in uniq if _norm(u["text"]) == _norm(ln["text"]) and _iou(u["box"], ln["box"]) > 0.4
                        and not any(min(u["key"], k_) < c <= max(u["key"], k_) for c in cuts)), None)
            if hit:
                if ln["conf"] > hit["conf"]:
                    hit.update(ln); hit["key"] = k_
                hit["seen"].append(k_)
            else:
                ln = dict(ln); ln["key"] = k_; ln["seen"] = [k_]
                uniq.append(ln)
    out, plans = [], []
    sx, sy = gw / W, gh / H
    for u in uniq:
        x, y, w, h = u["box"]
        gx0, gy0 = max(0, int(x * sx) - 1), max(0, int(y * sy) - 1)
        gx1, gy1 = min(gw, int((x + w) * sx) + 2), min(gh, int((y + h) * sy) + 2)
        if gx1 - gx0 < 4 or gy1 - gy0 < 3:
            continue
        k_ = u["key"]
        lo = max([c for c in cuts if c <= k_] + [0]); hi = min([c for c in cuts if c > k_] + [n]) - 1
        ref = gray[k_, gy0:gy1, gx0:gx1]
        sim = np.array([_ncc(gray[i, gy0:gy1, gx0:gx1], ref) for i in range(lo, hi + 1)])
        ki = k_ - lo
        a0 = ki
        while a0 > 0 and sim[a0 - 1] > 0.9:
            a0 -= 1
        b0 = ki
        while b0 < len(sim) - 1 and sim[b0 + 1] > 0.9:
            b0 += 1
        s0 = a0
        while s0 > 0 and sim[s0 - 1] > 0.3:
            s0 -= 1
        e0 = b0
        while e0 < len(sim) - 1 and sim[e0 + 1] > 0.3:
            e0 += 1
        full_in, full_out, first, gone = lo + a0, lo + b0, lo + s0, lo + e0
        words = len(u["text"].split())
        st = _style(frames_full[k_], u["box"])
        line = {"text": u["text"], "conf": r(u["conf"], 0), "frame": int(k_), "words": words, "chars": len(u["text"]),
                "box_pct": [r(100 * x / W, 1), r(100 * y / H, 1), r(100 * w / W, 1), r(100 * h / H, 1)],
                "height_pct": r(100 * h / H, 2), "height_px_1080": int(round(h * 1080 / H)),
                "case": "UPPER" if u["text"].isupper() else "Title" if u["text"].istitle() and words > 1 else "Sentence / mixed",
                "align_x": "centre" if abs((x + w / 2) / W - 0.5) < 0.03 else "left" if (x + w / 2) / W < 0.5 else "right",
                "first_frame": int(first), "readable_from": int(full_in), "readable_to": int(full_out), "gone_frame": int(gone),
                "in_ms": r((full_in - first) / fps * 1000, 0), "on_screen_ms": r((full_out - full_in + 1) / fps * 1000, 0),
                "ms_per_word": r((full_out - full_in + 1) / fps * 1000 / max(1, words), 0),
                "cut_off_by_shot_end": bool(full_out >= hi - 1), **st}
        # how it comes in: the stretch during which the box keeps changing, then per-slice the time each slice reaches its final look
        chg = lambda i: float(np.abs(gray[i, gy0:gy1, gx0:gx1].astype(np.int16) - gray[i - 1, gy0:gy1, gx0:gx1]).mean()) if i > lo else 0.0
        rs, gap = full_in, 0
        while rs - 1 > lo and gap <= 2 and full_in - rs < 4 * fps:
            gap = 0 if chg(rs) > 0.35 else gap + 1
            rs -= 1
        rs = min(rs + gap, first)
        re_, gap = full_in, 0
        while re_ + 1 < hi and gap <= 1 and re_ - full_in < fps:
            gap = 0 if chg(re_ + 1) > 0.35 else gap + 1
            re_ += 1
        re_ -= gap
        line["change_starts_frame"] = int(rs)
        if re_ - rs >= 3:
            slices = min(48, max(4, (gx1 - gx0) // 3))
            edges = np.linspace(0, gx1 - gx0, slices + 1).astype(int)
            base = np.abs(ref.astype(np.float32) - np.median(ref)).mean() + 1e-3
            tin = []
            for j in range(slices):
                rj = ref[:, edges[j]:edges[j + 1]].astype(np.float32)
                amp = np.abs(rj - np.median(ref)).mean()
                if amp < 0.25 * base:
                    tin.append(np.nan); continue
                t_j = re_
                for i in range(rs, re_ + 1):
                    if np.abs(gray[i, gy0:gy1, gx0 + edges[j]:gx0 + edges[j + 1]].astype(np.float32) - rj).mean() < 0.35 * amp + 2:
                        t_j = i; break
                tin.append(t_j)
            tin = np.array(tin, float); ok = ~np.isnan(tin)
            if ok.sum() >= 3:
                span = float(np.nanmax(tin) - np.nanmin(tin))
                xs_ = np.arange(slices)[ok]
                corr = 0.0 if np.std(tin[ok]) < 1e-6 else float(np.corrcoef(xs_, tin[ok])[0, 1])
                if span >= 2 and abs(corr) > 0.8:
                    line["reveal"] = "left to right" if corr > 0 else "right to left"
                    line["reveal_ms"] = r((span + 1) / fps * 1000, 0)
                    steps = len(np.unique(tin[ok]))
                    line["reveal_style"] = "smooth wipe / typewriter" if steps >= min(0.5 * ok.sum(), 0.6 * (span + 1)) else "in steps (word by word)"
                    tt = np.arange(rs - 3, re_ + 4)
                    pos = (xs_ + 0.5) / slices                      # how far across the line the reveal has reached
                    prog = np.array([float(pos[tin[ok] <= i].max()) if (tin[ok] <= i).any() else 0.0 for i in tt])
                    prog = (prog - prog[0]) / max(prog[-1] - prog[0], 1e-6)
                    f = easing.fit(tt / fps * 1000, prog, 1000 / fps)
                    if f and "bezier" in f:
                        line["reveal_easing"] = {k2: f[k2] for k2 in ("class", "bezier", "start_ms", "duration_ms", "frames", "confidence")}
                else:
                    line["reveal"] = "whole line at once (fade, slide or pop: see the moves list)"
        out.append(line)
        if NUM_RE.match(u["text"].strip()) and h >= 0.03 * H:
            pl = _counter_plan(u, lo, gray, (gx0, gy0, gx1, gy1))
            if pl:
                plans.append(pl)
    counters = _counters(plans, video, info, fps)
    out.sort(key=lambda l: (l["first_frame"], l["box_pct"][1]))
    hs = np.array([l["height_pct"] for l in out]) if out else np.array([])
    levels = []
    if len(hs):
        order = np.argsort(-hs); cur = [order[0]]
        for i in order[1:]:
            if hs[cur[-1]] / hs[i] > 1.25:
                levels.append(cur); cur = [i]
            else:
                cur.append(i)
        levels.append(cur)
        for li, grp in enumerate(levels):
            for i in grp:
                out[i]["size_level"] = li + 1
    read = [l["ms_per_word"] for l in out if not l["cut_off_by_shot_end"] or l["on_screen_ms"] > 400]
    summary = {"lines": len(out), "words_total": int(sum(l["words"] for l in out)),
               "size_levels_pct_of_height": [r(float(np.median(hs[g])), 2) for g in levels[:5]] if len(hs) else [],
               "median_ms_per_word": r(float(np.median(read)), 0) if read else None,
               "median_words_per_line": r(float(np.median([l["words"] for l in out])), 1) if out else None,
               "reveals": {k_: sum(1 for l in out if l.get("reveal", "").startswith(k_)) for k_ in ("left to right", "right to left", "whole line")},
               "weights": {wgt: sum(1 for l in out if l.get("weight_class") == wgt) for wgt in ("light", "regular", "medium / semibold", "bold")},
               "language_models": lang}
    return {"lines": out, "counters": counters, "summary": summary, "key_frames": [int(k_) for k_ in keys]}


def _counter_plan(u, lo, gray, gbox):
    """Is this number counting? Returns the frames to read it on, or None."""
    gx0, gy0, gx1, gy1 = gbox
    k_ = u["key"]
    d = np.array([np.abs(gray[i, gy0:gy1, gx0:gx1].astype(np.int16) - gray[i - 1, gy0:gy1, gx0:gx1]).mean() if i > lo else 0.0 for i in range(lo, k_ + 1)])
    ch = np.where(d > 1.0)[0]
    if len(ch) < 8:
        return None
    last = ch[-1]; first = last
    for i in ch[::-1]:
        if first - i > 6:
            break
        first = i
    f0, f1 = lo + max(0, first - 1), lo + last + 1
    if f1 - f0 < 8 or f1 - f0 > 400:
        return None
    step = max(1, int(np.ceil((f1 - f0) / 32)))
    x, y, w, h = u["box"]
    px, py = int(0.6 * h), int(0.35 * h)
    return {"u": u, "frames": list(range(f0, f1 + 1, step)), "step": step, "crop": (max(0, y - py), y + h + py, max(0, x - px - w // 3), x + w + px)}


def _counters(plans, video, info, fps):
    """Read every counting number on its frames: one decode for all of them, then OCR on the small crops."""
    from mva_common import frames as vframes
    plans = sorted(plans, key=lambda p: -p["u"]["box"][3])[:4]          # the biggest numbers are the ones that matter
    if not plans or video is None:
        return []
    want = {}
    for pi, p in enumerate(plans):
        for f in p["frames"]:
            want.setdefault(f, []).append(pi)
    last = max(want)
    crops = {}
    for i, fr in enumerate(vframes(video, info["width"], info["height"])):
        for pi in want.get(i, []):
            y0, y1, x0, x1 = plans[pi]["crop"]
            g = cv2.cvtColor(fr[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY)
            crops[(pi, i)] = cv2.resize(255 - g if g.mean() < 110 else g, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
        if i >= last:
            break
    pt = _tess()

    def read(key):
        try:
            t = pt.image_to_string(crops[key], lang="eng", config="--psm 7 -c tessedit_char_whitelist=0123456789.,")
        except Exception:
            return key, None
        m = re.search(r"\d[\d.,]*", t)
        try:
            return key, float(m.group(0).replace(",", "").rstrip(".")) if m else None
        except ValueError:
            return key, None

    with ThreadPoolExecutor(OCR_JOBS) as ex:
        vals = dict(ex.map(read, list(crops)))
    out = []
    for pi, p in enumerate(plans):
        pts = [(f, vals.get((pi, f))) for f in p["frames"] if vals.get((pi, f)) is not None]
        if len(pts) < 6:
            continue
        fi = np.array([q[0] for q in pts], float); vv = np.array([q[1] for q in pts], float)
        up = vv[-1] >= vv[0]
        keep = np.ones(len(vv), bool)
        best = vv[0]
        for i in range(1, len(vv)):                          # a counter only goes one way: drop readings that step back or jump past the end
            back = vv[i] < best if up else vv[i] > best
            past = vv[i] > vv[-1] if up else vv[i] < vv[-1]
            if back or past:
                keep[i] = False
            else:
                best = vv[i]
        fi, vv = fi[keep], vv[keep]
        if len(vv) < 6 or abs(vv[-1] - vv[0]) < 2 or len(np.unique(vv)) < 5:
            continue
        step = p["step"]
        pre = np.array([fi[0] - 2 * step, fi[0] - step]); post = fi[-1] + step * np.arange(1, 4)
        f = easing.fit(np.concatenate([pre, fi, post]) / fps * 1000, np.concatenate([[vv[0]] * 2, vv, [vv[-1]] * 3]), 1000 / fps * step)
        if not f or "bezier" not in f:
            continue
        out.append({"text_at_end": p["u"]["text"], "from": float(vv[0]), "to": float(vv[-1]), "frames": [int(fi[0]), int(fi[-1])], "t": r(fi[0] / fps),
                    "dur_ms": r((fi[-1] - fi[0]) / fps * 1000, 0), "readings": int(len(vv)), "sampled_every": int(step),
                    "easing": {k2: f[k2] for k2 in ("class", "bezier", "start_ms", "duration_ms", "frames", "confidence", "ae")},
                    "samples": [[int(a_), float(b_)] for a_, b_ in zip(fi, vv)]})
    return out

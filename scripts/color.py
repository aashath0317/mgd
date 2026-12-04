"""Colour system: palette per shot and overall, background and gradient, theme flips, accent colour and when it first
shows, contrast. Hex values come from a compressed video, so expect them a few steps off the designer's values."""
import math
import numpy as np, cv2
from sklearn.cluster import KMeans
from mva_common import r


def hexc(bgr):
    b, g, rr = [int(round(float(x))) for x in bgr]
    return "#%02X%02X%02X" % (max(0, min(255, rr)), max(0, min(255, g)), max(0, min(255, b)))


def to_lab(bgr):
    a = np.asarray(bgr, np.float32).reshape(-1, 1, 3) / 255.0
    return cv2.cvtColor(a, cv2.COLOR_BGR2Lab).reshape(-1, 3)


def _lum(bgr):
    c = np.asarray(bgr, float)[::-1] / 255.0
    c = np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return float(0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2])


def contrast(c1, c2):
    a, b = sorted([_lum(c1), _lum(c2)], reverse=True)
    return (a + 0.05) / (b + 0.05)


def palette(imgs, k=7):
    """Dominant colours of a few frames: [{hex, share, bgr, sat}] sorted by share. Near-identical clusters are merged."""
    px = np.concatenate([cv2.resize(im, (160, 90), interpolation=cv2.INTER_AREA).reshape(-1, 3) for im in imgs]).astype(np.float32)
    lab = to_lab(px)
    k = min(k, max(2, len(np.unique(px.astype(np.uint8) // 8, axis=0))))
    km = KMeans(n_clusters=k, n_init=2, random_state=0).fit(lab)
    out = []
    for j in range(k):
        m = km.labels_ == j
        if m.sum() == 0:
            continue
        out.append({"bgr": np.median(px[m], axis=0), "lab": km.cluster_centers_[j], "share": float(m.mean())})
    out.sort(key=lambda c: -c["share"])
    merged = []
    for c in out:
        hit = next((q for q in merged if np.linalg.norm(q["lab"] - c["lab"]) < 7), None)
        if hit:
            hit["share"] += c["share"]
        else:
            merged.append(c)
    res = []
    for c in merged:
        hsv = cv2.cvtColor(np.uint8([[c["bgr"]]]), cv2.COLOR_BGR2HSV)[0, 0]
        res.append({"hex": hexc(c["bgr"]), "share": r(c["share"]), "bgr": [int(x) for x in c["bgr"]], "sat": r(hsv[1] / 255), "val": r(hsv[2] / 255),
                    "L": r(float(c["lab"][0]), 1)})
    return res


def gradient(img):
    """Is the background a gradient? Fits lightness and colour across the frame's rim. Returns None for a flat background."""
    h, w = img.shape[:2]
    small = cv2.resize(img, (96, 54), interpolation=cv2.INTER_AREA)
    lab = to_lab(small.reshape(-1, 3)).reshape(54, 96, 3)
    ys, xs = np.mgrid[0:54, 0:96]
    rim = (xs < 8) | (xs >= 88) | (ys < 5) | (ys >= 49)
    X = np.stack([xs[rim] / 95.0, ys[rim] / 53.0, np.ones(rim.sum())], axis=1)
    L = lab[..., 0][rim]
    coef, *_ = np.linalg.lstsq(X, L, rcond=None)
    pred = X @ coef
    ss = float(((L - L.mean()) ** 2).sum())
    r2 = 0.0 if ss < 1e-6 else 1 - float(((L - pred) ** 2).sum()) / ss
    span = float(pred.max() - pred.min())
    cspan = float(np.linalg.norm(np.percentile(lab[rim][:, 1:], 95, axis=0) - np.percentile(lab[rim][:, 1:], 5, axis=0)))
    if (span < 4 or r2 < 0.5) and cspan < 10:
        return None
    ang = math.degrees(math.atan2(coef[1], coef[0]))
    order = np.argsort(pred)
    pix = small[rim]
    lo, hi = np.median(pix[order[: max(5, len(order) // 10)]], axis=0), np.median(pix[order[-max(5, len(order) // 10):]], axis=0)
    radial = None
    cen = lab[22:32, 40:56, 0].mean()
    if abs(cen - L.mean()) > 5 and r2 < 0.5:
        radial = "lighter centre" if cen > L.mean() else "darker centre"
    return {"type": "radial" if radial else "linear", "angle_deg": r(ang, 0), "from": hexc(lo), "to": hexc(hi), "lightness_span": r(span, 1),
            "fit_r2": r(r2, 2), "note": radial}


def analyse(key_frames, segs, a, fps):
    """key_frames: {segment index: [BGR frames]}. Returns per-segment colour and the video's colour system."""
    per = []
    total = sum(s["frames"] for s in segs) or 1
    allc = []
    for s in segs:
        imgs = key_frames.get(s["index"], [])
        if not imgs:
            continue
        pal = palette(imgs)
        bg = pal[0]
        g = gradient(imgs[len(imgs) // 2])
        txt = max(pal[1:], key=lambda c: contrast(c["bgr"], bg["bgr"]), default=bg)
        accent = max([c for c in pal if c["share"] > 0.004], key=lambda c: c["sat"] * (0.3 + c["val"]), default=bg)
        per.append({"segment": s["index"], "start": s["start"], "t": s["start_s"], "theme": "dark" if bg["L"] < 42 else "light" if bg["L"] > 72 else "mid",
                    "background": bg["hex"], "background_share": bg["share"], "gradient": g,
                    "palette": [{"hex": c["hex"], "share": c["share"]} for c in pal[:6]],
                    "accent": accent["hex"] if accent["sat"] > 0.25 else None, "strongest_contrast": r(contrast(txt["bgr"], bg["bgr"]), 1),
                    "mean_saturation": r(sum(c["sat"] * c["share"] for c in pal), 3)})
        for c in pal:
            allc.append((c, s["frames"] / total))
    # overall palette: merge segment colours weighted by screen time
    merged = []
    for c, wgt in allc:
        lab = to_lab([c["bgr"]])[0]
        hit = next((q for q in merged if np.linalg.norm(q["lab"] - lab) < 9), None)
        if hit:
            hit["w"] += c["share"] * wgt; hit["segs"] += 1
        else:
            merged.append({"lab": lab, "c": c, "w": c["share"] * wgt, "segs": 1})
    merged.sort(key=lambda q: -q["w"])
    overall = [{"hex": q["c"]["hex"], "share": r(q["w"]), "sat": q["c"]["sat"], "in_segments": q["segs"]} for q in merged[:10]]
    neutrals = [q for q in merged if q["c"]["sat"] < 0.15]
    colours = [q for q in merged if q["c"]["sat"] >= 0.25 and q["w"] > 0.002]
    brand = max(colours, key=lambda q: q["w"] * (0.5 + q["c"]["sat"]), default=None)
    first = None
    if brand is not None:
        # first frame where the brand colour covers at least 0.5 % of the picture (low-res scan of every frame)
        blab = brand["lab"]
        ct = a["cthumbs"]
        labs = cv2.cvtColor((ct.reshape(-1, 1, 3).astype(np.float32) / 255.0), cv2.COLOR_BGR2Lab).reshape(len(ct), -1, 3)
        share = (np.linalg.norm(labs - blab, axis=2) < 14).mean(axis=1)
        hit = np.where(share > 0.005)[0]
        first = None if not len(hit) else {"frame": int(hit[0]), "t": r(hit[0] / fps), "share_of_video_with_it": r(float((share > 0.005).mean()))}
    themes = [p["theme"] for p in per]
    dark = sum(s["frames"] for s, p in zip(segs, per) if p["theme"] == "dark") / total if per else 0
    flips = [{"frame": per[i]["start"], "t": per[i]["t"], "from": themes[i - 1], "to": themes[i]} for i in range(1, len(per)) if themes[i] != themes[i - 1] and "mid" not in (themes[i], themes[i - 1])]
    return {"segments": per, "overall_palette": overall,
            "brand_colour": None if brand is None else {"hex": brand["c"]["hex"], "share": r(brand["w"]), "first_seen": first},
            "accent_colours": [q["c"]["hex"] for q in sorted(colours, key=lambda q: -q["w"])[:4]],
            "neutrals": [q["c"]["hex"] for q in neutrals[:4]],
            "dark_share": r(dark), "light_share": r(1 - dark), "theme_flips": flips,
            "ratios": {"background": overall[0]["share"] if overall else None, "colour": r(sum(q["w"] for q in colours)), "neutral": r(sum(q["w"] for q in neutrals))}}

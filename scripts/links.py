"""What ties one scene to the next. For every transition the analyzer found, measure what carries across it:
an element that stays where it is, a shape that grows into the next background, a camera that travels to the next
scene, motion that keeps its direction through a cut, a match on position, a colour that carries.

It reads the pass-1 arrays (small frames kept in _work/pass1.npz), so it needs no new decode of the video.
Small frames (240 x 135 grey, 64 x 36 colour) mean: an element that stays but moves to a new place is not seen,
and every link label is a measurement of the picture, not of the designer's intent: treat the labels as (inferred).

  python links.py            every analysed video: add `link` to each transition and `links` to analysis.json
  python links.py <slug>     one video, with a printed table
  python links.py --summary  rebuild the per-video summaries and links.md from the stored records
  python links.py --calibrate [--force]
                             accuracy check: analyse the build pipeline's own test videos, whose links are known from
                             their specs, and compare -> Knowledge/_calibration/links/report.md
"""
import math, sys
from pathlib import Path
import numpy as np, cv2
from mva_common import KNOW, jload, jdump, log, r

GRID = (9, 16)
LINKS_VERSION = 3
CAMERA = ("camera move", "camera zoom to new content", "camera pan to new content", "push / slide", "whip pan / motion-blur wipe")
STRONG = ("shape grows into the next background", "panel wipes in", "camera travels to the next scene", "element stays on screen",
          "motion carries across the cut", "match on position and size", "cut hidden in motion", "overlap: old leaves while new arrives")
WEAK = ("background carries", "colour carries", "focus point stays")
NONE = "none found"
# Two classes of strong link. Content: something of the old scene is still there in the new one. Motion: the change itself
# is one move, but nothing of the old scene remains. A video whose scene changes are all motion-only still looks like
# unrelated scenes, so the build step (scene_links.py) asks for a share of content links taken from these numbers.
CONTENT = ("element stays on screen", "shape grows into the next background", "match on position and size")
MOTION = ("camera travels to the next scene", "motion carries across the cut", "cut hidden in motion", "overlap: old leaves while new arrives", "panel wipes in")


def kind_class(l):
    """content | motion | weak | none for one link record."""
    if any(k in CONTENT for k in l["strong"]):
        return "content"
    return "motion" if l["strong"] else ("weak" if l["weak"] else "none")


def _lab(bgr):
    lab = cv2.cvtColor(np.ascontiguousarray(bgr, np.uint8), cv2.COLOR_BGR2LAB).astype(np.float32)
    lab[..., 0] *= 100 / 255; lab[..., 1:] -= 128
    return lab


def _lab1(bgr):
    return _lab(np.uint8([[np.clip(bgr, 0, 255)]]))[0, 0]


def _hex(bgr):
    b, g, rr = [int(round(float(x))) for x in np.clip(bgr, 0, 255)]
    return f"#{rr:02X}{g:02X}{b:02X}"


def _ring(th):
    return float(np.median(np.concatenate([th[0], th[-1], th[:, 0], th[:, -1]])))


def _content(th):
    return np.abs(th.astype(np.int16) - _ring(th)) > 12


def _ncc(a, b):
    a = a - a.mean(); b = b - b.mean()
    d = math.sqrt(float((a * a).sum()) * float((b * b).sum()))
    return 1.0 if d < 1e-3 else float((a * b).sum() / d)


def _skip_cells(overlays):
    """Grid cells under a logo bug or watermark that sits there for most of the video: it would 'stay' across every cut."""
    sk = np.zeros(GRID, bool)
    for o in overlays or []:
        if o.get("present_share", 0) < 0.5:
            continue
        x, y, w, h = [v / 100 for v in o["box_pct"]]
        sk[int(y * GRID[0]):int(math.ceil((y + h) * GRID[0])), int(x * GRID[1]):int(math.ceil((x + w) * GRID[1]))] = True
    return sk


def cam_between(a, i, j):
    """The camera's own travel from frame i to frame j, added up from the frame-to-frame tracking of pass 1:
    (zoom, shift of the frame centre in pixels of the small frame)."""
    h, w = a["thumbs"][i].shape
    S, dx, dy = 1.0, 0.0, 0.0
    for k in range(i + 1, j + 1):
        if a["inl"][k] > 0.4:
            s = float(max(a["scale"][k], 1e-3))
            dx = dx * s + float(a["dx"][k]) * w; dy = dy * s + float(a["dy"][k]) * h; S *= s
    return S, dx, dy


def align(P, Q, guess=None):
    """Ways the earlier frame can be laid over the later one when the camera reframed between them (drift, push, pan).
    Each: (P laid over Q, the part of the frame it covers, {"zoom", "dx_pct", "dy_pct"}). Empty when nothing lines up."""
    h, w = P.shape
    p = cv2.GaussianBlur(P, (5, 5), 0).astype(np.float32); q = cv2.GaussianBlur(Q, (5, 5), 0).astype(np.float32)
    if p.std() < 2 or q.std() < 2:
        return []
    inv = lambda S, dx, dy: np.float32([[1 / S, 0, w / 2 - (w / 2 + dx) / S], [0, 1 / S, h / 2 - (h / 2 + dy) / S]])   # later frame -> earlier frame
    starts = [inv(1, 0, 0)]
    if guess and (abs(guess[0] - 1) > 0.01 or abs(guess[1]) > 0.5 or abs(guess[2]) > 0.5):
        starts.append(inv(*guess))
    starts += [inv(z, 0, 0) for z in (1.15, 0.87, 1.33, 0.75, 1.7, 0.6)]
    out = []; seen = []
    for n, M0 in enumerate(starts):
        try:
            cc, M = cv2.findTransformECC(q, p, M0.copy(), cv2.MOTION_AFFINE, (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 60, 1e-4), None, 5)
        except cv2.error:
            if n != 1:
                continue
            cc, M = 0.0, M0                                        # the tracked camera move, unrefined
        sx, sy = math.hypot(M[0, 0], M[1, 0]), math.hypot(M[0, 1], M[1, 1])
        if not (0.45 < sx < 2.2 and 0.45 < sy < 2.2) or abs(sx / sy - 1) > 0.12 or abs(M[0, 2]) > 0.6 * w or abs(M[1, 2]) > 0.6 * h:
            continue
        if abs(sx - 1) < 0.004 and abs(M[0, 2]) < 0.6 and abs(M[1, 2]) < 0.6:
            continue                                                # nothing moved: the plain comparison already covers it
        if any(np.abs(M - m).max() < 0.5 for m in seen):
            continue
        seen.append(M)
        fl = cv2.INTER_LINEAR + cv2.WARP_INVERSE_MAP
        Pw = cv2.warpAffine(P, M, (w, h), flags=fl, borderMode=cv2.BORDER_REPLICATE)
        ok = cv2.warpAffine(np.full((h, w), 255, np.uint8), M, (w, h), flags=fl, borderValue=0) > 250
        z = 1 / ((sx + sy) / 2)                                     # the map is later -> earlier; the camera's zoom is its inverse
        cx = (w / 2 - M[0, 2]) / M[0, 0] - w / 2 if abs(M[0, 0]) > 1e-3 else 0.0
        cy = (h / 2 - M[1, 2]) / M[1, 1] - h / 2 if abs(M[1, 1]) > 1e-3 else 0.0
        out.append((Pw, ok, {"zoom": r(z), "dx_pct": r(cx / w * 100, 1), "dy_pct": r(cy / h * 100, 1)}))
        if cc > 0.92:
            break
    return out


def stays(P, Q, skip, valid=None):
    """Cells of the frame that hold the same picture before and after (same place, same look)."""
    h, w = P.shape; ch, cw = h // GRID[0], w // GRID[1]
    mp, mq = _content(P), _content(Q)
    stay = np.zeros(GRID, bool); either = np.zeros(GRID, bool)
    for gy in range(GRID[0]):
        for gx in range(GRID[1]):
            if skip[gy, gx]:
                continue
            sl = (slice(gy * ch, (gy + 1) * ch), slice(gx * cw, (gx + 1) * cw))
            if valid is not None and valid[sl].mean() < 0.95:
                continue
            a, b = float(mp[sl].mean()), float(mq[sl].mean())
            if a >= 0.08 or b >= 0.08:
                either[gy, gx] = True
            if a >= 0.08 and b >= 0.08:
                pa, qa = P[sl].astype(np.float32), Q[sl].astype(np.float32)
                # an edge or a texture must be in the cell (a soft background gradient alone is not an element that stays)
                if min(float(pa.std()), float(qa.std())) >= 8 and float(np.abs(pa - qa).mean()) < 10 and _ncc(pa, qa) > 0.85 and abs(a - b) < 0.25:
                    stay[gy, gx] = True
    n = int(stay.sum()); box = None
    if n:
        ys, xs = np.where(stay)
        box = [r(xs.min() / GRID[1] * 100, 1), r(ys.min() / GRID[0] * 100, 1), r((xs.max() - xs.min() + 1) / GRID[1] * 100, 1), r((ys.max() - ys.min() + 1) / GRID[0] * 100, 1)]
    return n, int(either.sum()), box


def _box(th):
    m = _content(th)
    if m.mean() < 0.004:
        return None, 0.0
    ys, xs = np.where(m); h, w = th.shape
    return [xs.min() / w, ys.min() / h, (xs.max() + 1) / w, (ys.max() + 1) / h], float(m.mean())


def _shapes(th):
    """The separate things in a frame: [(mask, box [x0, y0, x1, y1] in pixels, share of the frame)], biggest first."""
    m = cv2.morphologyEx(_content(th).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, 8)
    out = []
    for i in range(1, n):
        x, y, w, h, area = st[i]
        if 0.004 <= area / m.size <= 0.4:
            out.append((lab == i, [int(x), int(y), int(x + w), int(y + h)], area / m.size))
    return sorted(out, key=lambda o: -o[2])[:8]


def match_shape(P, Q):
    """One shape of the old picture and one of the new that cover the same place with the same outline (a match cut),
    while what is inside them differs. -> {"overlap", "box_pct", "area"} or None."""
    best = None
    for ma, ba, sa in _shapes(P):
        for mb, bb, sb in _shapes(Q):
            if _iou(ba, bb) < 0.5:
                continue
            inter = float((ma & mb).sum()); v = inter / float((ma | mb).sum())
            if v >= 0.6 and (best is None or v > best["overlap"]):
                both = ma & mb
                same = float(np.abs(P[both].astype(np.float32) - Q[both].astype(np.float32)).mean()) < 8
                h, w = P.shape
                best = {"overlap": r(v), "box_pct": [r(bb[0] / w * 100, 1), r(bb[1] / h * 100, 1), r((bb[2] - bb[0]) / w * 100, 1), r((bb[3] - bb[1]) / h * 100, 1)],
                        "area": r(max(sa, sb)), "same_inside": bool(same)}
    return best


def _iou(a, b):
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0])); iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - ix * iy
    return ix * iy / u if u > 0 else 0.0


def grows(a, frames, bg_to):
    """Does the next background's colour take over the frame bit by bit? frames: the frames of the change, in order.
    Returns None, or how: a compact shape that grows, a panel that slides in from an edge, or an irregular takeover."""
    if len(frames) < 4:
        return None
    share, masks = [], []
    for i in frames:
        m = np.linalg.norm(_lab(a["cthumbs"][i]) - bg_to, axis=2) < 12
        masks.append(m); share.append(float(m.mean()))
    share = np.array(share); end = float(share[-3:].max())
    if share[0] > 0.45 or end < 0.6 or end - share[0] < 0.35:
        return None
    mid = (share > share[0] + 0.1 * (end - share[0])) & (share < share[0] + 0.9 * (end - share[0]))
    if mid.sum() < 2:                                               # the colour arrives in one step: a cut or a dissolve, not a growing shape
        return None
    d = np.diff(share)
    if float((d > -0.03).mean()) < 0.8:
        return None
    k = int(np.argmin(np.abs(share - (share[0] + 0.3 * (end - share[0])))))
    m = masks[k] & ~masks[0] if share[0] > 0.02 else masks[k]
    if m.sum() < 6:
        return None
    ys, xs = np.where(m); hh, ww = m.shape
    fill = float(m.sum() / ((xs.max() - xs.min() + 1) * (ys.max() - ys.min() + 1)))
    edges = {"top": float(m[0].mean()), "bottom": float(m[-1].mean()), "left": float(m[:, 0].mean()), "right": float(m[:, -1].mean())}
    full = [e for e, v in edges.items() if v > 0.9]
    first = next((j for j, s in enumerate(share) if s > share[0] + 0.03), k)
    f0 = masks[first] & ~masks[0] if share[0] > 0.02 else masks[first]
    if f0.sum():
        oy, ox = np.where(f0); origin = [r(float(ox.mean() + 0.5) / ww * 100, 1), r(float(oy.mean() + 0.5) / hh * 100, 1)]
    else:
        origin = [r(float(xs.mean() + 0.5) / ww * 100, 1), r(float(ys.mean() + 0.5) / hh * 100, 1)]
    touch = [e for e, v in edges.items() if v > 0.15]
    diagonal = not full and 0.35 <= fill <= 0.65 and any(set(c) <= set(touch) for c in (("top", "left"), ("top", "right"), ("bottom", "left"), ("bottom", "right")))
    how = "panel" if full or diagonal else ("shape" if fill > 0.6 else "irregular")
    return {"how": how, "frames": int(mid.sum()) + 2, "from_share": r(float(share[0])), "to_share": r(end), "origin_pct": origin,
            "from_edge": full[0] if full else ("+".join(touch[:2]) if diagonal else None), "box_fill": r(fill), "was_element_colour": bool(0.003 < share[0] < 0.45)}


def colours(a, i, j):
    """Colour that carries from frame i to frame j: background kept, or a strong colour used in both."""
    A, B = _lab(a["cthumbs"][i]), _lab(a["cthumbs"][j])
    bga, bgb = _lab1(a["border"][i]), _lab1(a["border"][j])
    de = float(np.linalg.norm(bga - bgb))
    out = {"bg_de": r(de, 1), "bg_same": bool(de < 8)}
    chroma_b = float(math.hypot(bgb[1], bgb[2]))
    in_a = float((np.linalg.norm(A - bgb, axis=2) < 10).mean())
    out["next_bg_was_element_colour"] = bool(de >= 12 and chroma_b > 15 and 0.004 <= in_a <= 0.5)
    shared = None

    def strong(L, bg):
        ch = np.hypot(L[..., 1], L[..., 2]); m = (ch > 22) & (np.linalg.norm(L - bg, axis=2) > 12)
        q = np.round(L[m] / [25, 14, 14]).astype(int)
        keys, cnt = np.unique(q, axis=0, return_counts=True) if len(q) else (np.zeros((0, 3), int), np.zeros(0, int))
        return {tuple(k): c / L[..., 0].size for k, c in zip(keys, cnt) if c / L[..., 0].size >= 0.008}
    sa, sb = strong(A, bga), strong(B, bgb)
    both = [(min(sa[k], sb[k]), k) for k in sa if k in sb]
    if both:
        s, k = max(both)
        lab = np.float32([[[k[0] * 25 * 255 / 100, k[1] * 14 + 128, k[2] * 14 + 128]]])
        shared = {"hex": _hex(cv2.cvtColor(np.clip(lab, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR)[0, 0]), "share_before": r(sa[k]), "share_after": r(sb[k])}
    out["accent_shared"] = shared
    return out


def is_scene_change(t):
    k = t.get("type_guess") or ""
    if t.get("cut") is not None or t.get("splits"):
        return True
    if k in ("camera zoom to new content", "camera pan to new content"):
        return True
    f = t.get("features") or {}
    return k.startswith("morph") and (t.get("similarity", 1) < 0.5 and f.get("changed_share", 0) >= 0.25)


def measure(a, t, skip):
    """The link record for one transition."""
    n = len(a["act"]); kind = t.get("type_guess") or ""; f = t.get("features") or {}
    cut = t.get("cut")
    if cut is not None:
        i, j = max(0, cut - 1), min(n - 1, cut)
        seq = list(range(max(0, t["a"]), cut)) + [min(n - 1, cut)]
    else:
        i, j = max(0, t["a"]), min(n - 1, t["b"])
        seq = list(range(i, j + 1))
    P, Q = a["thumbs"][i], a["thumbs"][j]
    ns, ne, sbox = stays(P, Q, skip); reframed = None
    if not (ns >= 3 and ne and ns / ne >= 0.2):
        for Pw, ok, how in align(P, Q, cam_between(a, i, j)):
            n2, e2, b2 = stays(Pw, Q, skip, ok)
            if n2 > ns and n2 >= 3 and e2 and n2 / e2 >= 0.1:
                ns, ne, sbox, reframed = n2, e2, b2, how
    col = colours(a, i, j)
    L = {"scene_change": is_scene_change(t), "frames": [int(i), int(j)], "stay_cells": ns, "stay_share": r(ns / ne) if ne else 0.0, "stay_box_pct": sbox,
         "stay_reframed": reframed, "eye_jump": t.get("eye_jump"), **col}
    de_seq = float(np.linalg.norm(_lab1(a["border"][seq[0]]) - _lab1(a["border"][j])))
    g = grows(a, seq, _lab1(a["border"][j])) if de_seq >= 12 else None
    L["grow"] = g
    ms = match_shape(P, Q)
    L["match"] = ms
    mot = None
    if cut is not None:
        pb, pa = f.get("pan_before", [0, 0]), f.get("pan_after", [0, 0]); zb, za = f.get("zoom_before", 1), f.get("zoom_after", 1)
        mb, ma = math.hypot(*pb), math.hypot(*pa)
        cos = (pb[0] * pa[0] + pb[1] * pa[1]) / (mb * ma) if mb > 1e-6 and ma > 1e-6 else 0.0
        pan_same = mb >= 0.04 and ma >= 0.04 and cos >= 0.7
        zoom_same = (zb > 1.04 and za > 1.04) or (zb < 0.96 and za < 0.96)
        mot = {"pan_same_direction": bool(pan_same), "zoom_same_direction": bool(zoom_same), "pan_before": pb, "pan_after": pa, "zoom_before": zb, "zoom_after": za,
               "moving_before_frames": f.get("lead_frames", 0), "moving_after_frames": f.get("tail_frames", 0)}
        if pan_same:
            ang = math.degrees(math.atan2(pa[1], pa[0])) % 360
            mot["direction"] = ["right", "down", "left", "up"][int(((ang + 45) % 360) // 90)]           # the way the picture travels
    L["motion"] = mot
    strong, weak = [], []
    if g and g["how"] == "shape":
        strong.append(STRONG[0])
    if g and g["how"] == "panel":
        strong.append(STRONG[1])
    if kind in CAMERA and cut is None:
        strong.append(STRONG[2])
    if ns >= 3 and ne and ns / ne >= 0.2:
        strong.append(STRONG[3])
    if mot and (mot["pan_same_direction"] or mot["zoom_same_direction"] or kind.startswith("whip-pan") or kind.startswith("zoom-through")):
        strong.append(STRONG[4])
    if ms and not ms["same_inside"] and STRONG[3] not in strong:    # same outline, new inside (the same inside is an element that stays)
        strong.append(STRONG[5])
    if cut is not None and f.get("lead_frames", 0) >= 3 and f.get("tail_frames", 0) >= 3 and STRONG[4] not in strong:
        strong.append(STRONG[6])
    if cut is None and kind.startswith("morph"):
        strong.append(STRONG[7])
    if g and g["how"] == "irregular" and not strong:
        strong.append(STRONG[7])
    if col["bg_same"]:
        weak.append(WEAK[0])
    if col["next_bg_was_element_colour"] or col["accent_shared"]:
        weak.append(WEAK[1])
    if (t.get("eye_jump") or 1) < 0.08:
        weak.append(WEAK[2])
    L["strong"] = strong; L["weak"] = weak
    L["primary"] = strong[0] if strong else (weak[0] if weak else NONE)
    return L


def merged(trs, fps):
    """The scene changes of a video, each counted once: pieces that touch (the next starts within 0.15 s of the last one's
    end) are one change with all their links. -> link-like records {strong, weak, primary, stay_share, eye_jump, at, pieces}."""
    out = []; end = None
    gap = max(3, int(round(0.15 * fps)))
    for i, t in enumerate(trs):
        l = t.get("link")
        if not l or not l["scene_change"]:
            continue
        if out and t["a"] <= end + gap:
            g = out[-1]
            g["strong"] += [k for k in l["strong"] if k not in g["strong"]]; g["weak"] += [k for k in l["weak"] if k not in g["weak"]]
            g["stay_share"] = max(g["stay_share"], l["stay_share"]); g["eye_jump"] = max(g["eye_jump"] or 0, l["eye_jump"] or 0); g["pieces"].append(i)
            end = max(end, t["b"])
        else:
            out.append({"strong": list(l["strong"]), "weak": list(l["weak"]), "stay_share": l["stay_share"], "eye_jump": l["eye_jump"], "at": t["a"], "pieces": [i]})
            end = t["b"]
    for g in out:
        g["strong"].sort(key=lambda k: (k not in CONTENT, STRONG.index(k)))          # content links first
        g["primary"] = g["strong"][0] if g["strong"] else (g["weak"][0] if g["weak"] else NONE)
    return out


def summary(trs, fps=25.0):
    sc = merged(trs, fps)
    n = len(sc)
    if not n:
        return {"scene_changes": 0, "_links_v": LINKS_VERSION}
    prim = {}
    for l in sc:
        prim[l["primary"]] = prim.get(l["primary"], 0) + 1
    anyk = {k: r(sum(1 for l in sc if k in l["strong"] or k in l["weak"]) / n) for k in STRONG + WEAK}
    cls = [kind_class(l) for l in sc]
    return {"scene_changes": n, "content_link_share": r(cls.count("content") / n), "motion_only_share": r(cls.count("motion") / n),
            "with_strong_link_share": r(sum(1 for l in sc if l["strong"]) / n), "weak_only_share": r(sum(1 for l in sc if not l["strong"] and l["weak"]) / n),
            "none_share": r(sum(1 for l in sc if not l["strong"] and not l["weak"]) / n), "links_per_change": r(sum(len(l["strong"]) + len(l["weak"]) for l in sc) / n, 2),
            "primary": dict(sorted(prim.items(), key=lambda kv: -kv[1])), "share_with": anyk,
            "median_stay_share": r(float(np.median([l["stay_share"] for l in sc]))), "median_eye_jump": r(float(np.median([l["eye_jump"] or 0 for l in sc]))),
            "_links_v": LINKS_VERSION, "note": "measured on small frames; labels are (inferred)"}


def annotate(a, res):
    """Add the link record to every transition of an analysis (in place) and return the per-video summary."""
    skip = _skip_cells(res.get("overlays"))
    for t in res.get("transitions") or []:
        t["link"] = measure(a, t, skip)
    res["links"] = summary(res.get("transitions") or [], res["specs"]["fps"])
    return res["links"]


def write_md(res, out_dir):
    """links.md next to digest.md: one row per scene change, for reading and for the written breakdown."""
    fps = res["specs"]["fps"]; S = res.get("links") or {}
    L = [f"# Scene links: {res['meta'].get('brand') or res['meta'].get('title')}", "",
         "What carries from each scene into the next. Measured on small frames, so every label is (inferred): check it on `sheets/trans_NN.jpg`.", ""]
    if S.get("scene_changes"):
        L += [f"- {S['scene_changes']} scene changes: {S['content_link_share'] * 100:.0f} % carry content (an element stays, a shape grows into the background, a match), "
              f"{S['motion_only_share'] * 100:.0f} % are linked by motion only, {S['weak_only_share'] * 100:.0f} % have only a weak link, {S['none_share'] * 100:.0f} % have none.",
              f"- Median share of the content that stays in place: {S['median_stay_share'] * 100:.0f} %. Median jump of the focus point: {S['median_eye_jump'] * 100:.1f} % of the frame.", ""]
    L += ["| # | at | transition (guess) | main link | also | content that stays | background change (dE) | detail |", "|---|---|---|---|---|---|---|---|"]
    for i, t in enumerate(res.get("transitions") or []):
        l = t.get("link")
        if not l or not l["scene_change"]:
            continue
        det = []
        if l.get("stay_reframed"):
            det.append(f"reframed: zoom {l['stay_reframed']['zoom']}, shift {l['stay_reframed']['dx_pct']} / {l['stay_reframed']['dy_pct']} %")
        if l.get("grow"):
            det.append(f"{l['grow']['how']} from {l['grow']['from_edge'] or l['grow']['origin_pct']} in {l['grow']['frames']} frames")
        if (l.get("motion") or {}).get("direction"):
            det.append("picture travels " + l["motion"]["direction"])
        if l.get("accent_shared"):
            det.append("shared colour " + l["accent_shared"]["hex"])
        L.append(f"| {i} | {t['a'] / fps:.2f} s (#{t['a']}) | {t['type_guess']} | {l['primary']} | {', '.join((l['strong'] + l['weak'])[1:])} | {l['stay_share'] * 100:.0f} % | {l['bg_de']} | {'; '.join(det)} |")
    (Path(out_dir) / "links.md").write_text("\n".join(L) + "\n", encoding="utf-8")


def run_all(only=None, force=False):
    done = 0
    for p in sorted((KNOW / "videos").glob("*/analysis.json")):
        if only and p.parent.name != only:
            continue
        z = p.parent / "_work" / "pass1.npz"
        if not z.exists():
            log("no pass1.npz, skipped:", p.parent.name); continue
        res = jload(p)
        if not force and (res.get("links") or {}).get("_links_v") == LINKS_VERSION:
            continue
        a = dict(np.load(z))
        annotate(a, res)
        jdump(p, res); write_md(res, p.parent); done += 1
        if only:
            fps = res["specs"]["fps"]
            for t in res["transitions"]:
                l = t["link"]
                print(f"{t['a'] / fps:7.2f}s #{t['a']:<5} {t['type_guess'][:34]:<34} {'scene' if l['scene_change'] else '     '} -> {l['primary']}"
                      f"  (stay {l['stay_share']}, bg dE {l['bg_de']}, eye {l['eye_jump']}; also: {', '.join((l['strong'] + l['weak'])[1:]) or '-'})")
            print(res["links"])
    log("links: updated", done, "videos")


def resummarise():
    """Rebuild every video's `links` summary from the link records already stored (no frames needed)."""
    n = 0
    for p in sorted((KNOW / "videos").glob("*/analysis.json")):
        res = jload(p)
        if any("link" in t for t in res.get("transitions") or []):
            res["links"] = summary(res["transitions"], res["specs"]["fps"]); jdump(p, res); write_md(res, p.parent); n += 1
    log("links: summaries rebuilt for", n, "videos")


def calibrate(force=False):
    """The build pipeline's test videos have known links (their compiled specs say what carries across each scene
    change). Analyse the renders like any reference video and count what the measurement finds."""
    import time
    import spec as SP, mva
    out = KNOW / "_calibration" / "links"; out.mkdir(parents=True, exist_ok=True)
    L = ["# Scene links: accuracy check", "", time.strftime("%Y-%m-%d %H:%M") + f", links version {LINKS_VERSION}", "",
         "The test videos are built from specs, so what carries across each scene change is known. Their After Effects renders are analysed like any reference video.", ""]
    tot = {"changes": 0, "found": 0, "kinds": 0, "kinds_hit": 0, "content": 0, "content_hit": 0, "extra": 0}
    per_kind = {}
    for name in ("pipeline-test-linked", "pipeline-test"):
        proj = SP.PROJECTS / name
        vids = sorted((proj / "renders").glob("* 16x9 preview.mp4")) if proj.exists() else []
        if not vids:
            L += [f"## {name}", "", "No render found: build and render the project first.", ""]; continue
        c = SP.compile_project(proj, write=False)
        d = out / name
        if force or not (d / "analysis.json").exists():
            res = mva.analyze(vids[0], out=d, force=True, with_audio=False, quiet=True)
        else:
            res = jload(d / "analysis.json"); annotate(dict(np.load(d / "_work" / "pass1.npz")), res); jdump(d / "analysis.json", res); write_md(res, d)
        fps = res["specs"]["fps"]; M = merged(res["transitions"], fps); used = set()
        L += [f"## {name}", "", f"{len(c['links'])} scene changes in the spec, {len(M)} found by the analyzer.", "",
              "| scene change | at frame | links in the spec | found at | links measured | spec links found |", "|---|---|---|---|---|---|"]
        for l in c["links"]:
            want = l["content"] + l["motion"]
            near = [(abs(g["at"] - l["at"]), i) for i, g in enumerate(M) if abs(g["at"] - l["at"]) <= 0.7 * fps or any(res["transitions"][k]["a"] - 3 <= l["at"] <= res["transitions"][k]["b"] + 3 for k in g["pieces"])]
            tot["changes"] += 1
            if not near:
                L.append(f"| {l['from']} -> {l['to']} | {l['at']} | {', '.join(want) or 'none'} | not found | | 0 of {len(want)} |")
                tot["kinds"] += len(want); tot["content"] += len(l["content"])
                for k in want:
                    per_kind.setdefault(k, [0, 0])[1] += 1
                continue
            g = M[min(near)[1]]; used.add(min(near)[1]); tot["found"] += 1
            got = g["strong"]; hit = [k for k in want if k in got]
            tot["kinds"] += len(want); tot["kinds_hit"] += len(hit); tot["content"] += len(l["content"]); tot["content_hit"] += sum(1 for k in l["content"] if k in got)
            for k in want:
                e = per_kind.setdefault(k, [0, 0]); e[1] += 1; e[0] += k in got
            L.append(f"| {l['from']} -> {l['to']} | {l['at']} | {', '.join(want) or 'none'} | {g['at']} | {', '.join(got) or 'none'} (weak: {', '.join(g['weak']) or 'none'}) | {len(hit)} of {len(want)} |")
        extra = [g for i, g in enumerate(M) if i not in used]
        tot["extra"] += len(extra)
        if extra:
            L += ["", "Scene changes reported that the spec does not have: " + "; ".join(f"frame {g['at']} ({g['primary']})" for g in extra) + "."]
        L.append("")
    L += ["## Totals", "",
          f"- Scene changes found: {tot['found']} of {tot['changes']}; reported but not in a spec: {tot['extra']}.",
          f"- Links of the specs found: {tot['kinds_hit']} of {tot['kinds']} (content links: {tot['content_hit']} of {tot['content']}).", "",
          "| link | found | of |", "|---|---|---|"] + [f"| {k} | {v[0]} | {v[1]} |" for k, v in sorted(per_kind.items())] + ["",
          "The carried element in `pipeline-test-linked` is a dot 26 px wide (of 1920) that moves at every scene change: too small and never in the same place, "
          "so \"element stays on screen\" is not expected to be found for it. That is the measurement's known limit, kept here so a change that fixes or worsens it shows.", ""]
    (out / "report.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    args = [x for x in sys.argv[1:] if not x.startswith("--")]
    if "--calibrate" in sys.argv:
        calibrate("--force" in sys.argv)
    elif "--summary" in sys.argv:
        resummarise()
    else:
        run_all(args[0] if args else None, force="--force" in sys.argv)

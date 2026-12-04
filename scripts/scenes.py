"""From the pass-1 arrays (shots.measure): cuts, transitions, segments, bursts of motion, visual events, holds,
camera moves and pacing. Every finding carries its frame number so it can be looked up on a sheet."""
import math
import numpy as np, cv2
from mva_common import runs, smooth, r
from shots import GRID, _ncc, _hist
import easing


def _sim(a, i, j):
    """How alike two frames are: structure (1 = same picture) and colour distance (0 = same colours)."""
    ncc = _ncc(a["thumbs"][i], a["thumbs"][j])
    hd = float(cv2.compareHist(_hist(a["cthumbs"][i]), _hist(a["cthumbs"][j]), cv2.HISTCMP_BHATTACHARYYA))
    return ncc, hd


def _lab(bgr):
    return cv2.cvtColor(np.uint8([[np.clip(bgr, 0, 255)]]), cv2.COLOR_BGR2LAB)[0, 0].astype(float) * [100 / 255, 1, 1] - [0, 128, 128]


def _focus(a, i, span=4):
    """Where the eye is at frame i, as fractions of the frame: centre of what differs from the background,
    and centre of what moved in the frames around it."""
    th = a["thumbs"][i].astype(np.float32)
    bg = float(np.median(np.concatenate([th[0], th[-1], th[:, 0], th[:, -1]])))
    w = np.abs(th - bg); w[w < 12] = 0
    h_, w_ = th.shape
    if w.sum() < 1:
        cx, cy = 0.5, 0.5
    else:
        ys, xs = np.mgrid[0:h_, 0:w_]
        cx, cy = float((w * xs).sum() / w.sum() / w_), float((w * ys).sum() / w.sum() / h_)
    g = a["grid"][max(0, i - span):i + span + 1].sum(axis=0)
    if g.sum() < 1e-6:
        mx, my = cx, cy
    else:
        ys, xs = np.mgrid[0:GRID[0], 0:GRID[1]]
        mx, my = float((g * (xs + 0.5)).sum() / g.sum() / GRID[1]), float((g * (ys + 0.5)).sum() / g.sum() / GRID[0])
    return {"content": [r(cx), r(cy)], "motion": [r(mx), r(my)]}


def cam_ok(a):
    """Frames whose dominant motion is a camera move: most tracked corners agree, they are spread over the frame,
    and moving the previous frame by that estimate explains most of the picture."""
    return (a["inl"] > 0.6) & (a["spread"] >= 0.6) & (a["rho"] < 0.5)


def bursts(act_s, calm):
    """Split the activity curve into bursts at its valleys. A burst is one rise-and-fall of motion: the unit pass 2 studies."""
    n = len(act_s)
    out = []
    for s, e in runs(act_s > calm):
        seg = act_s[s:e + 1]
        cuts = [0]
        i = 1
        while i < len(seg) - 1:
            if seg[i] <= seg[i - 1] and seg[i] < seg[i + 1]:
                left = seg[cuts[-1]:i + 1].max(); right_end = min(len(seg), i + 40)
                right = seg[i:right_end].max()
                if seg[i] < 0.45 * min(left, right):
                    cuts.append(i)
            i += 1
        cuts.append(len(seg))
        for k in range(len(cuts) - 1):
            a0, a1 = s + cuts[k], s + cuts[k + 1] - 1
            if a1 - a0 >= 1:
                out.append((int(a0), int(a1), float(act_s[a0:a1 + 1].max())))
    return out


def analyse(a, fps):
    n = len(a["act"]); act = a["act"].astype(float)
    noise = float(np.percentile(act[1:], 10)) if n > 20 else 0.0
    dead_thr = max(0.0004, noise * 1.5)
    calm_thr = max(0.0025, 3 * dead_thr)
    act_s = smooth(act, 5)
    # a small element moving barely shows in the whole-frame average, but it lights up its grid cell
    cell = a["grid"].reshape(n, -1).max(axis=1).astype(float)
    cell_thr = max(0.008, 4 * float(np.percentile(cell[1:], 10))) if n > 20 else 0.008
    busy = np.maximum(act_s / calm_thr, smooth(cell, 3) / cell_thr)        # > 1 = something is moving

    # --- hard cuts: one frame where the picture stops matching its predecessor, even after camera compensation
    rho = a["rho"]
    cand = []
    for i in range(1, n):
        if act[i] < 0.001:
            continue
        before = a["nccc"][i - 1] if i > 1 else 1.0
        after = a["nccc"][i + 1] if i + 1 < n else 1.0
        struct = act[i] >= 0.02 and a["nccc"][i] <= 0.55 and (min(before, after) - a["nccc"][i] > 0.2 or (a["hist"][i] > 0.5 and a["trk"][i] < 0.3))
        rb = rho[i - 1] if i > 1 else 0.0
        ra = rho[i + 1] if i + 1 < n else 0.0
        swap = rho[i] > 0.6 and rho[i] - max(rb, ra) > 0.3 and (a["content"][i - 1] > 0.003 or a["content"][i] > 0.15)
        if struct or swap:
            cand.append(i)
    extra = []
    for c in cand:
        if a["content"][c] < 0.002:                         # an empty frame: follow the run of empty frames
            j = c
            while j + 1 < n and a["content"][j + 1] < 0.002 and j - c < 4:
                j += 1
            if j + 1 < n and j - c < 4 and a["content"][j + 1] > 0.003 and rho[j + 1] > 0.6:
                extra.append(j + 1)
    cand = sorted(set(cand) | set(extra))
    cuts, flashes, grp = [], {}, []
    for c in cand + [10 ** 9]:
        if grp and c - grp[-1] > 3:
            cuts.append(grp[-1])
            if len(grp) > 1 and grp[0] > 0 and a["content"][grp[0] - 1] > 0.01:
                flashes[grp[-1]] = [f for f in range(grp[0], grp[-1]) if a["content"][f] < 0.002]
            grp = []
        grp.append(c)

    bl = bursts(busy, 1.0)
    trans = []
    for c in cuts:
        trans.append(_cut(a, c, fps, calm_thr, cuts, flashes.get(c, [])))
    for s, e, peak in bl:
        if any(s - 1 <= c <= e + 1 for c in cuts) or e - s < 2 or e - s > 3 * fps:
            continue
        fa, fb = max(0, s - 1), min(n - 1, e + 1)
        ncc, hd = _sim(a, fa, fb)
        if ncc > 0.45 and hd < 0.4:
            continue                                   # same picture afterwards: in-scene motion
        t = _gradual(a, fa, fb, fps, ncc, hd)
        if t:
            trans.append(t)
    trans.sort(key=lambda t: t["a"])

    # --- segments: split at cuts and at transitions that replace the picture (not at camera moves)
    split = sorted({t["cut"] if t.get("cut") is not None else (t["a"] + t["b"] + 1) // 2 for t in trans if t["splits"]})
    bounds = [0] + [b for b in split if 0 < b < n] + [n]
    segs = []
    for k in range(len(bounds) - 1):
        s, e = bounds[k], bounds[k + 1] - 1
        if e < s:
            continue
        bg = np.median(a["border"][s:e + 1], axis=0)
        L = _lab(bg)[0]
        segs.append({"index": len(segs), "start": int(s), "end": int(e), "frames": int(e - s + 1), "start_s": r(s / fps), "dur_s": r((e - s + 1) / fps),
                     "lum": r(float(a["lum"][s:e + 1].mean())), "bg_bgr": [int(x) for x in bg],
                     "theme": "dark" if L < 45 else "light" if L > 70 else "mid", "mean_act": r(float(act[s:e + 1].mean()), 5)})

    # --- visual events: activity onsets (something starts moving)
    nov = np.zeros(n)
    a3 = smooth(act, 3)
    for i in range(3, n):
        nov[i] = max(0.0, a3[i] - a3[i - 3:i].min())
    ev_thr = max(0.0012, 0.05 * float(np.percentile(a3, 95)))
    events, last = [], -99
    for i in range(1, n - 1):
        if nov[i] >= ev_thr and nov[i] >= nov[i - 1] and nov[i] > nov[i + 1] and i - last >= 4:
            j = i
            while j > 1 and a3[j - 1] < a3[j] and i - j < 4:
                j -= 1
            g = a["grid"][i]; tot = float(g.sum()) or 1.0
            ys, xs = np.mgrid[0:GRID[0], 0:GRID[1]]
            events.append({"frame": int(j), "t": r(j / fps), "strength": r(float(nov[i]), 4),
                           "x": r(float((g * (xs + 0.5)).sum() / tot / GRID[1])), "y": r(float((g * (ys + 0.5)).sum() / tot / GRID[0])),
                           "cut": bool(any(abs(j - c) <= 1 for c in cuts))})
            last = i

    # --- holds, dead frames, drift
    camok = cam_ok(a)
    holds = []
    for s, e in runs(busy < 1.0):
        if e - s + 1 < max(6, int(0.25 * fps)):
            continue
        good = camok[s + 1:e + 1]
        sc = float(np.sum(np.log(np.maximum(a["scale"][s + 1:e + 1], 1e-6))[good])) if good.any() else 0.0
        dx = float(np.sum(a["dx"][s + 1:e + 1][good])) if good.any() else 0.0
        dy = float(np.sum(a["dy"][s + 1:e + 1][good])) if good.any() else 0.0
        secs = (e - s + 1) / fps
        holds.append({"start": int(s), "end": int(e), "t": r(s / fps), "dur_s": r(secs), "mean_act": r(float(act[s:e + 1].mean()), 5),
                      "dead": bool(act[s:e + 1].mean() < dead_thr),
                      "drift_scale_pct_s": r((math.exp(sc) - 1) * 100 / secs, 2), "drift_x_pct_s": r(dx * 100 / secs, 2), "drift_y_pct_s": r(dy * 100 / secs, 2)})
    dead = runs(act[1:] < dead_thr)
    longest_dead = max(((e - s + 1, s + 1) for s, e in dead), default=(0, 0))

    # --- pictures held for 2 or 3 frames inside moving stretches (animation on 2s / 3s)
    moving = busy > 1.0
    dup = (act < dead_thr) & moving
    lengths = [e - s + 2 for s, e in runs(dup)]
    held_share = float(dup.sum() / max(1, moving.sum()))
    on_n = int(np.bincount(lengths).argmax()) if lengths and held_share > 0.2 else 1

    cams = _camera_moves(a, fps, cuts, camok)
    seg_len = np.array([s["frames"] for s in segs]) / fps
    gaps = np.diff([e["frame"] for e in events]) / fps if len(events) > 1 else np.array([])
    pacing = {"shots": len(segs), "cuts": len(cuts), "shots_per_min": r(len(segs) / (n / fps) * 60, 1),
              "shot_len_mean_s": r(seg_len.mean(), 2), "shot_len_median_s": r(np.median(seg_len), 2), "shot_len_max_s": r(seg_len.max(), 2),
              "events": len(events), "events_per_s": r(len(events) / (n / fps), 2),
              "event_gap_median_s": r(np.median(gaps), 2) if len(gaps) else None, "event_gap_max_s": r(gaps.max(), 2) if len(gaps) else None,
              "longest_still_s": r(longest_dead[0] / fps, 2), "longest_still_at": int(longest_dead[1]),
              "dead_share": r(float((act[1:] < dead_thr).mean()), 3), "calm_share": r(float((busy[1:] < 1.0).mean()), 3),
              "held_frame_share": r(held_share, 3), "animation_on": on_n,
              "noise_floor": r(noise, 6), "dead_thr": r(dead_thr, 6), "calm_thr": r(calm_thr, 6)}
    return {"cuts": [int(c) for c in cuts], "transitions": trans, "segments": segs,
            "bursts": [{"start": s, "end": e, "peak": r(p, 4), **_held(act, s, e, dead_thr)} for s, e, p in bl],
            "events": events, "holds": holds, "camera_moves": cams, "pacing": pacing}


def _cam_sum(a, s, e, loose=False):
    """Camera travel over frames s+1..e: zoom factor, pan in frame widths / heights, rotation, share of frames it was trackable."""
    if e <= s:
        return 1.0, 0.0, 0.0, 0.0, 0.0
    good = (a["inl"][s + 1:e + 1] > 0.4) if loose else cam_ok(a)[s + 1:e + 1]      # transitions are blurry: accept weaker tracking
    if not good.any():
        return 1.0, 0.0, 0.0, 0.0, 0.0
    sc = float(np.exp(np.sum(np.log(np.maximum(a["scale"][s + 1:e + 1], 1e-6))[good])))
    return sc, float(np.sum(a["dx"][s + 1:e + 1][good])), float(np.sum(a["dy"][s + 1:e + 1][good])), float(np.sum(a["rot"][s + 1:e + 1][good])), float(good.mean())


def _base(a, fa, fb, fps, ncc, hd):
    la, lb = _lab(a["border"][fa]), _lab(a["border"][fb])
    flip = (la[0] < 45 and lb[0] > 70) or (la[0] > 70 and lb[0] < 45)
    ea, eb = _focus(a, fa), _focus(a, fb)
    jump = math.hypot(ea["content"][0] - eb["content"][0], ea["content"][1] - eb["content"][1])
    return {"a": int(fa), "b": int(fb), "frames": int(fb - fa), "dur_ms": r((fb - fa) / fps * 1000, 0), "t": r(fa / fps),
            "theme_flip": bool(flip), "similarity": r(ncc), "colour_change": r(hd),
            "bg_from": [int(x) for x in a["border"][fa]], "bg_to": [int(x) for x in a["border"][fb]],
            "eye_before": ea, "eye_after": eb, "eye_jump": r(jump)}


def _cut(a, c, fps, calm, cuts, flash_frames=()):
    """A hard cut at frame c (c is the first frame of the new picture) and the motion that leads into and out of it."""
    n = len(a["act"]); act = a["act"]
    lim = max(2 * calm, 0.006)
    lead = 0
    while c - 2 - lead > 0 and act[c - 1 - lead] > lim and lead < fps and (c - 1 - lead) not in cuts:
        lead += 1
    tail = 0
    while c + 1 + tail < n - 1 and act[c + 1 + tail] > lim and tail < fps and (c + 1 + tail) not in cuts:
        tail += 1
    fa, fb = max(0, c - 1 - lead), min(n - 1, c + tail)
    ncc, hd = _sim(a, max(0, c - 1), c)
    t = _base(a, c - 1, c, fps, ncc, hd)
    sc0, dx0, dy0, _, tr0 = _cam_sum(a, fa, c - 1, loose=True)
    sc1, dx1, dy1, _, tr1 = _cam_sum(a, c, fb, loose=True)
    ref = float(np.median(a["sharp"][max(0, c - 1 - int(fps)):max(1, c - 1 - lead // 2) + 1]) or 1e-6)
    blur_before = 1 - float(a["sharp"][max(0, c - 3):c].min()) / max(ref, 1e-6)
    ref2 = float(np.median(a["sharp"][min(n - 1, c + tail // 2):min(n, c + int(fps))]) or 1e-6)
    blur_after = 1 - float(a["sharp"][c:min(n, c + 3)].min()) / max(ref2, 1e-6)
    lum = a["lum"]; w = lum[max(0, c - 3):min(n, c + 4)]
    base = max(lum[max(0, c - 4)], lum[min(n - 1, c + 4)]); low = min(lum[max(0, c - 4)], lum[min(n - 1, c + 4)])
    feat = {"lead_frames": int(lead), "tail_frames": int(tail), "blur_before": r(max(0.0, blur_before)), "blur_after": r(max(0.0, blur_after)),
            "lum_peak": r(float(w.max() - base)), "lum_dip": r(float(low - w.min())),
            "zoom_before": r(sc0), "pan_before": [r(dx0), r(dy0)], "zoom_after": r(sc1), "pan_after": [r(dx1), r(dy1)],
            "act_before": r(float(act[max(0, c - 3):c].mean()), 4), "act_after": r(float(act[c + 1:min(n, c + 4)].mean()), 4)}
    same_dir = (dx0 * dx1 + dy0 * dy1) > 0 and math.hypot(dx0, dy0) > 0.15 and math.hypot(dx1, dy1) > 0.15
    flatmin = float(a["flat"][max(0, c - 3):min(n, c + 2)].min())
    feat["flattest_frame_std"] = r(flatmin, 1); feat["flash_frames"] = [int(f) for f in flash_frames]
    fl = float(a["lum"][list(flash_frames)].mean()) if flash_frames else 0.0
    around = [float(a["lum"][max(0, flash_frames[0] - 1)]), float(a["lum"][c])] if flash_frames else [0.0, 0.0]
    if flash_frames and fl > max(around) + 0.02:
        kind = "flash cut"
        fa = min(fa, flash_frames[0] - 1)
        feat["flash_brightness"] = r(fl)
    elif flash_frames and fl < min(around) - 0.02:
        kind = "dip-to-dark cut"
        fa = min(fa, flash_frames[0] - 1)
    elif feat["lum_peak"] > 0.12 and flatmin < 25:
        kind = "flash cut"
    elif feat["lum_dip"] > 0.15 and flatmin < 25:
        kind = "dip-to-dark cut"
    elif same_dir:
        kind = "whip-pan cut (motion carries across)"
    elif (sc0 > 1.3 and sc1 > 1.3) or (sc0 < 0.77 and sc1 < 0.77) or sc0 > 2 or sc0 < 0.5:
        kind = "zoom-through cut"
    elif blur_before > 0.5 and lead >= 2:
        kind = "blur-out cut"
    elif lead >= 3 and tail >= 3:
        kind = "cut on motion (moving before and after)"
    elif tail >= 3:
        kind = "hard cut into motion"
    elif lead >= 3:
        kind = "cut out of motion"
    else:
        kind = "hard cut"
    t.update({"a": int(fa), "b": int(fb), "frames": int(fb - fa), "dur_ms": r((fb - fa) / fps * 1000, 0), "t": r(fa / fps),
              "cut": int(c), "cut_t": r(c / fps), "type_guess": kind, "splits": True, "features": feat, "mask_elements": None})
    if kind in ("flash cut", "dip-to-dark cut", "blur-out cut"):
        t["mask_elements"] = [int(fa), int(c - 1)]
    if kind == "zoom-through cut" or kind.startswith("whip-pan"):
        end = fb
        while end + 1 < n - 1 and act[end + 1] > calm and end - c < fps:      # until the picture has settled
            end += 1
        t["mask_elements"] = [int(fa), int(end)]
    return t


def _gradual(a, fa, fb, fps, ncc, hd):
    """A change of picture with no cut: dissolve, wipe, flash, or a camera move / morph into new content."""
    n = fb - fa
    A = a["thumbs"][fa].astype(np.float32); B = a["thumbs"][fb].astype(np.float32)
    lum = a["lum"][fa:fb + 1]; base = max(lum[0], lum[-1]); low = min(lum[0], lum[-1])
    D = B - A; den = float((D * D).sum()) or 1.0
    strong = np.abs(D) > 24
    changed = float(strong.mean())
    alphas, resid, bimodal = [], [], []
    for i in range(fa + 1, fb):
        F = a["thumbs"][i].astype(np.float32)
        al = float(((F - A) * D).sum() / den)
        alphas.append(al)
        resid.append(float(np.abs(F - (A + al * D)).mean()) / 255)
        if strong.sum() > 50:
            pa = np.clip((F[strong] - A[strong]) / D[strong], -0.5, 1.5)
            bimodal.append(float(((pa < 0.2) | (pa > 0.8)).mean()))
    sc, dx, dy, rot, trk = _cam_sum(a, fa, fb)
    lsc, ldx, ldy, _, _ = _cam_sum(a, fa, fb, loose=True)
    feat = {"lum_peak": r(float(lum.max() - base)), "lum_dip": r(float(low - lum.min())),
            "blend_resid": r(float(np.mean(resid)) if resid else 0.0, 4),
            "blend_monotonic": bool(len(alphas) >= 2 and np.all(np.diff(alphas) > -0.05)),
            "bimodal": r(float(np.mean(bimodal)) if bimodal else 0.0), "changed_share": r(changed),
            "cam_zoom": r(sc), "cam_pan": [r(dx), r(dy)], "cam_rot_deg": r(rot, 1), "cam_tracked": r(trk),
            "sharp_drop": r(max(0.0, float(1 - a["sharp"][fa:fb + 1].min() / max(1e-6, min(a["sharp"][fa], a["sharp"][fb]))))),
            "peak_act": r(float(a["act"][fa + 1:fb + 1].max()), 4)}
    g = a["grid"][fa + 1:fb + 1]
    if len(g) >= 3:
        xs = [(gg.sum(axis=0) * (np.arange(GRID[1]) + 0.5)).sum() / (gg.sum() or 1) / GRID[1] for gg in g]
        ys = [(gg.sum(axis=1) * (np.arange(GRID[0]) + 0.5)).sum() / (gg.sum() or 1) / GRID[0] for gg in g]
        feat["front_move"] = [r(float(xs[-1] - xs[0])), r(float(ys[-1] - ys[0]))]
    splits = True
    cam_big = trk > 0.6 and (sc > 1.15 or sc < 0.87 or abs(dx) > 0.12 or abs(dy) > 0.12)
    if feat["lum_peak"] > 0.15:
        kind = "flash / bloom"
    elif feat["lum_dip"] > 0.15:
        kind = "dip to dark"
    elif feat["blend_resid"] < 0.02 and feat["blend_monotonic"] and feat["bimodal"] < 0.6 and n >= 3 and not cam_big and changed > 0.2:
        kind = "dissolve"
    elif feat["sharp_drop"] > 0.6 and feat["peak_act"] > 0.03 and changed > 0.1:
        kind = "whip pan / motion-blur wipe"
        feat["blur_pan"] = [r(ldx), r(ldy)]
    elif cam_big and (abs(dx) > 0.6 or abs(dy) > 0.6) and ncc < 0.3:
        kind = "push / slide"
    elif cam_big:
        splits = False
        if sc > 1.6 or sc < 0.62:
            kind = "camera zoom to new content"
        elif abs(dx) > 0.5 or abs(dy) > 0.5:
            kind = "camera pan to new content"
        else:
            kind = "camera move"
    elif feat["blend_monotonic"] and feat["bimodal"] > 0.85 and n >= 3 and ncc < 0.3 and changed > 0.5:
        kind = "wipe / mask reveal"
    else:
        splits = ncc < 0.15 and hd > 0.5
        kind = "morph / continuous change"
    t = _base(a, fa, fb, fps, ncc, hd)
    t.update({"cut": None, "type_guess": kind, "splits": bool(splits), "features": feat,
              "mask_elements": [int(fa), int(fb)] if splits and not kind.startswith("morph") else None})
    return t


def _camera_moves(a, fps, cuts, camok):
    """Stretches where the whole picture moves together (pan, zoom, rotate). Split at cuts and at speed valleys."""
    n = len(a["act"])
    ls = np.log(np.maximum(a["scale"], 1e-6)) * camok
    dx = a["dx"] * camok; dy = a["dy"] * camok; rot = a["rot"] * camok
    speed = smooth(np.abs(ls) + np.hypot(dx, dy) + np.abs(rot) / 180, 5)
    for c in cuts:
        speed[c] = 0; ls[c] = dx[c] = dy[c] = rot[c] = 0
    out = []
    for s, e, peak in bursts(speed, 0.0004):
        if e - s + 1 < max(5, int(0.2 * fps)):
            continue
        s0, e0 = max(0, s - 2), min(n - 1, e + 2)
        t = np.arange(s0, e0 + 1) / fps * 1000
        cz, cx, cy, cr = np.cumsum(ls[s0:e0 + 1]), np.cumsum(dx[s0:e0 + 1]), np.cumsum(dy[s0:e0 + 1]), np.cumsum(rot[s0:e0 + 1])
        zoom = math.exp(cz[-1] - cz[0]); secs = (e - s + 1) / fps
        px, py, rr = (cx[-1] - cx[0]) * 100, (cy[-1] - cy[0]) * 100, cr[-1] - cr[0]
        if abs(zoom - 1) < 0.01 and math.hypot(px, py) < 1.5 and abs(rr) < 1.0:
            continue
        rate = abs(zoom - 1) / secs + math.hypot(px, py) / 100 / secs
        m = {"start": int(s), "end": int(e), "t": r(s / fps), "dur_ms": r(secs * 1000, 0), "zoom": r(zoom),
             "pan_x_pct": r(px, 1), "pan_y_pct": r(py, 1), "rot_deg": r(rr, 1),
             "zoom_pct_s": r((zoom - 1) * 100 / secs, 2), "pan_pct_s": r(math.hypot(px, py) / secs, 2),
             "kind": "drift" if rate < 0.05 else "camera move"}
        parts = []
        if abs(zoom - 1) > 0.02:
            parts.append("push in" if zoom > 1 else "pull out")
        if abs(px) > 2:
            parts.append("pan")
        if abs(py) > 2:
            parts.append("tilt")
        if abs(rr) > 1.5:
            parts.append("rotate")
        m["what"] = " + ".join(parts) or "slow drift"
        big = max((("zoom", cz), ("x", cx), ("y", cy)), key=lambda q: abs(q[1][-1] - q[1][0]))
        if m["kind"] == "camera move":
            f = easing.fit(t, big[1], 1000 / fps)
            if f and "bezier" in f:
                m["easing"] = {k: f[k] for k in ("class", "bezier", "start_ms", "duration_ms", "frames", "confidence", "overshoot_pct", "ae")}
                m["easing"]["on"] = big[0]
        out.append(m)
    return out


def _held(act, s, e, dead_thr):
    """Inside one burst: how many frames repeat the previous picture, and the usual hold (2 = animation on 2s)."""
    seg = act[s:e + 1] < dead_thr
    if len(seg) < 6 or seg.mean() < 0.25:
        return {"held_share": r(float(seg.mean())), "on": 1}
    lengths = [b - a_ + 2 for a_, b in runs(seg)]
    return {"held_share": r(float(seg.mean())), "on": int(np.bincount(lengths).argmax())}

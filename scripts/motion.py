"""Pass 2: what moves inside each burst of motion, and how.

For every burst the frames are stabilised against the camera, the changing pixels are grouped in space and time into
elements, and each element is measured three ways:
  change energy  -> overall timing and easing (always available, approximate)
  footprint      -> size, opacity and reveal, against the frame before the element appeared
  corner tracks  -> position, scale and rotation, from the frame where the element is at rest
Each property curve goes through easing.fit (or easing.fit_tail when the start of the move is hidden)."""
import math, os
from concurrent.futures import ProcessPoolExecutor, wait, FIRST_COMPLETED
import numpy as np, cv2
from scipy import ndimage
from mva_common import CFG, frames, sized, r, log
import easing
from scenes import cam_ok

MID_H = 540
MAX_WIN = 150


def windows(sh, n):
    """Bursts -> analysis windows that never cross a cut."""
    cuts = sorted(sh["cuts"])
    masked = np.zeros(n + 1, bool)
    for t in sh["transitions"]:
        if t.get("mask_elements"):
            masked[t["mask_elements"][0]:t["mask_elements"][1] + 1] = True
    out = []
    for b in sh["bursts"]:
        pts = [b["start"]] + [c for c in cuts if b["start"] < c <= b["end"]] + [b["end"] + 1]
        for k in range(len(pts) - 1):
            a0, a1 = pts[k], pts[k + 1] - 1
            while a0 <= a1 and masked[a0]:
                a0 += 1
            while a1 >= a0 and masked[a1]:
                a1 -= 1
            if a1 - a0 < 1 or masked[a0:a1 + 1].mean() > 0.5:
                continue
            lo = max([c for c in cuts if c <= a0] + [0])
            hi = min([c for c in cuts if c > a1] + [n]) - 1
            while a0 <= a1:                                   # very long bursts are studied in chunks
                c1 = min(a1, a0 + MAX_WIN - 9)
                out.append({"start": max(lo, a0 - 3), "end": min(hi, c1 + 5), "core": [a0, c1]})
                a0 = c1 + 1
    return out


def _cam_chain(a, s, e, W, H):
    """3x3 transforms taking each frame s..e into the coordinates of frame e, from the pass-1 camera estimate."""
    ok = cam_ok(a)
    cx, cy = W / 2, H / 2
    Ms = {e: np.eye(3)}
    travel = 0.0
    for t in range(e - 1, s - 1, -1):
        A = np.eye(3)
        if ok[t + 1]:
            sc = float(a["scale"][t + 1]); th = math.radians(float(a["rot"][t + 1]))
            c_, s_ = sc * math.cos(th), sc * math.sin(th)
            A[0, 0], A[0, 1], A[1, 0], A[1, 1] = c_, -s_, s_, c_
            A[0, 2] = float(a["dx"][t + 1]) * W + cx - c_ * cx + s_ * cy
            A[1, 2] = float(a["dy"][t + 1]) * H + cy - s_ * cx - c_ * cy
            travel += abs(math.log(max(sc, 1e-6))) + math.hypot(float(a["dx"][t + 1]), float(a["dy"][t + 1])) + abs(th)
        Ms[t] = Ms[t + 1] @ A
    return Ms, travel


CAM_KEYS = ("inl", "spread", "rho", "scale", "rot", "dx", "dy")
_POOL = None


def workers():
    return int(CFG.get("workers") or max(1, min(5, (os.cpu_count() or 2) // 2 - 1)))


def _pool():
    """Worker processes for the windows: each burst of motion is studied on its own, so they can run side by side."""
    global _POOL
    if _POOL is None:
        _POOL = ProcessPoolExecutor(workers(), initializer=cv2.setNumThreads, initargs=(1,))
    return _POOL


def _job(buf, w, cam, fps, W, H):
    try:
        return _window(np.array(buf), w, cam, fps, W, H), None
    except Exception as ex:                              # one bad window must not lose the video
        return [], repr(ex)[:120]


def analyse(path, info, a, sh, fps, progress=None):
    n = len(a["act"])
    nw = workers()
    cam = {k: np.asarray(a[k]) for k in CAM_KEYS}
    jobs = []
    W, H = sized(info["width"], info["height"], MID_H)
    wins = windows(sh, n)
    by_end = {}
    for w in wins:
        by_end.setdefault(w["end"], []).append(w)
    starts = sorted(w["start"] for w in wins)
    last = max((w["end"] for w in wins), default=-1)
    live, elements = [], []
    for i, f in enumerate(frames(path, W, H)):
        if i > last:
            break
        while starts and starts[0] <= i:
            starts.pop(0)
        for w in wins:
            if w["start"] == i:
                w["buf"] = []
                live.append(w)
        for w in live:
            w["buf"].append(f)
        for w in by_end.get(i, []):
            buf = w.pop("buf")
            live.remove(w)
            if nw <= 1:
                jobs.append((w, _job(buf, w, cam, fps, W, H)))
            else:
                jobs.append((w, _pool().submit(_job, buf, w, cam, fps, W, H)))
                del buf
                while True:                              # decoding is faster than measuring: do not pile up frames in memory
                    busy = [j for _, j in jobs if not j.done()]
                    if len(busy) <= nw:
                        break
                    wait(busy, return_when=FIRST_COMPLETED)
            if progress:
                progress(i, n)
    for w, j in jobs:                                    # in window order, so the ids do not depend on which worker finished first
        els, err = j if isinstance(j, tuple) else j.result()
        if err:
            log("  window", w["start"], "failed:", err)
        for e in els:
            e["id"] = f"m{len(elements):03d}"
            elements.append(e)
    groups = _stagger(elements, fps)
    return {"elements": elements, "stagger_groups": groups, "sequences": sequences(elements, fps), "windows": len(wins), "size": [W, H]}


def _window(F, w, a, fps, W, H):
    k = len(F)
    f0 = w["start"]
    Ms, travel = _cam_chain(a, f0, f0 + k - 1, W, H)
    cam_active = travel > 0.01
    valid = np.ones((H, W), np.uint8)
    if cam_active:
        G = np.empty_like(F)
        for i in range(k):
            M = Ms[f0 + i][:2]
            G[i] = cv2.warpAffine(F[i], M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            valid &= cv2.warpAffine(np.ones((H, W), np.uint8), M, (W, H), flags=cv2.INTER_NEAREST, borderValue=0)
        F = G
        valid = cv2.erode(valid, np.ones((9, 9), np.uint8))
    hw, hh = W // 2, H // 2
    small = np.array([cv2.blur(cv2.resize(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), (hw, hh), interpolation=cv2.INTER_AREA), (3, 3)) for f in F], np.float32)
    d = np.zeros_like(small)
    d[1:] = np.abs(small[1:] - small[:-1])
    vs = cv2.resize(valid, (hw, hh), interpolation=cv2.INTER_NEAREST).astype(bool)
    d *= vs
    noise = float(np.percentile(d[1:], 30))                 # most pixels are still: the low end of the differences is the noise
    thr = max(4.0, 4 * noise + 3.0) if not cam_active else max(7.0, 4 * noise + 4.0)
    C = d > thr
    if not C.any():
        return []
    ker = np.ones((5, 5), np.uint8)
    Cd = np.array([cv2.dilate(c.astype(np.uint8), ker) for c in C], bool)
    Cc = Cd.copy(); Cc[1:] |= Cd[:-1]; Cc[:-1] |= Cd[1:]
    lab, nlab = ndimage.label(Cc, structure=np.ones((3, 3, 3)))
    if nlab == 0:
        return []
    labC = lab * C
    E = np.array([np.bincount(labC[i].ravel(), weights=d[i].ravel(), minlength=nlab + 1) for i in range(k)])   # (k, nlab+1)
    tot = E.sum(axis=0); tot[0] = 0
    order = [int(j) for j in np.argsort(-tot) if tot[j] > 0][:14]
    keep = [j for j in order if tot[j] >= max(0.02 * tot[order[0]], 60.0)]
    out = []
    for grp in _merge(lab, E, keep, k):
        u = np.isin(lab, grp).any(axis=0)
        if u.sum() < (30 if not cam_active else 400):
            continue
        el = _element(F, u, E[:, grp].sum(axis=1), f0, fps, W, H, cam_active, w)
        if el:
            el["parts"] = len(grp)
            out.append(el)
    return out


def _merge(lab, E, keep, k):
    """Parts of one object often change separately (its flat middle does not change at all). Join components that
    start and stop together and sit next to each other; staggered neighbours start at different frames and stay apart."""
    info = {}
    for j in keep:
        oe = _onset_end(E[:, j])
        if oe is None:
            continue
        ys, xs = np.where((lab == j).any(axis=0))
        info[j] = (oe[0], oe[1], xs.min(), xs.max(), ys.min(), ys.max())
    parent = {j: j for j in info}

    def find(x):
        while parent[x] != x:
            x = parent[x]
        return x

    ids = list(info)
    for a_ in range(len(ids)):
        for b_ in range(a_ + 1, len(ids)):
            p, q = info[ids[a_]], info[ids[b_]]
            if abs(p[0] - q[0]) > 1 or abs(p[1] - q[1]) > 2:
                continue
            gx = max(p[2], q[2]) - min(p[3], q[3]); gy = max(p[4], q[4]) - min(p[5], q[5])
            if gx <= 14 and gy <= 14:
                parent[find(ids[b_])] = find(ids[a_])
    groups = {}
    for j in ids:
        groups.setdefault(find(j), []).append(j)
    return list(groups.values())


def _onset_end(e):
    pk = float(e.max())
    if pk <= 0:
        return None
    on = np.where(e > 0.03 * pk)[0]
    en = np.where(e > 0.02 * pk)[0]
    return int(on[0]), int(en[-1])


def _element(F, u, e, f0, fps, W, H, cam_active, w):
    k = len(F); fm = 1000.0 / fps
    oe = _onset_end(e)
    if oe is None:
        return None
    i_on, i_end = oe                       # first and last frame that differs from its predecessor
    if i_end - i_on < 1 and e[i_on] < 400:
        return None
    t_ms = (f0 + np.arange(k)) * fm
    ys, xs = np.where(u)
    x0, x1, y0, y1 = int(xs.min()) * 2, int(xs.max()) * 2 + 2, int(ys.min()) * 2, int(ys.max()) * 2 + 2
    pad = 8
    bx0, by0, bx1, by1 = max(0, x0 - pad), max(0, y0 - pad), min(W, x1 + pad), min(H, y1 + pad)
    area = float(u.mean())
    el = {"frames": [int(f0 + max(0, i_on - 1)), int(f0 + i_end)], "t": r((f0 + max(0, i_on - 1)) / fps), "dur_ms": r((i_end - i_on + 1) * fm, 0),
          "bbox_pct": [r(100 * bx0 / W, 1), r(100 * by0 / H, 1), r(100 * (bx1 - bx0) / W, 1), r(100 * (by1 - by0) / H, 1)],
          "area_pct": r(area * 100, 2), "camera_moving": bool(cam_active), "window": [int(w["start"]), int(w["end"])], "properties": {}, "notes": []}
    overall = easing.fit(t_ms, np.cumsum(e), fm)
    if overall and "bezier" in overall:
        el["overall"] = _slim(overall); el["overall"]["source"] = "change energy (approximate)"
    if area > 0.5:
        el["kind"] = "full-frame change"
        return el
    um = cv2.resize(u.astype(np.uint8), (W, H), interpolation=cv2.INTER_NEAREST)[by0:by1, bx0:bx1].astype(bool)
    um = cv2.dilate(um.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    i_pre, i_post = max(0, i_on - 1), min(k - 1, i_end + 2)
    pre, post = F[i_pre][by0:by1, bx0:bx1], F[i_post][by0:by1, bx0:bx1]
    c_pre, c_post = _content(pre, um), _content(post, um)
    if c_post > 1.5 * c_pre + 0.03:
        kind = "entrance"
    elif c_pre > 1.5 * c_post + 0.03:
        kind = "exit"
    else:
        kind = "move / change"
    el["kind"] = kind
    if i_on == 0:
        el["notes"].append("already moving at the first frame of the window (starts at a cut): start not seen")
    ref_i, full_i = (i_pre, i_post) if kind != "exit" else (i_post, i_pre)
    ref = F[ref_i][by0:by1, bx0:bx1].astype(np.int16)
    # --- footprint against the reference frame: how much of the element is there, how big, how opaque
    areas, p97, boxes = np.zeros(k), np.zeros(k), []
    dthr = 10
    for i in range(k):
        df = np.abs(F[i][by0:by1, bx0:bx1].astype(np.int16) - ref).max(axis=2).astype(np.uint8)
        df = cv2.blur(df, (3, 3))
        m = (df > dthr) & um
        areas[i] = m.sum()
        p97[i] = np.percentile(df[um], 97) if um.any() else 0
        boxes.append(_box(m))
    A_full, P_full = max(areas[full_i], 1.0), max(p97[full_i], 1.0)
    el["size_px_at_1080"] = None
    fb = boxes[full_i]
    if fb is not None:
        sc1080 = 1080.0 / H
        el["rest_box_pct"] = [r(100 * (bx0 + fb[0]) / W, 1), r(100 * (by0 + fb[1]) / H, 1), r(100 * (fb[2] - fb[0]) / W, 1), r(100 * (fb[3] - fb[1]) / H, 1)]
        el["size_px_at_1080"] = [int((fb[2] - fb[0]) * sc1080), int((fb[3] - fb[1]) * sc1080)]
    if kind != "move / change":
        op = np.clip(p97 / P_full, 0, 1.5)
        fo = easing.fit(t_ms, op, fm)
        rise = _rise_frames(op if kind == "entrance" else op[::-1])
        if fo and "bezier" in fo and rise >= 3:
            el["properties"]["opacity"] = _slim(fo, "footprint contrast")
        el["opacity_rise_frames"] = int(rise)
        if fb is not None:
            wf, hf = fb[2] - fb[0], fb[3] - fb[1]
            ws = np.array([(b[2] - b[0]) / wf if b else 0.0 for b in boxes]); hs = np.array([(b[3] - b[1]) / hf if b else 0.0 for b in boxes])
            edges = {"left": np.array([b[0] if b else np.nan for b in boxes]), "right": np.array([b[2] if b else np.nan for b in boxes]),
                     "top": np.array([b[1] if b else np.nan for b in boxes]), "bottom": np.array([b[3] if b else np.nan for b in boxes])}
            el["_size"] = (ws, hs, edges, (bx0, by0, bx1, by1), fb)
    # --- corner tracks from the frame where the element is whole
    tr = _track(F, (bx0, by0, bx1, by1), um, full_i if kind != "move / change" else i_pre, ref_i if kind != "move / change" else i_post, k)
    if tr is not None:
        _position_props(el, tr, t_ms, fm, f0, i_on, i_end, W, H, kind)
    _size_props(el, t_ms, fm, kind, i_on, i_end, W, H)
    el.pop("_size", None)
    if not el["properties"] and "overall" not in el:
        return None
    main = max(el["properties"].items(), key=lambda kv: {"high": 3, "medium": 2, "low": 1}[kv[1].get("confidence", "low")] * 10 + (kv[0] == "position"), default=(None, None))
    el["main_property"] = main[0]
    el["style"] = _style(el)
    return el


def _slim(f, source=None):
    keep = ("class", "from", "to", "delta", "start_ms", "duration_ms", "frames", "on_frames", "bezier", "model", "rmse", "samples", "confidence",
            "overshoot_pct", "anticipation_pct", "settle_ms", "hold_share", "hidden_share", "ae", "spring")
    o = {k_: f[k_] for k_ in keep if k_ in f}
    if "named" in f and f["named"]:
        o["nearest_named"] = f["named"][0]["name"]
    if source:
        o["source"] = source
    return o


def _content(img, um):
    """Share of the masked area that is not background (background = the median colour of the crop's rim)."""
    rim = np.concatenate([img[0], img[-1], img[:, 0], img[:, -1]]).astype(np.int16)
    bg = np.median(rim, axis=0)
    dev = np.abs(img.astype(np.int16) - bg).max(axis=2)
    return float((dev[um] > 14).mean()) if um.any() else 0.0


def _box(m):
    if m.sum() < 12:
        return None
    cols = np.where(m.sum(axis=0) >= 2)[0]; rows = np.where(m.sum(axis=1) >= 2)[0]
    if len(cols) < 2 or len(rows) < 2:
        return None
    return (int(cols[0]), int(rows[0]), int(cols[-1]) + 1, int(rows[-1]) + 1)


def _rise_frames(op):
    """Frames the opacity takes from 20 % to 80 %: 0-1 means it appears at once (slide, pop or reveal, not a fade)."""
    a = np.where(op >= 0.2)[0]; b = np.where(op >= 0.8)[0]
    if not len(a) or not len(b):
        return 0
    return max(0, int(b[0] - a[0]))


def _track(F, box, um, anchor, far, k):
    """Follow the element's corners from the anchor frame toward the far frame. Returns per-frame similarity transforms."""
    bx0, by0, bx1, by1 = box
    ga = cv2.cvtColor(F[anchor], cv2.COLOR_BGR2GRAY)
    gf = cv2.cvtColor(F[far], cv2.COLOR_BGR2GRAY)
    mask = np.zeros(ga.shape, np.uint8)
    diff = cv2.absdiff(F[anchor][by0:by1, bx0:bx1], F[far][by0:by1, bx0:bx1]).max(axis=2)
    mask[by0:by1, bx0:bx1] = ((cv2.dilate((diff > 12).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0) & um).astype(np.uint8) * 255
    pts = cv2.goodFeaturesToTrack(ga, 160, 0.01, 4, mask=mask)
    if pts is None or len(pts) < 5:
        return None
    p0 = pts.reshape(-1, 2).astype(np.float32)
    step = 1 if far > anchor else -1
    cur = p0.copy(); alive = np.ones(len(p0), bool)
    prev_g = ga
    out = {anchor: (0.0, 0.0, 1.0, 0.0, len(p0), 1.0)}
    centre = p0.mean(axis=0)
    vel = np.zeros_like(cur)
    lk = dict(winSize=(25, 25), maxLevel=4, criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.01))
    i = anchor
    lo, hi = 0, k - 1
    while lo <= i + step <= hi:
        i += step
        g = cv2.cvtColor(F[i], cv2.COLOR_BGR2GRAY)
        guess = (cur + vel).astype(np.float32)
        nxt, st, _ = cv2.calcOpticalFlowPyrLK(prev_g, g, cur.reshape(-1, 1, 2), guess.reshape(-1, 1, 2).copy(), flags=cv2.OPTFLOW_USE_INITIAL_FLOW, **lk)
        back, sb, _ = cv2.calcOpticalFlowPyrLK(g, prev_g, nxt, None, **lk)
        nxt = nxt.reshape(-1, 2); back = back.reshape(-1, 2)
        ok = alive & (st.ravel() == 1) & (sb.ravel() == 1) & (np.linalg.norm(back - cur, axis=1) < 1.5)
        ok &= (nxt[:, 0] > 1) & (nxt[:, 1] > 1) & (nxt[:, 0] < g.shape[1] - 2) & (nxt[:, 1] < g.shape[0] - 2)
        if ok.sum() < 4:
            break
        M, inl = cv2.estimateAffinePartial2D(p0[ok], nxt[ok], method=cv2.RANSAC, ransacReprojThreshold=2.0)
        if M is None or inl.sum() < max(3, 0.4 * ok.sum()):
            break
        idx = np.where(ok)[0][inl.ravel() == 1]
        alive[:] = False; alive[idx] = True
        vel = np.where(alive[:, None], nxt - cur, 0)
        cur = np.where(alive[:, None], nxt, cur)
        c = M[:, :2] @ centre + M[:, 2]
        out[i] = (float(c[0] - centre[0]), float(c[1] - centre[1]), float(math.hypot(M[0, 0], M[1, 0])), float(math.degrees(math.atan2(M[1, 0], M[0, 0]))),
                  int(alive.sum()), float(inl.mean()))
        prev_g = g
    return {"anchor": anchor, "far": far, "n0": len(p0), "poses": out, "centre": (float(centre[0]), float(centre[1]))}


def _series(tr, key, k):
    idx = sorted(tr["poses"])
    col = {"x": 0, "y": 1, "scale": 2, "rot": 3}[key]
    return np.array(idx), np.array([tr["poses"][i][col] for i in idx], float)


def _fit_series(idx, val, t_ms, fm, i_on, i_end, anchor_first):
    """Full fit when the track reaches back before the move starts, tail fit when its start is hidden."""
    t = t_ms[idx]
    reaches_start = idx[0] <= max(0, i_on - 1) if not anchor_first else True
    if reaches_start and len(idx) >= 5:
        f = easing.fit(t, val, fm)
        if f and "bezier" in f:
            return f
    if len(idx) >= 5:
        return easing.fit_tail(t, val, t_ms[max(0, i_on - 1)], t_ms[i_end], fm)
    return None


def _position_props(el, tr, t_ms, fm, f0, i_on, i_end, W, H, kind):
    idx, xs = _series(tr, "x", len(t_ms)); _, ys = _series(tr, "y", len(t_ms))
    _, sc = _series(tr, "scale", len(t_ms)); _, ro = _series(tr, "rot", len(t_ms))
    el["track"] = {"points": tr["n0"], "frames_tracked": int(len(idx)), "from_frame": int(f0 + idx[0]), "to_frame": int(f0 + idx[-1])}
    anchor_first = tr["anchor"] <= tr["far"]           # exits and moves are followed forward from rest
    far_pos = np.array([xs[-1], ys[-1]]) if anchor_first else np.array([xs[0], ys[0]])
    dist = float(np.hypot(*far_pos))
    covers = idx[0] <= max(0, i_on - 1) and idx[-1] >= i_end
    if not covers:
        el["notes"].append(f"track lost {'after' if anchor_first else 'before'} frame {int(f0 + (idx[-1] if anchor_first else idx[0]))}: part of the move is not measured")
    if dist > max(3.0, 0.004 * W):
        u = far_pos / dist
        proj = xs * u[0] + ys * u[1]                        # 0 at the anchor, dist at the far end
        perp = -xs * u[1] + ys * u[0]
        # entrances are followed backward from rest, so the value runs from the travelled distance down to 0
        f = _fit_series(idx, proj, t_ms, fm, i_on, i_end, anchor_first) if kind != "entrance" else _fit_entrance(idx, proj, t_ms, fm, i_on, i_end)
        if f:
            o = _slim(f, "corner tracks")
            total = abs(f.get("delta", dist))
            vx, vy = (-u[0], -u[1]) if kind == "entrance" else (u[0], u[1])
            o.update({"distance_pct_w": r(100 * total / W, 2), "direction_deg": r(math.degrees(math.atan2(-vy, vx)), 0),
                      "direction": _dirname(vx, vy), "path_bend_pct": r(100 * float(np.max(np.abs(perp))) / max(total, 1e-6), 1),
                      "peak_speed_pct_w_s": r(100 * float(np.max(np.abs(np.diff(proj)))) / W / (fm / 1000), 0) if len(proj) > 1 else None})
            o["path"] = "arc" if o["path_bend_pct"] > 6 else "straight"
            el["properties"]["position"] = o
    if abs(float(sc[0] if not anchor_first else sc[-1]) - 1) > 0.04:
        f = _fit_series(idx, sc, t_ms, fm, i_on, i_end, anchor_first) if kind != "entrance" else _fit_entrance(idx, sc, t_ms, fm, i_on, i_end)
        if f:
            el["properties"]["scale"] = _slim(f, "corner tracks")
    if abs(float(ro[0] if not anchor_first else ro[-1])) > 4.0:
        f = _fit_series(idx, ro, t_ms, fm, i_on, i_end, anchor_first) if kind != "entrance" else _fit_entrance(idx, ro, t_ms, fm, i_on, i_end)
        if f:
            el["properties"]["rotation"] = _slim(f, "corner tracks")


def _fit_entrance(idx, val, t_ms, fm, i_on, i_end):
    """Entrances are tracked backward from rest, so the first frames of the move are usually missing
    (the element was still transparent, tiny or off-screen): the start value is extrapolated."""
    if len(idx) < 5:
        return None
    return easing.fit_tail(t_ms[idx], val, t_ms[max(0, i_on - 1)], t_ms[i_end], fm)


def _dirname(vx, vy):
    a = math.degrees(math.atan2(-vy, vx)) % 360
    return ["right", "up-right", "up", "up-left", "left", "down-left", "down", "down-right"][int((a + 22.5) // 45) % 8]


def _size_props(el, t_ms, fm, kind, i_on, i_end, W, H):
    if "_size" not in el:
        return
    ws, hs, edges, (bx0, by0, bx1, by1), fb = el["_size"]
    vis = np.where((ws > 0) & (hs > 0))[0]
    if len(vis) < 4:
        return
    first = vis[0] if kind == "entrance" else vis[-1]
    w0, h0 = float(ws[first]), float(hs[first])
    tracked_move = "position" in el["properties"]
    if w0 < 0.8 and h0 < 0.8 and abs(w0 - h0) < 0.25:
        if "scale" not in el["properties"]:
            s = np.sqrt(np.clip(ws * hs, 0, None))
            f = easing.fit(t_ms, s, fm)
            if f and "bezier" in f:
                el["properties"]["scale"] = _slim(f, "footprint size")
    elif (w0 < 0.7) != (h0 < 0.7) and not tracked_move:
        axis = "x" if w0 < 0.7 else "y"
        grow = ws if axis == "x" else hs
        lo, hi = ("left", "right") if axis == "x" else ("top", "bottom")
        full_lo, full_hi = (fb[0], fb[2]) if axis == "x" else (fb[1], fb[3])
        lo_fixed = abs(np.nanmedian(edges[lo][vis]) - full_lo) < abs(np.nanmedian(edges[hi][vis]) - full_hi)
        f = easing.fit(t_ms, np.clip(grow, 0, 1.5), fm)
        if f and "bezier" in f:
            o = _slim(f, "footprint size")
            o["axis"] = axis
            o["from"] = ({"x": "left", "y": "top"} if lo_fixed else {"x": "right", "y": "bottom"})[axis] if kind == "entrance" else None
            el["properties"]["reveal"] = o


def _style(el):
    """Plain-word name of the move, from which properties change."""
    p = el["properties"]; kind = el.get("kind", "")
    parts = []
    if "reveal" in p:
        parts.append(f"reveal from {p['reveal'].get('from') or p['reveal']['axis']} (mask wipe or trim path)")
    if "scale" in p:
        parts.append("scale " + ("pop" if p["scale"].get("overshoot_pct", 0) > 2 else "in" if kind == "entrance" else "out" if kind == "exit" else "change"))
    if "position" in p:
        parts.append(f"slide {p['position'].get('direction', '')}".strip())
    if "rotation" in p:
        parts.append("rotate")
    if "opacity" in p:
        parts.append("fade")
    if not parts:
        parts.append("appears at once" if kind == "entrance" and el.get("opacity_rise_frames", 0) <= 1 and el["dur_ms"] <= 2 * 40 else "change in place")
    return f"{kind}: " + " + ".join(parts)


def _stagger(elements, fps):
    """Elements that do the same move one after another: the gap between their starts and the order they go in."""
    groups, used = [], set()
    els = sorted(elements, key=lambda e: e["frames"][0])
    for i, e in enumerate(els):
        if e["id"] in used or e.get("kind") == "full-frame change":
            continue
        grp = [e]
        for o in els[i + 1:]:
            if o["id"] in used or o.get("kind") != e.get("kind"):
                continue
            if o["frames"][0] - grp[-1]["frames"][0] > fps * 0.6:
                continue
            if not (0.6 <= (o["dur_ms"] + 1) / (e["dur_ms"] + 1) <= 1.67):
                continue
            sa, sb = e.get("size_px_at_1080"), o.get("size_px_at_1080")
            if sa and sb and not (0.5 <= (sb[0] * sb[1] + 1) / (sa[0] * sa[1] + 1) <= 2.0):
                continue
            grp.append(o)
        if len(grp) >= 3:
            on = np.array([g["frames"][0] for g in grp], float)
            gaps = np.diff(on) / fps * 1000
            cx = np.array([g["bbox_pct"][0] + g["bbox_pct"][2] / 2 for g in grp]); cy = np.array([g["bbox_pct"][1] + g["bbox_pct"][3] / 2 for g in grp])
            def corr(v):
                return 0.0 if np.std(v) < 1e-6 or np.std(on) < 1e-6 else float(np.corrcoef(v, on)[0, 1])
            cands = {"left to right": corr(cx), "right to left": -corr(cx), "top to bottom": corr(cy), "bottom to top": -corr(cy),
                     "centre out": corr(np.hypot(cx - cx.mean(), cy - cy.mean()))}
            order = max(cands.items(), key=lambda kv: kv[1])
            groups.append({"members": [g["id"] for g in grp], "count": len(grp), "style": e.get("style"),
                           "stagger_ms": r(float(np.median(gaps)), 0), "stagger_frames": r(float(np.median(np.diff(on))), 1),
                           "gaps_ms": [r(x, 0) for x in gaps], "even": bool(np.ptp(gaps) <= 1000 / fps * 1.01),
                           "order": order[0] if order[1] > 0.7 else "mixed", "t": r(on[0] / fps)})
            used.update(g["id"] for g in grp)
    return groups


def sequences(elements, fps):
    """Neighbours that appear one right after the other along a line: a text line or a row being revealed piece by piece."""
    ent = sorted([e for e in elements if e.get("kind") == "entrance"], key=lambda e: e["frames"][0])
    used, out = set(), []
    for e in ent:
        if e["id"] in used:
            continue
        chain = [e]
        while True:
            last = chain[-1]
            nxt = None
            for o in ent:
                if o["id"] in used or o in chain or not (last["frames"][1] - 2 <= o["frames"][0] <= last["frames"][1] + 2):
                    continue
                lb, ob = last["bbox_pct"], o["bbox_pct"]
                same_row = abs((lb[1] + lb[3] / 2) - (ob[1] + ob[3] / 2)) < 0.4 * max(lb[3], ob[3])
                same_col = abs((lb[0] + lb[2] / 2) - (ob[0] + ob[2] / 2)) < 0.4 * max(lb[2], ob[2])
                gap_x = max(lb[0], ob[0]) - min(lb[0] + lb[2], ob[0] + ob[2]); gap_y = max(lb[1], ob[1]) - min(lb[1] + lb[3], ob[1] + ob[3])
                if (same_row and gap_x < 4) or (same_col and gap_y < 4):
                    nxt = o
                    break
            if nxt is None:
                break
            chain.append(nxt)
        if len(chain) >= 2:
            used.update(c["id"] for c in chain)
            x0 = chain[0]["bbox_pct"][0] + chain[0]["bbox_pct"][2] / 2; x1 = chain[-1]["bbox_pct"][0] + chain[-1]["bbox_pct"][2] / 2
            y0 = chain[0]["bbox_pct"][1] + chain[0]["bbox_pct"][3] / 2; y1 = chain[-1]["bbox_pct"][1] + chain[-1]["bbox_pct"][3] / 2
            horiz = abs(x1 - x0) >= abs(y1 - y0)
            out.append({"members": [c["id"] for c in chain], "count": len(chain), "frames": [chain[0]["frames"][0], chain[-1]["frames"][1]],
                        "t": r(chain[0]["frames"][0] / fps), "dur_ms": r((chain[-1]["frames"][1] - chain[0]["frames"][0]) / fps * 1000, 0),
                        "direction": ("left to right" if x1 > x0 else "right to left") if horiz else ("top to bottom" if y1 > y0 else "bottom to top"),
                        "what": "progressive reveal (pieces appear one after another along a line)"})
    return out

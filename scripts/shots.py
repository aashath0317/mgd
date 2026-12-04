"""Pass 1: one decode at low resolution. Per-frame activity, camera motion, brightness and colour, then cuts,
transitions, visual events, holds, camera moves and pacing derived from them.

The activity curve (how much changes between consecutive frames) is reanimate's compare.ts idea, kept per frame and
per grid cell so later passes know when and where things move."""
import math
import numpy as np, cv2
from mva_common import frames, sized, runs, smooth, r, log
import easing

GRID = (9, 16)


def _ncc(a, b):
    a = a.astype(np.float32); b = b.astype(np.float32)
    a -= a.mean(); b -= b.mean()
    d = math.sqrt(float((a * a).sum()) * float((b * b).sum()))
    return 1.0 if d < 1e-3 else float((a * b).sum() / d)


def _hist(bgr):
    h = cv2.calcHist([bgr], [0, 1, 2], None, [8, 8, 8], [0, 256] * 3)
    return cv2.normalize(h, None, 1.0, 0, cv2.NORM_L1).flatten()


def measure(path, info, store=None):
    """Decode once at ~270 px high and return per-frame arrays. store: file that receives every grey frame
    (raw uint8, h x w each) so later passes can follow small regions through time without decoding again."""
    fh = open(store, "wb") if store else None
    W, H = sized(info["width"], info["height"], 270)
    tw, th = W // 2, H // 2
    cx, cy = W / 2, H / 2
    bw = max(2, int(0.04 * W))
    out = {k: [] for k in ("act", "resid", "hist", "lum", "sat", "sharp", "dx", "dy", "scale", "rot", "inl", "trk", "ncc", "nccc", "spread", "flat", "rho", "content")}
    grid, thumbs, cthumbs, border = [], [], [], []
    prev = prev_hist = None
    for i, f in enumerate(frames(path, W, H)):
        g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
        if fh:
            fh.write(g.tobytes())
        hsv = cv2.cvtColor(cv2.resize(f, (64, 36), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2HSV)
        hist = _hist(f)
        thumbs.append(cv2.resize(g, (tw, th), interpolation=cv2.INTER_AREA))
        cthumbs.append(cv2.resize(f, (64, 36), interpolation=cv2.INTER_AREA))
        ring = np.concatenate([f[:bw].reshape(-1, 3), f[-bw:].reshape(-1, 3), f[:, :bw].reshape(-1, 3), f[:, -bw:].reshape(-1, 3)])
        border.append(np.median(ring, axis=0))
        out["lum"].append(float(g.mean()) / 255); out["sat"].append(float(hsv[..., 1].mean()) / 255)
        out["sharp"].append(float(cv2.Laplacian(g, cv2.CV_32F).var()))
        out["flat"].append(float(g.std()))
        ringg = np.concatenate([g[:bw].ravel(), g[-bw:].ravel(), g[:, :bw].ravel(), g[:, -bw:].ravel()])
        out["content"].append(float((np.abs(g.astype(np.int16) - float(np.median(ringg))) > 12).mean()))
        if prev is None:
            for k in ("act", "resid", "hist", "dx", "dy", "rot", "inl", "trk", "spread", "rho"):
                out[k].append(0.0)
            out["scale"].append(1.0); out["ncc"].append(1.0); out["nccc"].append(1.0)
            grid.append(np.zeros(GRID, np.float32))
        else:
            d = cv2.absdiff(g, prev)
            out["act"].append(float(d.mean()) / 255)
            grid.append(cv2.resize(d.astype(np.float32) / 255, (GRID[1], GRID[0]), interpolation=cv2.INTER_AREA))
            out["hist"].append(float(cv2.compareHist(prev_hist, hist, cv2.HISTCMP_BHATTACHARYYA)))
            out["ncc"].append(_ncc(thumbs[-2], thumbs[-1]))
            M, inl, trk, spread = _global(prev, g)
            out["spread"].append(spread)
            if M is None:
                out["dx"].append(0.0); out["dy"].append(0.0); out["scale"].append(1.0); out["rot"].append(0.0)
                out["resid"].append(out["act"][-1]); out["nccc"].append(out["ncc"][-1])
                out["rho"].append(_replaced(prev, g, prev, bw))
            else:
                s = math.hypot(M[0, 0], M[1, 0])
                out["scale"].append(s); out["rot"].append(math.degrees(math.atan2(M[1, 0], M[0, 0])))
                out["dx"].append((M[0, 0] * cx + M[0, 1] * cy + M[0, 2] - cx) / W)     # shift of the frame centre, in frame widths
                out["dy"].append((M[1, 0] * cx + M[1, 1] * cy + M[1, 2] - cy) / H)
                w = cv2.warpAffine(prev, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
                out["resid"].append(float(cv2.absdiff(g, w).mean()) / 255)
                out["nccc"].append(max(out["ncc"][-1], _ncc(cv2.resize(w, (tw, th), interpolation=cv2.INTER_AREA), thumbs[-1])))
                out["rho"].append(min(_replaced(prev, g, w, bw), _replaced(prev, g, prev, bw)))
            out["inl"].append(inl); out["trk"].append(trk)
        prev, prev_hist = g, hist
    if fh:
        fh.close()
    a = {k: np.array(v, np.float32) for k, v in out.items()}
    a["gray_size"] = np.array([H, W])
    a["grid"] = np.array(grid, np.float32); a["thumbs"] = np.array(thumbs, np.uint8)
    a["cthumbs"] = np.array(cthumbs, np.uint8); a["border"] = np.array(border, np.float32)
    return a


def _replaced(prev, g, comp, bw):
    """Share of the picture content that is different in this frame (0 = same picture moved or untouched, 1 = all replaced).
    Content = what differs from the frame's own background; comp = the previous frame moved by the camera estimate."""
    def bg(x):
        return float(np.median(np.concatenate([x[:bw].ravel(), x[-bw:].ravel(), x[:, :bw].ravel(), x[:, -bw:].ravel()])))
    bp, bc = bg(prev), bg(g)
    union = (np.abs(prev.astype(np.int16) - bp) > 12) | (np.abs(g.astype(np.int16) - bc) > 12)
    if union.mean() < 0.003:
        return 1.0 if abs(bp - bc) > 25 else 0.0
    changed = cv2.absdiff(g, comp) > 18
    return float((changed & union).sum() / union.sum())


def _global(prev, g):
    """Dominant similarity transform prev -> g from tracked corners.
    Returns (2x3 matrix or None, inlier share, tracked share, spread = share of a 4x4 grid the inliers cover)."""
    pts = cv2.goodFeaturesToTrack(prev, 300, 0.01, 8)
    if pts is None or len(pts) < 12:
        return None, 0.0, 0.0, 0.0
    nxt, st, _ = cv2.calcOpticalFlowPyrLK(prev, g, pts, None, winSize=(21, 21), maxLevel=3)
    back, sb, _ = cv2.calcOpticalFlowPyrLK(g, prev, nxt, None, winSize=(21, 21), maxLevel=3)
    ok = (st.ravel() == 1) & (sb.ravel() == 1) & (np.linalg.norm((pts - back).reshape(-1, 2), axis=1) < 1.0)
    trk = float(ok.mean())
    if ok.sum() < 10:
        return None, 0.0, trk, 0.0
    M, inl = cv2.estimateAffinePartial2D(pts[ok], nxt[ok], method=cv2.RANSAC, ransacReprojThreshold=1.5)
    if M is None:
        return None, 0.0, trk, 0.0
    q = pts[ok].reshape(-1, 2)[inl.ravel() == 1]
    h, w = g.shape
    cells = set(zip((q[:, 0] * 4 // w).astype(int).tolist(), (q[:, 1] * 4 // h).astype(int).tolist()))
    return M, float(inl.mean()), trk, len(cells) / 16.0


def _sim(a, i, j):
    """How alike two frames are (1 = same picture): structure and colour."""
    ncc = _ncc(a["thumbs"][i], a["thumbs"][j])
    hd = float(cv2.compareHist(_hist(a["cthumbs"][i]), _hist(a["cthumbs"][j]), cv2.HISTCMP_BHATTACHARYYA))
    return ncc, hd


def _lab(bgr):
    return cv2.cvtColor(np.uint8([[np.clip(bgr, 0, 255)]]), cv2.COLOR_BGR2LAB)[0, 0].astype(float) * [100 / 255, 1, 1] - [0, 128, 128]



"""Which easing is this? Fit a measured value-over-time series to a cubic-bezier, named easings and a spring tail,
classify it, and convert it to After Effects keyframe ease (speed + influence).

Ported from reanimate's easing.ts (named-easing RMSE fit with a free duration), extended with a free bezier fit,
whole-frame snapping, spring/overshoot fitting, hold detection and the After Effects conversion.

  python easing.py --series "[[0,0],[40,12],[80,40]]"          # [t_ms, value] pairs
"""
import json, math, sys
import numpy as np
from scipy.optimize import least_squares

NAMED = {
    "linear": (0.0, 0.0, 1.0, 1.0),
    "ease": (0.25, 0.1, 0.25, 1.0), "ease-in": (0.42, 0, 1, 1), "ease-out": (0, 0, 0.58, 1), "ease-in-out": (0.42, 0, 0.58, 1),
    "AE easy ease (33/33)": (0.333, 0, 0.667, 1), "AE easy ease out 75": (0.333, 0, 0.25, 1), "AE 80/80": (0.8, 0, 0.2, 1),
    "AE 0/85 (strong out)": (0.167, 0.167, 0.15, 1), "AE 60/90": (0.6, 0, 0.1, 1),
    "easeOutQuad": (0.5, 1, 0.89, 1), "easeOutCubic": (0.33, 1, 0.68, 1), "easeOutQuart": (0.25, 1, 0.5, 1),
    "easeOutQuint": (0.22, 1, 0.36, 1), "easeOutExpo": (0.16, 1, 0.3, 1), "easeOutCirc": (0.075, 0.82, 0.165, 1),
    "easeInQuad": (0.11, 0, 0.5, 0), "easeInCubic": (0.32, 0, 0.67, 0), "easeInQuart": (0.5, 0, 0.75, 0), "easeInExpo": (0.7, 0, 0.84, 0),
    "easeInOutQuad": (0.45, 0, 0.55, 1), "easeInOutCubic": (0.65, 0, 0.35, 1), "easeInOutQuart": (0.76, 0, 0.24, 1),
    "easeInOutQuint": (0.83, 0, 0.17, 1), "easeInOutExpo": (0.87, 0, 0.13, 1),
    "easeOutBack": (0.34, 1.56, 0.64, 1), "easeInBack": (0.36, 0, 0.66, -0.56), "easeInOutBack": (0.68, -0.6, 0.32, 1.6),
    "material standard": (0.4, 0, 0.2, 1), "material emphasized": (0.2, 0, 0, 1), "material decelerate": (0, 0, 0.2, 1),
}
_U = np.linspace(0, 1, 513)


_A = 3 * (1 - _U) ** 2 * _U
_B = 3 * (1 - _U) * _U ** 2
_C = _U ** 3
_TAB = {}


def bezier(p, t):
    """y of cubic-bezier(x1,y1,x2,y2) at normalised time t (array)."""
    x1, y1, x2, y2 = p
    return np.interp(np.clip(t, 0, 1), _A * x1 + _B * x2 + _C, _A * y1 + _B * y2 + _C)


def _named(name, t):
    if name not in _TAB:
        x1, y1, x2, y2 = NAMED[name]
        _TAB[name] = (_A * x1 + _B * x2 + _C, _A * y1 + _B * y2 + _C)
    return np.interp(np.clip(t, 0, 1), *_TAB[name])


def curve_diff(p, q):
    """Largest vertical gap between two normalised beziers. Parameters can differ a lot while the motion agrees,
    so compare fits in the time domain (value_at) when start and duration are also fitted."""
    t = np.linspace(0, 1, 201)
    return float(np.max(np.abs(bezier(p, t) - bezier(q, t))))


def classify(p, overshoot=0.0, undershoot=0.0):
    """Name the curve from how long the first and last 10 % of the travel take (linear = 10 % of the time each)."""
    t = np.linspace(0, 1, 401)
    y = bezier(p, t)
    if np.max(np.abs(y - t)) < 0.04:
        return "linear"
    if overshoot > 0.025 or y.max() > 1.05:
        return "back/overshoot"
    if undershoot > 0.03 or y.min() < -0.05:
        return "anticipation"
    slow_in = float(t[np.argmax(y >= 0.1)]) / 0.1            # > 1: slower start than linear
    slow_out = float(1 - t[np.argmax(y >= 0.9)]) / 0.1       # > 1: slower end than linear
    half = float(y[200])
    if slow_in <= 1.25 and slow_out > 1.25:
        return "expo-out" if half > 0.9 else "strong ease-out" if half > 0.8 else "ease-out"
    if slow_in > 1.25 and slow_out <= 1.25:
        return "expo-in" if half < 0.1 else "strong ease-in" if half < 0.2 else "ease-in"
    if slow_in > 1.25 and slow_out > 1.25:
        return "ease-in-out" if 0.38 <= half <= 0.62 else ("ease-in-out (fast start)" if half > 0.62 else "ease-in-out (slow start)")
    return "near-linear"


def family(cls):
    """Coarse family used for pass/fail: out / in / in-out / linear / overshoot."""
    c = cls or ""
    if "spring" in c or "overshoot" in c:
        return "overshoot"
    if "linear" in c:
        return "linear"
    if "there-and-back" in c:
        return "there-and-back"
    if "in-out" in c:
        return "in-out"
    if "out" in c:
        return "out"
    if "in" in c or "anticipation" in c:
        return "in"
    return c


def ae_ease(p, delta=1.0, dur_s=1.0):
    """cubic-bezier -> After Effects KeyframeEase values for a two-key move of `delta` units over `dur_s` seconds.
    out = ease leaving the first key, in = ease arriving at the second key. Speeds are in units per second;
    *_x are the same speeds as multiples of the average speed (delta / dur_s), which is what carries between moves."""
    x1, y1, x2, y2 = [float(v) for v in p]
    avg = delta / dur_s if dur_s else 0.0
    oi = min(100.0, max(0.1, x1 * 100)); ii = min(100.0, max(0.1, (1 - x2) * 100))
    ox = y1 / max(x1, 1e-3); ix = (1 - y2) / max(1 - x2, 1e-3)
    return {"out_influence": round(oi, 1), "out_speed": round(ox * avg, 3), "out_speed_x": round(ox, 3),
            "in_influence": round(ii, 1), "in_speed": round(ix * avg, 3), "in_speed_x": round(ix, 3)}


def ae_to_bezier(out_influence, out_speed_x, in_influence, in_speed_x):
    x1 = out_influence / 100; x2 = 1 - in_influence / 100
    return (x1, out_speed_x * x1, x2, 1 - in_speed_x * (1 - x2))


def _holds(p):
    """Share of repeated samples inside the move and the usual hold length: animation on 2s or 3s shows up here."""
    d = np.abs(np.diff(p))
    moving = np.where(d > 0.004)[0]
    if len(moving) < 3:
        return 0.0, 1
    seg = d[moving[0]: moving[-1] + 1]
    still = seg <= 0.004
    lengths, run = [], 1
    for s in still:
        if s:
            run += 1
        else:
            lengths.append(run); run = 1
    lengths.append(run)
    step = int(np.bincount(lengths).argmax()) if lengths else 1
    return float(still.mean()), step


def _ls(fun, x0, lo, hi):
    x0 = np.minimum(np.maximum(np.asarray(x0, float), np.asarray(lo, float) + 1e-6), np.asarray(hi, float) - 1e-6)
    try:
        return least_squares(fun, x0, bounds=(lo, hi), max_nfev=60)
    except Exception:
        return None


def _rm(res):
    return float(np.sqrt(np.mean(res.fun ** 2)))


def fit(t_ms, v, frame_ms=40.0, eps=0.012):
    """Fit one move. t_ms, v: samples that start before the move and end after it has settled.
    Returns None when nothing moves.

    The first and last few percent of an eased move sit under the noise, so start, duration and curve can trade off:
    several (start, duration, bezier) triples describe the same motion. The fit therefore prefers the simplest
    description that still matches: speed 0 at both keys (influence only) > named > free bezier, and whole frames
    over fractions."""
    t = np.asarray(t_ms, float); v = np.asarray(v, float)
    if len(t) < 4:
        return None
    k = max(1, min(3, len(v) // 8))
    v0 = float(np.median(v[:k])); v1 = float(np.median(v[-k:]))
    delta = v1 - v0
    span = float(np.ptp(v))
    if span < 1e-9:
        return None
    if abs(delta) < 0.25 * span:           # there-and-back (pulse, wiggle): no single from -> to
        return {"class": "there-and-back", "from": round(v0, 4), "to": round(v1, 4),
                "peak": round(float(v[np.argmax(np.abs(v - v0))]), 4), "samples": int(len(t)), "confidence": "low"}
    p = (v - v0) / delta
    moved = np.where(np.abs(p) > eps)[0]
    unsettled = np.where(np.abs(p - 1) > eps)[0]
    if not len(moved) or not len(unsettled):
        return None
    i0 = max(0, moved[0] - 1); i1 = min(len(t) - 1, unsettled[-1] + 1)
    t_on, t_end = float(t[i0]), float(t[i1])
    vis = max(frame_ms, t_end - t_on)
    over = float(max(0.0, p.max() - 1)); under = float(max(0.0, -p.min()))
    hit = np.where(p[i0:] >= 1 - eps)[0]     # first arrival; what follows is overshoot / spring tail
    i_hit = i0 + int(hit[0]) if len(hit) else i1
    spring = _fit_spring(t[i_hit:] - t[i_hit], p[i_hit:], frame_ms) if over > 0.02 else None
    hold_share, hold_step = _holds(p[i0: i1 + 1])
    n_in = i1 - i0 + 1
    pad = int(max(3, round(0.4 * vis / frame_ms)))
    lo_i = max(0, i0 - pad); hi_i = min(len(t), i1 + pad + 1)
    tt, yy = t[lo_i:hi_i], p[lo_i:hi_i]
    # 1. named easings on a coarse (start, duration) grid: slow starts and long tails hide under the floor
    back = min(0.4 * vis, 12 * frame_ms)
    shifts = np.arange(-back, 1.01 * frame_ms, frame_ms / 2 if vis < 12 * frame_ms else frame_ms)
    named = []
    for name, q in NAMED.items():
        b = (9.0, vis, t_on)
        for kk in (0.8, 0.9, 1.0, 1.1, 1.2, 1.35, 1.5, 1.7, 1.9, 2.2):
            for sh in shifts:
                d = vis * kk; s = t_on + sh
                if s + d < t_end - frame_ms:
                    continue
                e = float(np.sqrt(np.mean((_named(name, (tt - s) / d) - yy) ** 2)))
                if e < b[0]:
                    b = (e, d, s)
        named.append((b[0], name, b[1], b[2]))
    named.sort()
    t_lo, t_hi = t_on - back - frame_ms, t_on + frame_ms
    T_lo, T_hi = vis * 0.7, vis * 2.6
    y_lo = [0, -0.02 - 4 * under if under > 0.03 else -0.02, 0, -0.5]
    y_hi = [1, 2.5, 1, 1.02 + 6 * over if over > 0.025 else 1.02]
    cands = [(named[0][0], "named", NAMED[named[0][1]], named[0][3], named[0][2])]   # (rmse, model, bezier, start, duration)
    if n_in >= 5:
        # 2. influence only: speed 0 at both keys, the usual After Effects easy-ease family
        best = None
        for _, nm, d, s in named[:3]:
            for x1, x2 in ((NAMED[nm][0], NAMED[nm][2]), (0.33, 0.67), (0.7, 0.2), (0.15, 0.15)):
                res = _ls(lambda q: bezier((q[0], 0.0, q[1], 1.0), (tt - q[2]) / q[3]) - yy,
                          [x1, x2, s, d], [0, 0, t_lo, T_lo], [1, 1, t_hi, T_hi])
                if res is not None and (best is None or res.cost < best.cost):
                    best = res
        if best is not None:
            cands.append((_rm(best), "influence-only", (best.x[0], 0.0, best.x[1], 1.0), best.x[2], best.x[3]))
    if n_in >= 7:
        # 3. free bezier
        best = None
        seeds = [(NAMED[nm], s, d) for _, nm, d, s in named[:4]]
        if len(cands) > 1:
            seeds.append((cands[-1][2], cands[-1][3], cands[-1][4]))
        for q0, s, d in seeds:
            res = _ls(lambda q: bezier(q[:4], (tt - q[4]) / q[5]) - yy, list(q0) + [s, d], y_lo + [t_lo, T_lo], y_hi + [t_hi, T_hi])
            if res is not None and (best is None or res.cost < best.cost):
                best = res
        if best is not None:
            cands.append((_rm(best), "free", tuple(best.x[:4]), best.x[4], best.x[5]))
    floor = min(c[0] for c in cands) * 1.25 + 0.001
    pick = next((c for name in ("influence-only", "named", "free") for c in cands if c[1] == name and c[0] <= floor), min(cands))
    rmse, model, bz, t0, T = pick[0], pick[1], tuple(float(x) for x in pick[2]), float(pick[3]), float(pick[4])
    free = next((c for c in cands if c[1] == "free"), None)
    # whole frames: real keyframes sit on frames
    Tf = max(1, int(round(T / frame_ms))); t0f = round(t0 / frame_ms) * frame_ms
    snapped = False
    if n_in >= 5:
        if model == "influence-only":
            rs = _ls(lambda q: bezier((q[0], 0.0, q[1], 1.0), (tt - t0f) / (Tf * frame_ms)) - yy, [bz[0], bz[2]], [0, 0], [1, 1])
            sb = None if rs is None else (rs.x[0], 0.0, rs.x[1], 1.0)
        else:
            rs = _ls(lambda q: bezier(q, (tt - t0f) / (Tf * frame_ms)) - yy, list(bz), y_lo, y_hi)
            sb = None if rs is None else tuple(rs.x)
        if rs is not None and _rm(rs) <= rmse * 1.25 + 0.001:
            snapped = True
            bz, rmse, t0, T = tuple(float(x) for x in sb), _rm(rs), t0f, Tf * frame_ms
    cls = classify(bz, over, under)
    if hold_share > 0.4 and hold_step >= 2:
        cls += f" (held, on {hold_step}s)"
    if spring and spring.get("cycles", 0) >= 1:
        cls = "spring/bounce"
    conf = "high" if rmse < 0.025 and n_in >= 7 else "medium" if rmse < 0.06 and n_in >= 4 else "low"
    out = {
        "class": cls, "from": round(v0, 4), "to": round(v1, 4), "delta": round(delta, 4),
        "start_ms": round(t0, 1), "duration_ms": round(T, 1), "frames": Tf, "on_frames": snapped,
        "first_visible_ms": round(t_on, 1), "visible_ms": round(vis, 1),
        "bezier": [round(x, 3) for x in bz], "model": model,
        "rmse": round(rmse, 4), "samples": int(n_in), "confidence": conf,
        "overshoot_pct": round(over * 100, 1), "anticipation_pct": round(under * 100, 1),
        "settle_ms": round(float(t[i1] - t[i_hit]), 1) if over > 0.02 else 0.0,
        "named": [{"name": n, "rmse": round(e, 4), "duration_ms": round(d, 1), "start_ms": round(s, 1)} for e, n, d, s in named[:3]],
        "hold_share": round(hold_share, 2),
        "ae": ae_ease(bz, delta, T / 1000.0),
    }
    if free:
        out["free_fit"] = {"bezier": [round(float(x), 3) for x in free[2]], "start_ms": round(float(free[3]), 1),
                           "duration_ms": round(float(free[4]), 1), "rmse": round(free[0], 4)}
    if spring:
        out["spring"] = spring
    return out


def fit_tail(t_ms, v, t0_ms, t1_ms, frame_ms=40.0):
    """Fit a move whose start is hidden (the element was off-screen, transparent or blurred for the first frames).
    t_ms, v: the samples that could be measured, ending after the move has settled. t0_ms: when the change starts
    (from the change-energy curve). t1_ms: when it visibly ends; the real duration may be up to ~2x longer because
    a slow tail hides under the noise. The start value is solved for, so it is an extrapolation."""
    t = np.asarray(t_ms, float); v = np.asarray(v, float)
    if len(t) < 5 or t1_ms - t0_ms < frame_ms:
        return None
    k = max(1, min(3, len(v) // 6))
    v1 = float(np.median(v[-k:]))
    Tv = t1_ms - t0_ms
    resid = v1 - v                               # = delta * (1 - B(tn))
    if np.max(np.abs(resid)) < 1e-9:
        return None

    def solve(q, T):
        left = 1 - bezier(q, (t - t0_ms) / T)
        d = float((left * resid).sum() / max((left * left).sum(), 1e-12))
        return d, d * left - resid

    best = None
    for name in ("easeOutCubic", "easeOutExpo", "AE easy ease (33/33)", "linear", "AE 80/80", "easeOutBack", "easeInOutCubic"):
        for kk in (1.0, 1.4):
            res = _ls(lambda q: solve(q[:4], q[4])[1], list(NAMED[name]) + [Tv * kk], [0, -1.0, 0, -0.5, Tv * 0.9], [1, 2.5, 1, 2.5, Tv * 2.2])
            if res is not None and (best is None or res.cost < best.cost):
                best = res
    if best is None:
        return None
    bz = tuple(float(x) for x in best.x[:4]); T = float(best.x[4])
    Tf = max(1, int(round(T / frame_ms)))
    rs = _ls(lambda q: solve(q, Tf * frame_ms)[1], list(bz), [0, -1.0, 0, -0.5], [1, 2.5, 1, 2.5])
    if rs is not None and rs.cost <= best.cost * 1.6 + 1e-9:
        bz, T = tuple(float(x) for x in rs.x), Tf * frame_ms
    delta, rr = solve(bz, T)
    seen = float(np.max(np.abs(resid)))
    if abs(delta) < 1e-9:
        return None
    rmse = float(np.sqrt(np.mean(rr ** 2))) / abs(delta)
    hidden = 1 - min(1.0, seen / abs(delta))
    over = float(max(0.0, np.max((v - v1) * np.sign(delta)) / abs(delta)))
    return {"class": classify(bz, over), "from": round(v1 - delta, 4), "to": round(v1, 4), "delta": round(delta, 4),
            "start_ms": round(float(t0_ms), 1), "duration_ms": round(float(T), 1), "frames": Tf, "on_frames": True,
            "visible_ms": round(float(Tv), 1),
            "bezier": [round(x, 3) for x in bz], "model": "tail (start hidden)", "rmse": round(rmse, 4), "samples": int(len(t)),
            "hidden_share": round(hidden, 2), "confidence": "medium" if rmse < 0.03 and hidden < 0.5 and len(t) >= 6 else "low",
            "overshoot_pct": round(over * 100, 1), "anticipation_pct": 0.0, "settle_ms": 0.0,
            "ae": ae_ease(bz, delta, T / 1000.0)}


def value_at(f, t_ms):
    """Value of a fitted move at absolute times: used to compare fits in the time domain."""
    t = np.asarray(t_ms, float)
    return f["from"] + f["delta"] * bezier(f["bezier"], (t - f["start_ms"]) / f["duration_ms"])


def _fit_spring(tau_ms, p, frame_ms):
    """Tail after the first arrival: p = 1 + A * exp(-decay * s) * sin(2 pi f s). Gives the numbers for an inertia expression."""
    s = np.asarray(tau_ms, float) / 1000.0
    e = np.asarray(p, float) - 1
    if len(s) < 5 or np.max(np.abs(e)) < 0.02:
        return None
    lim = max(0.008, 0.12 * float(np.max(e)))
    swings, cur = [], 0                      # signed runs whose peak clears the limit: + - + ...
    for x in e:
        sg = 1 if x > lim else -1 if x < -lim else 0
        if sg and sg != cur:
            swings.append(sg); cur = sg
    crossings = max(0, len(swings) - 1)
    best = None
    for f0 in (1.5, 2.5, 4.0, 6.0):
        for d0 in (3.0, 8.0):
            res = _ls(lambda q: q[0] * np.exp(-q[1] * s) * np.sin(2 * math.pi * q[2] * s) - e,
                      [np.max(np.abs(e)) * 1.5, d0, f0], [0, 0.1, 0.2], [3, 60, 15])
            if res is not None and (best is None or res.cost < best.cost):
                best = res
    if best is None:
        return None
    A, d, f = [float(x) for x in best.x]
    return {"cycles": crossings, "zero_crossings": crossings,
            "amp": round(A, 3), "freq_hz": round(f, 2), "decay": round(d, 2), "rmse": round(_rm(best), 4),
            "ae_expression": ("amp = %.3f; freq = %.2f; decay = %.2f; n = 0; if (numKeys > 0){ n = nearestKey(time).index; "
                              "if (key(n).time > time) n--; } if (n == 0){ value } else { t = time - key(n).time; "
                              "v = velocityAtTime(key(n).time - thisComp.frameDuration/10); "
                              "value + v * amp * Math.sin(freq * t * 2 * Math.PI) / Math.exp(decay * t) }") % (A, f, d)}


if __name__ == "__main__":
    a = sys.argv[1:]
    if "--series" not in a:
        print(__doc__); sys.exit(0)
    s = np.array(json.loads(a[a.index("--series") + 1]), float)
    fm = float(a[a.index("--frame-ms") + 1]) if "--frame-ms" in a else float(np.median(np.diff(s[:, 0])))
    print(json.dumps(fit(s[:, 0], s[:, 1], fm), indent=1))

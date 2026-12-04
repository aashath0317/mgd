"""Check a build against its spec.

1. Values: what After Effects plays (sampled every frame by ae/dump_values.jsx) against the spec's own curves.
   This is exact: it tests keys, eases and expressions, property by property.
2. Picture: the rendered video against the prototype video, frame for frame (difference, motion timing, side-by-side sheets).
   This catches what values cannot: layer order, masks, fonts, effects.
The idea (same capture both sides, fixed limits, fix the largest difference, at most 5 rounds) comes from reanimate.
"""
import json, math
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import numpy as np
from mva_common import frames, jdump, jload, log, sized
from spec import value_at

ACC = "area+accurate_rnd+full_chroma_int+full_chroma_inp"      # exact colour conversion when reading frames
LIMIT = {"value_pct": 0.5, "value_abs": 0.05, "colour_pct": 6.0, "timing_frames": 0.25, "lag_frames": 0, "diff_median_pct": 1.5, "diff_worst_pct": 5.0}


def _vec(v):
    return list(v) if isinstance(v, (list, tuple)) else [v]


def _half(series, a, b):
    """Frame (fractional) where the change from key a to key b is half done, read from a sampled series."""
    va, vb = _vec(series[a]), _vec(series[b])
    d = max(range(len(va)), key=lambda i: abs(vb[i] - va[i]))
    if abs(vb[d] - va[d]) < 1e-6:
        return None
    pr = [(_vec(series[f])[d] - va[d]) / (vb[d] - va[d]) for f in range(a, b + 1)]
    for i in range(1, len(pr)):
        if pr[i] >= 0.5 > pr[i - 1]:
            return a + i - 1 + (0.5 - pr[i - 1]) / (pr[i] - pr[i - 1])
    return None


def counter_text(c, v):
    """The same text the After Effects expression and the prototype show for a counter value (JavaScript toFixed)."""
    q = Decimal(float(v)).quantize(Decimal(1).scaleb(-int(c["decimals"])), rounding=ROUND_HALF_UP)
    whole, _, frac = f"{q:f}".partition(".")
    neg = whole.startswith("-"); whole = whole.lstrip("-")
    if c.get("thousands"):
        whole = c["thousands"].join([whole[max(0, i - 3):i] for i in range(len(whole), 0, -3)][::-1])
    return c["prefix"] + ("-" if neg else "") + whole + ("." + frac if frac else "") + c["suffix"]


def check_values(c, dump):
    """-> rows, one per animated property."""
    rows = []
    for m in dump.get("missing", []):
        rows.append({"shot": "", "layer": m, "prop": "", "ok": False, "note": "missing in the After Effects project"})
    for sh in c["shots"] + ([c["carry"]] if c.get("carry") else []):
        rec = dump["shots"].get(sh["id"])
        if rec is None:
            continue
        by = {l["id"]: l for l in sh["layers"]}

        def eff_opacity(l, f):
            o = value_at(l["p"]["opacity"], f); a = l["parent"]
            while a:
                o *= value_at(by[a]["p"]["opacity"], f) / 100; a = by[a]["parent"]
            return o
        for l in sh["layers"]:
            got = rec.get(l["id"]) or {}
            for nm, p in l["p"].items():
                if not p or (nm == "scale" and l["type"] == "slot"):
                    continue
                if "keys" not in p and nm not in got:
                    continue
                row = {"shot": sh["id"], "layer": l["id"], "prop": nm, "keys": len(p.get("keys", []))}
                if nm not in got:
                    rows.append(dict(row, ok=False, note="not sampled")); continue
                n = sh["frames"]
                exp = [eff_opacity(l, f) if (nm == "opacity" and l["type"] != "null") else value_at(p, f) for f in range(n)]
                E = np.array([_vec(v) for v in exp], float); G = np.array([_vec(v) for v in got[nm]], float)[:, :E.shape[1]]
                err = np.abs(E - G).max(1); wf = int(err.argmax())
                travel = float((E.max(0) - E.min(0)).max()) or 1.0
                pct = float(err.max() / travel * 100)
                tim = 0.0
                K = p.get("keys", [])
                for a, b in zip(K, K[1:]):
                    if a["e"] == "hold" or b["f"] >= n:
                        continue
                    he, hg = _half(exp, a["f"], b["f"]), _half([list(x) for x in G] if G.shape[1] > 1 else [float(x[0]) for x in G], a["f"], b["f"])
                    if he is not None and hg is not None:
                        tim = max(tim, abs(he - hg))
                colour = nm in ("fill", "stroke")
                lim = LIMIT["colour_pct"] if colour else LIMIT["value_pct"]
                ok = (pct <= lim or float(err.max()) <= LIMIT["value_abs"]) and (colour or tim <= LIMIT["timing_frames"])
                rows.append(dict(row, max_err=round(float(err.max()), 4), err_pct=round(pct, 3), worst_frame=wf, timing=round(tim, 3), ok=bool(ok),
                                 note="colour: After Effects eases colour its own way" if colour and pct > LIMIT["value_pct"] else ""))
            if "text" in got:
                bad = 0
                for f, t in enumerate(got["text"]):
                    if l.get("counter"):
                        v = got.get("value", [value_at(l["p"]["value"], f)] * (f + 1))[f]
                        want = counter_text(l["counter"], v)
                        frac = abs(v * 10 ** l["counter"]["decimals"] % 1 - 0.5)
                        bad += t != want and frac > 1e-3
                    else:
                        v = got["chars"][f]
                        bad += t != l["text"]["text"][:int(math.floor(v + 0.37))]
                rows.append({"shot": sh["id"], "layer": l["id"], "prop": "text shown", "keys": 0, "max_err": bad, "err_pct": 0, "timing": 0, "worst_frame": 0, "ok": bad == 0,
                             "note": f"{bad} frames show the wrong text" if bad else ""})
        for pn, p in (sh.get("main") or {}).items():
            got = (dump.get("main", {}).get(sh["id"]) or {}).get(pn)
            row = {"shot": "MAIN", "layer": sh["id"], "prop": pn, "keys": len(p["keys"])}
            if got is None:
                rows.append(dict(row, ok=False, note="not sampled")); continue
            E = np.array([_vec(value_at(p, f)) for f in range(c["frames"])], float); G = np.array([_vec(v) for v in got], float)[:, :E.shape[1]]
            err = np.abs(E - G).max(1); travel = float((E.max(0) - E.min(0)).max()) or 1.0
            pct = float(err.max() / travel * 100)
            rows.append(dict(row, max_err=round(float(err.max()), 4), err_pct=round(pct, 3), worst_frame=int(err.argmax()), timing=0.0, ok=pct <= LIMIT["value_pct"], note=""))
    return rows


def values_report(rows):
    bad = [r_ for r_ in rows if not r_["ok"]]
    num = [r_ for r_ in rows if "err_pct" in r_ and r_["prop"] not in ("fill", "stroke", "text shown")]
    L = [f"Values: {len(rows)} animated properties checked frame by frame, {len(rows) - len(bad)} within limits, {len(bad)} outside."]
    if num:
        L.append(f"Largest error (not colour): {max(r_['err_pct'] for r_ in num):.3f} % of the move's travel; largest timing error: {max(r_['timing'] for r_ in num):.3f} frames. "
                 f"Limits: {LIMIT['value_pct']} % and {LIMIT['timing_frames']} frames.")
    col = [r_ for r_ in rows if r_["prop"] in ("fill", "stroke") and "err_pct" in r_]
    if col:
        L.append(f"Colour changes: {len(col)}, largest error {max(r_['err_pct'] for r_ in col):.2f} % (limit {LIMIT['colour_pct']} %; After Effects eases colour by influence only).")
    if bad:
        L += ["", "| shot | layer | property | error | % of travel | timing (frames) | at frame | note |", "|---|---|---|---|---|---|---|---|"]
        for r_ in sorted(bad, key=lambda r_: -r_.get("err_pct", 999))[:40]:
            L.append(f"| {r_['shot']} | {r_['layer']} | {r_['prop']} | {r_.get('max_err', '')} | {r_.get('err_pct', '')} | {r_.get('timing', '')} | {r_.get('worst_frame', '')} | {r_.get('note', '')} |")
    return "\n".join(L)


# ---------------------------------------------------------------- picture
def _gray(path, w, h, n=None):
    out = []
    for i, f in enumerate(frames(path, w, h, "gray", ACC)):
        out.append(f.copy())
        if n and i + 1 >= n:
            break
    return np.array(out)


def _lag(a, b, span=4):
    """Frames by which b's motion trails a's (positive = b is late), from the two activity curves."""
    if len(a) < 8 or a.std() < 1e-6 or b.std() < 1e-6:
        return 0, 1.0
    best = (-2, 0)
    for k in range(-span, span + 1):
        x = a[max(0, -k):len(a) - max(0, k)]; y = b[max(0, k):len(b) - max(0, -k)]
        cc = float(np.corrcoef(x, y)[0, 1]) if len(x) > 4 else -2
        if cc > best[0] + 1e-9:
            best = (cc, k)
    c0 = float(np.corrcoef(a, b)[0, 1])
    return (best[1] if best[0] - c0 > 0.02 else 0), c0


def check_picture(c, render, proto, out_dir, w=480):
    """The render against the prototype. Returns {"shots": [...], "worst": {...}} and writes side-by-side sheets."""
    from PIL import Image, ImageDraw
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    tw, th = sized(c["W"], c["H"], round(w * c["H"] / c["W"]))
    A = _gray(render, tw, th); B = _gray(proto, tw, th)
    n = min(len(A), len(B), c["frames"])
    res = {"frames_render": int(len(A)), "frames_proto": int(len(B)), "frames_spec": c["frames"], "shots": []}
    A = A[:n].astype(np.int16); B = B[:n].astype(np.int16)
    diff = np.abs(A - B)
    mad = diff.reshape(n, -1).mean(1) / 255 * 100
    actA = np.r_[0, np.abs(np.diff(A, axis=0)).reshape(n - 1, -1).mean(1)]; actB = np.r_[0, np.abs(np.diff(B, axis=0)).reshape(n - 1, -1).mean(1)]
    res["diff_median_pct"] = round(float(np.median(mad)), 3); res["diff_worst_pct"] = round(float(mad.max()), 3); res["diff_worst_frame"] = int(mad.argmax())
    lag, cc = _lag(actB, actA)
    res["lag_frames"] = int(lag); res["motion_corr"] = round(cc, 4)

    picks = []
    for sh in c["shots"]:
        a, b = sh["start"], min(n, sh["start"] + sh["dur"])
        if b - a < 2:
            continue
        lg, cs = _lag(actB[a + 1:b], actA[a + 1:b])
        wf = int(a + mad[a:b].argmax())
        res["shots"].append({"shot": sh["id"], "frames": [a, b - 1], "diff_median_pct": round(float(np.median(mad[a:b])), 3), "diff_worst_pct": round(float(mad[a:b].max()), 3),
                             "worst_frame": wf, "lag_frames": int(lg), "motion_corr": round(cs, 4)})
        picks.append((sh["id"], sorted({a + (b - a) // 4, a + (b - a) // 2, a + (b - a) * 3 // 4, wf})))
    # where the largest difference sits, in full-size pixels
    wf = res["diff_worst_frame"]; d = diff[wf]
    ys, xs = np.where(d > max(24, d.max() * 0.5))
    if len(xs):
        k = c["W"] / tw
        res["worst_box"] = [int(xs.min() * k), int(ys.min() * k), int((xs.max() - xs.min() + 1) * k), int((ys.max() - ys.min() + 1) * k)]
    # sheets: render | prototype | difference
    want = sorted({f for _, fs in picks for f in fs})
    RA = dict(zip(want, frames_at(render, want, c))); RB = dict(zip(want, frames_at(proto, want, c)))
    cw = 560; ch = round(cw * c["H"] / c["W"])
    for sid, fs in picks:
        S = Image.new("RGB", (cw * 3 + 8, (ch + 22) * len(fs)), (16, 18, 22)); dr = ImageDraw.Draw(S)
        for i, f in enumerate(fs):
            a = Image.fromarray(RA[f][:, :, ::-1]).resize((cw, ch)); b = Image.fromarray(RB[f][:, :, ::-1]).resize((cw, ch))
            dd = np.abs(np.asarray(a, np.int16) - np.asarray(b, np.int16)).max(2)
            dimg = Image.fromarray(np.clip(dd * 4, 0, 255).astype(np.uint8)).convert("RGB")
            y = i * (ch + 22)
            S.paste(a, (0, y + 22)); S.paste(b, (cw + 4, y + 22)); S.paste(dimg, (cw * 2 + 8, y + 22))
            dr.text((4, y + 5), f"frame {f} ({f / c['fps']:.2f} s)   After Effects render", fill=(220, 220, 220)); dr.text((cw + 8, y + 5), "prototype", fill=(220, 220, 220))
            dr.text((cw * 2 + 12, y + 5), f"difference x4   mean {mad[f]:.2f} %", fill=(245, 185, 69))
        S.save(out_dir / f"compare_{sid}.jpg", quality=88)
    ok = (res["frames_render"] == c["frames"] and res["lag_frames"] == 0 and all(s["lag_frames"] == 0 for s in res["shots"])
          and res["diff_median_pct"] <= LIMIT["diff_median_pct"] and res["diff_worst_pct"] <= LIMIT["diff_worst_pct"])
    res["ok"] = bool(ok)
    return res


def frames_at(path, idx, c):
    """Full-size BGR frames at the given frame numbers (one pass)."""
    idx = sorted(set(idx)); out = {}
    if not idx:
        return []
    for i, f in enumerate(frames(path, c["W"], c["H"], "bgr24", ACC)):
        if i in idx:
            out[i] = f.copy()
        if i >= idx[-1]:
            break
    return [out[i] for i in idx if i in out]


def picture_report(res):
    L = [f"Picture: render {res['frames_render']} frames, prototype {res['frames_proto']}, spec {res['frames_spec']}. "
         f"Mean difference per frame: median {res['diff_median_pct']} %, worst {res['diff_worst_pct']} % at frame {res['diff_worst_frame']}"
         + (f" (in the area x {res['worst_box'][0]}, y {res['worst_box'][1]}, {res['worst_box'][2]} x {res['worst_box'][3]} px)" if res.get("worst_box") else "") + ". "
         f"Motion timing: {res['lag_frames']} frames apart overall (curves match {res['motion_corr']}).",
         "", "| shot | frames | median difference % | worst % | worst frame | timing apart (frames) | motion match |", "|---|---|---|---|---|---|---|"]
    for s in res["shots"]:
        L.append(f"| {s['shot']} | {s['frames'][0]}-{s['frames'][1]} | {s['diff_median_pct']} | {s['diff_worst_pct']} | {s['worst_frame']} | {s['lag_frames']} | {s['motion_corr']} |")
    L.append("")
    L.append(f"Limits: timing 0 frames, median difference {LIMIT['diff_median_pct']} %, worst frame {LIMIT['diff_worst_pct']} %. Result: {'within limits' if res['ok'] else 'OUTSIDE limits'}.")
    return "\n".join(L)

"""practice.py: what one short clip shows (a move, a stagger, a camera move, a scene change, a text reveal, a counter)
as one small record, and the comparison of two such records: a lesson's reference against the learner's render.

Both sides are measured by the same analyzer, so its habits cancel out. Everything is compared in milliseconds and
reported in frames of the learner's clip. `train.py` is the entry point; `train.py calibrate` shows how exact this is.
"""
import math
import numpy as np
import easing as EZ

FRAME_OK, FRAME_CLOSE = 1.01, 2.01          # length and offsets: within 1 frame is right, within 2 is close
CURVE_OK, CURVE_CLOSE = 6.0, 12.0           # largest gap between two curves, in % of the travel
DIRS = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0), "up-left": (-1, -1), "up-right": (1, -1),
        "down-left": (-1, 1), "down-right": (1, 1)}
KEY_HELP = "select the key, Animation > Keyframe Velocity (Ctrl+Shift+K)"


def r(v, n=1):
    return v if v is None or isinstance(v, str) else round(float(v), n)


def half_ms(bz, dur_ms, share=0.5):
    """Time after the start at which a move has covered `share` of its change (half way by default)."""
    t = np.linspace(0, 1, 401); y = EZ.bezier(bz, t)
    i = int(np.argmax(y >= share))
    return float(t[i] * dur_ms)


def slim(f):
    """The part of one fitted property that a learner can act on."""
    if not f or not f.get("bezier") or not f.get("duration_ms"):
        return None
    bz = [float(x) for x in f["bezier"]]
    ae = f.get("ae") or EZ.ae_ease(bz)
    o = {"class": f.get("class"), "bezier": [r(x, 3) for x in bz], "start_ms": r(f.get("start_ms")), "duration_ms": r(f["duration_ms"]),
         "half_ms": r(half_ms(bz, f["duration_ms"])), "from": r(f.get("from"), 4), "to": r(f.get("to"), 4),
         "overshoot_pct": r(f.get("overshoot_pct") or 0), "anticipation_pct": r(f.get("anticipation_pct") or 0),
         "confidence": f.get("confidence"), "model": f.get("model"),
         "ae": {k: r(ae.get(k), 2) for k in ("out_influence", "out_speed_x", "in_influence", "in_speed_x")}}
    for k in ("distance_pct_w", "direction", "path", "path_bend_pct"):
        if f.get(k) is not None:
            o[k] = f[k] if isinstance(f[k], str) else r(f[k], 2)
    return o


# ---------------------------------------------------------------- what a clip shows
def obs_move(d, m):
    fps = d["specs"]["fps"]
    props = {k: slim(v) for k, v in (m.get("properties") or {}).items()}
    props = {k: v for k, v in props.items() if v}
    b = m.get("rest_box_pct") or m.get("bbox_pct") or [40, 40, 20, 20]
    return {"kind": "move", "what": m["kind"], "style": m.get("style"), "id": m.get("id"), "fps": fps, "frames": [int(m["frames"][0]), int(m["frames"][1])],
            "main": m.get("main_property") if m.get("main_property") in props else (next(iter(props)) if props else None), "props": props,
            "fade_frames": int(m.get("opacity_rise_frames") or 0), "size_px": m.get("size_px_at_1080"), "box_pct": [r(x) for x in b],
            "area_pct": r(m.get("area_pct"), 2), "notes": list(m.get("notes") or [])}


def _order(ms):
    """In which direction a row of elements starts, from where they rest."""
    if len(ms) < 2:
        return "one element"
    c = [((m.get("rest_box_pct") or m["bbox_pct"])[0] + (m.get("rest_box_pct") or m["bbox_pct"])[2] / 2,
          (m.get("rest_box_pct") or m["bbox_pct"])[1] + (m.get("rest_box_pct") or m["bbox_pct"])[3] / 2) for m in ms]
    dx = [b[0] - a[0] for a, b in zip(c, c[1:])]; dy = [b[1] - a[1] for a, b in zip(c, c[1:])]
    horiz = sum(abs(v) for v in dx) >= sum(abs(v) for v in dy)
    s = dx if horiz else dy
    if all(v > 0.5 for v in s):
        return "left to right" if horiz else "top to bottom"
    if all(v < -0.5 for v in s):
        return "right to left" if horiz else "bottom to top"
    return "mixed"


def obs_stagger(d, ms):
    fps = d["specs"]["fps"]; fm = 1000.0 / fps
    ms = sorted(ms, key=lambda m: (m["frames"][0], (m.get("rest_box_pct") or m["bbox_pct"])[0]))
    starts = [m["frames"][0] * fm for m in ms]
    gaps = [b - a for a, b in zip(starts, starts[1:])]
    lead = max(ms, key=lambda m: m.get("area_pct") or 0)
    return {"kind": "stagger", "what": ms[0]["kind"], "style": ms[0].get("style"), "fps": fps, "count": len(ms), "frames": [int(ms[0]["frames"][0]), int(max(m["frames"][1] for m in ms))],
            "gaps_ms": [r(g) for g in gaps], "gap_ms": r(float(np.median(gaps))) if gaps else 0.0, "even": bool(gaps and max(gaps) - min(gaps) <= fm * 1.01),
            "order": _order(ms), "member": obs_move(d, lead), "ids": [m.get("id") for m in ms]}


def obs_camera(d, c):
    e = c.get("easing") or {}
    return {"kind": "camera", "what": c.get("what"), "fps": d["specs"]["fps"], "frames": [int(c["start"]), int(c["end"])], "zoom": r(c.get("zoom"), 3),
            "pan_x_pct": r(c.get("pan_x_pct")), "pan_y_pct": r(c.get("pan_y_pct")), "rot_deg": r(c.get("rot_deg")), "dur_ms": r(c.get("dur_ms")),
            "easing": slim(e) if e.get("bezier") else None, "on": e.get("on")}


def obs_transition(d, g):
    """g: one merged scene change (links.merged), or None with a plain transition record in `g['t']`."""
    fps = d["specs"]["fps"]; trs = d["transitions"]
    ps = [trs[i] for i in g["pieces"]]
    a = min(t["a"] for t in ps); b = max(t["b"] for t in ps)
    big = max(ps, key=lambda t: t["frames"]); l = big.get("link") or {}
    o = {"kind": "transition", "fps": fps, "frames": [int(a), int(b)], "length": int(b - a), "dur_ms": r((b - a) / fps * 1000), "type": big.get("type_guess"),
         "types": [t.get("type_guess") for t in ps], "strong": list(g.get("strong") or []), "weak": list(g.get("weak") or []), "primary": g.get("primary"),
         "stay_share": r(g.get("stay_share") or 0, 2), "bg_same": bool(l.get("bg_same")), "cut": next((int(t["cut"]) for t in ps if t.get("cut") is not None), None)}
    with_match = next((t for t in ps if (t.get("link") or {}).get("match")), None)
    pr = ((with_match or big).get("link") or {}).get("frames")
    if pr and len(pr) == 2:
        o["pair"] = [int(pr[0]), int(pr[1])]
    gr = next((t["link"]["grow"] for t in ps if (t.get("link") or {}).get("grow")), None)
    if gr:
        o["grow"] = {"frames": gr.get("frames"), "from_edge": gr.get("from_edge"), "origin_pct": gr.get("origin_pct"), "kind": gr.get("kind")}
    mt = next((t["link"]["match"] for t in ps if (t.get("link") or {}).get("match")), None)
    if mt:
        o["match"] = {"overlap": mt.get("overlap"), "box_pct": mt.get("box_pct"), "same_inside": bool(mt.get("same_inside"))}
        if mt.get("same_inside") and (mt.get("area") or 0) >= 0.02 and "element stays on screen" not in o["strong"]:
            o["strong"].append("element stays on screen")   # links.py counts this only from its cell test; for practice the matched shape is enough
    return o


def obs_text(d, ln):
    e = ln.get("reveal_easing") or {}
    return {"kind": "text", "fps": d["specs"]["fps"], "frames": [int(ln.get("change_starts_frame", ln["first_frame"])), int(ln["readable_from"])], "text": ln["text"],
            "words": ln.get("words"), "reveal": ln.get("reveal"), "style": ln.get("reveal_style"), "reveal_ms": r(ln.get("reveal_ms")), "height_px": ln.get("height_px_1080"),
            "box_pct": ln.get("box_pct"), "easing": {"class": e.get("class"), "bezier": e.get("bezier"), "duration_ms": e.get("duration_ms")} if e.get("bezier") else None}


def obs_counter(d, c):
    return {"kind": "counter", "fps": d["specs"]["fps"], "frames": [int(c["frames"][0]), int(c["frames"][1])], "from": c["from"], "to": c["to"], "dur_ms": r(c["dur_ms"]),
            "easing": slim(dict(c["easing"], duration_ms=c["easing"].get("duration_ms") or c["dur_ms"]))}


def find(d, T):
    """The record in a learner's clip that answers the target T, or None when the analyzer saw nothing of that kind."""
    k = T["kind"]
    if k in ("move", "stagger"):
        want = T["what"]
        ms = [m for m in d["moves"] if m.get("properties") and m["kind"] != "full-frame change"]
        same = [m for m in ms if m["kind"] == want]
        if k == "move":
            pool = same or ms
            if not pool:
                return None
            props = set(T["props"])
            return obs_move(d, max(pool, key=lambda m: (len(props & set(m["properties"])), m.get("area_pct") or 0)))
        pool = same if len(same) >= 2 else ms
        if pool:
            big = max(m.get("area_pct") or 0 for m in pool)
            main = [m for m in pool if (m.get("area_pct") or 0) >= 0.5 * big]
            firsts = {}
            for m in sorted(main, key=lambda m: m["frames"][0]):          # one move per resting place
                b = m.get("rest_box_pct") or m["bbox_pct"]
                firsts.setdefault((round((b[0] + b[2] / 2) / 6), round((b[1] + b[3] / 2) / 6)), m)
            pool = list(firsts.values()) if len(firsts) >= 2 else pool
        return obs_stagger(d, pool) if pool else None
    if k == "camera":
        cs = [c for c in d["camera_moves"] if c.get("kind") == "camera move"] or list(d["camera_moves"])
        return obs_camera(d, max(cs, key=lambda c: c.get("dur_ms") or 0)) if cs else None
    if k == "transition":
        import links as LK
        gs = LK.merged(d["transitions"], d["specs"]["fps"])
        if not gs and d["transitions"]:               # a change the analyzer did not count as a new scene: still compare its length and links
            i = max(range(len(d["transitions"])), key=lambda i: d["transitions"][i]["frames"])
            l = d["transitions"][i].get("link") or {}
            gs = [{"strong": list(l.get("strong") or []), "weak": list(l.get("weak") or []), "primary": l.get("primary"), "stay_share": l.get("stay_share") or 0,
                   "eye_jump": l.get("eye_jump"), "at": d["transitions"][i]["a"], "pieces": [i]}]
        if not gs:
            return None
        return obs_transition(d, max(gs, key=lambda g: (len(set(g["strong"]) & set(T["strong"])), len(g["strong"]), len(g["pieces"]))))
    if k == "text":
        ls = [l for l in d["text"]["lines"] if l.get("reveal") and not l["reveal"].startswith("whole")]
        return obs_text(d, max(ls, key=lambda l: l.get("height_pct") or 0)) if ls else None
    if k == "counter":
        cs = d["text"].get("counters") or []
        return obs_counter(d, max(cs, key=lambda c: c["dur_ms"])) if cs else None
    return None


# ---------------------------------------------------------------- comparing
def row(part, what, target, yours, verdict, fix=""):
    return {"part": part, "what": what, "target": target, "yours": yours, "verdict": verdict, "fix": fix}


def _fr(ms, fps):
    return f"{ms / 1000 * fps:.0f} f ({ms:.0f} ms)"


def _soft(*fits):
    """True when a curve settles so slowly that its last frames hide under the noise."""
    return any(f and ((f.get("ae") or {}).get("in_influence", 0) >= 75 or "expo-out" in (f.get("class") or "")) for f in fits)


def _len_rows(part, t_ms, y_ms, fps, what="length", how="the first key and the last key", soft=False):
    d = y_ms - t_ms; df = d / 1000 * fps
    a, b = (0.2, 0.35) if soft else (0.08, 0.16)
    v = "ok" if abs(df) <= FRAME_OK or abs(d) <= a * t_ms else "close" if abs(df) <= FRAME_CLOSE or abs(d) <= b * t_ms else "off"
    if soft and v != "ok" and not (v == "off" and d > 0):
        # a slow end hides under the noise, so a rebuild measures shorter than it is: only "clearly longer" is judged
        return [row(part, what + " (not judged: the slow end hides under the noise)", _fr(t_ms, fps), _fr(y_ms, fps), "info")]
    fix = "" if v == "ok" else (f"{'Shorten' if d > 0 else 'Lengthen'} it by {abs(df):.0f} frame{'s' if round(abs(df)) != 1 else ''}: "
                                f"{t_ms / 1000 * fps:.0f} frames between {how}.")
    return [row(part, what, _fr(t_ms, fps), _fr(y_ms, fps), v, fix)]


def _curve_rows(part, T, Y, unit="px/s"):
    u = np.linspace(0, 1, 201); a_, b_ = EZ.bezier(T["bezier"], u), EZ.bezier(Y["bezier"], u)
    if "overshoot" in (T.get("class") or "") or "overshoot" in (Y.get("class") or ""):
        a_, b_ = np.clip(a_, 0, 1), np.clip(b_, 0, 1)   # how far it swings past the end has its own row
    shape = float(np.max(np.abs(a_ - b_))) * 100
    ms = np.linspace(0, max(T["duration_ms"], Y["duration_ms"]), 301)
    clock = float(np.max(np.abs(np.clip(EZ.bezier(T["bezier"], ms / T["duration_ms"]), 0, 1) - np.clip(EZ.bezier(Y["bezier"], ms / Y["duration_ms"]), 0, 1)))) * 100
    gap = min(shape, clock)
    same = EZ.family(T["class"]) == EZ.family(Y["class"])
    k = 1.7 if "hidden" in (T.get("model") or "") or "hidden" in (Y.get("model") or "") else 1.0
    if "overshoot" in (T.get("class") or "") and "overshoot" in (Y.get("class") or ""):
        k = 2.0                                        # a curve that swings past the end is steep in the middle: small shifts make large gaps
    v = "ok" if gap <= CURVE_OK * k else "close" if gap <= CURVE_CLOSE * k else "off"
    a, b = T["ae"], Y["ae"]; tips = []
    if v != "ok":
        if abs(b["in_influence"] - a["in_influence"]) >= 10:
            tips.append(f"last key: incoming influence {b['in_influence']:.0f} % -> {a['in_influence']:.0f} %")
        if abs(b["out_influence"] - a["out_influence"]) >= 10:
            tips.append(f"first key: outgoing influence {b['out_influence']:.0f} % -> {a['out_influence']:.0f} %")
        if abs(b["out_speed_x"] - a["out_speed_x"]) >= 0.6:
            tips.append(f"first key: outgoing speed {b['out_speed_x']:.1f}x -> {a['out_speed_x']:.1f}x the average speed" + (" (the reference leaves at full speed, it does not ease in)" if a["out_speed_x"] > 1.5 else ""))
        if abs(b["in_speed_x"] - a["in_speed_x"]) >= 0.6:
            tips.append(f"last key: incoming speed {b['in_speed_x']:.1f}x -> {a['in_speed_x']:.1f}x the average speed")
        if not tips:
            tips.append("pull the handles in the graph editor until the two curves in curves.png lie on each other")
    rows = [row(part, "curve", f"{T['class']} {tuple(T['bezier'])}", f"{Y['class']} {tuple(Y['bezier'])}; gap {gap:.0f} % of the travel", v,
                ("" if v == "ok" else ("Same family, different strength. " if same else f"Different family ({Y['class']} instead of {T['class']}). ") + "; ".join(tips) + f" ({KEY_HELP}).")),
            row(part, "After Effects ease", f"out {a['out_influence']:.0f} % at {a['out_speed_x']:.1f}x, in {a['in_influence']:.0f} % at {a['in_speed_x']:.1f}x",
                f"out {b['out_influence']:.0f} % at {b['out_speed_x']:.1f}x, in {b['in_influence']:.0f} % at {b['in_speed_x']:.1f}x", "info"),
            row(part, "half way after", f"{T['half_ms']:.0f} ms", f"{Y['half_ms']:.0f} ms", "info")]
    return rows


def _swing_rows(part, T, Y, key, name, how, tiny=False):
    t, y = T.get(key) or 0, Y.get(key) or 0
    if t < 3 and y < 3:
        return []
    if tiny:                                           # a few pixels: below what a rebuild can be measured on
        return [row(part, name + " (not judged: too small to measure)", f"{t:.0f} %", f"{y:.0f} %", "info")]
    d = y - t
    v = "ok" if abs(d) <= 2.5 else "close" if abs(d) <= 5 else "off"
    if t < 3:
        fix = f"The reference has no {name}; yours has {y:.0f} %. Take it out."
    elif y < 1.5:
        fix = f"The {name} is missing: the reference goes {t:.0f} % {how}"
    else:
        fix = f"{'Less' if d > 0 else 'More'} {name}: {t:.0f} % instead of {y:.0f} %."
    return [row(part, name, f"{t:.0f} %", f"{y:.0f} %", v, "" if v == "ok" else fix)]


def _prop_rows(name, T, Y, fps, what):
    rows = []
    if name == "opacity":
        rows += _len_rows(name, T["duration_ms"], Y["duration_ms"], fps, "fade length")
        return rows
    rows += _len_rows(name, T["duration_ms"], Y["duration_ms"], fps, soft=_soft(T, Y))
    t9, y9 = half_ms(T["bezier"], T["duration_ms"], 0.9), half_ms(Y["bezier"], Y["duration_ms"], 0.9)
    d9 = y9 - t9; f9 = d9 / 1000 * fps
    v9 = "ok" if abs(f9) <= 1.51 or abs(d9) <= 0.15 * t9 else "close" if abs(f9) <= 2.51 or abs(d9) <= 0.3 * t9 else "off"
    rows.append(row(name, "90 % of the way after", _fr(t9, fps), _fr(y9, fps), v9,
                    "" if v9 == "ok" else f"Yours gets there {'later' if d9 > 0 else 'sooner'}: the whole move is too {'slow' if d9 > 0 else 'fast'}, or its curve too {'soft' if d9 > 0 else 'sharp'} at the start."))
    rows += _curve_rows(name, T, Y)
    tiny = False
    if name == "scale" and isinstance(T.get("from"), (int, float)) and T.get("to"):
        tiny = (T.get("overshoot_pct") or 0) * abs(1 - T["from"] / T["to"]) < 3.0          # overshoot as % of the element's size
    elif name == "position" and T.get("distance_pct_w"):
        tiny = (T.get("overshoot_pct") or 0) / 100 * T["distance_pct_w"] * 19.2 < 6.0      # overshoot in px at 1920 wide
    rows += _swing_rows(name, T, Y, "overshoot_pct", "overshoot", "past the end value and comes back. Drag the last handle above the end value in the value graph, or add a key at the peak.", tiny)
    if not (T.get("path") == "arc" or Y.get("path") == "arc"):
        rows += _swing_rows(name, T, Y, "anticipation_pct", "anticipation", "the wrong way first. Drag the first handle below the start value in the value graph, or add a small key before the move.")
    if name == "position":
        if T.get("direction") and Y.get("direction"):
            ok = T["direction"] == Y["direction"]
            rows.append(row(name, "direction", T["direction"], Y["direction"], "ok" if ok else "off", "" if ok else f"The reference travels {T['direction']}."))
        if T.get("distance_pct_w") and Y.get("distance_pct_w"):
            t, y = T["distance_pct_w"] * 19.2, Y["distance_pct_w"] * 19.2
            near = abs(y - t) <= max(20, 0.2 * t)
            rows.append(row(name, "travel", f"{t:.0f} px", f"{y:.0f} px", "ok" if near else "close",
                            "" if near else f"The reference travels {t:.0f} px (at 1920 wide). A longer travel in the same time looks faster."))
        if T.get("path") == "arc" or Y.get("path") == "arc":
            ok = T.get("path") == Y.get("path")
            rows.append(row(name, "path", f"{T.get('path')} (bends {T.get('path_bend_pct') or 0:.0f} % of the travel)", f"{Y.get('path')} (bends {Y.get('path_bend_pct') or 0:.0f} %)",
                            "ok" if ok else "off", "" if ok else "The reference travels on an arc: pull the motion-path handles in the Composition panel so the path bows."))
    if name == "scale" and T.get("from") is not None and Y.get("from") is not None and T.get("to") and Y.get("to"):
        t = T["from"] / T["to"] * 100; y = Y["from"] / Y["to"] * 100
        if what == "exit":
            t = T["to"] / T["from"] * 100 if T["from"] else 0; y = Y["to"] / Y["from"] * 100 if Y["from"] else 0
        d = abs(y - t)
        v = "ok" if d <= 12 else "close" if d <= 25 else "off"
        word = "ends" if what == "exit" else "starts"
        rows.append(row(name, f"scale it {word} at", f"{max(0, t):.0f} %", f"{max(0, y):.0f} %", v, "" if v == "ok" else f"The reference {word} at {max(0, t):.0f} % scale."))
    return rows


def compare_move(T, Y, prefix=""):
    fps = Y["fps"]; rows = []
    ok = T["what"] == Y["what"]
    why = {"entrance": "In the reference the element is not on screen before the move: start it at 0 % opacity, at 0 % scale or outside the frame.",
           "exit": "In the reference the element is gone after the move: end it at 0 % opacity, at 0 % scale or outside the frame.",
           "move / change": "In the reference the element is on screen before and after the move."}
    rows.append(row("move", "kind", T["what"], Y["what"], "ok" if ok else "off", "" if ok else why.get(T["what"], "")))
    t0 = min(p["start_ms"] for p in T["props"].values()); y0 = min((p["start_ms"] for p in Y["props"].values()), default=0)
    for name, tp in T["props"].items():
        yp = Y["props"].get(name)
        if not yp:
            if name == "opacity" and Y.get("fade_frames"):
                rows += _len_rows(name, tp["duration_ms"], Y["fade_frames"] / fps * 1000, fps, "fade length")
                continue
            rows.append(row(name, "animated", "yes", "not found", "off", f"The reference also animates {name}" + (f" ({tp['class']}, {_fr(tp['duration_ms'], fps)})." if name != "opacity" else f" (a fade of {_fr(tp['duration_ms'], fps)}).")))
            continue
        rows += _prop_rows(name, tp, yp, fps, T["what"])
        to, yo = tp["start_ms"] - t0, yp["start_ms"] - y0
        if len(T["props"]) > 1 and (to > 1 or yo > 1):
            df = (yo - to) / 1000 * fps
            v = "ok" if abs(df) <= FRAME_OK else "close" if abs(df) <= FRAME_CLOSE else "off"
            rows.append(row(name, "starts after the first property", _fr(to, fps), _fr(yo, fps), v, "" if v == "ok" else f"Start the {name} keys {to / 1000 * fps:.0f} frames after the first key of the move."))
    for name in Y["props"]:
        if name not in T["props"]:
            rows.append(row(name, "animated", "no", "yes", "info", ""))
    if prefix:
        for x in rows:
            x["part"] = prefix + x["part"]
    return rows


def compare_stagger(T, Y):
    fps = Y["fps"]; rows = []
    ok = T["count"] == Y["count"]
    rows.append(row("stagger", "elements", str(T["count"]), str(Y["count"]), "ok" if ok else "close", "" if ok else f"The reference staggers {T['count']} elements."))
    d = Y["gap_ms"] - T["gap_ms"]; df = d / 1000 * fps
    v = "ok" if abs(df) <= 0.6 else "close" if abs(df) <= 1.26 else "off"
    rows.append(row("stagger", "gap between starts", _fr(T["gap_ms"], fps), _fr(Y["gap_ms"], fps) + (f"; gaps {', '.join(str(round(g)) for g in Y['gaps_ms'])} ms" if len(Y["gaps_ms"]) > 1 else ""), v,
                    "" if v == "ok" else f"Offset each layer by {T['gap_ms'] / 1000 * fps:.0f} frames from the one before (select the layers in order, Animation > Keyframe Assistant > Sequence Layers, or drag them)."))
    if T["even"] != Y["even"]:
        rows.append(row("stagger", "even gaps", "yes" if T["even"] else "no", "yes" if Y["even"] else "no", "close", "The reference uses the same gap between all elements." if T["even"] else ""))
    ok = T["order"] == Y["order"] or "mixed" in (T["order"], Y["order"])
    rows.append(row("stagger", "order", T["order"], Y["order"], "ok" if ok else "off", "" if ok else f"The reference starts {T['order']}."))
    return rows + compare_move(T["member"], Y["member"], prefix="each element: ")


def compare_camera(T, Y):
    fps = Y["fps"]; rows = []
    tz, yz = (T["zoom"] - 1) * 100, (Y["zoom"] - 1) * 100
    if abs(tz) >= 2 or abs(yz) >= 2:
        d = abs(yz - tz)
        v = "ok" if d <= max(2.5, 0.15 * abs(tz)) else "close" if d <= max(5, 0.3 * abs(tz)) else "off"
        rows.append(row("camera", "zoom", f"{tz:+.0f} % (x{T['zoom']})", f"{yz:+.0f} % (x{Y['zoom']})", v, "" if v == "ok" else f"Scale the camera null to {T['zoom'] * 100:.0f} % of its start value."))
    for ax, nm in (("pan_x_pct", "pan across"), ("pan_y_pct", "pan up/down")):
        t, y = T.get(ax) or 0, Y.get(ax) or 0
        if abs(t) >= 2 or abs(y) >= 2:
            d = abs(y - t)
            v = "ok" if d <= max(2, 0.15 * abs(t)) else "close" if d <= max(4, 0.3 * abs(t)) else "off"
            rows.append(row("camera", nm, f"{t:+.1f} % of the frame", f"{y:+.1f} %", v, "" if v == "ok" else f"The picture should travel {t:+.1f} % of the frame."))
    rows += _len_rows("camera", T["dur_ms"], Y["dur_ms"], fps)
    if T.get("easing") and Y.get("easing"):
        rows += _curve_rows("camera", T["easing"], Y["easing"])
    elif T.get("easing"):
        rows.append(row("camera", "curve", T["easing"]["class"], "not measured", "info", ""))
    return rows


def compare_transition(T, Y):
    fps = Y["fps"]; rows = []
    d = Y["dur_ms"] - T["dur_ms"]; df = d / 1000 * fps
    v = "ok" if abs(df) <= 3.01 or abs(d) <= 0.25 * T["dur_ms"] else "close" if abs(df) <= 6.01 or abs(d) <= 0.5 * T["dur_ms"] else "off"
    if T.get("length_judged", True):
        rows.append(row("scene change", "length", _fr(T["dur_ms"], fps), _fr(Y["dur_ms"], fps), v, "" if v == "ok" else f"The whole change should measure about {T['dur_ms'] / 1000 * fps:.0f} frames, from the first frame that moves to the first settled frame of the new scene."))
    else:
        rows.append(row("scene change", "length (not judged: the change is a plain cut)", _fr(T["dur_ms"], fps), _fr(Y["dur_ms"], fps), "info"))
    ok = T["type"] == Y["type"]
    rows.append(row("scene change", "type (the analyzer's guess)", T["type"], Y["type"], "ok" if ok else "info", ""))
    want = T.get("lesson_link"); can = T.get("link_measurable", True)
    for k in T["strong"]:
        has = k in Y["strong"]
        if k != want:                                  # the reference has other links too; the lesson is about one (or about the kind of change)
            rows.append(row("link", k + " (in the reference, not judged in this lesson)", "yes", "yes" if has else "not seen", "info"))
        elif k == want and not can:
            rows.append(row("link", k + " (not judged: the measurement does not see it on a rebuild)", "yes", "yes" if has else "not seen", "info"))
        else:
            rows.append(row("link", k, "yes", "yes" if has else "not seen", "ok" if has else "off", "" if has else LINK_FIX.get(k, "")))
    for k in Y["strong"]:
        if k not in T["strong"]:
            rows.append(row("link", k, "no", "yes", "info", ""))
    if T.get("grow") and Y.get("grow") and T["grow"].get("frames") and Y["grow"].get("frames"):
        t, y = T["grow"]["frames"], Y["grow"]["frames"]
        rows.append(row("link", "frames the shape takes to fill the frame", f"{t} f", f"{y} f", "info"))
    if T.get("match") and Y.get("match"):
        rows.append(row("link", "outline overlap of the matched shapes", f"{(T['match'].get('overlap') or 0) * 100:.0f} %", f"{(Y['match'].get('overlap') or 0) * 100:.0f} %", "info", ""))
    if T["bg_same"] != Y["bg_same"]:
        rows.append(row("link", "background colour kept", "yes" if T["bg_same"] else "no", "yes" if Y["bg_same"] else "no", "info", ""))
    return rows


LINK_FIX = {
    "element stays on screen": "Keep one element on screen across the change, in the same place and at the same size, while everything else is replaced. It must be large enough to see (several % of the frame).",
    "shape grows into the next background": "Scale one shape of the old scene up until it covers the frame, in the colour of the next background, and cut when it fills the frame.",
    "match on position and size": "Start a shape of the new scene exactly on the box of a shape of the old scene (same centre, same size), and cut on that frame.",
    "motion carries across the cut": "The picture must be moving in the same direction on the last frames before the cut and the first frames after it.",
    "cut hidden in motion": "Put the cut inside a fast move, so the frames next to it are both moving.",
    "overlap: old leaves while new arrives": "Let the new scene's first elements arrive while the old scene's last elements are still leaving.",
    "camera travels to the next scene": "Move the camera (the parent null) from the old content to the new content in one move.",
    "panel wipes in": "Bring a full-height or full-width panel in from one edge until it covers the frame.",
}


def compare_text(T, Y):
    fps = Y["fps"]; rows = []
    ok = T["reveal"] == Y["reveal"]
    rows.append(row("text", "direction", T["reveal"], Y["reveal"], "ok" if ok else "off", "" if ok else f"The reference reveals {T['reveal']}."))
    ok = T["style"] == Y["style"]
    rows.append(row("text", "style", T["style"], Y["style"], "ok" if ok else "close", "" if ok else f"The reference reveals {T['style']}."))
    rows += _len_rows("text", T["reveal_ms"], Y["reveal_ms"], fps, "reveal length", "the first and the last key of the reveal")
    for x in rows[-1:]:
        if x["verdict"] == "off" and abs(Y["reveal_ms"] - T["reveal_ms"]) / 1000 * fps <= 4.01:
            x["verdict"] = "close"                      # text timing is read from letters: 2 frames either way is its floor
    if T.get("easing") and Y.get("easing"):
        rows.append(row("text", "curve of the reveal", T["easing"]["class"], Y["easing"]["class"], "info", ""))
    return rows


def compare_counter(T, Y):
    fps = Y["fps"]; rows = []
    for k, nm in (("from", "starts at"), ("to", "ends at")):
        ok = abs(T[k] - Y[k]) <= max(1, 0.02 * abs(T[k]))
        rows.append(row("counter", nm, f"{T[k]:g}", f"{Y[k]:g}", "ok" if ok else "info", ""))
    rows += _len_rows("counter", T["dur_ms"], Y["dur_ms"], fps, "length", "the two Slider keys")
    if T.get("easing") and Y.get("easing"):
        rows += _curve_rows("counter", T["easing"], Y["easing"])
    return rows


COMPARE = {"move": compare_move, "stagger": compare_stagger, "camera": compare_camera, "transition": compare_transition, "text": compare_text, "counter": compare_counter}
NOT_FOUND = {
    "move": "No element move was found. Leave about 10 still frames before the move and 20 after it, keep the background still, and make the element at least 150 px wide.",
    "stagger": "Fewer than two element moves were found. Each element needs its own layer and must rest in a different place.",
    "camera": "No camera move was found. Move every layer together (parent them to one null and animate the null), and give the scene several shapes so the move can be seen.",
    "transition": "No scene change was found. The picture has to be replaced: the old layout must be gone after the change.",
    "text": "No text reveal was found. Use large text (80 px or more), dark on light, and reveal it over several frames.",
    "counter": "No running number was found. Use large digits (80 px or more), dark on light, on a still background.",
}


BASELINE = {"transition": ("dur_ms",), "text": ("reveal_ms",), "counter": ("dur_ms", "from", "to", "easing")}


def compare(T, Y):
    """Rows for one try. Scene changes, text reveals and counters are measured roughly, and a clean rebuild of the
    reference's numbers does not measure the same as the reference. For those the lengths are compared with what the
    lesson's worked answer measures (T["rebuilt"], written by `train.py calibrate`); the report says so."""
    if Y is None:
        return [row(T["kind"], "found in your render", "yes", "no", "off", NOT_FOUND[T["kind"]])]
    B = T.get("rebuilt"); head = []
    if B and T["kind"] in BASELINE and B.get("kind") == T["kind"]:
        T = dict(T)
        for k in BASELINE[T["kind"]]:
            if B.get(k) is not None:
                T[k] = B[k]
        if T["kind"] == "transition" and T.get("lesson_link"):
            T["link_measurable"] = T["lesson_link"] in (B.get("strong") or [])
        head = [row(T["kind"], "lengths are compared with", "the lesson's worked answer, as the analyzer measures it", "", "info")]
    return head + COMPARE[T["kind"]](T, Y)


def summary(rows):
    n = {v: sum(1 for x in rows if x["verdict"] == v) for v in ("ok", "close", "off")}
    checks = n["ok"] + n["close"] + n["off"]
    return {"checks": checks, "ok": n["ok"], "close": n["close"], "off": n["off"], "passed": checks > 0 and n["off"] == 0 and n["ok"] >= math.ceil(checks * 0.6),
            "score": round((n["ok"] + 0.5 * n["close"]) / checks * 100) if checks else 0}


def table(rows):
    mark = {"ok": "ok", "close": "close", "off": "OFF", "info": "-"}
    L = ["| part | what | reference | yours | result |", "|---|---|---|---|---|"]
    L += [f"| {x['part']} | {x['what']} | {x['target']} | {x['yours']} | {mark[x['verdict']]} |" for x in rows]
    return L


def fixes(rows):
    order = {"off": 0, "close": 1}
    return [f"{x['part']}, {x['what']}: {x['fix']}" for x in sorted((x for x in rows if x["verdict"] in order and x["fix"]), key=lambda x: order[x["verdict"]])]


# ---------------------------------------------------------------- pictures
def curves_png(T, Y, out, title=""):
    """Progress against time for every property both clips have: the reference and the learner's curve on one clock."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    pairs = []
    if T["kind"] == "stagger":
        T, Y = T["member"], (Y or {}).get("member")
    if T["kind"] == "move":
        pairs = [(k, p, ((Y or {}).get("props") or {}).get(k)) for k, p in T["props"].items()]
    elif T["kind"] in ("camera", "counter") and T.get("easing"):
        pairs = [(T["kind"], T["easing"], (Y or {}).get("easing"))]
    if not pairs:
        return None
    fig, axs = plt.subplots(1, len(pairs), figsize=(5.2 * len(pairs), 3.6), squeeze=False)
    for ax, (name, tp, yp) in zip(axs[0], pairs):
        end = max(tp["duration_ms"], (yp or tp)["duration_ms"]) * 1.15
        t = np.linspace(0, end, 300)
        ax.plot(t, EZ.bezier(tp["bezier"], t / tp["duration_ms"]) * 100, color="#3D5AFE", lw=2.4, label=f"reference: {tp['class']}, {tp['duration_ms']:.0f} ms")
        if yp:
            ax.plot(t, EZ.bezier(yp["bezier"], t / yp["duration_ms"]) * 100, color="#FF7A00", lw=2.0, ls="--", label=f"yours: {yp['class']}, {yp['duration_ms']:.0f} ms")
        ax.axhline(100, color="#999", lw=0.6); ax.axhline(0, color="#999", lw=0.6)
        ax.set_title(name); ax.set_xlabel("ms after the move starts"); ax.set_ylabel("% of the change"); ax.legend(fontsize=8, loc="lower right"); ax.grid(alpha=0.25)
    if title:
        fig.suptitle(title, fontsize=10)
    fig.tight_layout(); fig.savefig(out, dpi=110); plt.close(fig)
    return out

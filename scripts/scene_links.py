"""Scene links on the build side: what ties each shot of a compiled spec to the next one, worked out from the spec's
own numbers (where every layer is, what colour it has, how it moves on the frames around the scene change).

The kinds are the ones the analyzer measures in the reference videos (links.py), so a spec can be held to the library:
  content  something of the old scene is still there in the new one: element stays on screen (a carried element),
           shape grows into the next background (grow), match on position and size (match_cut)
  motion   the change itself is one move: camera travels to the next scene (push, zoom), motion carries across the cut
           (whip, or exits and entrances that agree), cut hidden in motion, overlap: old leaves while new arrives (overlap)
  weak     background carries, colour carries, focus point stays
A push or a zoom between two unrelated layouts is a motion link only: the scenes still look unrelated. So the build asks
for both: every scene change has a content or motion link (or is marked  "link": "none", "why": "..."  on purpose), and a
share of them, taken from the library, carry content.
"""
import math
import numpy as np
from spec import value_at, kb_eases, SpecError

CONTENT = ("element stays on screen", "shape grows into the next background", "match on position and size")
MOTION = ("camera travels to the next scene", "motion carries across the cut", "cut hidden in motion", "overlap: old leaves while new arrives",
          "blur swap: the old scene softens while the new one sharpens")
STRONG = (CONTENT[0], CONTENT[1], MOTION[0], MOTION[1], CONTENT[2], MOTION[2], MOTION[3], MOTION[4])
WEAK = ("background carries", "colour carries", "focus point stays")
BY_TRANSITION = {"push": MOTION[0], "zoom": MOTION[0], "grow": CONTENT[1], "whip": MOTION[1], "overlap": MOTION[3], "blur": MOTION[4]}
CAP = 0.72            # a line of text is drawn from its baseline up to about this share of its size


# ---------------------------------------------------------------- where a layer is
def local_matrix(l, f):
    p = l["p"]; an = value_at(p["anchor"], f); sc = value_at(p["scale"], f); a = math.radians(value_at(p["rot"], f))
    c, s = math.cos(a), math.sin(a); sx, sy = sc[0] / 100, sc[1] / 100
    x, y = value_at(p["x"], f), value_at(p["y"], f)
    # translate(x, y) . rotate . scale . translate(-anchor): the same order as the prototype and After Effects
    return np.array([[c * sx, -s * sy, x - (c * sx * an[0] - s * sy * an[1])],
                     [s * sx, c * sy, y - (s * sx * an[0] + c * sy * an[1])],
                     [0, 0, 1.0]])


def world(sh, l, f, f_rest=None):
    """(matrix layer -> frame, opacity 0..1). With f_rest, the layer and its groups are taken where they rest (frame f_rest)
    while the camera and the transition rigs are taken at frame f: where the element will sit, as the camera sees it now."""
    by = {x["id"]: x for x in sh["layers"]}
    M = np.eye(3); alpha = 1.0
    while l is not None:
        ff = f if (f_rest is None or l.get("cam") or l.get("rig")) else f_rest
        M = local_matrix(l, ff) @ M; alpha *= value_at(l["p"]["opacity"], ff) / 100
        l = by.get(l["parent"])
    return M, alpha


def local_box(l, f):
    """[x0, y0, x1, y1] of what the layer draws, in its own coordinates. None for a group."""
    t = l["type"]
    if t in ("rect", "ellipse"):
        w, h = value_at(l["p"]["size"], f); return [-w / 2, -h / 2, w / 2, h / 2]
    if t == "slot":
        return [-l["w"] / 2, -l["h"] / 2, l["w"] / 2, l["h"] / 2]
    if t == "text":
        w, s = l["w_est"], l["text"]["size"]; x0 = {"left": 0, "center": -w / 2, "right": -w}[l["text"]["align"]]
        return [x0, -CAP * s, x0 + w, 0]
    if t == "path":
        xs = [p[0] for p in l["path"]["v"]]; ys = [p[1] for p in l["path"]["v"]]
        return [min(xs), min(ys), max(xs), max(ys)]
    return None


def world_box(sh, l, f, f_rest=None):
    b = local_box(l, f if f_rest is None else f_rest)
    M, _ = world(sh, l, f, f_rest)
    if b is None:
        p = M @ [0, 0, 1]; return [p[0], p[1], p[0], p[1]]
    pts = [M @ [x, y, 1] for x in (b[0], b[2]) for y in (b[1], b[3])]
    return [min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)]


def anchor_point(sh, l, f, f_rest, anchor=(0.5, 0.5), dx=0, dy=0):
    """A point on a layer's box (0, 0 = its top left, 1, 1 = its bottom right), moved by dx, dy in the layer's own pixels, in frame coordinates."""
    b = local_box(l, f_rest if f_rest is not None else f) or [0, 0, 0, 0]
    M, _ = world(sh, l, f, f_rest)
    p = M @ [b[0] + (b[2] - b[0]) * anchor[0] + dx, b[1] + (b[3] - b[1]) * anchor[1] + dy, 1]
    return float(p[0]), float(p[1])


def find(c, ref, what="layer"):
    """'S02/Card 1 plate' (or 'CARRY/Dot') -> (shot, layer)."""
    sid, _, lid = str(ref).partition("/")
    sh = next((s for s in c["shots"] if s["id"] == sid), None)
    if sh is None and sid == "CARRY" and c.get("carry"):
        sh = c["carry"]
    if sh is None:
        raise SpecError(f"{what} {ref!r}: no shot {sid!r} (write it as 'S02/Layer id')")
    l = next((x for x in sh["layers"] if x["id"] == lid), None)
    if l is None:
        near = [x["id"] for x in sh["layers"] if lid.lower() in x["id"].lower() or x["id"].lower().startswith(lid.lower()[:4])]
        raise SpecError(f"{what} {ref!r}: no layer {lid!r} in {sid}. Close: {', '.join(near[:8]) or ', '.join(x['id'] for x in sh['layers'][:12])}")
    return sh, l


def settle(sh):
    """The local frame from which a shot's incoming transition rig is at rest."""
    f = 0
    for l in sh["layers"]:
        if l.get("rig") and l["id"] in ("ZOOM IN", "WHIP IN"):
            for p in l["p"].values():
                if p and "keys" in p:
                    f = max(f, p["keys"][-1]["f"])
    return min(f, sh["frames"] - 1)


def leave(sh):
    """The local frame at which a shot's outgoing rig starts to move (the shot's last frame when it has none)."""
    f = sh["dur"] - 1
    for l in sh["layers"]:
        if l.get("rig") and l["id"] == "WHIP OUT":
            for p in l["p"].values():
                if p and "keys" in p:
                    f = min(f, p["keys"][0]["f"])
    return max(0, f)


# ---------------------------------------------------------------- what is on screen
def _rgb(l, f):
    for k in ("fill", "stroke"):
        p = l["p"].get(k)
        if p:
            return [float(x) for x in value_at(p, f)]
    return None


def _de(a, b):
    """Colour distance of two 0..1 RGB colours on a rough 0..100 scale (0 = same)."""
    return 100 * math.sqrt(sum(((x - y) * w) ** 2 for x, y, w in zip(a, b, (0.55, 0.75, 0.4))))


def _chroma(c):
    return max(c) - min(c)


def drawn(c, sh, f):
    """Layers that put something on screen at local frame f: [{id, box, area (share of the frame), alpha, rgb}]."""
    W, H = c["W"], c["H"]; out = []
    for l in sh["layers"]:
        if l["type"] == "null" or l.get("matteOnly") or l.get("link") or l.get("bgfill") or not (l["in"] <= f < l["out"]):
            continue
        M, al = world(sh, l, f)
        if al < 0.05:
            continue
        if l["type"] == "path" and l["p"].get("trimEnd") and value_at(l["p"]["trimEnd"], f) - value_at(l["p"]["trimStart"], f) < 1:
            continue
        if l["type"] == "text" and l["p"].get("chars") and value_at(l["p"]["chars"], f) < 1:
            continue
        b = world_box(sh, l, f)
        ix = min(b[2], W) - max(b[0], 0); iy = min(b[3], H) - max(b[1], 0)
        if ix <= 0 or iy <= 0:
            if not (l["type"] == "path" and (ix > 0 or iy > 0)):
                continue
        out.append({"id": l["id"], "box": b, "area": max(ix, 2) * max(iy, 2) / (W * H), "alpha": al, "rgb": _rgb(l, f), "type": l["type"]})
    return out


def _iou(a, b):
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0])); iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - ix * iy
    return ix * iy / u if u > 0 else 0.0


def _centroid(items, W, H):
    it = [d for d in items if d["area"] < 0.6]
    w = sum(d["area"] * d["alpha"] for d in it)
    if w <= 0:
        return 0.5, 0.5
    return (sum((d["box"][0] + d["box"][2]) / 2 * d["area"] * d["alpha"] for d in it) / w / W, sum((d["box"][1] + d["box"][3]) / 2 * d["area"] * d["alpha"] for d in it) / w / H)


def _velocity(c, sh, f0, f1):
    """Mean travel of what is on screen between two local frames, in % of the frame width per frame, and how much of it moves."""
    a = {d["id"]: d for d in drawn(c, sh, f0)}; b = {d["id"]: d for d in drawn(c, sh, f1)}
    n = max(1, f1 - f0); vx = vy = wsum = moving = 0.0
    for i in set(a) | set(b):
        p, q = a.get(i), b.get(i)
        if p is None or q is None:                      # it appears or leaves by other means (opacity, trim): it changes, with no direction
            d = p or q; moving += min(d["area"], 0.3); wsum += min(d["area"], 0.3); continue
        w = min(max(p["area"], q["area"]), 0.3)
        dx = ((q["box"][0] + q["box"][2]) - (p["box"][0] + p["box"][2])) / 2 / n; dy = ((q["box"][1] + q["box"][3]) - (p["box"][1] + p["box"][3])) / 2 / n
        grow = abs((q["box"][2] - q["box"][0]) - (p["box"][2] - p["box"][0])) / n
        vx += dx * w; vy += dy * w; wsum += w
        if math.hypot(dx, dy) + grow > 0.0008 * c["W"] or abs(p["alpha"] - q["alpha"]) > 0.05:
            moving += w
    if wsum <= 0:
        return 0.0, 0.0, 0.0
    return vx / wsum / c["W"] * 100, vy / wsum / c["W"] * 100, moving / wsum


# ---------------------------------------------------------------- the links
MARKER = 0.02      # share of the frame. Something smaller (a dot, a cursor) on both sides of a cut does not tie two scenes together.
FULL_AT = 4        # local frame of the new scene at which a cut is judged: is the scene there, or does it start empty?


def _shown(c, sh, f):
    return sum(d["area"] * d["alpha"] for d in drawn(c, sh, f) if d["area"] < 0.6)


def boundary_links(c):
    """One record per scene change of a compiled spec."""
    W, H = c["W"], c["H"]; out = []
    carry = c.get("carry")
    for A, B in zip(c["shots"], c["shots"][1:]):
        s = B["start"]; tr = A.get("tr_out") or {}; typ = tr.get("type", "cut")
        T = tr.get("dur", 0) if typ in ("push", "zoom", "dissolve", "overlap", "blur") else 0
        decl = A.get("link_decl") or {}
        strong, weak, notes = [], [], []
        fa = min(A["dur"] - 1, A["frames"] - 1); fb = min(int(B["dur"] * 0.6), B["frames"] - 1)
        # 1. an element that stays on screen through the change
        if carry:
            before = {d["id"]: d for d in drawn(c, carry, max(0, s - 3))}; after = {d["id"]: d for d in drawn(c, carry, min(c["frames"] - 1, s + T + 3))}
            stay = [i for i in before if i in after]
            big = [i for i in stay if max(before[i]["area"], after[i]["area"]) >= MARKER]
            if big:
                strong.append(STRONG[0]); notes.append("stays: " + ", ".join(f"CARRY/{i}" for i in big[:4]))
            elif stay:
                notes.append("only a small marker stays (" + ", ".join(stay[:3]) + f", under {MARKER * 100:.0f} % of the frame): that does not link two scenes")
        # 2. the transition itself
        if typ in BY_TRANSITION:
            strong.append(BY_TRANSITION[typ])
            notes.append({"push": f"push {tr.get('dir', 'left')}, {tr['dur']} frames", "zoom": f"zoom, {tr['dur']} frames", "grow": f"grows from {tr.get('from') or 'a point'}, {tr['dur']} frames",
                          "whip": f"whip {tr.get('dir', 'left')}, {tr['dur']} frames", "overlap": f"overlap, {tr['dur']} frames", "blur": f"blur swap, {tr['dur']} frames"}[typ])
            if typ == "overlap":
                late = [d["id"] for d in drawn(c, A, A["frames"] - 1)]
                if late:
                    c["warnings"].append(f"{A['id']}: still on screen when the overlap into {B['id']} ends, so it will pop off: {', '.join(late[:5])}. Give these an exit that ends by local frame {A['frames'] - 1}.")
        # 3. a match on position and size across a cut
        da, db0 = drawn(c, A, fa), drawn(c, B, 0)
        if typ in ("cut", "dissolve"):
            best = None; small = None
            for p in da:
                for q in db0:
                    if p["alpha"] < 0.3 or q["alpha"] < 0.3 or not (0.003 <= p["area"] <= 0.6 and 0.003 <= q["area"] <= 0.6):
                        continue
                    v = _iou(p["box"], q["box"])
                    if v >= 0.6 and min(p["area"], q["area"]) < MARKER:
                        small = (p, q); continue
                    if v >= 0.6 and (best is None or v > best[0]):
                        best = (v, p, q)
            if small and not best:
                notes.append(f"only a small marker matches ({A['id']}/{small[0]['id']} -> {B['id']}/{small[1]['id']}, under {MARKER * 100:.0f} % of the frame): a dot on both sides does not link two scenes")
            if best:
                v, p, q = best
                off = math.hypot((p["box"][0] + p["box"][2] - q["box"][0] - q["box"][2]) / 2, (p["box"][1] + p["box"][3] - q["box"][1] - q["box"][3]) / 2)
                strong.append(STRONG[4]); notes.append(f"match: {A['id']}/{p['id']} -> {B['id']}/{q['id']}, centres {off:.1f} px apart, overlap {v * 100:.0f} %")
        want = [l for l in B["layers"] if l.get("match_cut")]
        for l in want:
            src = l["match_cut"]["layer"] if isinstance(l["match_cut"], dict) else l["match_cut"]
            if STRONG[4] not in strong:
                notes.append(f"match_cut {B['id']}/{l['id']} on {src}: the two do not overlap at the cut (is the source still on screen on the last frame?)")
        # 4. motion on both sides of a cut
        if typ == "cut":
            k = 3
            ax, ay, am = _velocity(c, A, max(0, fa - k), fa); bx, by_, bm = _velocity(c, B, 0, min(k, B["frames"] - 1))
            sa, sb = math.hypot(ax, ay), math.hypot(bx, by_)
            if sa >= 0.25 and sb >= 0.25 and (ax * bx + ay * by_) / (sa * sb) >= 0.7:
                strong.append(STRONG[3]); notes.append(f"both sides travel the same way ({sa:.2f} and {sb:.2f} % of the width per frame)")
            elif am >= 0.25 and bm >= 0.25:
                strong.append(STRONG[5]); notes.append(f"{am * 100:.0f} % of the old picture and {bm * 100:.0f} % of the new one are moving at the cut")
        # weak links
        if _de(A["bg"], B["bg"]) < 8:
            weak.append(WEAK[0])
        cols_a = [d["rgb"] for d in da if d["rgb"] and d["area"] >= 0.003 and d["alpha"] >= 0.3]
        cols_b = [d["rgb"] for d in drawn(c, B, fb) if d["rgb"] and d["area"] >= 0.003 and d["alpha"] >= 0.3]
        if (_de(A["bg"], B["bg"]) >= 12 and _chroma(B["bg"]) > 0.12 and any(_de(x, B["bg"]) < 8 for x in cols_a)) or \
                any(_chroma(x) > 0.25 and _de(x, y) < 8 for x in cols_a for y in cols_b):
            weak.append(WEAK[1])
        ca, cb = _centroid(da, W, H), _centroid(drawn(c, B, fb), W, H)
        jump = math.hypot(ca[0] - cb[0], ca[1] - cb[1])
        if jump < 0.08:
            weak.append(WEAK[2])
        none = decl.get("link") == "none"
        if none and not decl.get("why"):
            notes.append('"link": "none" needs a "why"')
        # a cut into a scene that is not there yet: the viewer sees the old picture vanish and a blank frame
        empty = False
        if typ == "cut" and B["frames"] > 12:
            now = _shown(c, B, min(FULL_AT, B["frames"] - 1)); later = sorted(_shown(c, B, f) for f in range(0, B["frames"], 5))
            full = later[len(later) // 2]
            if full > 0.01 and now < 0.3 * full:
                empty = True
                notes.append(f"STARTS EMPTY: {FULL_AT} frames after the cut {B['id']} shows {now / full * 100:.0f} % of what it shows later. The old scene vanishes and the screen is blank. "
                             "Have the scene's main elements on screen at the cut (already in place, or moving in from where the old ones were), or bring it in with a transition that moves both.")
        out.append({"from": A["id"], "to": B["id"], "at": s, "transition": typ, "content": [k for k in strong if k in CONTENT], "motion": [k for k in strong if k in MOTION],
                    "strong": strong, "weak": weak, "notes": notes, "eye_jump": round(jump, 3),
                    "declared_none": decl.get("why") if none else None, "starts_empty": empty,
                    "ok": (bool(strong) and not empty) or (none and bool(decl.get("why")))})
    return out


def empty_runs(c, least=6):
    """Stretches where a shot shows nothing but its background (carried elements count as something): [(shot id, first local frame, last)]."""
    out = []; carry = c.get("carry")
    for sh in c["shots"]:
        run = None
        for f in range(sh["dur"]):
            area = sum(d["area"] * d["alpha"] for d in drawn(c, sh, f))
            if carry:
                area += 4 * sum(d["area"] * d["alpha"] for d in drawn(c, carry, sh["start"] + f))
            if area < 0.004:
                run = [f, f] if run is None else [run[0], f]
            else:
                if run and run[1] - run[0] + 1 >= least:
                    out.append((sh["id"], run[0], run[1]))
                run = None
        if run and run[1] - run[0] + 1 >= least:
            out.append((sh["id"], run[0], run[1]))
    return out


def content_need(c):
    """How many of a video's scene changes must carry content: the share three quarters of the library's videos reach
    (meta.links.content_share overrides it), and never fewer than one."""
    n = len(c.get("links") or [])
    share = (c.get("link_rules") or {}).get("content_share")
    if share is None:
        share = library().get("content_share_p25", 0.12)
    return (0 if share <= 0 or n == 0 else max(1, math.ceil(n * share - 1e-9))), share


def library():
    return (kb_eases().get("defaults") or {}).get("links") or {}


def report(c):
    L = c.get("links") or []
    if not L:
        return []
    out = ["  scene links (what carries from each shot into the next):"]
    for l in L:
        head = f"    {l['from']} -> {l['to']} at frame {l['at']} ({l['transition']}): "
        also = f"  | also: {', '.join(l['weak'])}" if l["weak"] else ""
        if l["content"]:
            out.append(head + "CONTENT " + "; ".join(l["content"]) + ("; motion: " + "; ".join(l["motion"]) if l["motion"] else "") + also)
        elif l["motion"]:
            out.append(head + "motion only: " + "; ".join(l["motion"]) + also)
        elif l["declared_none"]:
            out.append(head + f"no link, on purpose ({l['declared_none']})" + also)
        else:
            out.append(head + "NOT LINKED" + (f" (only: {', '.join(l['weak'])})" if l["weak"] else " (nothing carries across)"))
        for n in l["notes"]:
            out.append("        " + n)
    for sid, f0, f1 in empty_runs(c):
        c["warnings"].append(f"{sid}: nothing but the background for local frames {f0}-{f1} ({(f1 - f0 + 1) / c['fps']:.2f} s). A scene change into an empty frame carries nothing: bring something in sooner.")
    n = len(L); ct = sum(1 for l in L if l["content"]); mo = sum(1 for l in L if l["motion"] and not l["content"]); no = n - ct - mo
    need, share = content_need(c); lib = library()
    line = f"    {ct} of {n} scene changes carry content, {mo} are linked by motion only, {no} have no link. Needed: content on at least {need}"
    if lib:
        line += (f". Library: content on {lib.get('content_share_median', 0) * 100:.0f} % of scene changes (middle half of the videos {lib.get('content_share_p25', 0) * 100:.0f} to "
                 f"{lib.get('content_share_p75', 0) * 100:.0f} %), no link at all on {lib.get('none_share_median', 0) * 100:.0f} %")
    out.append(line)
    return out


def gate(cs):
    """Stop a build whose scene changes are not linked."""
    bad = []
    for c in cs:
        L = c.get("links") or []
        for l in L:
            if not l["ok"]:
                bad.append(f"{l['from']} -> {l['to']} ({c['format']}) " + ("cuts into an empty scene" if l.get("starts_empty") else "has no link") + (": " + l["notes"][-1] if l["notes"] and "needs" in l["notes"][-1] else ""))
        need, share = content_need(c); ct = sum(1 for l in L if l["content"])
        if ct < need:
            bad.append(f"{c['format']}: {ct} of {len(L)} scene changes carry content from one shot into the next; at least {need} must (a push, zoom, whip or overlap "
                       f"moves between shots but carries nothing)")
    if bad:
        raise SpecError("scene links: " + "; ".join(bad) + '. Link scenes the way the reference videos do: a real element of the old scene (a card, a panel, a line: not a dot) moves or '
                        'changes into an element of the new one (match_cut, "carry" with a path), a shape grows into the next background, or the camera travels '
                        '(whip, push, zoom, overlap) with the new scene already on screen; or mark a hard break on purpose in the shot\'s "out": {"type": "cut", "link": "none", "why": "..."}. See references/build.md, Scene links.')

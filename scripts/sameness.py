"""sameness.py: do the scenes of a storyboard share one layout?

The user's test of a storyboard (2026-12-19): "every scene looks the same layout". Numbers on motion, links and voice all
passed on that storyboard, so layout needs its own measure.

A scene's layout is where its edges are: the still is cut into a coarse grid and each cell holds how much edge it has
(text, cards, pictures, shapes). Two scenes with the title, the card, the picture and the caption in the same places
get nearly the same grid, whatever the background or the words. The measure is compared with pairs of scenes from the
reference videos (`calibrate` writes Knowledge/layout.json), so "the same" means "more alike than reference scenes are".

  python sameness.py calibrate                 # from the intake frames of the reference videos -> Knowledge/layout.json
  python sameness.py <project>                 # the project's storyboard stills -> table, and the scenes that repeat
"""
import json, sys
from pathlib import Path
import numpy as np
from PIL import Image

COLS = 16


def signature(path):
    im = Image.open(path).convert("L"); w = 192; h = max(32, round(w * im.height / im.width)); im = im.resize((w, h), Image.BILINEAR)
    a = np.asarray(im, np.float32) / 255.0
    gy, gx = np.gradient(a); e = np.hypot(gx, gy)
    rows = max(4, round(COLS * h / w)); ys = np.linspace(0, h, rows + 1).astype(int); xs = np.linspace(0, w, COLS + 1).astype(int)
    g = np.array([[e[ys[r]:ys[r + 1], xs[c]:xs[c + 1]].mean() for c in range(COLS)] for r in range(rows)])
    g = np.sqrt(g); g = g - g.mean(); n = np.linalg.norm(g)
    return g / n if n > 1e-6 else g


def alike(a, b):
    """-1 .. 1: how alike two layouts are (1 = edges in the same places)."""
    if a.shape != b.shape:
        return 0.0
    return float((a * b).sum())


def limits():
    try:
        from mva_common import know_file                      # this PC's Knowledge folder, else the snapshot packed with the skill
        return json.loads(Path(know_file("layout.json")).read_text(encoding="utf-8"))
    except Exception:
        return {"same_above": 0.62, "neighbours_alike_share": 0.12, "source": "default (not calibrated on this PC)"}


def measure(stills, ids=None):
    """stills: one picture per scene, in order. -> {"pairs", "same_share", "groups", ...}"""
    L = limits(); T = L["same_above"]
    ids = ids or [Path(p).stem for p in stills]; S = [signature(p) for p in stills]; n = len(S)
    nb = [round(alike(S[i], S[i + 1]), 2) for i in range(n - 1)]
    M = np.array([[alike(S[i], S[j]) for j in range(n)] for i in range(n)])
    # groups: a scene joins the layout whose first scene it is alike to (no chains: A like B and B like C does not make A like C)
    heads = []; member = {}
    for i in range(n):
        best = max(heads, key=lambda h: M[i, h], default=None)
        if best is not None and M[i, best] > T:
            member[best].append(i)
        else:
            heads.append(i); member[i] = [i]
    groups = sorted(([ids[i] for i in g] for g in member.values() if len(g) > 1), key=len, reverse=True)
    same_nb = sum(1 for v in nb if v > T)
    return {"scenes": n, "limit": T, "library_share": L["neighbours_alike_share"], "source": L.get("source", ""),
            "median_alike": round(float(np.median(nb)), 2) if nb else 0.0, "library_median": L.get("median", 0.21), "library_p75": L.get("p75", 0.4),
            "neighbours": [{"a": ids[i], "b": ids[i + 1], "alike": nb[i], "same": nb[i] > T} for i in range(n - 1)],
            "neighbours_same": same_nb, "neighbours_same_share": round(same_nb / max(1, n - 1), 2),
            "layouts": n - sum(len(g) - 1 for g in groups), "groups": groups,
            "biggest_group_share": round(len(groups[0]) / n, 2) if groups else round(1 / max(1, n), 2)}


def verdict(m):
    """One plain sentence, and whether it is a warning."""
    big = m["groups"][0] if m["groups"] else []
    bad = m["scenes"] >= 5 and (m["biggest_group_share"] > 0.34 or m["neighbours_same_share"] >= 0.25 or m["median_alike"] > m["library_p75"])
    s = (f"{m['layouts']} different layouts in {m['scenes']} scenes; {m['neighbours_same']} of {m['scenes'] - 1} scene changes keep the same layout "
         f"(reference videos: about {round(m['library_share'] * 100)} in 100); a scene is {m['median_alike']:.2f} alike to the next one on a scale of 0 to 1 "
         f"(reference videos: {m['library_median']:.2f}, and three in four are under {m['library_p75']:.2f})")
    if big:
        s += f"; the most repeated layout is used by {len(big)} scenes ({', '.join(big[:12])}{'...' if len(big) > 12 else ''})"
    if bad:
        s += (". Too alike: the viewer sees one template with new words. Change where things are and how big they are from scene to scene "
              "(full-frame object, centred type, split, a row of cards, a close-up of one part, an object scene with no card), "
              "and keep fixed elements (logo, presenter, captions) small")
    return s + ".", bad


def calibrate():
    """Pairs of sampled frames inside each reference video (8 % of the video apart, so nearly always different scenes)."""
    from mva_common import ROOT
    K = Path(ROOT) / "Knowledge"; cat = {r["id"]: r for r in json.loads((K / "_intake" / "catalog.json").read_text(encoding="utf-8"))}
    by = {}; allv = []
    for i, r in cat.items():
        if r["look"] in ("reel", "live"):
            continue
        fs = sorted((K / "_intake" / "frames" / i).glob("*.jpg"))
        if len(fs) < 6:
            continue
        S = [signature(f) for f in fs]
        v = [alike(S[k], S[k + 1]) for k in range(len(S) - 1)]
        by.setdefault(r["look"], []).extend(v); allv.extend(v)
    a = np.array(allv); T = round(float(np.percentile(a, 90)), 2)
    out = {"same_above": T, "neighbours_alike_share": round(float((a > T).mean()), 3), "pairs": int(a.size), "videos": len(cat),
           "median": round(float(np.median(a)), 2), "p75": round(float(np.percentile(a, 75)), 2), "p95": round(float(np.percentile(a, 95)), 2),
           "by_look": {k: {"median": round(float(np.median(v)), 2), "p90": round(float(np.percentile(v, 90)), 2), "pairs": len(v)} for k, v in sorted(by.items())},
           "source": f"{a.size} pairs of frames from {len(cat)} reference videos (Knowledge/_intake), frames 8 % of the video apart"}
    (K / "layout.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))


def project(name):
    from mva_common import ROOT
    d = Path(name) if Path(name).exists() else Path(ROOT) / "Projects" / name
    st = sorted(p for p in (d / "storyboard").glob("[SM][0-9]*.jpg") if "_out" not in p.stem)
    m = measure(st); print(verdict(m)[0])
    print("  " + "  ".join(f"{x['a']}>{x['b']} {x['alike']:.2f}{'*' if x['same'] else ''}" for x in m["neighbours"]))
    return m


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent))
    calibrate() if sys.argv[1] == "calibrate" else project(sys.argv[1])

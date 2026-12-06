"""life.py: is the video alive or rigid? The same pass-1 measures as on the reference videos, on a project's own picture.

  build.py life <project> [--style 01]   draw the prototype video, measure it, compare with the library's videos of that
                                         style (default: the SaaS UI folder), and list the scenes that stand still
                                         -> <project>/storyboard/life.md
  python life.py --library               rebuild Knowledge/life.json from the analysed videos (after new videos)

What is measured, per video and per scene: picture events per second (something new starts moving), whole-frame moves
per minute (camera and transition moves), the share of fully still frames, the longest still stretch, the longest wait
between two events. These are the numbers that separate the strong videos from the weak ones most clearly. They say
how much moves and how often, not whether the design is good: look at the frames as well.
"""
import statistics as st, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
from mva_common import KNOW, know_file, jdump, jload, log, probe, tc

# key, label, which side is the rigid one, digits
ROWS = [("events_per_s", "picture events per second", "low", 2), ("camera_moves_per_min", "whole-frame moves per minute (camera, transitions)", "low", 1),
        ("scene_changes_per_min", "scene changes per minute", "low", 1), ("still_share", "share of fully still frames", "high", 3),
        ("longest_still_s", "longest still stretch (s)", "high", 2), ("event_gap_max_s", "longest wait between two events (s)", "high", 2)]


def numbers(pc, cams, trans, dur):
    return {"events_per_s": pc.get("events_per_s"), "camera_moves_per_min": sum(1 for c in cams if c["kind"] == "camera move") / dur * 60,
            "scene_changes_per_min": len(trans) / dur * 60, "still_share": pc.get("dead_share"), "longest_still_s": pc.get("longest_still_s"),
            "event_gap_max_s": pc.get("event_gap_max_s")}


def library():
    import kb
    by = {}
    for d in kb.load():
        if d["_role"] != "strong" or d.get("_dup_of"):
            continue
        m = numbers(d["pacing"], d["camera_moves"], d["transitions"], d["specs"]["duration"])
        for k in ("All styles", d["meta"].get("category", "")):
            by.setdefault(k, []).append(m)
    out = {"built": time.strftime("%Y-%m-%d %H:%M"), "styles": {}}
    for k, ms in sorted(by.items()):
        o = {"videos": len(ms)}
        for key, *_ in ROWS:
            v = sorted(x[key] for x in ms if x[key] is not None)
            q = st.quantiles(v, n=4) if len(v) >= 4 else [v[0], st.median(v), v[-1]]
            o[key] = [round(q[0], 3), round(st.median(v), 3), round(q[2], 3)]
        out["styles"][k] = o
    jdump(KNOW / "life.json", out)
    log(f"life.json: {len(out['styles'])} styles -> {KNOW / 'life.json'}")


def run_lengths(mask):
    best = cur = 0
    for v in mask:
        cur = cur + 1 if v else 0; best = max(best, cur)
    return best


def measure(proj, c):
    import shots, scenes, proto as PR
    proj = Path(proj); out = proj / "storyboard"; out.mkdir(exist_ok=True)
    PR.build_html(proj, c)
    mp4 = PR.video(proj, c, out / "_life.mp4", blur=False); raw = out / "_life.raw"
    info = probe(mp4); fps = info["fps"]
    a = shots.measure(mp4, info, store=str(raw)); sh = scenes.analyse(a, fps)
    for f in (raw, mp4):
        try:
            f.unlink()
        except OSError:
            pass
    return a, sh, fps


def report(proj, c, style=None):
    lib = jload(know_file("life.json")) or {}
    styles = lib.get("styles") or {}
    name = next((k for k in styles if style and k.lower().startswith(str(style).lower())), None) or next((k for k in styles if k.startswith("01")), None) or "All styles"
    ref = styles.get(name)
    a, sh, fps = measure(proj, c)
    act = np.asarray(a["act"], float); n = len(act); dur = n / fps; pc = sh["pacing"]
    mine = numbers(pc, sh["camera_moves"], sh["transitions"], dur)
    L = [f"# Is it alive? {c['name']}", "", time.strftime("%Y-%m-%d %H:%M"), "",
         f"Measured on the prototype picture ({n} frames, {dur:.1f} s) with the same first-pass measures as the reference videos. Compared with: {name}" + (f" ({ref['videos']} videos)." if ref else " (no library numbers found)."),
         "A clean render is stiller than a filmed or compressed one, so read small differences generously.", "",
         "| measure | this video | library: middle half (median) | reading |", "|---|---|---|---|"]
    rigid = []
    for key, label, side, nd in ROWS:
        v = mine[key]; q = (ref or {}).get(key)
        if v is None or not q:
            L.append(f"| {label} | {'-' if v is None else round(v, nd)} | - | |"); continue
        lo, md, hi = q
        if (side == "low" and v < lo) or (side == "high" and v > hi):
            word = "**rigid side**: " + ("less happens than in three quarters of the library" if side == "low" else "stiller than three quarters of the library"); rigid.append(label)
        elif (side == "low" and v > hi) or (side == "high" and v < lo):
            word = "livelier than most"
        else:
            word = "in the usual range"
        L.append(f"| {label} | {round(v, nd)} | {round(lo, nd)} to {round(hi, nd)} ({round(md, nd)}) | {word} |")
    # per scene
    dead = act <= pc["dead_thr"]; ev = np.array([e["frame"] for e in sh["events"]] or [-1])
    cams = [(x["start"], x["end"]) for x in sh["camera_moves"] if x["kind"] == "camera move"]
    q_ev = (ref or {}).get("events_per_s", [0.6, 0.9, 1.2])[0]
    L += ["", "## Scene by scene", "", "| scene | length | events per second | whole-frame moves | still frames | longest still | reading |", "|---|---|---|---|---|---|---|"]
    stiff = []
    for s in c["shots"]:
        x, y = s["start"], min(n, s["start"] + s["frames"]); ln = max(1, y - x) / fps
        e = int(((ev >= x) & (ev < y)).sum()) / ln; cm = sum(1 for p, q in cams if p < y and q > x)
        ds = float(dead[x:y].mean()) if y > x else 0.0; ls = run_lengths(dead[x:y]) / fps
        why = []
        if ls >= 2.0:
            why.append(f"nothing moves for {ls:.1f} s")
        if ln >= 4.5 and cm == 0:
            why.append("no camera move in a long scene")
        if e < q_ev:
            why.append("few events")
        if why:
            stiff.append(s["id"])
        L.append(f"| {s['id']} {s.get('name') or ''} | {ln:.1f} s | {e:.2f} | {cm} | {ds * 100:.0f} % | {ls:.1f} s | {'**rigid**: ' + '; '.join(why) if why else 'ok'} |")
    L += ["", "## What to do", ""]
    if rigid or stiff:
        if stiff:
            L.append(f"- Rework {', '.join(stiff)}: give each a camera move (push in, travel to the next part) and something new every 2 to 3 seconds (parts arriving one after another, a number counting, a line drawing).")
        if "whole-frame moves per minute (camera, transitions)" in rigid:
            L.append("- Too few whole-frame moves: add `camera` keys (not only `drift`) and link scenes with moves (whip, push, zoom, a camera that travels) instead of plain cuts.")
        if "picture events per second" in rigid:
            L.append("- Too few events: split big groups into parts with their own entrances and a stagger; animate inside the interface (rows, toggles, counters, chart lines).")
        if any(k in rigid for k in ("share of fully still frames", "longest still stretch (s)")):
            L.append("- Too still: move something inside the scene (parts arriving, a number counting, a line drawing, the pointer travelling) and shorten the holds. Do not add camera moves to hide a still scene.")
    else:
        L.append("- The amount of motion is in the range of the library. Still check the frames for the slide look (see SKILL.md).")
    (Path(proj) / "storyboard" / "life.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L[4:]))
    return {"rigid": rigid, "stiff_scenes": stiff, "numbers": mine}


if __name__ == "__main__":
    if "--library" in sys.argv:
        library()
    else:
        print(__doc__)

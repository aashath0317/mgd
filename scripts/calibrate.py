"""Accuracy check: render the calibration clip (every cut, move, easing, sound and word is known), run the analyzer
on it, compare, and write a report. Re-run after any change to the scripts.

  python calibrate.py [--blur] [--keep]      -> Knowledge/_calibration/report.md

--blur also tests a version rendered with motion blur (180-degree shutter)."""
import json, sys, time
from pathlib import Path
import numpy as np

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
from mva_common import WORK, KNOW, jdump, jload, log
import easing, calib_render, mva

LEVELS = (0.1, 0.5, 0.9)


def _t_at(bez, start_ms, dur_ms, level):
    t = np.linspace(0, 1, 2001)
    y = easing.bezier(bez, t)
    i = int(np.argmax(y >= level))
    return start_ms + dur_ms * t[i]


def score(res, truth):
    fps = truth["fps"]; fm = 1000.0 / fps
    R = {"cuts": {}, "transitions": [], "moves": [], "camera": [], "stagger": [], "text": {}, "audio": {}}
    # ---- cuts
    found = res["cuts"]
    hit = [c for c in truth["cuts"] if c in found]
    R["cuts"] = {"truth": truth["cuts"], "found": found, "exact": len(hit), "missed": [c for c in truth["cuts"] if c not in found],
                 "extra": [c for c in found if c not in truth["cuts"]]}
    # ---- transitions
    names = {"hard cut": ("hard cut",), "dissolve": ("dissolve",), "flash cut": ("flash",), "whip pan": ("whip", "push"), "zoom-through": ("zoom",)}
    for t in truth["transitions"]:
        best = None
        for f in res["transitions"]:
            ov = min(t["b"], f["b"]) - max(t["a"], f["a"])
            if ov >= 0 and (best is None or ov > best[0]):
                best = (ov, f)
        f = best[1] if best else None
        ok = bool(f and any(k in f["type_guess"] for k in names[t["type"]]))
        R["transitions"].append({"truth": t["type"], "truth_frames": [t["a"], t["b"]], "found": f["type_guess"] if f else None,
                                 "found_frames": [f["a"], f["b"]] if f else None, "type_ok": ok,
                                 "length_error_frames": None if not f else (f["b"] - f["a"]) - (t["b"] - t["a"])})
    # ---- moves
    for m in truth["moves"]:
        prop = m["property"]
        cand = None
        if prop == "counter":
            for c in res["text"]["counters"]:
                cand = {"fit": c["easing"], "from": c["from"], "to": c["to"], "id": "counter", "kind": "counter"}
        elif prop == "reveal":
            for ln in res["text"]["lines"]:
                if "reveal_easing" in ln and abs(ln["first_frame"] - m["start"]) < 12:
                    cand = {"fit": ln["reveal_easing"], "id": "text line", "kind": ln.get("reveal"), "from": 0, "to": 1}
            if cand is None:
                for s in res["sequences"]:
                    if abs(s["frames"][0] - m["start"]) < 8:
                        cand = {"fit": None, "id": "sequence", "kind": s["direction"], "seq": s}
        else:
            for e in res["moves"]:
                p = e["properties"].get(prop)
                if not p or "bezier" not in p:
                    continue
                d = abs(e["frames"][0] - m["start"])
                if d <= 6 and (cand is None or d < cand["d"]):
                    cand = {"fit": p, "id": e["id"], "kind": e.get("style"), "d": d, "from": p.get("from"), "to": p.get("to"), "el": e}
        row = {"id": m["id"], "property": prop, "truth": f"{m['name']}, start #{m['start']}, {m['frames']} f", "found": bool(cand)}
        if cand and cand.get("fit"):
            f = cand["fit"]
            st_f = f["start_ms"] / fm
            row.update({"element": cand["id"], "style": cand["kind"], "start_error_frames": round(st_f - m["start"], 1),
                        "duration_error_frames": round(f["duration_ms"] / fm - m["frames"], 1),
                        "class": f["class"], "family_ok": easing.family(f["class"]) == easing.family(easing.classify(m["bezier"])) or
                        (easing.family(f["class"]) == "overshoot" and "Back" in m["name"]),
                        "bezier": f["bezier"], "confidence": f.get("confidence")})
            errs = [_t_at(f["bezier"], f["start_ms"], f["duration_ms"], lv) - _t_at(m["bezier"], m["start"] * fm, m["frames"] * fm, lv) for lv in LEVELS]
            row["timing_error_ms_at_10_50_90"] = [round(e) for e in errs]
            row["worst_timing_error_ms"] = round(max(abs(e) for e in errs))
            if prop == "position":
                true_pct = abs(m["to"] - m["from"]) / 1920 * 100
                row["amount"] = f"{f.get('distance_pct_w')} % of width (truth {true_pct:.1f})"
                row["amount_error_pct"] = round(100 * (f.get("distance_pct_w", 0) - true_pct) / true_pct, 1)
            elif prop == "scale":
                a_, b_ = f["from"], f["to"]
                ratio = (b_ / a_) if a_ and abs(a_) > 0.05 else None
                tr = (m["to"] / m["from"]) if m["from"] else None
                row["amount"] = f"{a_} -> {b_} (truth {m['from']} -> {m['to']})"
                if ratio and tr:
                    row["amount_error_pct"] = round(100 * (ratio - tr) / tr, 1)
            elif prop == "rotation":
                row["amount"] = f"{abs(f['delta']):.1f} deg (truth {abs(m['to'] - m['from'])})"
                row["amount_error_pct"] = round(100 * (abs(f["delta"]) - abs(m["to"] - m["from"])) / abs(m["to"] - m["from"]), 1)
            elif prop == "counter":
                row["amount"] = f"{cand['from']} -> {cand['to']} (truth {m['from']} -> {m['to']})"
        elif cand:
            row.update({"element": cand["id"], "style": cand["kind"], "note": "found as a sequence of pieces, no single easing"})
        R["moves"].append(row)
    # ---- camera
    for c in truth["camera"]:
        best = None
        for f in res["camera_moves"]:
            ov = min(c["start"] + c["frames"], f["end"]) - max(c["start"], f["start"])
            if ov > 0 and (best is None or ov > best[0]):
                best = (ov, f)
        f = best[1] if best else None
        tz = c["to"] / c["from"]
        row = {"truth": f"zoom x{tz:.3f}, start #{c['start']}, {c['frames']} f, {c['name']}", "found": bool(f)}
        if f:
            row.update({"zoom": f["zoom"], "zoom_error_pct": round(100 * (f["zoom"] - tz) / tz, 2), "start_error_frames": f["start"] - c["start"] - 1,
                        "duration_error_frames": round(f["dur_ms"] / fm - c["frames"], 1), "kind": f["kind"]})
            if f.get("easing"):
                row["class"] = f["easing"]["class"]; row["family_ok"] = easing.family(f["easing"]["class"]) == easing.family(easing.classify(c["bezier"]))
                row["bezier"] = f["easing"]["bezier"]
        R["camera"].append(row)
    # ---- stagger
    for s in truth["stagger"]:
        g = max(res["stagger_groups"], key=lambda g: g["count"], default=None)
        R["stagger"].append({"truth": f"{s['count']} elements, {s['gap_ms']} ms apart, {s['order']}", "found": bool(g),
                             **({"count": g["count"], "gap_ms": g["stagger_ms"], "order": g["order"], "even": g["even"]} if g else {})})
    # ---- animation on 2s
    on2 = [m for m in truth["moves"] if m.get("on", 1) > 1]
    if on2:
        b = [x for x in res["bursts"] if x["start"] <= on2[0]["start"] + 6 <= x["end"]]
        R["on_2s"] = {"truth": on2[0]["on"], "found_in_burst": b[0]["on"] if b else None,
                      "found_in_move": next((r_["class"] for r_ in R["moves"] if r_["id"] == on2[0]["id"] and "class" in r_), None)}
    # ---- text
    want = ["Close cases faster", "Sophia Bennet", "Ethan Brooks", "Medical report", "100%"]
    got = [ln["text"] for ln in res["text"]["lines"]]
    R["text"] = {"wanted": want, "read": [w for w in want if any(w.lower().replace(" ", "") in g.lower().replace(" ", "") for g in got)], "lines_found": len(got),
                 "close": [w for w in want if any(__import__("difflib").SequenceMatcher(None, w.lower(), g.lower()).ratio() > 0.85 for g in got)],
                 "all_read": got[:30]}
    # ---- audio
    ta = truth["audio"]; au = res.get("audio") or {}
    if au and not au.get("none"):
        A = {}
        b = au["beat"]
        A["bpm"] = {"truth": ta["bpm"], "found": b.get("bpm"), "from_grid": b.get("bpm_from_grid")}
        tb = np.array(ta["beats"]); fb = np.array(b.get("beats", []))
        if len(fb):
            off = np.array([fb[np.argmin(np.abs(fb - t))] - t for t in tb if t < fb[-1]])
            A["beat_grid_offset_ms"] = {"median": round(float(np.median(off)) * 1000, 1), "worst": round(float(np.max(np.abs(off))) * 1000, 1)}
        hits = au["sfx"]["hits"]
        rows, used = [], set()
        fam = {"whoosh": ("whoosh",), "pop": ("pop",), "click": ("click", "tick", "blip"), "tick": ("click", "tick", "blip"), "impact": ("impact",), "riser": ("riser",)}
        for s in sorted(ta["sfx"], key=lambda x: x["t"]):
            j = min(range(len(hits)), key=lambda i: abs(hits[i]["t"] - s["t"]), default=None)
            if j is not None and abs(hits[j]["t"] - s["t"]) <= 0.12:
                used.add(j)
                rows.append({"truth": s["type"], "t": s["t"], "found_t": hits[j]["t"], "error_ms": round((hits[j]["t"] - s["t"]) * 1000), "kind": hits[j]["kind"],
                             "kind_ok": any(k in hits[j]["kind"] for k in fam[s["type"]]), "truth_offset_ms": s["offset_ms"]})
            else:
                rows.append({"truth": s["type"], "t": s["t"], "found_t": None})
        errs = [abs(r_["error_ms"]) for r_ in rows if r_.get("found_t") is not None]
        A["sfx"] = {"rows": rows, "found": len(errs), "of": len(rows), "extra_hits": len(hits) - len(used), "median_error_ms": float(np.median(errs)) if errs else None,
                    "worst_error_ms": max(errs) if errs else None, "kind_right": sum(1 for r_ in rows if r_.get("kind_ok"))}
        pairs = {p["sfx_t"]: p for p in (res["sync"].get("sfx_vs_picture") or {}).get("pairs", [])}
        offs = []
        for r_ in rows:
            p = pairs.get(r_.get("found_t"))
            if p:
                offs.append({"truth_ms": r_["truth_offset_ms"], "found_ms": p["offset_ms"], "error_ms": round(p["offset_ms"] - r_["truth_offset_ms"])})
        A["sfx_vs_picture"] = {"rows": offs, "worst_error_ms": max((abs(o["error_ms"]) for o in offs), default=None)}
        if ta.get("vo"):
            d = au.get("ducking") or {}
            sp = au.get("speech", {})
            tw = [w.strip(".").lower() for w in ta["vo"]["text"].split()]
            gw = [w["word"].strip(".,").lower() for w in sp.get("words", [])]
            A["voice"] = {"truth_text": ta["vo"]["text"], "heard": sp.get("text"), "words_right": sum(1 for w in tw if w in gw), "words": len(tw),
                          "language": sp.get("language"), "duck_truth_db": ta["vo"]["duck_db"], "duck_found_db": d.get("music_under_voice_db"),
                          "attack_truth_ms": ta["vo"]["attack_s"] * 1000, "attack_found_ms": d.get("attack_ms"),
                          "release_truth_ms": ta["vo"]["release_s"] * 1000, "release_found_ms": d.get("release_ms")}
        A["loudness"] = au.get("mix")
        R["audio"] = A
    return R


def report(R, res, title):
    L = [f"## {title}", ""]
    c = R["cuts"]
    L += [f"**Cuts:** {c['exact']} of {len(c['truth'])} found on the exact frame. Missed: {c['missed'] or 'none'}. Extra: {c['extra'] or 'none'}.", "",
          "**Transitions**", "", "| truth | found | type right | length error (frames) |", "|---|---|---|---|"]
    for t in R["transitions"]:
        L.append(f"| {t['truth']} #{t['truth_frames'][0]}-{t['truth_frames'][1]} | {t['found']} #{t['found_frames']} | {'yes' if t['type_ok'] else 'NO'} | {t['length_error_frames']} |")
    L += ["", "**Moves** (timing error = how far apart in time the measured and the true curve reach 10 %, 50 % and 90 % of the travel)", "",
          "| move | property | truth | found | start error (f) | length error (f) | easing family right | worst timing error | amount | confidence |", "|---|---|---|---|---|---|---|---|---|---|"]
    for m in R["moves"]:
        if not m["found"]:
            L.append(f"| {m['id']} | {m['property']} | {m['truth']} | NOT FOUND | | | | | | |"); continue
        if "class" not in m:
            L.append(f"| {m['id']} | {m['property']} | {m['truth']} | {m.get('style')} ({m.get('note')}) | | | | | | |"); continue
        L.append(f"| {m['id']} | {m['property']} | {m['truth']} | {m['class']} {m['bezier']} | {m['start_error_frames']:+} | {m['duration_error_frames']:+} | {'yes' if m['family_ok'] else 'NO'} | "
                 f"{m['worst_timing_error_ms']} ms | {m.get('amount', '')} | {m['confidence']} |")
    L += ["", "**Camera**", "", "| truth | found | zoom error | start error (f) | length error (f) | easing |", "|---|---|---|---|---|---|"]
    for m in R["camera"]:
        L.append(f"| {m['truth']} | {'x%s (%s)' % (m.get('zoom'), m.get('kind')) if m['found'] else 'NOT FOUND'} | {m.get('zoom_error_pct', '')} % | {m.get('start_error_frames', '')} | {m.get('duration_error_frames', '')} | {m.get('class', 'not fitted (drift)')} {'(right)' if m.get('family_ok') else ''} |")
    for s in R["stagger"]:
        L += ["", f"**Stagger:** truth {s['truth']}. Found: " + (f"{s['count']} elements, {s['gap_ms']:.0f} ms apart, {s['order']}, {'even' if s['even'] else 'uneven'}." if s["found"] else "NOT FOUND.")]
    if "on_2s" in R:
        L += ["", f"**Animation on 2s:** truth on {R['on_2s']['truth']}s. Found in the motion burst: on {R['on_2s']['found_in_burst']}s; in the move: {R['on_2s']['found_in_move']}."]
    t = R["text"]
    L += ["", f"**Text (OCR):** read {len(t['read'])} of {len(t['wanted'])} test strings exactly ({', '.join(t['read']) or 'none'}), "
              f"{len(t['close'])} within one or two characters; {t['lines_found']} lines found in total."]
    A = R.get("audio") or {}
    if A:
        s = A["sfx"]
        L += ["", "**Sound**", "",
              f"- Tempo: {A['bpm']['found']} bpm (truth {A['bpm']['truth']}). Beat grid offset: median {A.get('beat_grid_offset_ms', {}).get('median')} ms, worst {A.get('beat_grid_offset_ms', {}).get('worst')} ms.",
              f"- Sound effects: {s['found']} of {s['of']} found, {s['extra_hits']} extra. Start time error: median {s['median_error_ms']} ms, worst {s['worst_error_ms']} ms. Kind named right: {s['kind_right']} of {s['of']}.",
              f"- Sound against picture (lead or lag): worst error {A['sfx_vs_picture']['worst_error_ms']} ms over {len(A['sfx_vs_picture']['rows'])} pairs.", "",
              "| truth | at | found at | error | kind found | kind right |", "|---|---|---|---|---|---|"]
        for r_ in s["rows"]:
            L.append(f"| {r_['truth']} | {r_['t']} s | {r_.get('found_t')} | {r_.get('error_ms', '')} ms | {r_.get('kind', 'MISSED')} | {'yes' if r_.get('kind_ok') else 'no'} |")
        if "voice" in A:
            v = A["voice"]
            L += ["", f"- Voice: heard \"{v['heard']}\" ({v['words_right']} of {v['words']} words right, language {v['language']}).",
                  f"- Ducking: {v['duck_found_db']} dB (truth {v['duck_truth_db']}); attack {v['attack_found_ms']} ms (truth {v['attack_truth_ms']:.0f}); release {v['release_found_ms']} ms (truth {v['release_truth_ms']:.0f}).",
                  f"- Loudness of the mix: {A['loudness']}."]
    L.append("")
    return L


def main(argv):
    out = KNOW / "_calibration"; out.mkdir(parents=True, exist_ok=True)
    cdir = WORK / "calib"
    variants = [("clip", False)] + ([("clip_blur", True)] if "--blur" in argv else [])
    L = ["# Analyzer calibration report", "", time.strftime("Run on %Y-%m-%d %H:%M."),
         "", "The test clip is rendered by `calib_render.py`: 28 seconds, 8 scenes, with known cuts, transitions, moves, easing curves, stagger, camera moves, "
         "sound effects, tempo, voice line and ducking. It is encoded like a YouTube download (H.264 1080p, AAC). The analyzer then measures it blind and "
         "this report compares the two. Synthetic graphics are cleaner than real videos, so read these as best-case numbers.", ""]
    summary = {}
    for tag, blur in variants:
        mp4 = cdir / f"{tag}.mp4"
        if not mp4.exists() or "--render" in argv:
            log("rendering", tag); calib_render.render(cdir, blur=blur, tag=tag)
        truth = jload(cdir / f"{tag}.truth.json")
        t0 = time.time()
        res = mva.analyze(mp4, out=cdir / f"out_{tag}", force=True)
        secs = time.time() - t0
        R = score(res, truth)
        jdump(out / f"score_{tag}.json", R)
        L += report(R, res, "Test clip" + (" with motion blur (180-degree shutter)" if blur else " (no motion blur)"))
        stages = {k: jload(cdir / f"out_{tag}" / "_work" / f"{k}.json", {}).get("_seconds") for k in ("pass1", "motion", "audio", "text", "assets", "colour")}
        L += [f"**Speed:** {secs:.0f} s for {truth['frames'] / truth['fps']:.0f} s of video ({secs / (truth['frames'] / truth['fps']):.1f} s per second of video). "
              f"By stage: {stages}. The sound stage includes loading the models once.", ""]
        summary[tag] = R
    (out / "report.md").write_text("\n".join(L), encoding="utf-8")
    log("report ->", out / "report.md")
    return summary


if __name__ == "__main__":
    main(sys.argv[1:])

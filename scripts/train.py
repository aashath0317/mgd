"""train.py: training mode. Lessons made from the knowledge base, practice rebuilds measured against the reference, quizzes.

  train.py lessons [--only L03,L07] [--repick]   build Training/: one folder per lesson (reference clip, numbers, After Effects
                                                 steps, quiz) and the course page Training/index.html
  train.py candidates [<lesson>] [--n 6]         the most typical examples of a lesson on one sheet, to choose its reference by eye
  train.py pin <lesson> <number>                 keep that candidate as the lesson's reference (stored in Training/pins.json)
  train.py list                                  the lessons with what is done so far
  train.py next                                  the next lesson to do
  train.py show <lesson>                         print one lesson (lesson.md)
  train.py start <lesson> [--reset]              the practice project in After Effects: placeholders at rest, nothing animated
  train.py check <lesson> [render.mp4]           measure a rebuild against the reference. With no file: renders the saved practice
                                                 project (or takes the newest video in the lesson's practice inbox)
  train.py answer <lesson> [--ae]                the worked answer as a browser prototype and video (--ae: also as an After Effects project)
  train.py quiz <lesson> [--answers 2,1,3,4]     print the quiz as JSON; with --answers (1 = first option) mark it and save the result
  train.py calibrate [--only L01,L06]            how exact the check is: every answer and versions with a known mistake are rendered
                                                 and checked -> Knowledge/_calibration/training/report.md

Practice rebuilds are for learning: one short move or scene change, with placeholder shapes. Real projects use the user's own
assets and original designs (build.py).
"""
import json, math, random, re, shutil, subprocess, sys, time
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE / "ae"))
from mva_common import ROOT, KNOW, VIDEO_EXT, log, jdump, jload, slugify, probe, run, tc
import easing as EZ
import practice as PRC
import curriculum as CU

TRAIN = ROOT / "Training"
PIN = TRAIN / "pins.json"                    # {"L06": {"slug": "...", "id": "m012"}}: a reference chosen by hand
GOOD = ("high", "medium")


def lesson_dir(L):
    return TRAIN / "lessons" / f"{L['id']} {slugify(L['title'], 50)}"


def practice_dir(L):
    return TRAIN / "practice" / L["id"]


def get(lid):
    lid = lid.upper()
    if re.fullmatch(r"\d+", lid):
        lid = f"L{int(lid):02d}"
    if lid not in CU.BY_ID:
        raise SystemExit(f"no lesson {lid}: lessons are {CU.LESSONS[0]['id']} to {CU.LESSONS[-1]['id']} (train.py list)")
    return CU.BY_ID[lid]


def target(L):
    t = jload(lesson_dir(L) / "target.json")
    if not t:
        raise SystemExit(f"{L['id']} is not built yet: run `train.py lessons`")
    return t


# ---------------------------------------------------------------- picking the reference example
def _src(d):
    p = Path(d["meta"].get("file") or "")
    return p if p.exists() else None


def _med_bez(bs):
    return [float(np.median([b[i] for b in bs])) for i in range(4)]


def sane(f):
    """A fit whose numbers can be typed into After Effects: no speed of 20 times the average, no handle far outside the range."""
    b = f.get("bezier") or [0, 0, 1, 1]; a = f.get("ae") or EZ.ae_ease(b)
    sx = max(abs(a.get("out_speed_x") or 0), abs(a.get("in_speed_x") or 0))
    return sx <= 9 and -0.6 <= b[1] <= 1.75 and -0.6 <= b[3] <= 1.75


def cand_moves(L, recs):
    pk = L["pick"]; out = []
    for d in recs:
        slots = None
        if pk.get("slot"):
            slots = {s["comes_in_with"]["move"] for s in d["photo_slots"]["slots"] if s.get("comes_in_with") and s["shape"].startswith("circle") and (s.get("glow_or_shadow") or {}).get("kind")}
            if not slots:
                continue
        cuts = d["cuts"]
        for m in d["moves"]:
            st = m.get("style") or ""; P = m.get("properties") or {}
            if slots is not None:
                if m["id"] not in slots or "scale" not in st or not st.startswith("entrance"):
                    continue
            elif pk.get("styles") and st not in pk["styles"]:
                continue
            elif pk.get("style_starts") and not any(st.startswith(s) for s in pk["style_starts"]):
                continue
            if m.get("camera_moving") or (m.get("parts") or 1) != 1 or "rotate" in st or "reveal" in P:
                continue
            prop = pk.get("prop") or m.get("main_property")
            f = P.get(prop)
            if not f or not f.get("bezier") or f.get("confidence") not in GOOD or not sane(f):
                continue
            if pk.get("classes") and f["class"] not in pk["classes"]:
                continue
            lo, hi = pk.get("ms", [200, 2000])
            if not lo <= f["duration_ms"] <= hi:
                continue
            over, ant = f.get("overshoot_pct") or 0, f.get("anticipation_pct") or 0
            if over < pk.get("min_overshoot", 0) or over > pk.get("max_overshoot", 99) or ant < pk.get("min_anticipation", 0) or ant > pk.get("max_anticipation", 99):
                continue
            if pk.get("arc") and not (f.get("path") == "arc" and (f.get("path_bend_pct") or 0) >= pk["arc"] and f.get("direction") in pk["dirs"]):
                continue
            if any(n not in P or (n != "opacity" and (P[n].get("confidence") not in GOOD or not sane(P[n]))) for n in pk.get("need", [])):
                continue
            if not pk.get("min_area", 1.0) <= (m.get("area_pct") or 0) <= 30 or any(m["frames"][0] - 6 <= c <= m["frames"][1] + 6 for c in cuts):
                continue
            if any(not q.get("bezier") for q in P.values()):
                continue
            pen = 0.3 * len(m.get("notes") or []) + (0.15 if f["confidence"] != "high" else 0) + 0.6 * (f.get("hidden_share") or 0) + 8 * (f.get("rmse") or 0)
            pen += 0.3 * sum(1 for n, q in P.items() if n != "opacity" and q is not f and (q.get("confidence") not in GOOD or not sane(q)))   # these are left out of the lesson
            if pk.get("still") and ((P.get("position") or {}).get("distance_pct_w") or 0) > 3.0:
                continue
            if pk.get("min_swing"):                       # the overshoot has to be large enough to see: % of the element's size
                a_, z_ = f.get("from"), f.get("to")
                if not isinstance(a_, (int, float)) or not z_ or over * abs(1 - a_ / z_) < pk["min_swing"]:
                    continue
            if over > pk.get("max_overshoot", 30):
                continue
            if pk.get("min_anticipation"):
                pen -= 0.04 * min(ant, 15)                # a clear pull-back teaches better than a faint one
            if pk.get("min_overshoot"):
                pen -= 0.03 * min(over, 15)
            if pk.get("still") and "position" in P:       # a pop that also travels is a different move
                pen += 0.08 * (P["position"].get("distance_pct_w") or 0)
            out.append({"d": d, "rec": m, "fit": f, "f0": m["frames"][0], "f1": m["frames"][1], "ms": f["duration_ms"], "bez": f["bezier"], "pen": pen})
    return out


def cand_stagger(L, recs):
    out = []
    for d in recs:
        ids = {m["id"]: m for m in d["moves"]}
        for g in d["stagger_groups"]:
            ms = [ids[i] for i in g["members"] if i in ids]
            if not g["style"].startswith(L["pick"]["style"]) or not 3 <= len(ms) <= 6 or not 40 <= g["stagger_ms"] <= 400 or "rotate" in g["style"]:
                continue
            if any(not m.get("properties") or "reveal" in m["properties"] or any(not q.get("bezier") for q in m["properties"].values()) for m in ms):
                continue
            o = PRC.obs_stagger(d, ms)
            f = (o["member"]["props"] or {}).get(o["member"]["main"])
            fm = 1000.0 / d["specs"]["fps"]
            if max(o["gaps_ms"]) - min(o["gaps_ms"]) > 2.01 * fm or min(o["gaps_ms"]) < 0.9 * fm or o["order"] == "mixed" or not f or f["confidence"] not in GOOD or not 240 <= f["duration_ms"] <= 1400:
                continue
            out.append({"d": d, "rec": ms, "f0": o["frames"][0], "f1": o["frames"][1], "ms": o["gap_ms"], "bez": f["bezier"], "pen": 0.2 * abs(len(ms) - 4) + sum(0.1 * len(m.get("notes") or []) + 0.25 * bool(m.get("camera_moving")) for m in ms) + (0 if o["even"] else 0.4)})
    return out


def cand_camera(L, recs):
    out = []
    for d in recs:
        for c in d["camera_moves"]:
            e = c.get("easing") or {}
            if c.get("kind") != "camera move" or c.get("what") != L["pick"]["what"] or not e.get("bezier") or e.get("confidence") not in GOOD:
                continue
            if not 600 <= c["dur_ms"] <= 3600 or not 1.06 <= c["zoom"] <= 1.7 or any(c["start"] - 4 <= x <= c["end"] + 4 for x in d["cuts"]):
                continue
            out.append({"d": d, "rec": c, "f0": c["start"], "f1": c["end"], "ms": c["dur_ms"], "bez": e["bezier"], "pen": 0.15 if e["confidence"] != "high" else 0})
    return out


def cand_transitions(L, recs):
    import links as LK
    pk = L["pick"]; out = []
    for d in recs:
        fps = d["specs"]["fps"]
        for g in LK.merged(d["transitions"], fps):
            o = PRC.obs_transition(d, g)
            if pk.get("types") and not any(t in pk["types"] for t in o["types"]):
                continue
            if pk.get("link") and pk["link"] not in o["strong"] and not pk.get("types"):
                continue
            if not 5 <= o["length"] <= 46:
                continue
            others = [k for k in o["strong"] if k != pk.get("link")]
            pen = 0.25 * len(others)
            if pk.get("link") and pk["link"] not in o["strong"]:
                pen += 0.6
            if pk.get("link") == "element stays on screen":
                pen += abs(o["stay_share"] - 0.25) + (0.6 if o["bg_same"] else 0)        # the scene has to change around the element
            if pk.get("link") == "shape grows into the next background":
                pen += 0 if (o.get("grow") or {}).get("kind") == "shape" else 0.8
            if pk.get("link") == "match on position and size":
                pen += 3 * (1 - ((o.get("match") or {}).get("overlap") or 0)) + (0.5 if o["bg_same"] else 0)
            out.append({"d": d, "rec": g, "f0": o["frames"][0], "f1": o["frames"][1], "ms": o["dur_ms"], "bez": None, "pen": pen})
    return out


def cand_text(L, recs):
    pk = L["pick"]; out = []
    for d in recs:
        for ln in d["text"]["lines"]:
            if ln.get("reveal") != pk["reveal"] or pk["style"] not in (ln.get("reveal_style") or "") or not ln.get("reveal_ms"):
                continue
            if ln.get("conf", 0) < 85 or (ln.get("height_px_1080") or 0) < 44 or not 2 <= ln.get("words", 0) <= 7 or not 240 <= ln["reveal_ms"] <= 1600:
                continue
            if any(ord(ch) > 127 for ch in ln["text"]) or not re.search(r"[A-Za-z]{3}", ln["text"]):
                continue
            f0 = ln.get("change_starts_frame", ln["first_frame"])
            out.append({"d": d, "rec": ln, "f0": f0, "f1": ln["readable_from"], "ms": ln["reveal_ms"], "bez": None, "pen": 0.3 * (ln["height_px_1080"] < 70) + (100 - ln["conf"]) / 100})
    return out


def cand_counter(L, recs):
    out = []
    for d in recs:
        for c in d["text"].get("counters") or []:
            e = c.get("easing") or {}
            if not e.get("bezier") or e.get("confidence") not in GOOD or not 400 <= c["dur_ms"] <= 3200 or abs(c["to"]) <= abs(c["from"]):
                continue
            out.append({"d": d, "rec": c, "f0": c["frames"][0], "f1": c["frames"][1], "ms": c["dur_ms"], "bez": e["bezier"], "pen": 0.15 if e["confidence"] != "high" else 0})
    return out


CAND = {"move": cand_moves, "stagger": cand_stagger, "camera": cand_camera, "transition": cand_transitions, "text": cand_text, "counter": cand_counter}


def ranked(L, recs):
    """Every example that fits the lesson, the most typical first: closest to the median length and curve of all of them."""
    cs = [c for c in CAND[L["kind"]](L, recs) if _src(c["d"])]
    if not cs:
        return [], {}
    med_ms = float(np.median([c["ms"] for c in cs]))
    if L["kind"] in ("move", "stagger"):
        for c in cs:                                      # a move that happens alone is a clearer reference than one in a busy moment
            mine = {id(m) for m in (c["rec"] if isinstance(c["rec"], list) else [c["rec"]])}
            busy = sum(1 for m in c["d"]["moves"] if id(m) not in mine and m["frames"][0] <= c["f1"] + 2 and m["frames"][1] >= c["f0"] - 2 and (m.get("area_pct") or 0) >= 0.3)
            c["pen"] += 0.12 * min(busy, 8); c["busy"] = busy
    bs = [c["bez"] for c in cs if c["bez"]]
    mb = _med_bez(bs) if bs else None
    for c in cs:
        c["score"] = abs(math.log(max(c["ms"], 1) / med_ms)) + (2 * EZ.curve_diff(c["bez"], mb) if c["bez"] and mb else 0) + c["pen"]
    cs.sort(key=lambda c: (round(c["score"], 4), c["d"]["meta"]["slug"], c["f0"]))
    lib = {"examples": len(cs), "videos": len({c["d"]["meta"]["slug"] for c in cs}), "median_ms": round(med_ms), "median_bezier": [round(x, 2) for x in mb] if mb else None}
    return cs, lib


def grab_span(src, info, a, b, height=None, crop=None):
    """Frames a..b of a video as {index: BGR}, by seeking (fast on long videos)."""
    import cv2
    fps = info["fps"]; a = max(0, int(a)); n = int(b) - a + 1
    w, h = info["width"], info["height"]
    buf = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(0, (a - 0.4) / fps):.4f}", "-i", str(src), "-frames:v", str(n), "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True).stdout
    out = {}
    for i in range(min(n, len(buf) // (w * h * 3))):
        f = np.frombuffer(buf[i * w * h * 3:(i + 1) * w * h * 3], np.uint8).reshape(h, w, 3)
        if crop is not None:
            x, y, cw, ch = [int(v) for v in crop]
            f = f[max(0, y):y + ch, max(0, x):x + cw]
        if height:
            f = cv2.resize(f, (max(2, int(round(f.shape[1] * height / f.shape[0]))), height), interpolation=cv2.INTER_AREA)
        out[a + i] = f
    return out


def cmd_candidates(L, n=6):
    """The n most typical examples of a lesson on one sheet, to choose the reference by eye. `train.py pin <lesson> <number>` keeps one."""
    import kb, sheets
    recs = kb.counted(kb.load())
    cs, lib = ranked(L, recs)
    items = []; listing = []
    for k, c in enumerate(cs[:n]):
        d = c["d"]; src = _src(d); info = probe(src); fps = d["specs"]["fps"]
        T = observe(L, c)
        crop = crop_of(T, info) if L["kind"] in ("move", "text") else None
        span = c["f1"] - c["f0"]
        idx = [c["f0"] - 2] + [int(round(c["f0"] + q * span)) for q in (0.12, 0.3, 0.5, 0.75, 1.0)] + [c["f1"] + 5]
        if L["kind"] == "transition" and T.get("pair"):   # the frames either side of the change itself
            a_, b_ = T["pair"]
            idx = [c["f0"] - 2, a_ - 4, a_ - 1, a_, b_, b_ + 2, c["f1"] + 5]
        fr = grab_span(src, info, min(idx), max(idx), height=200, crop=crop)
        for j, i in enumerate(idx):
            if i in fr:
                items.append((fr[i], (f"#{k + 1} {d['_name'][:18]} {tc(c['f0'], fps)} " if j == 0 else "") + f"f{i}"))
        listing.append({"n": k + 1, "slug": d["meta"]["slug"], "name": d["_name"], "f0": int(c["f0"]), "f1": int(c["f1"]), "tc": tc(c["f0"], fps), "ms": round(c["ms"]), "score": round(c["score"], 3),
                        "id": c["rec"].get("id") if isinstance(c["rec"], dict) else None, "busy": c.get("busy")})
    out = TRAIN / "_candidates" / f"{L['id']}.jpg"
    sheets.sheet(items, out, cols=7, width=250, title=f"{L['id']} {L['title']}: {len(cs)} examples fit; the {len(listing)} most typical, one per row")
    jdump(TRAIN / "_candidates" / f"{L['id']}.json", listing)
    for x in listing:
        print(f"  #{x['n']} {x['name']} {x['tc']} frames {x['f0']}-{x['f1']} ({x['ms']} ms, score {x['score']}" + (f", {x['busy']} other moves at the same time" if x["busy"] is not None else "") + ")")
    print(out)
    return listing


def cmd_pin(L, n):
    """Keep candidate n (from the last `candidates` run) as the lesson's reference and rebuild the lesson."""
    import kb
    listing = jload(TRAIN / "_candidates" / f"{L['id']}.json") or []
    x = next((x for x in listing if x["n"] == int(n)), None)
    if not x:
        raise SystemExit(f"no candidate {n} for {L['id']}: run `train.py candidates {L['id']}` first")
    pins = jload(PIN, {}) or {}
    pins[L["id"]] = {"slug": x["slug"], "f0": x["f0"], "id": x["id"], "name": x["name"], "tc": x["tc"]}
    jdump(PIN, pins)
    recs = kb.counted(kb.load())
    D = build_lesson(L, recs, link_shares(recs), repick=True)
    write_course()
    print(f"{L['id']} now uses {D['example']['name']} {D['example']['tc']} (frames {D['example']['f0']}-{D['example']['f1']})")


def _clean(M, raw):
    """Leave out of a reference the properties that were measured badly: a lesson should not teach numbers nobody trusts."""
    out = []
    for n in list(M["props"]):
        q = (raw.get("properties") or {}).get(n) or {}
        if n != "opacity" and n != M["main"] and (q.get("confidence") not in GOOD or not sane(q)):
            M["props"].pop(n); out.append(n)
    if out:
        M["left_out"] = out
    return M


def observe(L, c):
    d = c["d"]; k = L["kind"]
    T = {"move": PRC.obs_move, "stagger": PRC.obs_stagger, "camera": PRC.obs_camera, "transition": PRC.obs_transition, "text": PRC.obs_text, "counter": PRC.obs_counter}[k](d, c["rec"])
    if k == "move":
        _clean(T, c["rec"])
    elif k == "stagger":
        _clean(T["member"], next(m for m in c["rec"] if m.get("id") == T["member"]["id"]))
    return T


# ---------------------------------------------------------------- what a lesson shows
def bz(b):
    return "cubic-bezier(" + ", ".join(f"{x:g}" for x in b) + ")"


def _fit_rows(name, p, fps):
    a = p["ae"]
    rows = [[f"{name}: curve", f"{p['class']}, {bz(p['bezier'])}"], [f"{name}: length", f"{p['duration_ms'] / 1000 * fps:.0f} frames ({p['duration_ms']:.0f} ms)"],
            [f"{name}: After Effects ease", f"first key out {a['out_influence']:.0f} % at {a['out_speed_x']:.1f}x the average speed; last key in {a['in_influence']:.0f} % at {a['in_speed_x']:.1f}x"],
            [f"{name}: half way after", f"{p['half_ms']:.0f} ms"]]
    if (p.get("overshoot_pct") or 0) >= 3:
        rows.append([f"{name}: overshoot", f"{p['overshoot_pct']:.0f} % past the end value"])
    if (p.get("anticipation_pct") or 0) >= 3:
        rows.append([f"{name}: anticipation", f"{p['anticipation_pct']:.0f} % the wrong way first"])
    return rows


def numbers(T):
    fps = T["fps"]; k = T["kind"]; R = []
    if k == "stagger":
        R += [["elements", str(T["count"])], ["gap between starts", f"{T['gap_ms'] / 1000 * fps:.1f} frames ({T['gap_ms']:.0f} ms)"], ["order", T["order"]]]
        T = T["member"]; k = "move"
    if k == "move":
        R.append(["kind", f"{T['what']} ({T['style']})"])
        for name, p in T["props"].items():
            if name == "opacity":
                R.append(["opacity: fade length", f"{p['duration_ms'] / 1000 * fps:.0f} frames ({p['duration_ms']:.0f} ms)"]); continue
            R += _fit_rows(name, p, fps)
            if name == "position" and p.get("distance_pct_w"):
                R.append(["position: travel", f"{p['distance_pct_w'] * 19.2:.0f} px at 1920 wide, {p.get('direction')}" + (f", on an arc (bends {p.get('path_bend_pct'):.0f} % of the travel)" if p.get("path") == "arc" else "")])
            if name == "scale" and p.get("to"):
                R.append(["scale: from -> to", f"{max(0, p['from'] / p['to'] * 100):.0f} % -> 100 %" if T["what"] != "exit" else f"100 % -> {max(0, p['to'] / p['from'] * 100 if p['from'] else 0):.0f} %"])
        if T.get("size_px"):
            R.append(["element size", f"{T['size_px'][0]} x {T['size_px'][1]} px at 1080p"])
        if T.get("left_out"):
            R.append(["left out", f"{', '.join(T['left_out'])} also changes in the reference, but it was measured with low confidence, so it is not part of this lesson"])
    elif k == "camera":
        R += [["move", T["what"]], ["zoom", f"x{T['zoom']} ({(T['zoom'] - 1) * 100:+.0f} %)"], ["pan", f"{T['pan_x_pct']:+.1f} % across, {T['pan_y_pct']:+.1f} % down"], ["length", f"{T['dur_ms'] / 1000 * fps:.0f} frames ({T['dur_ms']:.0f} ms)"]]
        if T.get("easing"):
            R += _fit_rows("zoom", T["easing"], fps)[:1] + _fit_rows("zoom", T["easing"], fps)[2:3]
    elif k == "transition":
        R += [["length", f"{T['length']} frames ({T['dur_ms']:.0f} ms)"], ["type (the analyzer's guess)", ", ".join(dict.fromkeys(T["types"]))],
              ["what carries across (inferred)", ", ".join(T["strong"]) or "nothing strong"], ["weak links", ", ".join(T["weak"]) or "none"],
              ["background colour kept", "yes" if T["bg_same"] else "no"]]
        if T.get("grow"):
            R.append(["the shape fills the frame in", f"{T['grow'].get('frames')} frames, from {T['grow'].get('from_edge') or 'a point at ' + str(T['grow'].get('origin_pct')) + ' % of the frame'}"])
        if T.get("match"):
            R.append(["matched outlines overlap", f"{(T['match'].get('overlap') or 0) * 100:.0f} %"])
        if T.get("stay_share"):
            R.append(["share of the content that stays", f"{T['stay_share'] * 100:.0f} %"])
    elif k == "text":
        R += [["line", f"\"{T['text']}\" ({T['words']} words)"], ["reveal", f"{T['reveal']}, {T['style']}"], ["reveal length", f"{T['reveal_ms'] / 1000 * fps:.0f} frames ({T['reveal_ms']:.0f} ms)"],
              ["text height", f"{T['height_px']} px at 1080p"]]
        if T.get("easing"):
            R.append(["curve of the reveal", str(T["easing"]["class"])])
    elif k == "counter":
        R += [["runs", f"{T['from']:g} -> {T['to']:g}"], ["length", f"{T['dur_ms'] / 1000 * fps:.0f} frames ({T['dur_ms']:.0f} ms)"]]
        if T.get("easing"):
            R += _fit_rows("value", T["easing"], fps)[:1] + _fit_rows("value", T["easing"], fps)[2:3]
    return R


def library_rows(L, lib):
    unit = {"stagger": "gap", "text": "reveal length", "camera": "length", "transition": "length", "counter": "length"}.get(L["kind"], "length")
    R = [["examples that fit this lesson", f"{lib['examples']} in {lib['videos']} videos"], [f"median {unit}", f"{lib['median_ms']} ms ({lib['median_ms'] / 40:.0f} frames at 25 fps)"]]
    if lib.get("median_bezier"):
        b = lib["median_bezier"]; a = EZ.ae_ease(b)
        R += [["median curve", bz(b)], ["median After Effects ease", f"out {a['out_influence']:.0f} %, in {a['in_influence']:.0f} %"]]
    if lib.get("link_share") is not None:
        R.append(["share of all scene changes with this link", f"{lib['link_share'] * 100:.0f} %"])
    return R


# ---------------------------------------------------------------- quiz
FEEL = {"out": "It starts fast and slows down", "in": "It starts slowly and ends fast", "in-out": "It is slow at both ends and fastest in between", "linear": "It runs at one speed",
        "overshoot": "It goes past the end value and comes back"}
LINK_CLASS = {"content": "Content: something of the old scene is still there", "motion": "Motion: the change is one move, but nothing of the old scene remains",
              "weak": "Weak: only a colour or the focus point carries", "none": "None: a hard break"}


def _mc(rng, q, right, wrong, why):
    opts = [right] + [w for w in dict.fromkeys(wrong) if w != right][:3]
    rng.shuffle(opts)
    return {"q": q, "options": opts, "answer": opts.index(right), "why": why}


def make_quiz(L, T, P, lib):
    import links as LK
    rng = random.Random(L["id"]); Q = []
    for q, right, wrong, why in L["quiz"]:
        Q.append(_mc(rng, q, right, wrong, why))
    fps = P["fps"]; k = T["kind"]
    fit = None
    if k == "move":
        fit = T["props"].get(T["main"]) if T["main"] != "opacity" else next((p for n, p in T["props"].items() if n != "opacity"), None)
    elif k == "stagger":
        fit = T["member"]["props"].get(T["member"]["main"])
    elif k in ("camera", "counter"):
        fit = T.get("easing")
    if fit:
        n = max(2, round(fit["duration_ms"] / 1000 * fps)); ms = n * 1000 / fps
        Q.append(_mc(rng, f"The reference move lasts {n} frames at {fps} fps. How long is that?", f"{ms:.0f} ms", [f"{n * 10} ms", f"{ms * 2:.0f} ms", f"{n * 1000 / 60:.0f} ms" if fps != 60 else f"{ms / 2:.0f} ms", f"{n} ms"],
                     f"One frame at {fps} fps lasts {1000 / fps:.0f} ms, so {n} frames last {ms:.0f} ms."))
        fam = EZ.family(fit["class"])
        if fit["class"] == "anticipation":
            right = "It pulls back first, then goes"
        else:
            right = FEEL.get(fam)
        if right:
            Q.append(_mc(rng, f"The measured curve is {bz(fit['bezier'])} ({fit['class']}). What does the move do?", right, [v for v in list(FEEL.values()) + ["It pulls back first, then goes"] if v != right][:4],
                         "In cubic-bezier(x1, y1, x2, y2) time runs along x and progress along y. A first handle that rises steeply means a fast start; a second handle that lies flat at the top means a slow end."))
        a = fit["ae"]
        if fam in ("out", "in") and abs(a["in_influence"] - a["out_influence"]) >= 20:
            big_in = a["in_influence"] > a["out_influence"]
            Q.append(_mc(rng, f"This move has one large influence: {max(a['in_influence'], a['out_influence']):.0f} %. Where do you type it?",
                         "On the last key, as Incoming Velocity" if big_in else "On the first key, as Outgoing Velocity",
                         ["On the first key, as Outgoing Velocity" if big_in else "On the last key, as Incoming Velocity", "On both keys", "In the comp settings"],
                         "Incoming influence on the last key stretches the slow-down; outgoing influence on the first key stretches the slow start."))
    if k == "stagger":
        g, n = P["gap"], P["count"]
        Q.append(_mc(rng, f"{n} elements, each starting {g} frames after the one before. How many frames after the first does the last one start?", f"{(n - 1) * g}", [f"{n * g}", f"{g}", f"{(n + 1) * g}", f"{n}"],
                     f"There are {n - 1} gaps between {n} elements."))
    if k == "transition":
        link = L["pick"].get("link")
        if link:
            cls = "content" if link in LK.CONTENT else "motion" if link in LK.MOTION else "weak"
            Q.append(_mc(rng, f"\"{link.capitalize()}\" is which kind of link?", LINK_CLASS[cls], [v for c, v in LINK_CLASS.items() if c != cls],
                         "Content links are an element that stays, a shape that grows into the next background, and a match on position and size. A build needs at least one of them."))
        Q.append(_mc(rng, f"The reference change takes {T['length']} frames at {T['fps']:g} fps. How long is that?", f"{T['dur_ms']:.0f} ms",
                     [f"{T['length'] * 10} ms", f"{T['dur_ms'] * 2:.0f} ms", f"{T['length']} ms", f"{T['dur_ms'] / 4:.0f} ms"], f"One frame at {T['fps']:g} fps lasts {1000 / T['fps']:.0f} ms."))
    if k == "text":
        w = len(P["words"])
        Q.append(_mc(rng, f"The practice line has {w} words. At the library's median of 720 ms per word, how long should it stay readable?", f"About {w * 0.72:.1f} s", [f"About {w * 0.072:.2f} s", f"About {w * 7.2:.0f} s", "About 0.72 s whatever its length", f"About {w * 0.24:.1f} s"],
                     f"{w} x 720 ms = {w * 720} ms."))
    return Q[:5]


# ---------------------------------------------------------------- lesson files
def cut_clip(src, fps, f0, f1, out, height=540):
    """A clip whose frame 0 is source frame f0 (exact: the seek decodes from the key frame before it)."""
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-ss", f"{max(0, (f0 - 0.4) / fps):.4f}", "-i", str(src), "-frames:v", str(f1 - f0 + 1), "-vf", f"scale=-2:{height}:flags=lanczos",
           "-c:v", "libx264", "-crf", "20", "-preset", "medium", "-g", "1", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(out)]
    subprocess.run(cmd, capture_output=True)
    return out.exists()


def crop_of(T, info, grow=1.9):
    b = T.get("box_pct")
    if not b:
        return None
    w, h = info["width"], info["height"]
    cx, cy = (b[0] + b[2] / 2) / 100 * w, (b[1] + b[3] / 2) / 100 * h
    bw = max(b[2] / 100 * w * grow, w * 0.3); bh = max(b[3] / 100 * h * grow, h * 0.3)
    side = max(bw, bh * 16 / 9); bw, bh = min(w, side), min(h, side * 9 / 16)
    x = min(max(0, cx - bw / 2), w - bw); y = min(max(0, cy - bh / 2), h - bh)
    return (x, y, bw, bh)


def build_lesson(L, recs, link_share, repick=False):
    import sheets
    out = lesson_dir(L); out.mkdir(parents=True, exist_ok=True)
    cs, lib = ranked(L, recs)
    if not cs:
        log(f"{L['id']}: no example in the library fits ({L['title']})"); return None
    pins = jload(PIN, {}) or {}
    old = jload(out / "target.json") or {}
    want = pins.get(L["id"]) or (None if repick else (old.get("example") and {"slug": old["example"]["slug"], "f0": old["example"]["f0"]}))
    pick = None
    if want:
        pick = next((c for c in cs if c["d"]["meta"]["slug"] == want["slug"] and (want.get("f0") is None or c["f0"] == want["f0"]) and (want.get("id") is None or (isinstance(c["rec"], dict) and c["rec"].get("id") == want["id"]))), None)
    if want and not pick and pins.get(L["id"]):
        log(f"{L['id']}: the pinned reference ({want.get('name')} {want.get('tc')}) no longer fits the lesson's filters; using the most typical example instead")
    pick = pick or cs[0]
    d = pick["d"]; fps = d["specs"]["fps"]; src = _src(d); info = probe(src)
    T = observe(L, pick)
    if L["kind"] == "transition" and L["pick"].get("link") in ("shape grows into the next background", "match on position and size", "element stays on screen", "panel wipes in", "camera travels to the next scene") and L["pick"]["link"] not in T["strong"]:
        T["strong"].append(L["pick"]["link"])
    if L["kind"] in ("move", "stagger"):
        for q in (T["member"] if L["kind"] == "stagger" else T)["props"].values():
            q["anticipation_pct"] = 0.0                  # no lesson is about a pull-back, and the two-key recipe does not make one
            if not L["pick"].get("arc"):                 # a slight bend of the path is not what these lessons are about
                q.pop("path", None); q.pop("path_bend_pct", None)
    if L["kind"] == "transition":
        T["lesson_link"] = L["pick"].get("link")
        T["length_judged"] = L["tr"]["type"] not in ("match", "carry")
    same = old.get("example", {}).get("slug") == d["meta"]["slug"] and old.get("example", {}).get("f0") == pick["f0"]
    if same and (old.get("target") or {}).get("rebuilt"):   # what the worked answer measures, from the last calibrate
        T["rebuilt"] = old["target"]["rebuilt"]
    P = CU.plan(L, T, fps)
    if L["pick"].get("link"):
        lib["link_share"] = link_share.get(L["pick"]["link"])
    lead, tail = int(round(0.8 * fps)), int(round(1.2 * fps))
    c0 = max(0, pick["f0"] - lead); c1 = min(int(info["frames_est"]) - 1, pick["f1"] + tail)
    clip = out / "reference.mp4"
    if repick or not clip.exists() or old.get("example", {}).get("slug") != d["meta"]["slug"] or old.get("example", {}).get("f0") != pick["f0"]:
        cut_clip(src, fps, c0, c1, clip)
        span = pick["f1"] - pick["f0"] + 1; every = 1 if span <= 30 else 2 if span <= 70 else 4
        crop = crop_of(T["member"] if L["kind"] == "stagger" else T, info) if L["kind"] in ("move", "text") else None
        if L["kind"] == "stagger":
            crop = None
        sheets.filmstrip(src, info, fps, max(0, pick["f0"] - 2 * every), min(c1, pick["f1"] + 3 * every), out / "reference.jpg", every=every, cols=6, width=320,
                         title=f"{L['id']} {L['title']}: {d['_name']} {tc(pick['f0'], fps)} (frames {pick['f0']}-{pick['f1']})", crop=crop)
    ex = {"slug": d["meta"]["slug"], "name": d["_name"], "year": d["_year"], "category": d["meta"].get("category", ""), "f0": int(pick["f0"]), "f1": int(pick["f1"]), "tc": tc(pick["f0"], fps), "fps": round(fps, 3),
          "file": str(src), "clip_first_frame": int(c0), "clip_frames": int(c1 - c0 + 1)}
    more = []
    for c in cs:
        s = c["d"]["meta"]["slug"]
        if s != ex["slug"] and s not in {m["slug"] for m in more}:
            more.append({"slug": s, "name": c["d"]["_name"], "tc": tc(c["f0"], c["d"]["specs"]["fps"]), "f0": int(c["f0"]), "digest": f"../Knowledge/videos/{s}/digest.md"})
        if len(more) >= 4:
            break
    cal = (jload(TRAIN / "calibration.json", {}) or {}).get(L["id"])
    data = {"id": L["id"], "level": L["level"], "title": L["title"], "kind": L["kind"], "idea": L["idea"], "watch": L["watch"], "example": ex, "target": T, "plan": P, "library": lib,
            "numbers": numbers(T), "library_rows": library_rows(L, lib), "steps": CU.steps(L, P), "quiz": make_quiz(L, T, P, lib), "more": more, "trust": trust_text(L, cal),
            "dir": f"lessons/{out.name}", "built": time.strftime("%Y-%m-%d %H:%M")}
    jdump(out / "target.json", data)
    (out / "lesson.md").write_text(lesson_md(data), encoding="utf-8")
    return data


def trust_text(L, cal):
    if not cal:
        return "The check for this lesson has not been tested yet (train.py calibrate)."
    if cal["grade"] == "measured":
        return f"Checked by measurement. In the accuracy test the worked answer passed ({cal['answer']['ok']} of {cal['answer']['checks']} checks right) and every planted mistake was found ({cal['caught']} of {cal['planted']})."
    rough = {"transition": "Scene changes are measured roughly", "text": "Text is read from letters, so its timing is rough", "counter": "Digits are read from letters, so the timing is rough"}.get(L["kind"])
    if cal["grade"] == "partly" and rough and not cal.get("weak"):
        return (f"Partly checked by measurement. {rough}: lengths are compared with what the lesson's worked answer measures, not with the reference directly. "
                f"In the accuracy test the worked answer passed and {cal['caught']} of {cal['planted']} planted mistakes were found. Also compare the frames by eye (compare.jpg).")
    if cal["grade"] == "partly":
        return (f"Partly checked by measurement. In the accuracy test the worked answer scored {cal['answer']['ok']} of {cal['answer']['checks']} checks right and {cal['caught']} of {cal['planted']} planted mistakes were found"
                + (f"; not reliable here: {', '.join(cal['weak'])}" if cal.get("weak") else "") + ". Also compare the frames by eye (compare.jpg).")
    return "Checked by eye. The measurement is not reliable for this lesson" + (f" (in the accuracy test it did not notice a version that was {', '.join(cal['weak'])})" if cal.get("weak") else "") + ": use compare.jpg and the reference clip."


def lesson_md(D):
    e = D["example"]
    L = [f"# {D['id']} {D['title']}", "", f"Level {D['level']}: {CU.LEVELS[D['level']]}", "", D["idea"], "",
         "## Reference", "", f"{e['name']} ({e['year']}, {e['category']}), {e['tc']}, frames {e['f0']}-{e['f1']} at {e['fps']:g} fps.", "",
         f"- Clip: `reference.mp4` (frame 0 of the clip is frame {e['clip_first_frame']} of the video)", "- Frames: `reference.jpg`", "",
         "## What to watch", ""] + [f"- {w}" for w in D["watch"]] + ["", "## Measured numbers", "", "| | this example |", "|---|---|"] + [f"| {a} | {b} |" for a, b in D["numbers"]]
    L += ["", "| | the library |", "|---|---|"] + [f"| {a} | {b} |" for a, b in D["library_rows"]]
    L += ["", "The curve, the length and the start are a recipe that reproduces the measured motion. The designer's own keyframes may have been different.", "",
          "## Rebuild it in After Effects", ""] + [f"{i + 1}. {s}" for i, s in enumerate(D["steps"])]
    L += ["", "## Practice", "", f"- Start: `train.py start {D['id']}` makes the practice project with the placeholders in place.", f"- Check: `train.py check {D['id']}` renders your saved project and measures it against the reference.",
          f"- Stuck: `train.py answer {D['id']}` shows the worked answer.", f"- {D['trust']}", "- Practice rebuilds are for learning. A real project uses your own assets and an original design.", "",
          "## Quiz", ""]
    for i, q in enumerate(D["quiz"]):
        L += [f"{i + 1}. {q['q']}"] + [f"   - {chr(97 + j)}) {o}" for j, o in enumerate(q["options"])] + [""]
    L += ["<details><summary>Answers</summary>", ""] + [f"{i + 1}. {chr(97 + q['answer'])}) {q['options'][q['answer']]}. {q['why']}" for i, q in enumerate(D["quiz"])] + ["", "</details>", ""]
    if D["more"]:
        L += ["## More examples", ""] + [f"- {m['name']} {m['tc']} (frame {m['f0']}): `{m['digest'][3:]}`" for m in D["more"]] + [""]
    return "\n".join(L)


def link_shares(recs):
    import kb
    sc = [l for d in recs for l in kb.scene_changes(d)]
    n = max(1, len(sc)); c = Counter(k for l in sc for k in l["strong"] + l["weak"])
    return {k: v / n for k, v in c.items()}


def cmd_lessons(only=None, repick=False):
    import kb
    recs = kb.counted(kb.load())
    shares = link_shares(recs)
    TRAIN.mkdir(exist_ok=True)
    made = 0
    for L in CU.LESSONS:
        if only and L["id"] not in only:
            continue
        D = build_lesson(L, recs, shares, repick)
        if D:
            made += 1
            log(f"{L['id']} {L['title']}: {D['example']['name']} {D['example']['tc']} ({D['library']['examples']} examples in {D['library']['videos']} videos)")
    write_course()
    print(f"{made} lessons built -> {TRAIN / 'index.html'}")


# ---------------------------------------------------------------- course page and progress
def progress():
    return jload(TRAIN / "progress.json", {}) or {"lessons": {}}


def save_progress(p):
    jdump(TRAIN / "progress.json", p)
    (TRAIN / "progress.js").write_text("window.PROGRESS = " + json.dumps(p, ensure_ascii=True) + ";\n", encoding="utf-8")


def write_course():
    data = []
    for L in CU.LESSONS:
        D = jload(lesson_dir(L) / "target.json")
        if D:
            data.append({k: D[k] for k in ("id", "level", "title", "kind", "idea", "watch", "example", "numbers", "library_rows", "steps", "quiz", "more", "trust", "dir")})
    js = "window.COURSE = " + json.dumps({"levels": CU.LEVELS, "lessons": data, "built": time.strftime("%Y-%m-%d %H:%M")}, ensure_ascii=True).replace("</", "<\\/") + ";\n"
    (TRAIN / "course.js").write_text(js, encoding="utf-8")
    shutil.copy2(HERE / "train" / "course.html", TRAIN / "index.html")
    save_progress(progress())


def status(L, p):
    s = (p["lessons"].get(L["id"]) or {})
    at = s.get("attempts") or []
    best = max((a["score"] for a in at), default=None)
    passed = any(a["passed"] for a in at)
    q = s.get("quiz")
    return {"attempts": len(at), "best": best, "passed": passed, "quiz": f"{q['score']}/{q['of']}" if q else None, "quiz_ok": bool(q and q["score"] >= math.ceil(q["of"] * 0.8))}


def cmd_list():
    p = progress(); lvl = 0
    for L in CU.LESSONS:
        if L["level"] != lvl:
            lvl = L["level"]; print(f"\nLevel {lvl}: {CU.LEVELS[lvl]}")
        s = status(L, p); D = jload(lesson_dir(L) / "target.json")
        ref = f"{D['example']['name']} {D['example']['tc']}" if D else "not built"
        prac = "practice passed" if s["passed"] else (f"practice {s['attempts']} tries, best {s['best']} %" if s["attempts"] else "practice not tried")
        print(f"  {L['id']} {L['title']:<44} {prac:<34} quiz {s['quiz'] or 'not done':<9} ref: {ref}")


def cmd_next():
    p = progress()
    for L in CU.LESSONS:
        s = status(L, p)
        if not (s["passed"] and s["quiz_ok"]):
            todo = [x for x, ok in (("practice rebuild", s["passed"]), ("quiz", s["quiz_ok"])) if not ok]
            print(f"Next: {L['id']} {L['title']} (level {L['level']}). Still to do: {', '.join(todo)}.")
            print(f"Lesson: {lesson_dir(L) / 'lesson.md'}")
            return L
    print("Every lesson has a passed practice rebuild and a passed quiz.")


# ---------------------------------------------------------------- practice: start, answer, check
def write_spec(L, folder, mode, err=None):
    D = target(L)
    folder.mkdir(parents=True, exist_ok=True)
    S = CU.spec(L, D["plan"], mode, err)
    jdump(folder / "motion_spec.json", S)
    return S


def cmd_start(L, reset=False):
    import build as B, aectl
    proj = practice_dir(L)
    aeps = list((proj / "ae").glob("*.aep")) if (proj / "ae").exists() else []
    if aeps and not reset:
        print(f"The practice project for {L['id']} already exists: {aeps[0]}\nOpen it and carry on, or run `train.py start {L['id']} --reset` to start again (the old file is kept in ae/backups).")
        return aeps[0]
    write_spec(L, proj, "starter")
    (proj / "inbox").mkdir(exist_ok=True)
    aep = B.cmd_ae(proj)
    ref = lesson_dir(L) / "reference.mp4"
    try:
        txt = aectl.run_jsx(HERE / "ae" / "practice_reference.jsx", {"clip": str(ref).replace("\\", "/"), "aep": str(aep).replace("\\", "/")}, log=proj / "ae" / "reference-log.txt", timeout=180, quiet=True)
        if "ERROR" in txt:
            print("  note: the reference clip was not added to the project: " + txt.strip().splitlines()[0])
    except Exception as e:
        print(f"  note: the reference clip was not added to the project ({e})")
    print(f"Practice project: {aep}\n  Animate in the comp 'S01 Practice' (transitions: 'S01 Old scene', 'S02 New scene' and the MAIN comp). The comp 'REFERENCE' plays the reference clip.\n"
          f"  Save, then: train.py check {L['id']}")
    return aep


def cmd_answer(L, ae=False):
    import build as B
    proj = practice_dir(L) / "answer"
    write_spec(L, proj, "solution")
    v = B.cmd_proto(proj, video=True)
    print(f"Worked answer: {proj / 'proto' / 'index.html'} (scrub it in a browser) and {v[0]}")
    if ae:
        print(f"After Effects project: {B.cmd_ae(proj)}")
    return v[0]


def _render_practice(L):
    """Render the saved practice project. Parts from an earlier render are thrown away: the project was changed by hand."""
    import build as B
    proj = practice_dir(L)
    shutil.rmtree(proj / "renders" / "_parts", ignore_errors=True)
    return B.cmd_render(proj, quiet=True)


def newest_inbox(L):
    box = practice_dir(L) / "inbox"
    vs = [p for p in box.glob("*") if p.suffix.lower() in VIDEO_EXT] if box.exists() else []
    return max(vs, key=lambda p: p.stat().st_mtime) if vs else None


def measure(video, out):
    import mva
    return mva.analyze(video, out=out, force=True, with_audio=False, quiet=True)


def compare_sheet(D, T, Y, video, out):
    """The reference above the rebuild, at the same times after each one's own start."""
    import sheets
    L = CU.BY_ID[D["id"]]; e = D["example"]; ref = lesson_dir(L) / "reference.mp4"
    if not ref.exists():
        return None
    ri, yi = probe(ref), probe(video)
    r0 = T["frames"][0] - e["clip_first_frame"]; y0 = (Y or {}).get("frames", [D["plan"].get("a", CU.LEAD)])[0]
    span = max(T["frames"][1] - T["frames"][0], 4) / e["fps"] * 1000
    if Y:
        span = max(span, (Y["frames"][1] - Y["frames"][0]) / Y["fps"] * 1000)
    offs = [-80.0] + [span * q for q in (0, 0.1, 0.2, 0.35, 0.5, 0.7, 1.0)] + [span + 200]
    ra = [max(0, min(e["clip_frames"] - 1, int(round(r0 + o / 1000 * e["fps"])))) for o in offs]
    ya = [max(0, min(int(yi["frames_est"]) - 1, int(round(y0 + o / 1000 * yi["fps"])))) for o in offs]
    rf = sheets.grab(ref, ra, ri, height=270); yf = sheets.grab(video, ya, yi, height=270)
    items = [(rf[i], f"reference {o:+.0f} ms") for i, o in zip(ra, offs) if i in rf] + [(yf[i], f"yours {o:+.0f} ms (frame {i})") for i, o in zip(ya, offs) if i in yf]
    return sheets.sheet(items, out, cols=len(offs), width=260, title=f"{D['id']} {D['title']}: reference (top) and your rebuild (bottom), times counted from each one's own start")


def run_check(L, video, out, quiet=False):
    D = target(L); T = D["target"]
    res = measure(video, out / "analysis")
    Y = PRC.find(res, T)
    rows = PRC.compare(T, Y); s = PRC.summary(rows)
    info = res["specs"]
    notes = []
    if abs(info["fps"] - T["fps"]) > 0.5:
        notes.append(f"Your render is {info['fps']:g} fps and the reference {T['fps']:g} fps. Times are compared in milliseconds; frames are counted at your frame rate.")
    if Y and Y.get("frames", [99])[0] < 3:
        notes.append("Your move starts on the first frames of the clip. Leave about 10 still frames first: the start of a move cannot be measured without them.")
    if Y and Y.get("notes"):
        notes += [f"Analyzer note on your render: {n}." for n in Y["notes"][:3]]
    pics = []
    try:
        c = PRC.curves_png(T, Y, out / "curves.png", f"{D['id']} {D['title']}")
        if c:
            pics.append("curves.png")
    except Exception as e:
        notes.append(f"curves.png was not made ({e})")
    try:
        if compare_sheet(D, T, Y, video, out / "compare.jpg"):
            pics.append("compare.jpg")
    except Exception as e:
        notes.append(f"compare.jpg was not made ({e})")
    fx = PRC.fixes(rows)
    R = [f"# {D['id']} {D['title']}: practice check", "", f"Render: `{video}` ({info['width']}x{info['height']}, {info['fps']:g} fps, {info['duration']:.2f} s)", "",
         f"**{s['ok']} of {s['checks']} checks match the reference, {s['close']} are close, {s['off']} are off.** " + ("Passed." if s["passed"] else "Not passed yet."), ""]
    R += PRC.table(rows) + [""]
    if fx:
        R += ["## What to change, largest first", ""] + [f"{i + 1}. {f}" for i, f in enumerate(fx)] + [""]
    if notes:
        R += ["## Notes", ""] + [f"- {n}" for n in notes] + [""]
    R += ["## How to read this", "", "- `ok`: within what the measurement can tell apart. `close`: a small difference. `OFF`: a clear difference. `-`: shown for information.",
          "- Length within 1 frame is ok. Curves are compared as the largest gap between the two progress curves: up to 6 % of the travel is ok, up to 12 % is close.",
          f"- {D['trust']}", "- Pictures: " + (", ".join(f"`{p}`" for p in pics) if pics else "none") + ".", ""]
    (out / "report.md").write_text("\n".join(R), encoding="utf-8")
    jdump(out / "result.json", {"lesson": D["id"], "video": str(video), "summary": s, "rows": rows, "yours": Y, "notes": notes})
    return s, rows, Y, fx


def cmd_check(L, video=None):
    proj = practice_dir(L); proj.mkdir(parents=True, exist_ok=True)
    if video is None:
        box = newest_inbox(L)
        aeps = sorted((proj / "ae").glob("*.aep")) if (proj / "ae").exists() else []
        if box and (not aeps or box.stat().st_mtime > aeps[0].stat().st_mtime):
            video = box
        elif aeps:
            print(f"Rendering the saved practice project ({aeps[0].name}). Unsaved changes in After Effects are not in it.")
            video = _render_practice(L)
        else:
            raise SystemExit(f"Nothing to check for {L['id']}: run `train.py start {L['id']}`, or give a video file, or put one in {proj / 'inbox'}")
    video = Path(video)
    if not video.exists():
        raise SystemExit(f"no such file: {video}")
    n = len(list((proj / "attempts").glob("*/result.json"))) + 1 if (proj / "attempts").exists() else 1
    out = proj / "attempts" / f"{n:02d}"; out.mkdir(parents=True, exist_ok=True)
    s, rows, Y, fx = run_check(L, video, out)
    p = progress(); e = p["lessons"].setdefault(L["id"], {})
    e.setdefault("attempts", []).append({"n": n, "date": time.strftime("%Y-%m-%d %H:%M"), "score": s["score"], "passed": s["passed"], "ok": s["ok"], "close": s["close"], "off": s["off"], "checks": s["checks"],
                                         "report": f"practice/{L['id']}/attempts/{n:02d}/report.md", "fix": fx[:3]})
    save_progress(p)
    print(f"{L['id']} {L['title']}, try {n}: {s['ok']} of {s['checks']} checks match, {s['close']} close, {s['off']} off. {'Passed.' if s['passed'] else 'Not passed yet.'}")
    for x in rows:
        if x["verdict"] in ("off", "close"):
            print(f"  {x['verdict'].upper():<5} {x['part']}, {x['what']}: reference {x['target']}; yours {x['yours']}")
    for i, f in enumerate(fx[:5]):
        print(f"  fix {i + 1}: {f}")
    print(f"Report: {out / 'report.md'}")
    return s


# ---------------------------------------------------------------- quiz
def cmd_quiz(L, answers=None):
    D = target(L); Q = D["quiz"]
    if answers is None:
        print(json.dumps({"lesson": L["id"], "title": L["title"], "questions": [{"n": i + 1, "q": q["q"], "options": q["options"], "answer": q["answer"] + 1, "why": q["why"]} for i, q in enumerate(Q)]}, indent=1, ensure_ascii=False))
        return
    got = [int(x) - 1 for x in re.split(r"[,\s]+", answers.strip()) if x]
    if len(got) != len(Q):
        raise SystemExit(f"{L['id']} has {len(Q)} questions; got {len(got)} answers")
    right = [g == q["answer"] for g, q in zip(got, Q)]
    p = progress(); p["lessons"].setdefault(L["id"], {})["quiz"] = {"score": sum(right), "of": len(Q), "date": time.strftime("%Y-%m-%d %H:%M"), "wrong": [i + 1 for i, r_ in enumerate(right) if not r_]}
    save_progress(p)
    print(f"{L['id']} quiz: {sum(right)} of {len(Q)} right.")
    for i, (r_, q) in enumerate(zip(right, Q)):
        if not r_:
            print(f"  {i + 1}. {q['q']}\n     right answer: {q['options'][q['answer']]}. {q['why']}")


# ---------------------------------------------------------------- how exact is the check
def variants(L, T):
    k = T["kind"]; V = [("answer", {}, None)]
    if k in ("move", "stagger"):
        M = T if k == "move" else T["member"]
        main = [n for n in M["props"] if n != "opacity"]
        if main:
            V.append(("half as long again", {"dur": 1.5}, "length"))
            fit = M["props"][main[0]]
            if EZ.curve_diff(fit["bezier"], CU.LINEAR) >= 0.14:
                V.append(("linear instead of the curve", {"ease": "linear"}, "curve"))
            if (fit.get("overshoot_pct") or 0) >= 5:
                V.append(("no overshoot", {"no_overshoot": True}, "overshoot"))
            if fit.get("path") == "arc":
                V.append(("straight instead of the arc", {"no_arc": True}, "path"))
        if k == "stagger":
            V.append(("twice the gap", {"gap": 2.0}, "gap between starts"))
    elif k == "camera":
        V += [("half as long again", {"dur": 1.5}, "length"), ("half the zoom", {"zoom": 0.5}, "zoom")]
        if T.get("easing") and EZ.curve_diff(T["easing"]["bezier"], CU.LINEAR) >= 0.14:
            V.append(("linear instead of the curve", {"ease": "linear"}, "curve"))
    elif k == "transition":
        V.append(("a plain cut, no link", {"plain": True}, "link"))
        if T.get("length_judged", True):
            V.append(("twice as long", {"dur": 2.0}, "length"))
    elif k == "text":
        V.append(("twice as long", {"dur": 2.0}, "reveal length"))
    elif k == "counter":
        V += [("half as long again", {"dur": 1.5}, "length"), ("linear instead of the curve", {"ease": "linear"}, "curve")]
    return V


def cmd_calibrate(only=None):
    import spec as SP, proto as PR
    base = TRAIN / "_calibration"; cal = jload(TRAIN / "calibration.json", {}) or {}
    rep = KNOW / "_calibration" / "training"; rep.mkdir(parents=True, exist_ok=True)
    for L in CU.LESSONS:
        if only and L["id"] not in only:
            continue
        D = jload(lesson_dir(L) / "target.json")
        if not D:
            continue
        T = D["target"]; res = {"runs": []}
        if T.pop("rebuilt", None) is not None:           # measure the worked answer afresh
            jdump(lesson_dir(L) / "target.json", D)
        flagged0 = {}
        for name, err, expect in variants(L, T):
            proj = base / L["id"] / slugify(name, 30)
            try:
                write_spec(L, proj, "solution", err)
                c = SP.compile_project(proj)
                PR.build_html(proj, c)
                v = PR.video(proj, c)
                s, rows, Y, fx = run_check(L, v, proj / "check", quiet=True)
            except Exception as e:
                res["runs"].append({"variant": name, "error": str(e)[:300]}); log(f"{L['id']} {name}: FAILED {str(e)[:200]}"); continue
            if name == "answer" and Y is not None and T["kind"] in PRC.BASELINE:
                T["rebuilt"] = Y; jdump(lesson_dir(L) / "target.json", D)      # the baseline for the lengths of this lesson
                rows = PRC.compare(T, Y); s = PRC.summary(rows)
            bad = [x for x in rows if x["verdict"] in ("off", "close")]
            if name == "answer":
                flagged0 = {(x["part"], x["what"]): x["verdict"] for x in bad}
            worse = lambda x: flagged0.get((x["part"], x["what"])) is None or (flagged0[(x["part"], x["what"])] == "close" and x["verdict"] == "off")
            hit = [x for x in bad if expect and worse(x) and (expect == x["what"] or (expect == "link" and x["part"] in ("link", "transition", "scene change")) or (expect == "length" and x["what"] in ("length", "fade length", "90 % of the way after")) or expect in x["what"])]
            res["runs"].append({"variant": name, "expect": expect, "found": Y is not None, "summary": s, "caught": bool(hit) if expect else None,
                                "flagged": [f"{x['part']}, {x['what']}: {x['target']} / {x['yours']} ({x['verdict']})" for x in bad]})
            log(f"{L['id']} {name}: {s['ok']}/{s['checks']} ok, {s['close']} close, {s['off']} off" + (f"; planted mistake {'found' if hit else 'MISSED'}" if expect else ""))
        ans = next((r_ for r_ in res["runs"] if r_["variant"] == "answer" and "summary" in r_), None)
        planted = [r_ for r_ in res["runs"] if r_.get("expect")]
        caught = sum(1 for r_ in planted if r_.get("caught"))
        weak = [r_["variant"] for r_ in planted if not r_.get("caught")]
        if ans and ans["summary"]["passed"] and ans["summary"]["off"] == 0 and caught == len(planted) and T["kind"] not in PRC.BASELINE:
            grade = "measured"
        elif ans and ans["found"] and ans["summary"]["off"] <= 1 and caught >= 1:
            grade = "partly"
        else:
            grade = "by eye"
        if ans and ans["summary"]["off"]:
            weak = [f.split(":")[0] for f in ans["flagged"] if "(off)" in f] + weak
        cal[L["id"]] = {"grade": grade, "answer": ans["summary"] if ans else {"ok": 0, "checks": 0}, "planted": len(planted), "caught": caught, "weak": weak, "runs": res["runs"], "date": time.strftime("%Y-%m-%d %H:%M")}
        jdump(TRAIN / "calibration.json", cal)
    R = ["# Training mode: how exact is the practice check", "", time.strftime("%Y-%m-%d %H:%M"), "",
         "For every lesson the worked answer is rendered from the lesson's own numbers and checked like a learner's render. It should pass. "
         "Then versions with one planted mistake are rendered; the check should flag that mistake. The renders come from the browser prototype, which uses the same maths as the After Effects build.", "",
         "| lesson | check | worked answer | planted mistakes found | missed or wrongly flagged |", "|---|---|---|---|---|"]
    tot = Counter()
    for L in CU.LESSONS:
        c = cal.get(L["id"])
        if not c:
            continue
        a = c["answer"]; tot[c["grade"]] += 1; tot["planted"] += c["planted"]; tot["caught"] += c["caught"]
        R.append(f"| {L['id']} {L['title']} | {c['grade']} | {a.get('ok', 0)} of {a.get('checks', 0)} ok, {a.get('close', 0)} close, {a.get('off', 0)} off | {c['caught']} of {c['planted']} | {'; '.join(c['weak']) or '-'} |")
    R += ["", f"Lessons checked by measurement: {tot['measured']}; partly: {tot['partly']}; by eye: {tot['by eye']}. Planted mistakes found: {tot['caught']} of {tot['planted']}.", "", "## Every run", ""]
    for L in CU.LESSONS:
        c = cal.get(L["id"])
        if not c:
            continue
        R += [f"### {L['id']} {L['title']}", ""]
        for r_ in c["runs"]:
            if "error" in r_:
                R.append(f"- {r_['variant']}: could not be rendered or measured ({r_['error']})"); continue
            s = r_["summary"]
            R.append(f"- {r_['variant']}: {s['ok']} of {s['checks']} ok, {s['close']} close, {s['off']} off" + ("" if r_["expect"] is None else f"; planted mistake ({r_['expect']}) {'found' if r_['caught'] else 'MISSED'}")
                     + (f". Flagged: {'; '.join(r_['flagged'][:6])}" if r_["flagged"] else ""))
        R.append("")
    (rep / "report.md").write_text("\n".join(R), encoding="utf-8")
    for L in CU.LESSONS:                                  # the lessons quote the result
        D = jload(lesson_dir(L) / "target.json")
        if D:
            D["trust"] = trust_text(L, cal.get(L["id"])); jdump(lesson_dir(L) / "target.json", D)
            (lesson_dir(L) / "lesson.md").write_text(lesson_md(D), encoding="utf-8")
    write_course()
    print(f"report: {rep / 'report.md'}")
    print(f"by measurement: {tot['measured']}, partly: {tot['partly']}, by eye: {tot['by eye']}; planted mistakes found: {tot['caught']} of {tot['planted']}")


# ---------------------------------------------------------------- entry
def main(argv):
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__); return
    cmd = argv[0]; rest = [a for a in argv[1:] if not a.startswith("--")]
    opt = lambda name: (argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else None)
    rest = [a for a in rest if a != opt("--n")]
    only = opt("--only"); only = [x.strip().upper() for x in only.split(",")] if only else None
    if only:
        rest = [a for a in rest if a.upper() not in only and a != opt("--only")]
    if cmd == "lessons":
        cmd_lessons(only, "--repick" in argv)
    elif cmd == "list":
        cmd_list()
    elif cmd == "next":
        cmd_next()
    elif cmd == "show":
        print((lesson_dir(get(rest[0])) / "lesson.md").read_text(encoding="utf-8"))
    elif cmd == "start":
        cmd_start(get(rest[0]), "--reset" in argv)
    elif cmd == "answer":
        cmd_answer(get(rest[0]), "--ae" in argv)
    elif cmd == "check":
        cmd_check(get(rest[0]), rest[1] if len(rest) > 1 else None)
    elif cmd == "quiz":
        a = opt("--answers")
        cmd_quiz(get([x for x in rest if x != a][0]), a)
    elif cmd == "calibrate":
        cmd_calibrate(only)
    elif cmd == "candidates":
        ls = [get(x) for x in rest] or [L for L in CU.LESSONS if not only or L["id"] in only]
        n = int(opt("--n") or 6)
        for L in ls:
            print(f"{L['id']} {L['title']}"); cmd_candidates(L, n)
    elif cmd == "pin":
        cmd_pin(get(rest[0]), rest[1])
    elif cmd == "page":
        write_course(); print(TRAIN / "index.html")
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])

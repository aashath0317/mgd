"""Motion Video Analyzer: entry point.

  python mva.py setup                              one-time: OCR languages, face model, Demucs weights
  python mva.py analyze <video> [--force] [--no-audio] [--out <dir>]
  python mva.py batch [<folder> ...] [--limit N] [--force]      every video not analysed yet (resumes where it stopped)
  python mva.py index                              rebuild Knowledge/INDEX.md from the analysed videos
  python mva.py links [<slug>] [--force]           what ties each scene to the next, for every analysed video (reads _work/pass1.npz)

Run it with the analyzer's Python (the one `setup.py --python` prints) ...
Each video gets a folder in Knowledge/videos/<slug>/ with analysis.json (every number), digest.md (the numbers in
a form to read), timeline.png and contact sheets. Stages are cached in _work/, so a stopped run continues."""
import json, sys, threading, time, traceback
from pathlib import Path
import numpy as np, cv2

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
from mva_common import CFG, ROOT, WORK, KNOW, VIDEO_EXT, probe, parse_name, frames, sized, jdump, jload, log, r, tc
import shots, scenes, motion, sheets, color, text, assets, audio, speech

VERSION = 3


def _stage(work, name, fn, force=False):
    p = work / f"{name}.json"
    if p.exists() and not force:
        d = jload(p)
        if d.get("_v") == VERSION:
            return d
    t0 = time.time()
    d = fn() or {}
    d["_v"] = VERSION; d["_seconds"] = round(time.time() - t0, 1)
    jdump(p, d)
    return d


def collect(path, info, idxs, height):
    """One decode: the wanted frames at the given height, kept as JPEG bytes."""
    want = set(int(i) for i in idxs)
    if not want:
        return {}
    w, h = sized(info["width"], info["height"], height)
    last = max(want); out = {}
    for i, f in enumerate(frames(path, w, h)):
        if i in want:
            out[i] = cv2.imencode(".jpg", f, [cv2.IMWRITE_JPEG_QUALITY, 88])[1]
        if i >= last:
            break
    return out


def _dec(b):
    return cv2.imdecode(b, cv2.IMREAD_COLOR)


def overlays(a):
    """Things that sit in the same place for most of the video: logo bug, watermark, credit."""
    th = a["thumbs"]
    n = len(th)
    idx = np.linspace(0, n - 1, min(n, 60)).astype(int)
    st = th[idx].astype(np.float32)
    bg = np.array([np.median(np.concatenate([s[0], s[-1], s[:, 0], s[:, -1]])) for s in st])
    content = np.abs(st - bg[:, None, None]) > 22
    presence = content.mean(axis=0)
    stable = (presence > 0.8) & (st.std(axis=0) < 40)
    num, lab, stats, _ = cv2.connectedComponentsWithStats(cv2.dilate(stable.astype(np.uint8), np.ones((3, 3), np.uint8)))
    H, W = th.shape[1:]
    out = []
    for j in range(1, num):
        x, y, w, h, area = stats[j]
        if area < 6 or w * h > 0.2 * W * H:
            continue
        cx, cy = (x + w / 2) / W, (y + h / 2) / H
        where = ("top" if cy < 0.33 else "bottom" if cy > 0.67 else "middle") + "-" + ("left" if cx < 0.33 else "right" if cx > 0.67 else "centre")
        out.append({"where": where, "box_pct": [r(100 * x / W, 1), r(100 * y / H, 1), r(100 * w / W, 1), r(100 * h / H, 1)], "present_share": r(float(presence[y:y + h, x:x + w].max()), 2)})
    return out[:6]


def fingerprint(a):
    """Twelve small difference-hashes along the video: lets later steps spot re-uploads and re-cuts."""
    th = a["thumbs"]; n = len(th)
    hs = []
    for i in np.linspace(0.04 * n, 0.96 * n - 1, 12).astype(int):
        s = cv2.resize(th[i], (9, 8), interpolation=cv2.INTER_AREA)
        bits = (s[:, 1:] > s[:, :-1]).ravel()
        hs.append("%016x" % int("".join("1" if b else "0" for b in bits), 2))
    return hs


def analyze(path, out=None, force=False, with_audio=True, quiet=False, keep_work=False):
    path = Path(path)
    meta = parse_name(path)
    info = probe(path); fps = info["fps"]
    meta["category"] = path.parent.name; meta["library"] = path.parent.parent.name; meta["file"] = str(path)
    out = Path(out) if out else KNOW / "videos" / meta["slug"]
    work = out / "_work"; work.mkdir(parents=True, exist_ok=True)
    (out / "sheets").mkdir(exist_ok=True)
    t_all = time.time()
    say = (lambda *x: None) if quiet else log
    say("analysing", meta["slug"], f"{info['width']}x{info['height']} {fps:.2f}fps {info['duration']:.1f}s")

    # ---- pass 1: per-frame measures, scenes
    p1 = work / "pass1.npz"; graw = work / "gray.raw"
    if p1.exists() and graw.exists() and not force and jload(work / "pass1.json", {}).get("_v") == VERSION:
        a = dict(np.load(p1))
    else:
        t0 = time.time()
        a = shots.measure(path, info, store=str(graw))
        np.savez_compressed(p1, **a)
        jdump(work / "pass1.json", {"_v": VERSION, "_seconds": round(time.time() - t0, 1), "frames": len(a["act"])})
    n = len(a["act"])
    gh, gw = [int(v) for v in a["gray_size"]]
    gray = np.memmap(graw, np.uint8, "r", shape=(n, gh, gw))
    sh = _stage(work, "scenes", lambda: scenes.analyse(a, fps), force)
    say(f"  pass 1: {n} frames, {len(sh['cuts'])} cuts, {len(sh['segments'])} shots, {len(sh['bursts'])} bursts of motion")

    # ---- sound and voice (on the graphics card, at the same time as pass 2 on the processor)
    au, sp, tl = {}, {}, None
    side = {}
    if with_audio and info["audio"]:
        def do_audio():
            x = audio.__dict__["_x"] = __import__("mva_common").audio(path)
            if x is None or len(x) < 2000:
                return {"none": True}
            res, stems, tline = audio.analyse(x)
            audio._stems, audio._tl = stems, tline
            jdump(work / "audio_timeline.json", tline)
            res["speech"] = speech.transcribe(stems["vocals"]) if stems and res["voice"]["present"] else {"has_voiceover": False}
            return res
        def run_audio():
            try:
                side["au"] = _stage(work, "audio", do_audio, force)
            except Exception:
                side["err"] = traceback.format_exc()
        th = threading.Thread(target=run_audio)
        th.start()

    # ---- pass 2: element moves
    mo = _stage(work, "motion", lambda: motion.analyse(path, info, a, sh, fps), force)
    say(f"  pass 2: {len(mo['elements'])} moves, {len(mo['stagger_groups'])} stagger groups")

    if with_audio and info["audio"]:
        th.join()
        if "err" in side:
            raise RuntimeError("sound stage failed: " + side["err"])
        au = side["au"]
        sp = au.get("speech", {})
        tl = jload(work / "audio_timeline.json")
        if tl is not None:
            tl["words"] = sp.get("words", [])
        say(f"  sound: {au.get('mix', {}).get('lufs')} LUFS, {au.get('beat', {}).get('bpm')} bpm, {len(au.get('sfx', {}).get('hits', []))} sound hits, voice: {sp.get('has_voiceover')} {sp.get('language') or ''}")

    # ---- key frames: text, photo slots, colour
    keys = text.pick_keyframes(sh, n, fps)
    lang = "eng"
    have = text.have_langs()
    extra = text.LANG_MAP.get(sp.get("language") or "", None)
    if extra and extra in have:
        lang = f"eng+{extra}"
    box = {}

    def full():
        if "f" not in box:
            w, h = info["width"], info["height"]
            want = set(keys); lastk = max(want) if want else -1
            box["f"] = {}
            for i, f in enumerate(frames(path, w, h)):
                if i in want:
                    box["f"][i] = f.copy()
                if i >= lastk:
                    break
        return box["f"]

    tx = _stage(work, "text", lambda: text.analyse(full(), keys, gray, info, sh, fps, lang, video=path), force)
    ast = _stage(work, "assets", lambda: assets.analyse(full(), keys, info, fps), force)

    def do_colour():
        want = {}
        for s in sh["segments"]:
            L = s["frames"]
            want[s["index"]] = sorted({s["start"] + min(L - 1, int(L * q)) for q in (0.3, 0.6, 0.92)})
        got = collect(path, info, [i for v in want.values() for i in v], 360)
        return color.analyse({k: [_dec(got[i]) for i in v if i in got] for k, v in want.items()}, sh["segments"], a, fps)
    co = _stage(work, "colour", do_colour, force)
    box.clear()
    say(f"  text: {tx['summary']['lines']} lines, photos: {ast['summary']['photo_slots']} slots, colour: {co.get('brand_colour', {}) and co['brand_colour']['hex']}")

    # ---- cross-checks between picture and sound
    cut_t = [c / fps for c in sh["cuts"]]
    move_t = sorted({e["frames"][0] / fps for e in mo["elements"]} | set(cut_t))
    sync = {}
    if au and not au.get("none"):
        sync["cuts_on_beat"] = audio.cuts_on_beat(cut_t, au["beat"]["beats"]) if au.get("beat") else None
        sync["moves_on_beat"] = audio.cuts_on_beat(move_t, au["beat"]["beats"]) if au.get("beat") else None
        sync["sfx_vs_picture"] = audio.pair_with_picture(au["sfx"]["hits"], move_t)
        sync["voice_vs_picture"] = speech.sync(sp, tx["lines"], cut_t, move_t, fps) if sp.get("has_voiceover") else None

    # ---- link photo slots to the move that brings them in
    for s in ast["slots"]:
        best = None
        for e in mo["elements"]:
            b = e.get("rest_box_pct") or e["bbox_pct"]
            if b[0] - 2 <= s["centre_pct"][0] <= b[0] + b[2] + 2 and b[1] - 2 <= s["centre_pct"][1] <= b[1] + b[3] + 2 and e["frames"][0] <= s["frame"]:
                if best is None or e["frames"][0] > best["frames"][0]:
                    best = e
        if best and best.get("kind") == "entrance":
            s["comes_in_with"] = {"move": best["id"], "style": best.get("style"), "frame": best["frames"][0]}

    specs = dict(info); specs["source_note"] = "YouTube download: codec, bitrate and loudness are YouTube's re-encode, not the studio master"
    result = {"analyzer_version": VERSION, "meta": meta, "specs": specs, "pacing": sh["pacing"], "cuts": sh["cuts"], "transitions": sh["transitions"],
              "segments": sh["segments"], "camera_moves": sh["camera_moves"], "holds": sh["holds"], "events": sh["events"], "bursts": sh["bursts"],
              "moves": mo["elements"], "stagger_groups": mo["stagger_groups"], "sequences": mo.get("sequences", []),
              "text": tx, "photo_slots": ast, "colour": co, "audio": {k: v for k, v in au.items() if not k.startswith("_")}, "sync": sync,
              "overlays": overlays(a), "fingerprint": fingerprint(a)}
    import links
    links.annotate(a, result)                             # what carries across each scene change
    result["seconds"] = round(time.time() - t_all, 1)
    jdump(out / "analysis.json", result)
    links.write_md(result, out)

    # ---- pictures: timeline and contact sheets (one decode for all of them)
    made = make_sheets(path, info, fps, a, result, out, tl)
    (out / "digest.md").write_text(digest(result, made), encoding="utf-8")
    if not keep_work:
        try:
            gray._mmap.close()
        except Exception:
            pass
        del gray
        try:
            graw.unlink()
        except OSError:
            pass
    say(f"  done in {time.time() - t_all:.0f}s -> {out}")
    return result


def make_sheets(path, info, fps, a, res, out, tl):
    sdir = out / "sheets"
    for old in sdir.glob("*.jpg"):
        old.unlink()
    made = []
    n = len(a["act"])
    plan = []                                                 # (file, title, [frames], cols, width, crop_pct or None, marks)
    ov = []
    for s in res["segments"]:
        L = s["frames"]
        k = max(2, min(8, int(round(L / fps / 1.5)) + 1))
        ov += [(s["start"] + int(q * (L - 1)), f"S{s['index']}") for q in np.linspace(0.04, 0.96, k)]
    ov = ov[:: max(1, len(ov) // 72 + (1 if len(ov) % 72 and len(ov) > 72 else 0))][:72]
    plan.append(("overview.jpg", "overview: every shot (S = shot number)", [f for f, _ in ov], 8, 232, None, {f: m for f, m in ov}))
    for s in res["segments"]:
        L = s["frames"]
        step = max(1, int(np.ceil(L / 40)))
        plan.append((f"shot_{s['index']:02d}.jpg", f"shot {s['index']}: frames {s['start']}-{s['end']} ({s['dur_s']} s), every {step} frame(s)",
                     list(range(s["start"], s["end"] + 1, step)), 8, 232, None, {}))
    for i, t in enumerate(res["transitions"]):
        if not t["splits"] and not t["type_guess"].startswith("camera"):
            continue
        a0, b0 = max(0, t["a"] - 2), min(n - 1, t["b"] + 2)
        step = max(1, int(np.ceil((b0 - a0 + 1) / 24)))
        marks = {t["cut"]: "CUT"} if t.get("cut") is not None else {}
        plan.append((f"trans_{i:02d}.jpg", f"transition {i} at {tc(t['a'], fps)}: {t['type_guess']} ({t['frames']} frames)", list(range(a0, b0 + 1, step)), 8, 232, None, marks))
    conf = {"high": 3, "medium": 2, "low": 1}
    def score(e):
        p = e["properties"].get(e.get("main_property") or "", {})
        return e["area_pct"] * conf.get(p.get("confidence", "low"), 1) * (1.5 if e.get("kind") == "entrance" else 1)
    top = sorted([e for e in res["moves"] if e.get("kind") != "full-frame change"], key=score, reverse=True)[:14]
    for e in top:
        a0, b0 = max(0, e["frames"][0] - 1), min(n - 1, e["frames"][1] + 2)
        step = max(1, int(np.ceil((b0 - a0 + 1) / 16)))
        plan.append((f"move_{e['id']}.jpg", f"move {e['id']} at {tc(e['frames'][0], fps)}: {e.get('style')}", list(range(a0, b0 + 1, step)), 8, 232, e["bbox_pct"], {}))
    got = collect(path, info, [f for p in plan for f in p[2]], 540)
    for name, title, fr, cols, width, crop, marks in plan:
        items = []
        for f in fr:
            if f not in got:
                continue
            im = _dec(got[f])
            if crop:
                h, w = im.shape[:2]
                x0, y0 = int(max(0, (crop[0] - 3) / 100 * w)), int(max(0, (crop[1] - 3) / 100 * h))
                x1, y1 = int(min(w, (crop[0] + crop[2] + 3) / 100 * w)), int(min(h, (crop[1] + crop[3] + 3) / 100 * h))
                if x1 - x0 > 8 and y1 - y0 > 8:
                    im = im[y0:y1, x0:x1]
            items.append((im, f"#{f} {tc(f, fps)}" + (f" {marks[f]}" if f in marks else "")))
        if crop and items:
            hh, ww = items[0][0].shape[:2]
            width = int(min(360, max(150, 1800 / 8)))
        p = sheets.sheet(items, sdir / name, cols=cols, width=width, title=title)
        if p:
            made.append((name, title))
    try:
        sheets.timeline(a, {"transitions": res["transitions"], "events": res["events"], "holds": res["holds"], "camera_moves": res["camera_moves"]},
                        fps, out / "timeline.png", audio=tl, title=res["meta"]["slug"])
    except Exception as ex:
        log("  timeline failed:", repr(ex)[:120])
    return made


def _ease(p):
    if not p:
        return ""
    ae = p.get("ae", {})
    s = f"{p['class']}, {p.get('frames', '?')}f, bezier({', '.join(str(x) for x in p['bezier'])})"
    if ae:
        s += f", AE out {ae['out_influence']}% @ {ae['out_speed_x']}x / in {ae['in_influence']}% @ {ae['in_speed_x']}x"
    if p.get("overshoot_pct", 0) > 2.5:
        s += f", overshoot {p['overshoot_pct']}%"
    return s + f" [{p.get('confidence', '?')}]"


def digest(res, made):
    """Every number a reader needs, on one page of tables. Written for the model (or person) who writes the breakdown."""
    m, sp_, pc = res["meta"], res["specs"], res["pacing"]
    fps = sp_["fps"]
    L = [f"# Digest: {m['name']}", "",
         f"- file: `{m['file']}`  |  category: {m['category']}  |  date: {m['date']}  |  brand: {m['brand']}",
         f"- {sp_['width']}x{sp_['height']} ({sp_['aspect']}), {fps:.2f} fps, {sp_['duration']:.1f} s, {sp_['vcodec']} {round(sp_['bitrate'] / 1000)} kb/s. {sp_['source_note']}",
         f"- frame N is at N / {fps:.2f} seconds. Times below are m:ss.ff.", "",
         "## Pacing (exact)", "",
         f"- shots: {pc['shots']} ({pc['shots_per_min']}/min), hard cuts: {pc['cuts']}, shot length mean {pc['shot_len_mean_s']} s / median {pc['shot_len_median_s']} s / longest {pc['shot_len_max_s']} s",
         f"- picture events (something starts moving): {pc['events']} = {pc['events_per_s']}/s, median gap {pc['event_gap_median_s']} s, longest gap {pc['event_gap_max_s']} s",
         f"- longest fully still stretch: {pc['longest_still_s']} s (from frame {pc['longest_still_at']}); fully still share {pc['dead_share']}; calm share {pc['calm_share']}",
         f"- frames held inside motion: {pc['held_frame_share']} (animation on {pc['animation_on']}s)", ""]
    if res["overlays"]:
        L += ["Persistent overlays (logo bug / credit): " + "; ".join(f"{o['where']} {o['box_pct']}" for o in res["overlays"]), ""]
    L += ["## Shots", "", "| # | start | length | theme | background | accent | gradient |", "|---|---|---|---|---|---|---|"]
    csegs = {c["segment"]: c for c in res["colour"].get("segments", [])}
    for s in res["segments"]:
        c = csegs.get(s["index"], {})
        g = c.get("gradient")
        L.append(f"| {s['index']} | {tc(s['start'], fps)} (#{s['start']}) | {s['dur_s']} s | {c.get('theme', s['theme'])} | {c.get('background', '')} | {c.get('accent') or ''} | {'%s %s->%s %s deg' % (g['type'], g['from'], g['to'], g['angle_deg']) if g else ''} |")
    L += ["", "## Transitions (frames exact, type is a guess to confirm on the sheet)", "", "| # | at | frames | cut frame | type guess | theme flip | eye jump | notes |", "|---|---|---|---|---|---|---|---|"]
    for i, t in enumerate(res["transitions"]):
        if not t["splits"] and not t["type_guess"].startswith("camera"):
            continue                                            # in-shot changes are in the moves list
        f = t["features"]
        note = ", ".join(f"{k}={v}" for k, v in f.items() if k in ("lead_frames", "tail_frames", "blur_before", "zoom_before", "zoom_after", "cam_zoom", "cam_pan", "blend_resid", "flash_frames") and v not in (None, 0, 0.0, [], 1.0))
        L.append(f"| {i} | {tc(t['a'], fps)} | {t['frames']} | {t['cut'] if t['cut'] is not None else ''} | {t['type_guess']} | {'yes' if t['theme_flip'] else ''} | {t['eye_jump']} | {note} |")
    L += ["", "Eye jump = how far the centre of the picture content moves across the transition, in frame diagonals (0 = same place).", "",
          "## Camera (measured; whole picture moving together)", "", "| at | length | what | zoom | pan x / y % | rotation | easing |", "|---|---|---|---|---|---|---|"]
    for c in res["camera_moves"]:
        L.append(f"| {tc(c['start'], fps)} | {c['dur_ms']:.0f} ms | {c['kind']}: {c['what']} | x{c['zoom']} ({c['zoom_pct_s']}%/s) | {c['pan_x_pct']} / {c['pan_y_pct']} | {c['rot_deg']} deg | {_ease(c.get('easing'))} |")
    drift = [h for h in res["holds"] if abs(h["drift_scale_pct_s"]) > 0.3 or abs(h["drift_x_pct_s"]) > 0.3 or abs(h["drift_y_pct_s"]) > 0.3]
    L += ["", f"Holds: {len(res['holds'])}, of which {sum(1 for h in res['holds'] if h['dead'])} fully still and {len(drift)} drifting "
          f"(median drift {r(float(np.median([abs(h['drift_scale_pct_s']) for h in drift])), 2) if drift else 0} % scale per second)."]
    conf = {"high": 3, "medium": 2, "low": 1}

    def weight(e):
        p = e["properties"].get(e.get("main_property") or "", {})
        return e["area_pct"] * conf.get(p.get("confidence", "low"), 0.5) * (1.5 if e.get("kind") == "entrance" else 1.0) * (0.6 if e["camera_moving"] else 1.0)
    real = [e for e in res["moves"] if e.get("kind") != "full-frame change"]
    shown = sorted(sorted(real, key=weight, reverse=True)[:60], key=lambda e: e["frames"][0])
    kinds = {}
    for e in real:
        kinds[e.get("kind")] = kinds.get(e.get("kind"), 0) + 1
    fams, durs = {}, []
    for e in real:
        p = e["properties"].get(e.get("main_property") or "")
        if p and p.get("confidence") in ("high", "medium"):
            fams[p["class"]] = fams.get(p["class"], 0) + 1
            durs.append(p.get("frames", 0))
    L += ["", f"## Moves ({len(real)} found: {kinds}; the {len(shown)} largest and surest are listed, all are in analysis.json)", "",
          f"Easing classes among the sure ones: {dict(sorted(fams.items(), key=lambda kv: -kv[1]))}. "
          f"Length in frames: median {int(np.median(durs)) if durs else '?'}, middle half {int(np.percentile(durs, 25)) if durs else '?'}-{int(np.percentile(durs, 75)) if durs else '?'}.", "",
          "Start frame is right to about 1 frame; easing confidence in brackets; length and curve go together (see references/ae-ease.md).", "",
          "| id | at | length | what | where x,y,w,h % | main easing | other properties | notes |", "|---|---|---|---|---|---|---|---|"]
    for e in shown:
        mp = e.get("main_property")
        main = e["properties"].get(mp) if mp else e.get("overall")
        others = "; ".join(f"{k}: {v['class']} {v.get('frames', '?')}f" + (f" {v.get('distance_pct_w')}%w {v.get('direction', '')}" if k == "position" else "") for k, v in e["properties"].items() if k != mp)
        extra = ""
        if mp == "position":
            p = e["properties"]["position"]; extra = f" travel {p.get('distance_pct_w')}% of width {p.get('direction')}, {p.get('path')}"
        L.append(f"| {e['id']} | {tc(e['frames'][0], fps)} (#{e['frames'][0]}) | {e['dur_ms']:.0f} ms | {e.get('style') or e.get('kind')} | {e['bbox_pct']} | {(mp or 'overall') + ': ' + _ease(main)}{extra} | {others} | {'; '.join(e['notes'])[:90]}{' camera moving' if e['camera_moving'] else ''} |")
    L += ["", "## Stagger and sequences", ""]
    for g in res["stagger_groups"]:
        L.append(f"- at {g['t']} s: {g['count']} elements ({', '.join(g['members'])}), {g['style']}, gap {g['stagger_ms']:.0f} ms ({g['stagger_frames']} frames), {'even' if g['even'] else 'uneven'}, order: {g['order']}")
    for g in res["sequences"]:
        L.append(f"- at {g['t']} s: {g['what']}, {g['count']} pieces {g['direction']} over {g['dur_ms']:.0f} ms ({', '.join(g['members'])})")
    tx = res["text"]
    L += ["", f"## On-screen text ({tx['summary']['lines']} lines, {tx['summary']['words_total']} words; size levels as % of frame height: {tx['summary']['size_levels_pct_of_height']})", "",
          f"Median time on screen per word: {tx['summary']['median_ms_per_word']} ms. Weights: {tx['summary']['weights']}.", "",
          "| readable from | on screen | text | height % | weight | colour on bg | contrast | comes in |", "|---|---|---|---|---|---|---|---|"]
    seen_t, lines_ = set(), []
    for ln in sorted(tx["lines"], key=lambda l: -l["height_pct"]):          # biggest text first, each wording once
        key = ln["text"].lower()
        if key not in seen_t and len(lines_) < 45:
            seen_t.add(key); lines_.append(ln)
    for ln in sorted(lines_, key=lambda l: l["readable_from"]):
        L.append(f"| {tc(ln['readable_from'], fps)} | {ln['on_screen_ms']:.0f} ms | {ln['text'][:70]} | {ln['height_pct']} (L{ln.get('size_level', '?')}) | {ln.get('weight_class', '')} | {ln.get('colour', '')} on {ln.get('on', '')} | {ln.get('contrast', '')} | {ln.get('reveal', '')} {ln.get('reveal_ms', '') or ''} |")
    for c in tx["counters"]:
        L.append(f"\nCounter at {c['t']} s: {c['from']} -> {c['to']} in {c['dur_ms']:.0f} ms, {_ease(c['easing'])}")
    ps = res["photo_slots"]
    L += ["", f"## Photo slots ({ps['summary']})", "", "| first seen | where % | size px @1080 | shape | ring | glow / shadow | crop (face / slot) | comes in |", "|---|---|---|---|---|---|---|---|"]
    for s in sorted(ps["slots"], key=lambda q: -q["size_px_1080"][1])[:20]:
        L.append(f"| {tc(s['frame'], fps)} | {s['centre_pct']} | {s['size_px_1080']} | {s['shape']} | {s.get('ring', '')} | {s.get('glow_or_shadow', '')} | {s['face_share_of_slot_height']} | {(s.get('comes_in_with') or {}).get('style', '')} |")
    co = res["colour"]
    L += ["", "## Colour", "", f"- overall palette (share of screen time): " + ", ".join(f"{c['hex']} {c['share']}" for c in co.get("overall_palette", [])[:8]),
          f"- brand colour: {co.get('brand_colour')}", f"- accents: {co.get('accent_colours')}, neutrals: {co.get('neutrals')}",
          f"- dark {co.get('dark_share')} / light {co.get('light_share')}; theme flips: {co.get('theme_flips')}", f"- ratios: {co.get('ratios')}", ""]
    au = res["audio"]
    if au and not au.get("none"):
        b = au.get("beat", {}); sf = au.get("sfx", {}); sy = res["sync"]
        L += ["## Sound (measured, never judged by ear)", "",
              f"- mix: {au['mix']}; voice: {au['voice'].get('loudness')}; music + effects: {au.get('music_and_effects')}",
              f"- tempo: {b.get('bpm')} bpm, beat grid confidence {b.get('confidence', 'unknown')} (kicks sit within {b.get('kick_spread_ms')} ms of the grid; "
              f"grid shifted {b.get('shifted_ms')} ms), {len(b.get('beats', []))} beats",
              f"- cuts on the beat: {sy.get('cuts_on_beat')}", f"- move starts on the beat: {sy.get('moves_on_beat')}",
              f"- ducking under the voice: {au.get('ducking')}", f"- silences [start, length s]: {au.get('silences')}; music drops: {au.get('music_drops')}",
              f"- music energy: {au.get('energy_shape')}", "",
              f"### Sound effects ({len(sf.get('hits', []))} hits, confidence {sf.get('confidence')}; {sf.get('note') or ''})", ""]
        sv = sy.get("sfx_vs_picture") or {}
        L += [f"Against the picture: {sv.get('sfx_matched')} of {sv.get('sfx_total')} hits sit within 300 ms of a move or cut; median offset {sv.get('median_offset_ms')} ms "
              f"(negative = sound first); {sv.get('picture_events_with_sound_share')} of picture events have a sound.", "",
              "| at | kind (from the signal) | length | over music | pitch | pan | nearest picture event | offset |", "|---|---|---|---|---|---|---|---|"]
        pairs = {p["sfx_t"]: p for p in sv.get("pairs", [])}
        for h in sf.get("hits", [])[:70]:
            p = pairs.get(h["t"], {})
            L.append(f"| {h['t']} s | {h['kind']} | {h['dur_ms']:.0f} ms | {h['over_music_db']} dB | {h['pitch_move']} | {h['pan']} | {p.get('picture_t', '')} | {p.get('offset_ms', '')} |")
        for g in sf.get("runs", []):
            L.append(f"\n{g['kind']}: {g['count']} hits from {g['t']} to {g['end']} s ({g['per_second']}/s)")
        sp = au.get("speech", {})
        L += ["", "### Voiceover", ""]
        if sp.get("has_voiceover"):
            L += [f"- language: {sp['language']} ({sp['language_prob']}), {sp['word_count']} words, {sp['words_per_second']} words/s while speaking, {sp['words_per_minute_overall']} wpm overall",
                  f"- first word {sp['first_word_s']} s, last word {sp['last_word_s']} s, {sp['pause_count']} pauses (longest {sp['longest_pause_ms']} ms), pitch {sp.get('pitch')}",
                  f"- stressed words (louder by 3 dB+): {sp['stressed_words'][:25]}", f"- sync with the picture: {json.dumps(sy.get('voice_vs_picture'), ensure_ascii=False)[:900]}", "", "Transcript:", ""]
            L += [f"- [{s['start']}-{s['end']}] {s['text']}" for s in sp["sentences"]]
            if sp.get("english"):
                L += ["", "English: " + sp["english"]]
        else:
            L.append("- no voiceover found: treat as a music-led video")
    L += ["", "## Sheets to look at", ""] + [f"- `sheets/{n_}`: {t}" for n_, t in made] + ["- `timeline.png`: motion, light, camera and sound on one time axis", ""]
    return "\n".join(str(x) for x in L)


def find_videos(folders):
    out = []
    for f in folders:
        p = Path(f)
        if not p.is_absolute():
            p = ROOT / f
        out += sorted(q for q in p.rglob("*") if q.suffix.lower() in VIDEO_EXT)
    return out


def write_index():
    rows = []
    for p in sorted((KNOW / "videos").glob("*/analysis.json")):
        d = jload(p)
        m, s, pc, au = d["meta"], d["specs"], d["pacing"], d.get("audio") or {}
        sp = au.get("speech", {})
        rows.append(f"| [{m['brand'] or m['title']}](videos/{m['slug']}/digest.md) | {m['date']} | {m['category']} | {s['duration']:.0f} s | {pc['shots']} | {pc['events_per_s']} | "
                    f"{(au.get('beat') or {}).get('bpm') or ''} | {'yes (' + str(sp.get('language')) + ')' if sp.get('has_voiceover') else 'no'} | {len(d['moves'])} | "
                    f"{'yes' if (p.parent / 'breakdown.md').exists() else ''} | {time.strftime('%Y-%m-%d', time.localtime(p.stat().st_mtime))} |")
    txt = ["# Index of analysed videos", "", f"{len(rows)} videos. Numbers come from `analysis.json`; `breakdown` = a written breakdown exists.", "",
           "| video | date | category | length | shots | events/s | bpm | voiceover | moves | breakdown | analysed |", "|---|---|---|---|---|---|---|---|---|---|---|"] + rows
    (KNOW / "INDEX.md").parent.mkdir(parents=True, exist_ok=True)
    (KNOW / "INDEX.md").write_text("\n".join(txt) + "\n", encoding="utf-8")
    return len(rows)


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__); return
    cmd, rest = argv[0], argv[1:]
    flags = {x for x in rest if x.startswith("--")}
    pos = [x for i, x in enumerate(rest) if not x.startswith("--") and not (i > 0 and rest[i - 1] in ("--out", "--limit", "--clips"))]
    opt = lambda k, d=None: rest[rest.index(k) + 1] if k in rest else d
    if cmd == "setup":
        log("OCR languages:", text.setup_langs()); log("face model:", assets.setup())
        import torch
        log("torch", torch.__version__, "cuda", torch.cuda.is_available())
        from demucs.pretrained import get_model
        get_model("htdemucs"); log("Demucs weights ready")
    elif cmd == "analyze":
        analyze(pos[0], out=opt("--out"), force="--force" in flags, with_audio="--no-audio" not in flags, keep_work="--keep-work" in flags)
    elif cmd == "batch":
        vids = find_videos(pos or CFG.get("libraries", []) + CFG.get("contrast_sets", []))
        groups = {}
        for v in sorted(vids, key=lambda v: v.name, reverse=True):
            groups.setdefault(str(v.parent), []).append(v)
        vids = [g[i] for i in range(max(map(len, groups.values()), default=0)) for g in groups.values() if i < len(g)]
        todo = [v for v in vids if not (KNOW / "videos" / parse_name(v)["slug"] / "analysis.json").exists() or "--force" in flags]
        log(f"batch: {len(todo)} of {len(vids)} videos to analyse")
        limit = int(opt("--limit", "0")) or None
        if sys.platform == "win32":                       # a long run: ask Windows not to idle-sleep while this process lives (no setting is changed)
            import ctypes
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)
        done = 0; t0 = time.time(); total_s = 0.0
        for v in vids:
            slug = parse_name(v)["slug"]
            if (KNOW / "videos" / slug / "analysis.json").exists() and "--force" not in flags:
                continue
            try:
                res = analyze(v, force="--force" in flags, with_audio="--no-audio" not in flags)
                total_s += res["specs"]["duration"]; done += 1
            except Exception:
                log("FAILED", v.name); traceback.print_exc()
                jdump(KNOW / "videos" / slug / "_work" / "error.json", {"error": traceback.format_exc()[-1500:]})
            log(f"batch progress: {done} done this run, {total_s / 60:.1f} min of video in {(time.time() - t0) / 60:.1f} min")
            if limit and done >= limit:
                break
        el = time.time() - t0
        log(f"batch: {done} videos, {total_s / 60:.1f} min of video in {el / 60:.1f} min ({el / max(total_s, 1):.2f} s per second of video)")
        write_index()
    elif cmd == "index":
        log("index rows:", write_index())
    elif cmd == "links":
        import links
        links.run_all(pos[0] if pos else None, force="--force" in flags)
    elif cmd == "kb":                                     # rebuild STATS.md, PLAYBOOK.md, techniques.json and gallery.html
        import kb
        write_index()
        kb.build(clips=int(opt("--clips", "0")))
    elif cmd == "find":                                   # find "zoom transition" [--clips 6]
        import kb
        kb.search(" ".join(pos), clips=int(opt("--clips", "0")))
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])

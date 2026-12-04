"""Knowledge base across all analysed videos: STATS.md, PLAYBOOK.md, techniques.json, gallery.html and loop clips.

Everything is rebuilt from the analysis.json files (and the lessons in each breakdown.md), so running it again after new
videos merges them in: a technique is listed once with "seen in N videos", never appended twice.
Reposts are counted once, showreels are matched back to their sources and kept out of the numbers,
and the contrast set (weaker videos) is only used for the strong-against-weak comparison."""
import json, re, time
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
from mva_common import CFG, KNOW, jdump, jload, log, slugify, tc

NOTES_A, NOTES_B = "<!-- notes:start (kept when the playbook is rebuilt) -->", "<!-- notes:end -->"
GOOD = ("high", "medium")
SCORES = ["motion", "easing", "transitions", "design", "type", "colour", "sound", "script", "pacing", "polish"]
ALIASES = {"avatar": "photo slot", "avatars": "photo slot", "headshot": "photo slot", "zoom-through": "zoom", "zoomthrough": "zoom",
           "typewriter": "left to right", "count-up": "counter", "countup": "counter", "sfx": "sound:", "bounce": "overshoot",
           "spring": "overshoot", "pop": "scale pop", "wipe": "reveal", "cascade": "stagger", "dissolve": "morph"}
FILLER = {"show", "me", "every", "all", "the", "a", "an", "of", "with", "treatments", "treatment", "transitions", "transition"}


# ------------------------------------------------------------------ loading

def load():
    recs = []
    for p in sorted((KNOW / "videos").glob("*/analysis.json")):
        d = jload(p)
        m = d["meta"]
        d["_dir"] = p.parent
        d["_year"] = m["date"][:4] or "unknown"
        cat = m.get("category", "")
        weak = cat in CFG.get("contrast_sets", []) or m.get("library") in CFG.get("contrast_sets", [])
        reel = bool(re.search(r"showreel|compilation", cat, re.I)) or bool(re.search(r"showreel|\breel\b|compilation|best .* examples", m.get("title", ""), re.I))
        d["_role"] = "weak" if weak else "reel" if reel else "strong"
        d["_name"] = m.get("brand") or m.get("title") or m["slug"]
        recs.append(d)
    _duplicates(recs)
    return recs


def _bits(hs):
    return np.unpackbits(np.array([[int(h[i:i + 2], 16) for i in range(0, 16, 2)] for h in hs], np.uint8), axis=1)


def _duplicates(recs):
    """Same picture at the same length = a repost: keep the oldest, mark the others."""
    fp = [(_bits(d["fingerprint"]) if d.get("fingerprint") else None) for d in recs]
    for i, a in enumerate(recs):
        for j in range(i):
            b = recs[j]
            if fp[i] is None or fp[j] is None or b.get("_dup_of"):
                continue
            la, lb = a["specs"]["duration"], b["specs"]["duration"]
            if abs(la - lb) / max(la, lb) > 0.02:
                continue
            ham = float((fp[i] != fp[j]).sum(axis=1).mean())
            if ham <= 8:
                old, new = (b, a) if b["meta"]["date"] <= a["meta"]["date"] else (a, b)
                new["_dup_of"] = old["meta"]["slug"]; new["_dup_ham"] = round(ham, 1)
                break


def counted(recs, role="strong"):
    return [d for d in recs if d["_role"] == role and not d.get("_dup_of")]


# ------------------------------------------------------------------ showreels

def _frame_hashes(d, idx):
    p = d["_dir"] / "_work" / "pass1.npz"
    if not p.exists():
        return None
    import cv2
    th = np.load(p)["thumbs"]
    out = []
    for i in idx(len(th)):
        s = cv2.resize(th[int(i)], (9, 8), interpolation=cv2.INTER_AREA)
        out.append((int(i), (s[:, 1:] > s[:, :-1]).ravel()))
    return out


def reels(recs):
    """Each showreel shot -> the video it was taken from (small picture hashes, 2 of 3 samples must agree)."""
    src = [d for d in recs if d["_role"] != "reel" and not d.get("_dup_of")]
    bank, owner = [], []
    for k, d in enumerate(src):
        for _, b in _frame_hashes(d, lambda n: range(0, n, 6)) or []:
            if 10 <= b.sum() <= 54:                          # flat frames match everything
                bank.append(b); owner.append(k)
    out = []
    if not bank:
        return out
    bank = np.array(bank); owner = np.array(owner)
    for d in recs:
        if d["_role"] != "reel":
            continue
        segs = [s for s in d["segments"] if s["frames"] >= 8]
        want = {s["index"]: [s["start"] + int(s["frames"] * q) for q in (0.25, 0.5, 0.75)] for s in segs}
        hs = dict(_frame_hashes(d, lambda n: sorted({min(n - 1, i) for v in want.values() for i in v})) or [])
        rows, hit_s = [], 0.0
        for s in segs:
            votes = Counter()
            for i in want[s["index"]]:
                b = hs.get(i)
                if b is None or not 10 <= b.sum() <= 54:
                    continue
                ham = (bank != b).sum(axis=1)
                for k in set(owner[ham <= 6].tolist()):
                    votes[k] += 1
            best = votes.most_common(1)
            if best and best[0][1] >= 2:
                rows.append({"shot": s["index"], "t": s["start_s"], "dur_s": s["dur_s"], "source": src[best[0][0]]["meta"]["slug"]})
                hit_s += s["dur_s"]
        out.append({"reel": d["meta"]["slug"], "name": d["_name"], "shots": len(segs), "matched": len(rows),
                    "matched_share_of_time": round(hit_s / max(d["specs"]["duration"], 1), 2),
                    "sources": dict(Counter(r_["source"] for r_ in rows).most_common()), "rows": rows})
    return out


# ------------------------------------------------------------------ numbers per video

def main_fit(m):
    f = (m.get("properties") or {}).get(m.get("main_property") or "") or m.get("overall") or {}
    return f if f.get("bezier") else {}


def scene_changes(d):
    """The link records (links.py) of a video's scene changes; empty when links were not measured."""
    import links as LK
    return LK.merged(d["transitions"], d["specs"]["fps"])


def link_metrics(d):
    import links as LK
    sc = scene_changes(d)
    if len(sc) < 4:                                    # too few scene changes for a share to mean anything
        return {}
    n = len(sc); cls = [LK.kind_class(l) for l in sc]
    has = lambda k: sum(1 for l in sc if k in l["strong"] or k in l["weak"]) / n
    return {"link_content_share": cls.count("content") / n, "link_motion_only_share": cls.count("motion") / n, "link_weak_only_share": cls.count("weak") / n,
            "link_none_share": cls.count("none") / n, "link_stays_share": has("element stays on screen"), "link_bg_carries_share": has("background carries"),
            "link_colour_carries_share": has("colour carries"), "link_eye_jump": float(np.median([l["eye_jump"] or 0 for l in sc])),
            "scene_changes_per_min": n / d["specs"]["duration"] * 60}


def metrics(d):
    dur = d["specs"]["duration"]; pc = d["pacing"]; mv = d["moves"]
    au = d.get("audio") or {}; sp = au.get("speech") or {}; sy = d.get("sync") or {}; tx = d["text"]["summary"]; co = d.get("colour") or {}
    good = [(m, f) for m, f in ((m, main_fit(m)) for m in mv) if f.get("confidence") in GOOD]
    med = lambda v: float(np.median(v)) if len(v) else None
    tr = d["transitions"]
    cob = sy.get("cuts_on_beat") or {}; svp = sy.get("sfx_vs_picture") or {}
    beat = au.get("beat") or {}
    sure = beat.get("confidence") != "low"
    vo = bool(sp.get("has_voiceover"))
    # a line the reader caught for a frame or two (moving UI) says nothing about reading time: count lines held 400 ms or more
    held = [l for l in d["text"].get("lines") or [] if (l.get("on_screen_ms") or 0) >= 400]
    out = {
        "length_s": dur, "shots_per_min": pc.get("shots_per_min"), "shot_median_s": pc.get("shot_len_median_s"),
        "events_per_s": pc.get("events_per_s"), "still_share": pc.get("dead_share"), "longest_still_s": pc.get("longest_still_s"),
        "moves_per_s": len(mv) / dur,
        "entrance_ms": med([f["duration_ms"] for m, f in good if m["kind"] == "entrance"]),
        "exit_ms": med([f["duration_ms"] for m, f in good if m["kind"] == "exit"]),
        "overshoot_share": (sum(1 for _, f in good if (f.get("overshoot_pct") or 0) > 3) / len(good)) if good else None,
        "stagger_ms": med([g["stagger_ms"] for g in d["stagger_groups"] if g["stagger_ms"] > 0]),
        "stagger_groups_per_min": len(d["stagger_groups"]) / dur * 60,
        "camera_moves_per_min": sum(1 for c in d["camera_moves"] if c["kind"] == "camera move") / dur * 60,
        "hard_cut_share": (sum(1 for t in tr if t["type_guess"].startswith("hard cut")) / len(tr)) if tr else None,
        "transition_ms": med([t["dur_ms"] for t in tr if not t["type_guess"].startswith("hard cut")]),
        "text_ms_per_word": med([l["ms_per_word"] for l in held]), "text_words_per_s": sum(l["words"] for l in held) / dur,
        "light_share": co.get("light_share"), "colour_share": (co.get("ratios") or {}).get("colour"),
        "brand_colour_share": (co.get("brand_colour") or {}).get("share"),
        "photo_slots": d["photo_slots"]["summary"].get("photo_slots"),
        "bpm": beat.get("bpm") if sure else None,
        "loudness_lufs": (au.get("mix") or {}).get("lufs"),
        "voice_over_music_lu": ((au["voice"]["loudness"]["lufs"] - au["music_and_effects"]["lufs"])
                                if vo and (au.get("voice") or {}).get("loudness") and au.get("music_and_effects") else None),
        "sfx_per_min": (au.get("sfx") or {}).get("hits_per_minute"),
        "sfx_offset_ms": svp.get("median_offset_ms"), "events_with_sound_share": svp.get("picture_events_with_sound_share"),
        "cuts_on_beat_over_chance": (cob["on_beat_share"] - cob["chance_beat_share"]) if cob.get("cuts_checked", 0) >= 5 and sure else None,
        "has_voiceover": (1.0 if vo else 0.0) if au and not au.get("none") else None,
        "voice_words_per_s": sp.get("words_per_second") if vo else None,
    }
    out.update(link_metrics(d))
    return {k: (None if v is None else float(v)) for k, v in out.items()}


LABELS = [
    ("length_s", "length (s)", 0), ("shots_per_min", "shots per minute", 1), ("shot_median_s", "median shot length (s)", 2),
    ("events_per_s", "picture events per second", 2), ("moves_per_s", "measured moves per second", 2),
    ("still_share", "share of fully still frames (includes repeated frames)", 3), ("longest_still_s", "longest still stretch (s)", 2),
    ("entrance_ms", "entrance length (ms)", 0), ("exit_ms", "exit length (ms)", 0), ("overshoot_share", "share of moves with overshoot > 3 %", 2),
    ("stagger_ms", "stagger gap (ms)", 0), ("stagger_groups_per_min", "stagger groups per minute", 1),
    ("camera_moves_per_min", "whole-frame moves per minute (camera and transition moves)", 1), ("hard_cut_share", "share of transitions that are plain hard cuts", 2),
    ("transition_ms", "length of the other transitions (ms)", 0),
    ("scene_changes_per_min", "scene changes per minute", 1),
    ("link_content_share", "scene changes that carry content (element stays, shape grows, match)", 2),
    ("link_motion_only_share", "scene changes linked by motion only", 2), ("link_weak_only_share", "scene changes with only a weak link (background, colour, focus)", 2),
    ("link_none_share", "scene changes with no link found", 2), ("link_stays_share", "scene changes where an element stays on screen", 2),
    ("link_bg_carries_share", "scene changes that keep the background colour", 2), ("link_colour_carries_share", "scene changes where a colour carries", 2),
    ("link_eye_jump", "jump of the focus point at a scene change (share of the frame)", 3),
    ("text_ms_per_word", "on-screen time per word (ms, lines held 400 ms or more)", 0), ("text_words_per_s", "words on screen per second (same lines)", 2),
    ("light_share", "share of time on a light theme", 2), ("colour_share", "share of the picture that is saturated colour", 3),
    ("brand_colour_share", "share of the picture in the brand colour", 3), ("photo_slots", "photo slots (faces)", 0),
    ("bpm", "music tempo (bpm, sure grids only)", 0), ("loudness_lufs", "loudness (LUFS, YouTube copy)", 1),
    ("voice_over_music_lu", "voice above music (LU)", 1), ("sfx_per_min", "sound hits per minute", 1),
    ("sfx_offset_ms", "sound minus picture (ms)", 0), ("events_with_sound_share", "share of picture events with a sound", 2),
    ("cuts_on_beat_over_chance", "cuts on the beat, above chance", 2), ("has_voiceover", "share of videos with a voiceover", 2),
    ("voice_words_per_s", "voice pace (words per second)", 2),
]


def table(groups, order=None):
    """groups: {column name: [metrics dict]} -> markdown table of medians."""
    cols = order or sorted(groups)
    rows = ["| measure | " + " | ".join(f"{c} (n={len(groups[c])})" for c in cols) + " |", "|---|" + "---|" * len(cols)]
    for key, label, nd in LABELS:
        cells = []
        for c in cols:
            v = [m[key] for m in groups[c] if m.get(key) is not None]
            if not v:
                cells.append("")
            elif key == "has_voiceover":
                cells.append(f"{np.mean(v):.2f}")
            else:
                q1, q3 = np.percentile(v, [25, 75])
                cells.append(f"{np.median(v):.{nd}f}" + (f" ({q1:.{nd}f} to {q3:.{nd}f})" if len(v) >= 4 else ""))
        rows.append(f"| {label} | " + " | ".join(cells) + " |")
    return rows


def class_shares(ds, kind=None):
    c = Counter()
    for d in ds:
        for m in d["moves"]:
            f = main_fit(m)
            if f.get("confidence") in GOOD and (kind is None or m["kind"] == kind):
                c[f["class"]] += 1
    n = sum(c.values())
    return [(k, v / n) for k, v in c.most_common()] if n else []


# ------------------------------------------------------------------ technique index

def techniques(recs):
    out = []
    for d in recs:
        if d.get("_dup_of") or d["_role"] == "reel":
            continue
        fps = d["specs"]["fps"]; m_ = d["meta"]; sdir = d["_dir"] / "sheets"
        seg_of = lambda f: next((s["index"] for s in d["segments"] if s["start"] <= f <= s["end"]), 0)

        def add(tech, f0, f1, detail, img=None, conf=None, rank=0.0):
            img = img if img and (sdir / img).exists() else f"shot_{seg_of(f0):02d}.jpg"
            out.append({"tech": tech, "slug": m_["slug"], "name": d["_name"], "cat": m_.get("category", ""), "year": d["_year"], "role": d["_role"],
                        "f0": int(f0), "f1": int(f1), "t": round(f0 / fps, 2), "tc": tc(f0, fps), "dur_ms": round((f1 - f0 + 1) / fps * 1000),
                        "detail": detail, "img": f"videos/{m_['slug']}/sheets/{img}" if (sdir / img).exists() else None, "conf": conf, "rank": float(rank)})

        for i, t in enumerate(d["transitions"]):
            add("transition: " + t["type_guess"], t["a"], t["b"], f"{t['frames']} frames" + (", theme flips" if t.get("theme_flip") else ""), f"trans_{i:02d}.jpg", rank=t["frames"])
            l = t.get("link")
            if l and l["scene_change"]:
                for k in l["strong"] or [l["primary"]]:
                    det = f"{t['type_guess']}, {t['frames']} frames"
                    if k.startswith("element stays"):
                        det += f", {l['stay_share'] * 100:.0f} % of the content stays" + (f", reframed (zoom {l['stay_reframed']['zoom']})" if l.get("stay_reframed") else "")
                    if l.get("grow") and (k.startswith("shape grows") or k.startswith("panel")):
                        det += f", from {l['grow']['from_edge'] or 'a point at ' + str(l['grow']['origin_pct']) + ' %'} in {l['grow']['frames']} frames"
                    if k.startswith("motion carries") and (l.get("motion") or {}).get("direction"):
                        det += f", picture travels {l['motion']['direction']}"
                    add("scene link: " + k, t["a"], t["b"], det + " (inferred)", f"trans_{i:02d}.jpg", rank=l["stay_share"] * 10 + t["frames"] / 100)
            if t.get("theme_flip"):
                add("colour: theme flip (light <-> dark)", t["a"], t["b"], t["type_guess"], f"trans_{i:02d}.jpg")
        per = Counter()
        for m in sorted(d["moves"], key=lambda m: -(m.get("area_pct") or 0)):
            f = main_fit(m)
            if f.get("confidence") not in GOOD or not m.get("style"):
                continue
            ae = f.get("ae") or {}
            det = (f"{f['class']}, {f['frames']} frames, bezier {tuple(f['bezier'])}, AE out {ae.get('out_influence')} % / in {ae.get('in_influence')} %"
                   + (f", overshoot {f['overshoot_pct']} %" if (f.get("overshoot_pct") or 0) > 3 else ""))
            tags = [m["style"]]
            if (f.get("overshoot_pct") or 0) > 3:
                tags.append("easing: overshoot / spring")
            if (f.get("anticipation_pct") or 0) > 3:
                tags.append("easing: anticipation (pulls back first)")
            if ((m.get("properties") or {}).get("position") or {}).get("path") == "arc":
                tags.append("path: arc")
            for tg in tags:
                per[tg] += 1
                if per[tg] <= 4:                             # the biggest few per video are enough to study
                    add(tg, m["frames"][0], m["frames"][1], det, f"move_{m['id']}.jpg", f.get("confidence"), m.get("area_pct") or 0)
        for c in d["camera_moves"]:
            if c["kind"] == "camera move":
                e = c.get("easing") or {}
                add("camera: " + c["what"], c["start"], c["end"], f"zoom x{c['zoom']}, pan {c['pan_x_pct']} / {c['pan_y_pct']} %, {c['dur_ms']:.0f} ms"
                    + (f", {e.get('class')} {tuple(e['bezier'])}" if e.get("bezier") else ""), conf=e.get("confidence"), rank=c["dur_ms"])
        ids = {m["id"]: m for m in d["moves"]}
        for g in d["stagger_groups"]:
            ms = [ids[i] for i in g["members"] if i in ids]
            if ms and g["stagger_ms"] > 0:
                add(f"stagger: {g['style'].split(':')[0]}", min(m["frames"][0] for m in ms), max(m["frames"][1] for m in ms),
                    f"{g['count']} elements, {g['stagger_ms']:.0f} ms apart ({g['stagger_frames']} frames), {'even' if g['even'] else 'uneven'}, {g['order']}; {g['style']}", rank=g["count"])
        for s in d.get("sequences", []):
            add("sequence: " + s["what"].split(" (")[0], s["frames"][0], s["frames"][1], f"{s['count']} pieces, {s['direction']}, {s['dur_ms']:.0f} ms", rank=s["count"])
        for s in d["photo_slots"]["slots"]:
            g = s.get("glow_or_shadow") or {}
            name = "photo slot: " + s["shape"] + (" + ring" if s.get("ring") else "") + (f" + {g['kind']}" if g.get("kind") else "")
            add(name, s["frame"], s["frame"], f"{s['size_px_1080'][0]}x{s['size_px_1080'][1]} px at 1080p, face fills {s.get('face_share_of_slot_height')} of the slot"
                + (f", comes in with {s['comes_in_with']['style']}" if s.get("comes_in_with") else ""), rank=s.get("size_pct_of_height") or 0)
        for ln in d["text"]["lines"]:
            if ln.get("reveal") and not ln["reveal"].startswith("whole"):
                e = ln.get("reveal_easing") or {}
                add(f"text reveal: {ln['reveal']}, {ln.get('reveal_style', '')}".rstrip(", "), ln.get("change_starts_frame", ln["first_frame"]), ln["readable_from"],
                    f"\"{ln['text'][:50]}\" in {ln.get('reveal_ms')} ms" + (f", {e.get('class')}" if e else ""), rank=ln["height_pct"])
        for c in d["text"].get("counters", []):
            e = c["easing"]
            add("text: number counter", c["frames"][0], c["frames"][1], f"{c['from']:g} -> {c['to']:g} in {c['dur_ms']:.0f} ms, {e['class']} {tuple(e['bezier'])}", conf=e.get("confidence"))
        hits = ((d.get("audio") or {}).get("sfx") or {}).get("hits", [])
        per = Counter()
        for h in sorted(hits, key=lambda h: -(h.get("over_music_db") or 0)):
            per[h["kind"]] += 1
            if per[h["kind"]] <= 3:
                f0 = int(h["t"] * fps)
                add("sound: " + h["kind"] + " (kind is a guess)", f0, f0 + max(1, int(h["dur_ms"] / 1000 * fps)),
                    f"{h['dur_ms']:.0f} ms, {h.get('over_music_db')} dB over the music, {h.get('centroid_hz') or 0:.0f} Hz, pitch {h.get('pitch_move')}", rank=h.get("over_music_db") or 0)
    return out


def find(entries, query, limit=40):
    words = [ALIASES.get(w, w) for w in re.findall(r"[\w:<>+-]+", query.lower())]
    keep = [w for w in words if w not in FILLER]
    words = keep or words
    hay = lambda e: f"{e['tech']} {e['detail']} {e['name']} {e['cat']} {e['year']}".lower()
    hits = [e for e in entries if all(w in hay(e) for w in words)]
    hits.sort(key=lambda e: (-(e["conf"] == "high"), -e["rank"]))
    seen, out = Counter(), []
    for e in hits:                                           # spread over videos first
        seen[e["slug"]] += 1
        if seen[e["slug"]] <= 3:
            out.append(e)
    return out[:limit], len(hits), len({e["slug"] for e in hits})


# ------------------------------------------------------------------ clips

def clip_path(e):
    return KNOW / "clips" / slugify(e["tech"], 60) / f"{e['slug']}_{e['f0']}.mp4"


def _best(es, n):
    """The n best examples, taking a different video each time while there are any left."""
    es = sorted(es, key=lambda e: (-(e["conf"] == "high"), -e["rank"]))
    first, rest, seen = [], [], set()
    for e in es:
        (rest if e["slug"] in seen else first).append(e)
        seen.add(e["slug"])
    return (first + rest)[:n]


def make_clips(entries, recs, per=6, only=None):
    """Loop clips for the best examples of every technique."""
    import sheets
    by_slug = {d["meta"]["slug"]: d for d in recs}
    if only is not None:
        pick = list(only)
    else:
        by = defaultdict(list)
        for e in entries:
            if e["role"] == "strong":
                by[e["tech"]].append(e)
        pick = [e for es in by.values() for e in _best(es, per)]
    made = 0
    for e in pick:
        p = clip_path(e)
        src = Path(by_slug[e["slug"]]["meta"]["file"]) if e["slug"] in by_slug else None
        if p.exists() or src is None or not src.exists():
            continue
        fps = by_slug[e["slug"]]["specs"]["fps"]
        sheets.clip(src, e["f0"] / fps - 0.5, (e["f1"] + 1) / fps + 0.6, p)
        made += p.exists()
    return made


# ------------------------------------------------------------------ breakdowns (written lessons and scores)

def breakdowns(recs):
    out = []
    for d in recs:
        p = d["_dir"] / "breakdown.md"
        if not p.exists():
            continue
        s = p.read_text(encoding="utf-8")
        les = re.search(r"\*\*Lessons to reuse:?\*\*:?\s*\n(.*?)(?:\n\s*\n\*\*|\n## )", s, re.S)
        lessons = [re.sub(r"^\s*(?:\d+\.|-)\s*", "", x).strip() for x in (les.group(1).strip().split("\n") if les else []) if x.strip()]
        sc = re.search(r"\|\s*Motion\s*\|\s*Easing.*?\n\|[-| ]+\|\n\|(.*?)\|\s*\n", s, re.S)
        scores = {}
        if sc:
            for nme, v in zip(SCORES, [x.strip() for x in sc.group(1).split("|")]):
                if re.fullmatch(r"[1-5](\.\d)?", v):
                    scores[nme] = float(v)
        out.append({"slug": d["meta"]["slug"], "name": d["_name"], "cat": d["meta"].get("category", ""), "lessons": lessons, "scores": scores})
    return out


# ------------------------------------------------------------------ writing

def _link(e):
    return f"[{e['name']} {e['tc']} #{e['f0']}]({e['img'] or 'videos/' + e['slug'] + '/digest.md'})"


def _bucket(ms):
    return "under 200 ms" if ms < 200 else "200-400 ms" if ms < 400 else "400-700 ms" if ms < 700 else "700-1200 ms" if ms < 1200 else "over 1200 ms"


def easing_library(ds):
    """Curves that recur: grouped by what the move does, the curve class and the length."""
    cl = defaultdict(list)
    for d in ds:
        fps = d["specs"]["fps"]
        for m in d["moves"]:
            f = main_fit(m)
            if f.get("confidence") not in GOOD or m["kind"] == "full-frame change":
                continue
            cl[(m["kind"], f["class"], _bucket(f["duration_ms"]))].append((d, m, f, fps))
    rows = []
    for (kind, cls, bk), items in cl.items():
        vids = {d["meta"]["slug"] for d, *_ in items}
        bz = np.median([f["bezier"] for _, _, f, _ in items], axis=0)
        ae = [f.get("ae") or {} for _, _, f, _ in items]
        medk = lambda k: float(np.median([a[k] for a in ae if a.get(k) is not None] or [0]))
        seen, ex = set(), []
        for d, m, f, fps in sorted(items, key=lambda x: (x[2]["confidence"] != "high", x[2].get("rmse") or 1)):
            if d["meta"]["slug"] in seen:
                continue
            seen.add(d["meta"]["slug"])
            img = f"videos/{d['meta']['slug']}/sheets/move_{m['id']}.jpg"
            ex.append(f"[{d['_name']} {tc(m['frames'][0], fps)} #{m['frames'][0]}]({img if (KNOW / img).exists() else 'videos/' + d['meta']['slug'] + '/digest.md'})")
            if len(ex) >= 3:
                break
        ms = float(np.median([f["duration_ms"] for _, _, f, _ in items]))
        rows.append({"kind": kind, "class": cls, "length": bk, "moves": len(items), "videos": len(vids), "ms": ms, "frames_25": ms / 40,
                     "bezier": [round(float(x), 2) for x in bz], "out_inf": medk("out_influence"), "in_inf": medk("in_influence"),
                     "overshoot": float(np.median([f.get("overshoot_pct") or 0 for _, _, f, _ in items])), "examples": ", ".join(ex)})
    rows.sort(key=lambda r_: (-r_["videos"], -r_["moves"]))
    return rows


def link_defaults(M):
    """Library numbers for the build's scene-link check (scene_links.py): per-video shares, as median and quartiles."""
    out = {}
    for key, name in (("link_content_share", "content_share"), ("link_motion_only_share", "motion_only_share"), ("link_none_share", "none_share"),
                      ("link_bg_carries_share", "bg_carries_share"), ("link_weak_only_share", "weak_only_share")):
        v = [m[key] for m in M if m.get(key) is not None]
        if v:
            q = np.percentile(v, [25, 50, 75])
            out.update({name + "_p25": round(float(q[0]), 3), name + "_median": round(float(q[1]), 3), name + "_p75": round(float(q[2]), 3)})
    out["videos"] = sum(1 for m in M if m.get("link_content_share") is not None)
    return out


def write_eases(recs):
    """eases.json: the measured curves by name, for the build step (`"ease": "kb:entrance/expo-out"`), plus the
    median timings a new video starts from. Rebuilt with the rest, so builds follow the library as it grows."""
    strong = counted(recs)
    rows = easing_library(strong)
    out = {}
    for r_ in rows:                                   # rows come most-seen first
        k = f"{r_['kind'].split(' ')[0]}/{r_['class']}"
        e = out.setdefault(k, {"bezier": r_["bezier"], "ms": round(r_["ms"]), "videos": r_["videos"], "moves": r_["moves"], "overshoot_pct": round(r_["overshoot"], 1), "lengths": {}})
        e["lengths"][r_["length"]] = {"bezier": r_["bezier"], "ms": round(r_["ms"]), "videos": r_["videos"], "moves": r_["moves"]}
    M = [metrics(d) for d in strong]
    med = lambda k: (lambda v: round(float(np.median(v)), 1) if v else None)([m[k] for m in M if m.get(k) is not None])
    jdump(KNOW / "eases.json", {"built": time.strftime("%Y-%m-%d %H:%M"), "videos": len(strong),
                                "defaults": {"entrance_ms": med("entrance_ms"), "exit_ms": med("exit_ms"), "stagger_ms": med("stagger_ms"),
                                             "transition_ms": med("transition_ms"), "ms_per_word": med("text_ms_per_word"),
                                             "shots_per_min": med("shots_per_min"), "sfx_per_min": med("sfx_per_min"),
                                             "sfx_offset_ms": med("sfx_offset_ms"), "voice_over_music_lu": med("voice_over_music_lu"),
                                             "loudness_lufs": med("loudness_lufs"), "voice_words_per_s": med("voice_words_per_s"),
                                             "links": link_defaults(M)},
                                "eases": out})
    return len(out)


def write_stats(recs, reel_rows):
    strong, weak = counted(recs), counted(recs, "weak")
    M = {d["meta"]["slug"]: metrics(d) for d in recs}
    L = ["# Stats across the analysed videos", "",
         f"Rebuilt {time.strftime('%Y-%m-%d %H:%M')} from {len(recs)} analysed videos: {len(strong)} counted, {len(weak)} in the contrast set (weaker videos), "
         f"{sum(1 for d in recs if d['_role'] == 'reel')} showreels or compilations (kept out of the numbers), {sum(1 for d in recs if d.get('_dup_of'))} reposts (counted once).", "",
         "Each cell is the median over videos; the bracket is the middle half (25th to 75th percentile) when there are 4 or more videos. "
         "All numbers are measured by the analyzer; see `_calibration/report.md` for how exact each one is. Sound numbers are from YouTube copies, not studio masters.", ""]
    L += ["## Overall, and strong against weak", ""]
    g = {"strong": [M[d["meta"]["slug"]] for d in strong]}
    if weak:
        g["weak (contrast set)"] = [M[d["meta"]["slug"]] for d in weak]
    L += table(g, list(g)) + [""]
    if weak and strong:
        gaps = []
        for key, label, nd in LABELS:
            a = [m[key] for m in g["strong"] if m.get(key) is not None]; b = [m[key] for m in g["weak (contrast set)"] if m.get(key) is not None]
            if key in ("sfx_offset_ms", "cuts_on_beat_over_chance"):   # signed and near zero: a ratio means nothing
                continue
            mid = np.mean if key == "has_voiceover" else np.median
            if len(a) >= 3 and len(b) >= 3 and mid(a) > 0 and mid(b) > 0:
                ra = float(mid(a) / mid(b))
                gaps.append((abs(np.log(ra)), f"| {label} | {mid(a):.{nd}f} | {mid(b):.{nd}f} | x{ra:.2f} |"))
        if gaps:
            L += ["### What separates strong from weak (largest gaps first)", "", "| measure | strong | weak | strong / weak |", "|---|---|---|---|"]
            L += [x for _, x in sorted(gaps, reverse=True)[:14]] + ["", f"The contrast set has only {len(weak)} videos, so read these gaps as hints, not rules.", ""]
    L += ["## Easing classes (share of well-measured moves)", "", "| group | 1st | 2nd | 3rd | 4th | 5th |", "|---|---|---|---|---|---|"]
    for name, ds, kind in [("strong: entrances", strong, "entrance"), ("strong: exits", strong, "exit"), ("weak: entrances", weak, "entrance"), ("weak: exits", weak, "exit")]:
        sh = class_shares(ds, kind)[:5]
        if sh:
            L.append(f"| {name} | " + " | ".join([f"{k} {v:.2f}" for k, v in sh] + [""] * (5 - len(sh))) + " |")
    L += ["", "## Per category", ""]
    cats = defaultdict(list)
    for d in strong:
        cats[d["meta"].get("category", "")].append(M[d["meta"]["slug"]])
    L += table(cats) + ["", "## Per year (trend)", ""]
    yrs = defaultdict(list)
    for d in strong:
        yrs[d["_year"]].append(M[d["meta"]["slug"]])
    L += table(yrs) + [""]
    tt = defaultdict(Counter)
    for d in strong:
        for t in d["transitions"]:
            tt[d["_year"]][t["type_guess"]] += 1
    if tt:
        kinds = [k for k, _ in sum(tt.values(), Counter()).most_common(8)]
        L += ["### Transition types per year (share of all transitions; types are the analyzer's guess)", "", "| year | " + " | ".join(kinds) + " |", "|---|" + "---|" * len(kinds)]
        for y in sorted(tt):
            n = sum(tt[y].values())
            L.append(f"| {y} | " + " | ".join(f"{tt[y][k] / n:.2f}" for k in kinds) + " |")
        L.append("")
    bd = breakdowns(recs)
    if any(b["scores"] for b in bd):
        L += ["## Quality scores (from the written breakdowns, 1 to 5)", "", "| video | " + " | ".join(SCORES) + " |", "|---|" + "---|" * len(SCORES)]
        for b in bd:
            L.append(f"| [{b['name']}](videos/{b['slug']}/breakdown.md) | " + " | ".join(f"{b['scores'][k]:g}" if k in b["scores"] else "" for k in SCORES) + " |")
        L.append("")
    dups = [d for d in recs if d.get("_dup_of")]
    if dups:
        L += ["## Reposts (counted once)", ""] + [f"- {d['_name']} ({d['meta']['date']}) is the same picture as `{d['_dup_of']}` (hash distance {d['_dup_ham']} of 64 bits)" for d in dups] + [""]
    vers = defaultdict(list)
    for d in recs:
        if not d.get("_dup_of") and d["meta"].get("brand"):
            vers[d["meta"]["brand"].lower()].append(d)
    vv = [v for v in vers.values() if len(v) > 1]
    if vv:
        L += ["## Same brand, different videos or versions (each counted)", ""] + [
            "- " + "; ".join(f"{d['_name']} {d['meta']['date']} ({d['specs']['duration']:.0f} s)" for d in v) for v in vv] + [""]
    if reel_rows:
        L += ["## Showreels and compilations (not in the numbers above)", ""]
        for r_ in reel_rows:
            L.append(f"- **{r_['name']}**: {r_['matched']} of {r_['shots']} shots matched to an analysed video ({r_['matched_share_of_time']:.0%} of its length)"
                     + (": " + ", ".join(f"`{k}` x{v}" for k, v in list(r_["sources"].items())[:12]) if r_["sources"] else ""))
        L.append("")
    (KNOW / "STATS.md").write_text("\n".join(L) + "\n", encoding="utf-8")


def scene_link_section(strong, M, section):
    """What ties one scene to the next, measured at every scene change (links.py)."""
    import links as LK
    sc = [l for d in strong for l in scene_changes(d)]
    L = ["## 2b. How scenes are linked", ""]
    if not sc:
        return L + ["Not measured yet: run `links.py`, then rebuild.", ""]
    n = len(sc); cls = Counter(LK.kind_class(l) for l in sc)
    q = lambda k: (lambda v: "n/a" if not v else f"{np.median(v) * 100:.0f} % (middle half of the videos {np.percentile(v, 25) * 100:.0f} to {np.percentile(v, 75) * 100:.0f} %)")([m[k] for m in M if m.get(k) is not None])
    L += [f"{n} scene changes in {sum(1 for d in strong if scene_changes(d))} videos. A scene change is a cut, a transition that replaces the picture, or a camera move to new content. "
          "Each one is checked for what carries across it. The labels come from small frames and are (inferred): open the linked sheet to judge an example.", "",
          "| class | what it means | share of all scene changes | per video |", "|---|---|---|---|",
          f"| content link | something of the old scene is still there in the new one: an element stays on screen, a shape grows into the next background, or the new picture matches the old one in position and size | {cls['content'] / n * 100:.0f} % | {q('link_content_share')} |",
          f"| motion link only | the change is one move (camera travel, motion that carries through the cut, a cut hidden in motion, old leaving while new arrives, a panel wipe) but nothing of the old scene remains | {cls['motion'] / n * 100:.0f} % | {q('link_motion_only_share')} |",
          f"| weak link only | only the background colour, a colour, or the focus point carries | {cls['weak'] / n * 100:.0f} % | {q('link_weak_only_share')} |",
          f"| no link found | a hard break | {cls['none'] / n * 100:.0f} % | {q('link_none_share')} |", ""]
    kinds = Counter(k for l in sc for k in l["strong"] + l["weak"])
    L += ["| link | class | scene changes that have it | share |", "|---|---|---|---|"]
    for k, v in kinds.most_common():
        L.append(f"| {k} | {'content' if k in LK.CONTENT else 'motion' if k in LK.MOTION else 'weak'} | {v} | {v / n * 100:.0f} % |")
    both = sum(1 for l in sc if len(l["strong"]) + len(l["weak"]) >= 2)
    L += ["", f"- {both / n * 100:.0f} % of scene changes have two or more links at once; the median number of links per scene change is {np.median([len(l['strong']) + len(l['weak']) for l in sc]):.0f}.",
          f"- The background colour stays the same across {kinds['background carries'] / n * 100:.0f} % of scene changes: most videos keep one canvas and change what is on it.",
          f"- Median jump of the focus point at a scene change: {np.median([l['eye_jump'] or 0 for l in sc]) * 100:.1f} % of the frame.",
          "- Not measured: the same subject shown again in a new framing (a character, a device) and links in meaning between the words. Those show up here only as \"colour carries\". "
          "An element that stays but moves far while the picture behind it is replaced is also missed.",
          "- For a build: `scene_links.py` checks a spec against these numbers (`build.py check`); see `references/build.md`, Scene links.", ""]
    return L + section("", "scene link:", "Examples of each link (the sheet shows the frames before, during and after).")


def write_playbook(recs, entries):
    strong = counted(recs)
    n = len(strong)
    p = KNOW / "PLAYBOOK.md"
    notes = ""
    if p.exists():
        m = re.search(re.escape(NOTES_A) + r"(.*?)" + re.escape(NOTES_B), p.read_text(encoding="utf-8"), re.S)
        notes = m.group(1) if m else ""
    by = defaultdict(list)
    for e in entries:
        if e["role"] == "strong":
            by[e["tech"]].append(e)
    nv = lambda es: len({e["slug"] for e in es})
    M = [metrics(d) for d in strong]

    def med(k, nd=0):
        v = [m[k] for m in M if m.get(k) is not None]
        return f"{np.median(v):.{nd}f}" if v else "n/a"

    L = ["# Motion playbook (measured)", "",
         f"Rebuilt {time.strftime('%Y-%m-%d %H:%M')} from {n} videos (reposts, showreels and the contrast set are left out). "
         "Every technique is listed once with the number of videos it was seen in and links to examples. "
         "Numbers are measured; anything marked (guess) is the analyzer's label and should be checked on the linked sheet. "
         "Search it with `mva.py find \"...\"`, browse it in `gallery.html`, and see `STATS.md` for per-category and per-year numbers.", "",
         NOTES_A + (notes or "\n\nWrite your own notes here. This block is kept when the playbook is rebuilt.\n\n") + NOTES_B, ""]

    L += ["## 1. Easing library", "",
          "Grouped by what the move does, the curve class and the length. Bezier and After Effects influence are the median of the group "
          "(frames are at 25 fps). Only moves measured with high or medium confidence are used.", "",
          "| move | curve | length | bezier (median) | AE out / in influence | overshoot | seen in | examples |", "|---|---|---|---|---|---|---|---|"]
    for r_ in [r_ for r_ in easing_library(strong) if r_["videos"] >= max(1, min(3, n // 10))][:40]:
        L.append(f"| {r_['kind']} | {r_['class']} | {r_['ms']:.0f} ms ({r_['frames_25']:.0f} f) | ({', '.join(f'{x:g}' for x in r_['bezier'])}) | {r_['out_inf']:.0f} % / {r_['in_inf']:.0f} % | "
                 f"{r_['overshoot']:.1f} % | {r_['videos']} videos, {r_['moves']} moves | {r_['examples']} |")
    L += ["", f"Typical lengths: entrance {med('entrance_ms')} ms, exit {med('exit_ms')} ms. Share of moves with overshoot above 3 %: {med('overshoot_share', 2)}.", ""]

    def section(title, prefix, intro, top=30):
        rows = sorted(((t, es) for t, es in by.items() if t.startswith(prefix)), key=lambda x: (-nv(x[1]), -len(x[1])))
        o = ([title, ""] if title else []) + [intro, ""]
        if not rows:
            return o + ["Nothing measured yet.", ""]
        o += ["| technique | seen in | examples kept | typical length | examples |", "|---|---|---|---|---|"]
        for t, es in rows[:top]:
            o.append(f"| {t[len(prefix):].strip() or t} | {nv(es)} of {n} videos | {len(es)} | {np.median([e['dur_ms'] for e in es]):.0f} ms | {', '.join(_link(e) for e in _best(es, 3))} |")
        return o + [""]

    L += section("## 2. Transition library", "transition:", "Types are the analyzer's guess (guess); the linked sheet shows the frames.")
    L += scene_link_section(strong, M, section)
    L += section("## 3. Entrances", "entrance:", "How elements come in. Up to 4 examples are kept per video and style.")
    L += section("## 4. Exits", "exit:", "How elements leave.")
    L += section("## 5. Moves in place", "move / change:", "Changes to elements that are already on screen.", 20)
    L += section("## 6. Easing character and paths", "easing:", "Moves with a measured overshoot or pull-back.") + section("", "path:", "Moves whose path bends.")
    L += section("## 7. Stagger and sequences", "stagger:", f"Median gap between staggered elements: {med('stagger_ms')} ms.") + section("", "sequence:", "Pieces that appear one after another along a line.")
    L += section("## 8. Camera", "camera:", f"Whole-frame moves (camera moves and transition moves, not drift). Median {med('camera_moves_per_min', 1)} per minute.")
    L += section("## 9. Text", "text", f"On-screen time per word: {med('text_ms_per_word')} ms. Words on screen per second: {med('text_words_per_s', 2)}.")
    L += section("## 10. Photo slots", "photo slot:", "Faces only: product shots, screenshots and logos are not detected. Shape, ring and glow are measured around the face.")
    L += section("## 11. Colour", "colour:", f"Share of time on a light theme: {med('light_share', 2)}. Share of the picture in saturated colour: {med('colour_share', 3)}; in the brand colour: {med('brand_colour_share', 3)}.")
    L += section("## 12. Sound effects", "sound:", "Kinds are guesses from the signal (the calibration clip got 3 of 7 right); times are exact to about 20 ms. "
                 f"Median {med('sfx_per_min', 1)} hits per minute; sound minus picture {med('sfx_offset_ms')} ms; share of picture events with a sound {med('events_with_sound_share', 2)}.")
    vo = [m["has_voiceover"] for m in M if m.get("has_voiceover") is not None]
    L += ["## 13. Music, voice and pacing", "",
          f"- Tempo (sure beat grids only): {med('bpm')} bpm. Cuts on the beat, above chance: {med('cuts_on_beat_over_chance', 2)}.",
          f"- Voiceover in {np.mean(vo) if vo else 0:.0%} of videos; pace {med('voice_words_per_s', 2)} words per second; voice sits {med('voice_over_music_lu', 1)} LU above the music.",
          f"- Shots: {med('shots_per_min', 1)} per minute, median length {med('shot_median_s', 2)} s. Picture events: {med('events_per_s', 2)} per second. Fully still frames: {med('still_share', 3)} of the video.", ""]
    bd = breakdowns(recs)
    L += ["## 14. Lessons from the written breakdowns", ""]
    if any(b["lessons"] for b in bd):
        for b in bd:
            if b["lessons"]:
                L += [f"**[{b['name']}](videos/{b['slug']}/breakdown.md)** ({b['cat']})", ""] + [f"- {x}" for x in b["lessons"]] + [""]
    else:
        L += ["No breakdowns written yet.", ""]
    L += ["## 15. Script formulas, storyboard patterns, After Effects recipes", "",
          "These come from the written breakdowns (sections 2, 3 and 8 of each `breakdown.md`), not from measurement. Videos with a breakdown: "
          + (", ".join(f"[{b['name']}](videos/{b['slug']}/breakdown.md)" for b in bd) or "none yet") + ".", ""]
    p.write_text("\n".join(L) + "\n", encoding="utf-8")


GALLERY = r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Motion technique gallery</title>
<style>
:root{--bg:#f6f6f4;--panel:#fff;--ink:#1c1d1f;--mute:#6b6f76;--line:#e2e2de;--acc:#2456d6}
@media (prefers-color-scheme: dark){:root{--bg:#16171a;--panel:#1f2125;--ink:#ecedee;--mute:#9a9fa8;--line:#30333a;--acc:#7da2ff}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.45 system-ui,Segoe UI,sans-serif;display:grid;grid-template-columns:320px 1fr;height:100vh}
aside{border-right:1px solid var(--line);overflow:auto;padding:12px;background:var(--panel)}main{overflow:auto;padding:16px}
input,select{width:100%;padding:7px 9px;margin:0 0 8px;border:1px solid var(--line);border-radius:6px;background:var(--bg);color:var(--ink);font:inherit}
h1{font-size:16px;margin:0 0 10px}h2{font-size:15px;margin:0 0 4px}.g{font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:var(--mute);margin:12px 0 4px}
.t{display:flex;justify-content:space-between;gap:8px;padding:4px 6px;border-radius:5px;cursor:pointer}.t:hover{background:var(--bg)}.t.on{background:var(--acc);color:#fff}
.t span:last-child{color:var(--mute);white-space:nowrap}.t.on span:last-child{color:#fff}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(330px,1fr));gap:14px;margin-top:12px}
.c{background:var(--panel);border:1px solid var(--line);border-radius:8px;overflow:hidden}.c img,.c video{width:100%;display:block;background:#000;max-height:260px;object-fit:contain}
.c div{padding:9px 11px}.c b{display:block}.c small{color:var(--mute);display:block;margin-top:3px;overflow-wrap:anywhere}.c a{color:var(--acc);text-decoration:none;margin-right:10px}
.sub{color:var(--mute)}@media(max-width:800px){body{grid-template-columns:1fr;height:auto}aside{border-right:0;border-bottom:1px solid var(--line);max-height:45vh}}
</style></head><body>
<aside><h1>Motion technique gallery</h1><input id="q" placeholder="search: zoom, circle, stagger, brand..."><select id="cat"></select><select id="yr"></select><div id="list"></div></aside>
<main><h2 id="title"></h2><div class="sub" id="sub"></div><div class="cards" id="cards"></div></main>
<script src="gallery_data.js"></script>
<script>
const E=DATA.entries,$=id=>document.getElementById(id);let cur=null;
const uniq=a=>[...new Set(a)].sort(),esc=s=>String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
$("cat").innerHTML='<option value="">all categories</option>'+uniq(E.map(e=>e.cat)).map(c=>`<option>${esc(c)}</option>`).join("");
$("yr").innerHTML='<option value="">all years</option>'+uniq(E.map(e=>e.year)).map(c=>`<option>${esc(c)}</option>`).join("");
const nvid=a=>new Set(a.map(e=>e.slug)).size;
function pool(){const q=$("q").value.toLowerCase().split(/\s+/).filter(Boolean),c=$("cat").value,y=$("yr").value;
 return E.filter(e=>(!c||e.cat===c)&&(!y||e.year===y)&&q.every(w=>(e.tech+" "+e.detail+" "+e.name).toLowerCase().includes(w)));}
function draw(){const p=pool(),by={};p.forEach(e=>{(by[e.tech]=by[e.tech]||[]).push(e)});
 const techs=Object.keys(by).sort((a,b)=>a.split(":")[0].localeCompare(b.split(":")[0])||nvid(by[b])-nvid(by[a]));
 if(!by[cur])cur=techs[0];let h="",g="";
 techs.forEach(t=>{const grp=t.split(":")[0];if(grp!==g){g=grp;h+=`<div class="g">${esc(g)}</div>`}
  h+=`<div class="t${t===cur?" on":""}" data-t="${encodeURIComponent(t)}"><span>${esc(t.slice(t.indexOf(":")+1).trim()||t)}</span><span>${nvid(by[t])} videos</span></div>`});
 $("list").innerHTML=h||"<p class=sub>Nothing matches.</p>";
 const all=by[cur]||[],es=all.slice().sort((a,b)=>(b.clip?1:0)-(a.clip?1:0)||(b.conf==="high")-(a.conf==="high")||b.rank-a.rank).slice(0,120);
 $("title").textContent=cur||"";$("sub").textContent=cur?`${all.length} examples in ${nvid(all)} videos (showing ${es.length}). Built ${DATA.built}. Sound and transition kinds are the analyzer's guess.`:"";
 $("cards").innerHTML=es.map(e=>`<div class="c">${e.clip?`<video src="${e.clip}" muted loop playsinline preload="metadata" onmouseenter="this.play()" onmouseleave="this.pause()" controls></video>`:e.img?`<a href="${e.img}" target="_blank"><img loading="lazy" src="${e.img}"></a>`:""}
  <div><b>${esc(e.name)} <span class="sub">${e.tc} · #${e.f0} · ${e.dur_ms} ms</span></b><small>${esc(e.cat)} · ${e.year}${e.conf?" · confidence "+e.conf:""}</small><small>${esc(e.detail)}</small>
  <small><a href="videos/${e.slug}/digest.md">digest</a>${e.bd?`<a href="videos/${e.slug}/breakdown.md">breakdown</a>`:""}${e.img?`<a href="${e.img}" target="_blank">frames</a>`:""}</small></div></div>`).join("");}
$("list").onclick=ev=>{const t=ev.target.closest(".t");if(t){cur=decodeURIComponent(t.dataset.t);draw()}};
["q","cat","yr"].forEach(i=>$(i).oninput=draw);draw();
</script></body></html>
"""


def write_gallery(recs, entries):
    has_bd = {d["meta"]["slug"] for d in recs if (d["_dir"] / "breakdown.md").exists()}
    rows = []
    for e in entries:
        if e["role"] != "strong":
            continue
        c = clip_path(e)
        rows.append({**{k: e[k] for k in ("tech", "slug", "name", "cat", "year", "f0", "tc", "dur_ms", "detail", "img", "conf")}, "rank": round(e["rank"], 2),
                     "clip": c.relative_to(KNOW).as_posix() if c.exists() else None, "bd": e["slug"] in has_bd})
    (KNOW / "gallery_data.js").write_text("const DATA = " + json.dumps({"built": time.strftime("%Y-%m-%d %H:%M"), "entries": rows}, ensure_ascii=False) + ";\n", encoding="utf-8")
    (KNOW / "gallery.html").write_text(GALLERY, encoding="utf-8")
    return len(rows)


def build(clips=0):
    recs = load()
    if not recs:
        log("no analysed videos yet"); return
    entries = techniques(recs)
    rr = reels(recs)
    jdump(KNOW / "techniques.json", {"built": time.strftime("%Y-%m-%d %H:%M"), "entries": entries})
    jdump(KNOW / "reels.json", rr)
    made = make_clips(entries, recs, clips) if clips else 0
    write_stats(recs, rr)
    write_eases(recs)
    write_playbook(recs, entries)
    g = write_gallery(recs, entries)
    log(f"knowledge base: {len(recs)} videos ({len(counted(recs))} counted, {len(counted(recs, 'weak'))} contrast, {sum(1 for d in recs if d['_role'] == 'reel')} reels, "
        f"{sum(1 for d in recs if d.get('_dup_of'))} reposts), {len(entries)} technique examples in {len({e['tech'] for e in entries})} techniques, {g} in the gallery, {made} new clips")


def search(query, clips=0):
    t = jload(KNOW / "techniques.json")
    if not t:
        print("run `mva.py kb` first"); return
    hits, total, vids = find(t["entries"], query)
    print(f"{total} examples in {vids} videos for \"{query}\" (showing {len(hits)}):")
    if clips:
        make_clips(t["entries"], load(), only=hits[:clips])
    for e in hits:
        c = clip_path(e)
        print(f"- {e['name']} {e['tc']} #{e['f0']} ({e['dur_ms']} ms) | {e['tech']} | {e['detail']}\n    frames: {KNOW / e['img'] if e['img'] else '-'}" + (f"\n    clip: {c}" if c.exists() else ""))

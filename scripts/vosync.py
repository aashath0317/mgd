"""vosync.py: does the picture say what the voice is saying, at the moment it says it?

  build.py words <project>          when each word of each voice clip is spoken -> audio/vo/words.json
  build.py sync <project>           every element that shows a spoken word against the frame that word is spoken,
                                    and every scene change against the end of its sentence -> verify/voice_sync.md
  build.py sync <project> --apply   move those elements onto their words and lengthen scenes whose change starts
                                    before the voice has finished (motion_spec.json is rewritten; a backup is kept)

Why: the first video made with a voice per scene had every line start with its scene, and still looked out of step.
Inside a scene the parts arrived on a fixed stagger from the scene's first frame, so on a long sentence the picture
ran 1.5 to 2 s ahead of the words ("Verify, Set up, Spend" were all on screen before the first was spoken), and the
scene changes began while the last word was still being said.

Word times come from faster-whisper on each clip when it is installed (to about 50 ms). Without it they are
estimated from the letters of each word across the clip (rough, marked "estimated").
"""
import copy, json, re, shutil, subprocess, time
from pathlib import Path
import spec as SP
from mva_common import log

EARLY = 10        # frames at 25 fps: an element may arrive up to this long before its word starts
LATE = 6          # ... and no later than this after the word has started
NUM = {"zero": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9", "ten": "10",
       "eleven": "11", "twelve": "12", "twenty": "20", "thirty": "30", "forty": "40", "fifty": "50", "hundred": "100", "percent": "%"}
STOP = set("a an the of to in on for and or with your you our is are it its this that from by at as be get up all so".split())


def _tok(s):
    out = []
    for w in re.findall(r"[A-Za-z]+|\d+(?:[.,]\d+)?|%", str(s).lower()):
        w = NUM.get(w, w).replace(",", "")
        out.append(w)
    return out


def _clips(proj):
    d = Path(proj) / "audio" / "vo"
    return {p.stem: p for p in sorted(d.glob("*")) if p.suffix.lower() in (".mp3", ".wav", ".m4a", ".flac") and p.stem != "vo"} if d.exists() else {}


def _seconds(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)], capture_output=True, text=True)
    try:
        return float(r.stdout.strip().split(",")[0])
    except ValueError:
        return 0.0


def _whisper(p):
    import numpy as np
    import speech
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True).stdout
    y = np.frombuffer(raw, dtype=np.float32)
    model, _ = speech._load()
    segs, _info = model.transcribe(y, task="transcribe", word_timestamps=True, vad_filter=False, beam_size=5, condition_on_previous_text=False)
    return [{"w": w.word.strip(), "s": round(float(w.start), 3), "e": round(float(w.end), 3)} for s in segs for w in (s.words or [])]


def _estimate(text, secs):
    ws = text.split(); pad = 0.06
    n = sum(len(re.sub(r"\W", "", w)) + 1.5 + (3 if re.search(r"[.,:;!?]$", w) else 0) for w in ws) or 1
    t = pad; out = []
    for w in ws:
        d = (len(re.sub(r"\W", "", w)) + 1.5) / n * max(0.1, secs - 2 * pad); tail = (3 / n * (secs - 2 * pad)) if re.search(r"[.,:;!?]$", w) else 0
        out.append({"w": w, "s": round(t, 3), "e": round(t + d, 3)}); t += d + tail
    return out


def words(proj, quiet=False):
    """audio/vo/words.json: {line id: {"seconds", "source", "words": [{"w", "s", "e"}]}} (seconds inside the clip)."""
    proj = Path(proj); clips = _clips(proj)
    if not clips:
        raise SP.SpecError("no voice clips in audio/vo/ (one per script line: L1.mp3 ...). Run `build.py voice` or put the user's clips there first")
    import film; sp = proj / "motion_spec.json"; spec = json.loads(sp.read_text(encoding="utf-8")) if sp.exists() else {"script": film.lines(proj)}; text = {l["id"]: l.get("text", "") for l in spec.get("script") or []}
    out = {}; how = None
    for lid, p in clips.items():
        secs = _seconds(p); ws = None
        if how != "estimated":
            try:
                ws = _whisper(p); how = "whisper"
            except Exception as ex:                         # not installed on this PC, or no graphics libraries
                if how is None and not quiet:
                    log("  word times are estimated from the letters (faster-whisper is not usable here:", repr(ex)[:80] + ")")
                how = "estimated"
        if not ws:
            ws = _estimate(text.get(lid, ""), secs)
        out[lid] = {"seconds": round(secs, 3), "source": how if ws and how == "whisper" else "estimated", "words": ws}
    (proj / "audio" / "vo" / "words.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    if not quiet:
        log(f"word times: {len(out)} clips, {sum(len(v['words']) for v in out.values())} words ({how}) -> {proj / 'audio' / 'vo' / 'words.json'}")
    return out


# ---------------------------------------------------------------- the check
def _raw_layers(spec):
    """{(shot id, layer id): raw layer}, groups walked."""
    out = {}

    def walk(Ls, sid):
        for L in Ls or []:
            out[(sid, L.get("id"))] = L; walk(L.get("layers"), sid)
    for s in spec.get("shots") or []:
        walk(s.get("layers"), s.get("id"))
    return out


def _appear(l, by=None):
    """Local frame at which a layer starts to arrive. A layer inside a group arrives no earlier than the group does."""
    fs = [p["keys"][0]["f"] for pn, p in l["p"].items() if p and "keys" in p and pn not in ("value", "fill", "stroke")]
    own = min(fs) if fs else max(0, l.get("in") or 0)
    par = (by or {}).get(l.get("parent"))
    if par is not None and not par.get("cam") and not par.get("rig"):
        own = max(own, _appear(par, by))
    return own


def _raw_id(sid, l, by, raw):
    """The id of the layer in the written spec that a compiled layer came from (a text block's lines and a group's parts are its children)."""
    x = l
    while x is not None and not x.get("cam") and not x.get("rig"):
        if (sid, x["id"]) in raw:
            return x["id"]
        x = by.get(x.get("parent"))
    return None


def _match(want, allw):
    """The spoken word a caption belongs to: where most of its words are spoken in order (so "1 back" finds "one back", not the first "one")."""
    best = None
    for i, w in enumerate(allw):
        if not w["t"] or want[0] not in w["t"]:
            continue
        j = i; n = 0
        for t in want:
            k = next((x for x in range(j, min(j + 3, len(allw))) if t in allw[x]["t"]), None)
            if k is None:
                break
            n += 1; j = k + 1
        if best is None or n > best[0]:
            best = (n, w)
    if best:
        return best[1]
    return next((w for w in allw if any(t in w["t"] for t in want[:2])), None)


def _lead_start(c, sh):
    """Global frame at which the change out of this shot begins to disturb its picture (None: the last shot)."""
    tr = sh.get("tr_out")
    cut = sh["start"] + sh["dur"]
    if not tr:
        return cut if sh is not c["shots"][-1] else None
    if tr["type"] in ("grow", "whip"):
        return tr["at"]
    if tr["type"] == "blur":
        fx = [f for f in c.get("fx") or [] if f["in"] <= cut <= f["out"]]
        return min([f["in"] for f in fx] + [cut])
    return cut


def measure(proj):
    proj = Path(proj); c = SP.compile_project(proj); fps = c["fps"]; k = fps / 25
    spec = json.loads((proj / "motion_spec.json").read_text(encoding="utf-8")); raw = _raw_layers(spec)
    wp = proj / "audio" / "vo" / "words.json"
    W = json.loads(wp.read_text(encoding="utf-8")) if wp.exists() else words(proj, quiet=True)
    newer = [p for p in _clips(proj).values() if p.stat().st_mtime > wp.stat().st_mtime] if wp.exists() else []
    if newer:
        W = words(proj, quiet=True)
    lines = []
    for L in c["script"]:
        if L["id"] not in W:
            continue
        ws = [{"w": w["w"], "t": _tok(w["w"]), "s": L["at"] + w["s"] * fps, "e": L["at"] + w["e"] * fps} for w in W[L["id"]]["words"]]
        if ws:
            lines.append({"id": L["id"], "text": L["text"], "at": L["at"], "words": ws, "end": ws[-1]["e"], "source": W[L["id"]]["source"]})
    rows, changes = [], []
    for sh in c["shots"]:
        a, b = sh["start"], sh["start"] + sh["dur"]
        mine = [l for l in lines if a - 6 <= l["at"] < b]
        allw = [w for l in mine for w in l["words"]]; by = {l["id"]: l for l in sh["layers"]}
        for l in sh["layers"]:
            rid = _raw_id(sh["id"], l, by, raw); r = raw.get((sh["id"], rid)) or {}
            say = r.get("say"); istext = l["type"] == "text" and isinstance(l.get("text"), dict)
            if not istext and not isinstance(say, str):
                continue                                              # a shape or group is tied to a word only when it says so
            txt = l["text"].get("text", "") if istext else f"({r.get('type', 'layer')})"; size = l["text"].get("size", 0) if istext else c["H"]
            if say is False or (say is None and size < 0.035 * c["H"]):
                continue                                              # small print and labels: not tied to a word
            cnt = l.get("counter")
            if cnt and "value" in l["p"] and "keys" in l["p"]["value"]:
                vk = l["p"]["value"]["keys"]; want = _tok(say) if say else _tok(str(int(vk[-1]["v"]) if float(vk[-1]["v"]).is_integer() else vk[-1]["v"]))
                hit = next((w for w in allw if any(t in w["t"] for t in want)), None)
                if not hit:
                    continue
                land = a + vk[-1]["f"]; off = land - hit["e"]
                flag = "LATE" if off > 2 * k else "EARLY" if land < hit["s"] - 12 * k else ""
                rows.append({"shot": sh["id"], "layer": l["id"], "raw": rid, "kind": "counter", "shows": f"counts {vk[0]['v']:g} to {vk[-1]['v']:g}", "word": hit["w"], "word_s": hit["s"], "word_e": hit["e"],
                             "at": land, "off": off, "flag": flag, "fix": round(hit["e"] - 1 * k - land), "from_zero": float(vk[0]["v"]) == 0 and float(vk[-1]["v"]) >= 3})
                continue
            want = [t for t in (_tok(say) if say else _tok(txt)) if t not in STOP]
            if not want:
                continue
            hit = _match(want, allw)
            if not hit:
                continue
            ap = a + _appear(l, by); off = ap - hit["s"]
            flag = "EARLY" if off < -EARLY * k else "LATE" if off > LATE * k else ""
            rows.append({"shot": sh["id"], "layer": l["id"], "raw": rid, "kind": "text", "shows": txt[:40], "word": hit["w"], "word_s": hit["s"], "word_e": hit["e"], "at": ap, "off": off, "flag": flag,
                         "fix": round(hit["s"] - 3 * k - ap), "from_zero": False})
        lead = _lead_start(c, sh)
        if lead is not None and mine:
            end = max(l["end"] for l in mine); last = max(mine, key=lambda l: l["end"])["words"][-1]["w"]
            over = end + 2 * k - lead
            changes.append({"shot": sh["id"], "type": (sh.get("tr_out") or {}).get("type", "cut"), "lead": lead, "voice_end": end, "last": last, "over": over, "flag": "CUTS THE VOICE" if over > 0 else ""})
    return {"c": c, "rows": rows, "changes": changes, "lines": lines, "estimated": any(l["source"] != "whisper" for l in lines)}


def report(proj, m=None):
    proj = Path(proj); m = m or measure(proj); c = m["c"]; fps = c["fps"]; t = lambda f: f"{f / fps:.2f} s"
    bad = [r for r in m["rows"] if r["flag"]]; cut = [x for x in m["changes"] if x["flag"]]; zero = [r for r in m["rows"] if r["from_zero"]]
    L = [f"# Voice and picture: {c['name']}", "", time.strftime("%Y-%m-%d %H:%M"), "",
         f"{len(m['rows'])} elements that show a spoken word, {len(bad)} out of step; {len(m['changes'])} scene changes, {len(cut)} begin before the voice has finished."
         + (" Word times are **estimated** from the letters (faster-whisper is not installed here): read differences under 0.3 s as nothing." if m["estimated"] else " Word times from faster-whisper (about 0.05 s)."), "",
         f"An element should arrive between {EARLY / 25:.1f} s before its word starts and {LATE / 25:.2f} s after. A counter should land on its number as the number is spoken. "
         "A scene change should not begin until the scene's sentence has ended.", "",
         "## Elements against their words", "", "| scene | element | shows | the word | spoken at | on screen at | difference | |", "|---|---|---|---|---|---|---|---|"]
    for r in m["rows"]:
        L.append(f"| {r['shot']} | {r['layer']} | {r['shows']} | {r['word']} | {t(r['word_s'])} | {t(r['at'])}{' (lands)' if r['kind'] == 'counter' else ''} | {r['off'] / fps:+.2f} s | {('**' + r['flag'] + '**') if r['flag'] else 'ok'} |")
    L += ["", "## Scene changes against the voice", "", "| out of | change | begins | the voice ends (last word) | overlap | |", "|---|---|---|---|---|---|"]
    for x in m["changes"]:
        L.append(f"| {x['shot']} | {x['type']} | {t(x['lead'])} | {t(x['voice_end'])} ({x['last']}) | {max(0, x['over']) / fps:.2f} s | {('**' + x['flag'] + '**') if x['flag'] else 'ok'} |")
    if zero:
        L += ["", "## Counters that start at zero", "", "These show wrong numbers on the way (\"1 million\", \"18 %\") in large type. Start a counter close to its final value, or count something that is true at every step.", ""]
        L += [f"- {r['shot']} / {r['layer']}: {r['shows']}" for r in zero]
    L += ["", "## What to do", "", "- EARLY: the picture gives the answer before the voice gets there. Move the element to its word (`build.py sync <project> --apply` does it), or give the layer `\"say\": \"<the word it belongs to>\"` when the wrong word was matched, or `\"say\": false` when it is not tied to the voice.",
          "- LATE: the voice has moved on. Move it earlier, or shorten what comes before it.",
          "- CUTS THE VOICE: lengthen the scene so its change begins after the last word (`--apply`), or use a change with a short lead (`zoom`, `overlap`, `cut`).",
          "- Then look at the frames at each word: is the thing being named the thing that is moving?"]
    out = proj / "verify"; out.mkdir(exist_ok=True); (out / "voice_sync.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"voice and picture: {len(bad)} of {len(m['rows'])} elements out of step, {len(cut)} of {len(m['changes'])} scene changes begin before the voice has finished"
          + (f", {len(zero)} counters start at zero" if zero else "") + f" -> {out / 'voice_sync.md'}")
    for r in bad:
        print(f"  {r['flag']:5} {r['shot']} / {r['layer']} ({r['shows']}): on screen {t(r['at'])}, \"{r['word']}\" spoken {t(r['word_s'])} ({r['off'] / fps:+.2f} s)")
    for x in cut:
        print(f"  {x['flag']} {x['shot']}: the {x['type']} begins {t(x['lead'])}, \"{x['last']}\" ends {t(x['voice_end'])}")
    return m


# ---------------------------------------------------------------- the fix
def _shift_layer(L, d):
    for k in ("enter", "exit"):
        if isinstance(L.get(k), dict) and "at" in L[k]:
            L[k]["at"] = max(0, int(L[k]["at"]) + d)
    for a in L.get("anim") or []:
        if "keys" in a:
            a["keys"] = [[max(0, k[0] + d)] + list(k[1:]) for k in a["keys"]]
        elif "at" in a:
            a["at"] = max(0, int(a["at"]) + d)
    if L.get("click"):
        L["click"] = [max(0, f + d) for f in L["click"]]


def _floor(L):
    fs = [L[k]["at"] for k in ("enter", "exit") if isinstance(L.get(k), dict) and "at" in L[k]]
    fs += [k[0] for a in L.get("anim") or [] for k in a.get("keys") or []] + [a["at"] for a in L.get("anim") or [] if "at" in a and "keys" not in a]
    return min(fs) if fs else 0


def apply(proj):
    proj = Path(proj); sp = proj / "motion_spec.json"
    bak = proj / "build" / f"motion_spec.before_sync.{time.strftime('%Y%m%d-%H%M%S')}.json"; bak.parent.mkdir(exist_ok=True); shutil.copy2(sp, bak)
    spec = json.loads(sp.read_text(encoding="utf-8")); m = measure(proj); n_len = n_mov = 0
    # 1. scenes whose change begins before the voice has finished get the missing frames
    starts = {}; f = 0
    for s in spec["shots"]:
        starts[s["id"]] = f; f += int(s["dur"])
    add = {x["shot"]: int(-(-x["over"] // 1)) for x in m["changes"] if x["over"] > 0}
    for s in spec["shots"]:
        n = add.get(s["id"])
        if not n:
            continue
        end = starts[s["id"]] + int(s["dur"]); s["dur"] = int(s["dur"]) + n; n_len += 1
        tr = s.get("out")
        for L in spec.get("script") or []:
            if L["at"] >= end - 6:
                L["at"] += n
        for C in spec.get("carry") or []:
            for a in C.get("anim") or []:
                if "keys" in a:
                    a["keys"] = [[k[0] + (n if k[0] >= end else 0)] + list(k[1:]) for k in a["keys"]]
            for key in ("in", "out"):
                if isinstance(C.get(key), (int, float)) and C[key] >= end:
                    C[key] += n
            if C.get("click"):
                C["click"] = [f + (n if f >= end else 0) for f in C["click"]]
        for sid in starts:
            if starts[sid] >= end:
                starts[sid] += n
        _ = tr
    sp.write_text(json.dumps(spec, indent=1, ensure_ascii=False), encoding="utf-8")
    # 2. elements onto their words (measured again, the scenes have moved)
    m = measure(proj); spec = json.loads(sp.read_text(encoding="utf-8")); raw = _raw_layers(spec)
    done = set()
    for r in m["rows"]:
        L = raw.get((r["shot"], r.get("raw")))
        if not r["flag"] or not L or (r["shot"], r["raw"]) in done:
            continue                                                  # a block of several lines moves once, with its first line
        done.add((r["shot"], r["raw"]))
        d = max(int(r["fix"]), -_floor(L))
        if d:
            _shift_layer(L, d); n_mov += 1
    sp.write_text(json.dumps(spec, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"sync applied: {n_len} scenes lengthened, {n_mov} elements moved onto their words. Backup: {bak}")
    print("Parts that belong to a moved element (its underline, its icon) did not move with it: give them the same \"say\" and run again, or move them by hand. Then run check, board and look.")
    return report(proj)

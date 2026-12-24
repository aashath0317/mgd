"""build.py: from a motion spec to an After Effects project, a render, an asset request and a delivery.

  build.py new "<name>" --look=3d|2d     start a video: HTML film first, then After Effects (commands of a film project: see film.py)
  build.py new "<name>" --look=2d --storyboard     the older way: brief, script, storyboard and starter spec. All commands below are for these projects:
  build.py check <project>               compile the spec; print lengths, scene links, warnings, reading times
  build.py ideas <project>               how reference videos pictured lines like each script line: one sheet of frames per line
                                         -> ideas/ (look at them before writing the storyboard; ideas only, never copy a frame)
  build.py words <project>               when each word of each voice clip is spoken -> audio/vo/words.json
  build.py sync <project> [--apply]      the picture against the voice, word by word, and scene changes against the end of
                                         each sentence -> verify/voice_sync.md (--apply moves elements onto their words)
  build.py proto <project> [--video]     write proto/index.html (and proto_<format>.mp4 with --video)
  build.py board <project>               the storyboard as pictures: storyboard/storyboard.html and storyboard.jpg, one still per scene
                                         drawn from the spec. The user approves THIS before `ae`.
  build.py life <project> [--style 01]   is it alive or rigid: motion measured on the prototype and compared with the library,
                                         scene by scene -> storyboard/life.md. Run it with `board`, before the user sees the storyboard.
  build.py ae <project> [--shots S02,S05] [--formats 9:16,1:1]
                                         build (or rebuild some shots of) the After Effects project
  build.py render <project> [--shots ..] [--format 9:16] [--proto]
                                         render MAIN with aerender, in parts -> renders/<name> preview.mp4
                                         (--proto, or a PC without After Effects: the same file from the browser prototype)
  build.py verify <project> [--format ..] values in After Effects against the spec, render against the prototype
  build.py assets <project>              the asset request table (which images to send) with a picture of each slot
  build.py replace <project> [--restore SLOT,..] [--no-render]
                                         put the images from assets/inbox into their slots, check them, re-render
  build.py voices [<search>]             the ElevenLabs voices on the user's account
  build.py voice <project> --voice <id> [--model id] [--lines L1,L3] [--take a]
                                         one voice clip per script line with ElevenLabs -> audio/vo/
  build.py sfx <project> [--only whoosh,pop]
                                         the effects the cues need, with ElevenLabs -> audio/sfx/<kind>.wav
  build.py sound <project> [--music file] [--vo file] [--off 290,296] [--on 290|all] [--risers] [--no-sfx] [--bundled]
                                         cue list, effects from audio/sfx/, mix, loudness check -> audio/
                                         every effect is also its own file in audio/parts/; --off removes single effects by frame
  build.py deliver <project>             master mp4 with sound, the other formats, captions, QA checklist
  build.py all <project>                 proto, ae, render, verify, assets in one go

<project> is a folder name under Projects/ (or a path). Everything is written inside the project folder.
"""
import json, re, shutil, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE / "ae"))
import spec as SP
import proto as PR
from mva_common import CFG, ROOT, log, jdump, jload, slugify, run

LIB = HERE / "ae" / "lib.jsx"


def tag(c):
    return c["format"].replace(":", "x")


def is_base(c):
    return c["format"] == c["base_format"]


def aep_path(proj, c):
    return proj / "ae" / f"{slugify(c['name'], 60)}.aep"


def main_name(c):
    return f"MAIN - {c['name']}" if is_base(c) else f"MAIN {tag(c)} - {c['name']}"


def spec_js(proj, c):
    """The compiled spec as a file After Effects can read (ASCII only, no raw newlines in strings)."""
    p = proj / "build" / f"compiled_{tag(c)}.js"
    p.parent.mkdir(exist_ok=True)
    p.write_text("$.global.MVA_SPEC = " + json.dumps(c, ensure_ascii=True, separators=(",", ":")) + ";\n", encoding="utf-8")
    return p


def formats(proj, extra=None):
    m = SP.load(proj).get("meta") or {}
    out = [None]
    for f in (extra if extra is not None else m.get("formats") or []):
        if f not in SP.FORMATS:
            raise SP.SpecError(f"unknown format {f!r}: use one of {', '.join(SP.FORMATS)}")
        if f not in out:
            out.append(f)
    return out


def ae_ok(txt, what):
    bad = [l for l in txt.splitlines() if l.startswith(("ERROR", "ABORT"))]
    if bad:
        raise RuntimeError(f"{what} failed in After Effects: {bad[0]}")


# ---------------------------------------------------------------- commands
def cmd_new(name):
    proj = SP.PROJECTS / slugify(name, 60)
    if (proj / "motion_spec.json").exists():
        raise SystemExit(f"{proj} already has a motion_spec.json")
    for d in ("assets/inbox", "assets/placed", "assets/request", "assets/brand", "audio", "ae", "proto", "renders", "verify", "build"):
        (proj / d).mkdir(parents=True, exist_ok=True)
    T = HERE.parent / "templates"
    d = SP.defaults(25); kb = SP.kb_eases().get("defaults") or {}
    fill = {"{{NAME}}": name, "{{DATE}}": time.strftime("%Y-%m-%d"), "{{ENTER_F}}": str(d["enter"]), "{{EXIT_F}}": str(d["exit"]), "{{STAGGER_F}}": str(d["stagger"]),
            "{{MS_PER_WORD}}": str(round(d["ms_per_word"])), "{{WPS}}": str(kb.get("voice_words_per_s", 2.8)), "{{SHOTS_PER_MIN}}": str(kb.get("shots_per_min", 15)),
            "{{SFX_PER_MIN}}": str(kb.get("sfx_per_min", 56)), "{{LUFS}}": str(kb.get("loudness_lufs", -15.2)), "{{VO_OVER_MUSIC}}": str(kb.get("voice_over_music_lu", 8.9))}
    for src, dst in (("brief.md", "brief.md"), ("storylines.md", "storylines.md"), ("script.md", "script.md"), ("direction.md", "direction.md"),
                     ("storyboard.md", "storyboard.md"), ("motion_spec.starter.json", "motion_spec.json")):
        t = (T / src).read_text(encoding="utf-8")
        for k, v in fill.items():
            t = t.replace(k, v)
        if src.endswith(".json") and "inter 24pt|semibold" not in SP.font_index():
            # the starter's typeface is not installed here: start with one every Windows PC has, and say so
            t = t.replace('"family": "Inter 24pt", "style": "SemiBold"', '"family": "Segoe UI", "style": "Semibold"').replace('"family": "Inter 24pt", "style": "Medium"', '"family": "Segoe UI", "style": "Regular"')
            print("The typeface Inter is not installed on this PC: the starter spec uses Segoe UI. Ask the user for the brand typeface (static .ttf/.otf, installed).")
        (proj / dst).write_text(t, encoding="utf-8")
    print(f"new project: {proj}\nFill in brief.md first. Stop for approval after storyboard.md, before the build.")
    return proj


def cmd_check(proj, fmts=None):
    cs = []
    for f in formats(proj, fmts):
        c = SP.compile_project(proj, f)
        print(SP.report(c))
        if c["eases_used"]:
            print("  eases from the library: " + "; ".join(f"{k} = {v['bezier']} (seen in {v['videos']} videos, median {v['ms']} ms)" for k, v in c["eases_used"].items()))
        cs.append(c)
    return cs


def cmd_proto(proj, video=False, fmts=None):
    out = []
    for f in formats(proj, fmts):
        c = SP.compile_project(proj, f)
        p = PR.build_html(proj, c)
        print(f"prototype: {p}")
        if video:
            out.append(PR.video(proj, c))
    return out


def cmd_ae(proj, shots=None, fmts=None):
    import aectl
    aectl.need_ae()
    cs = cmd_check(proj, fmts)
    import scene_links
    scene_links.gate(cs)                         # a scene change with nothing carried across stops the build here
    aep = aep_path(proj, cs[0]); aep.parent.mkdir(exist_ok=True)
    if aep.exists():
        b = aep.parent / "backups"; b.mkdir(exist_ok=True)
        shutil.copy2(aep, b / f"{aep.stem} - before {'shots ' + ' '.join(shots) if shots else 'rebuild'} {time.strftime('%Y%m%d-%H%M%S')}.aep")
        for old_ in sorted(b.glob("*.aep"), key=lambda f: f.stat().st_mtime)[:-10]:      # keep the ten newest backups
            old_.unlink()
    if shots and not aep.exists():
        shots = None
    sig = {tag(c): json.loads(json.dumps([[s["id"], s["start"], s["frames"], s.get("main")] for s in c["shots"]] + [c["cues"], c["script"], bool(c.get("carry"))])) for c in cs}
    old = jload(proj / "ae" / "built.json", {}) or {}
    args = {"lib": str(LIB).replace("\\", "/"), "specs": [str(spec_js(proj, c)).replace("\\", "/") for c in cs], "aep": str(aep).replace("\\", "/"),
            "placed": str(proj / "assets" / "placed").replace("\\", "/"), "shots": shots,
            "main": any(old.get(k) != v for k, v in sig.items() if k in old)}
    for c in cs:
        PR.build_html(proj, c)
    t0 = time.time()
    txt = aectl.run_jsx(HERE / "ae" / "build_from_spec.jsx", args, log=proj / "ae" / "build-log.txt", timeout=1800)
    ae_ok(txt, "the build")
    jdump(proj / "ae" / "built.json", dict(old, **sig))
    print(f"After Effects project: {aep} ({time.time() - t0:.0f}s)")
    return aep


def parts_plan(c, limit=200):
    """Render parts of at most `limit` frames, cut at shot starts where possible (Lossless AVI breaks near 2 GB)."""
    cuts = sorted({s["start"] for s in c["shots"]} | {c["frames"]})
    parts = []; a = 0; prev = 0
    for b in cuts[1:]:
        if b - a > limit and prev > a:
            parts.append([a, prev]); a = prev
        while b - a > limit:
            parts.append([a, a + limit]); a += limit
        prev = b
    if c["frames"] > a:
        parts.append([a, c["frames"]])
    return parts


def render_proto(proj, c):
    """The preview file drawn by the browser prototype instead of After Effects: the same spec, frame for frame, but no .aep to hand-edit."""
    PR.build_html(proj, c)
    out = proj / "renders" / f"{slugify(c['name'], 60)} {tag(c)} preview.mp4"; out.parent.mkdir(exist_ok=True)
    PR.video(proj, c, out)
    (proj / "renders" / f"source_{tag(c)}.txt").write_text("prototype", encoding="utf-8")
    print(f"render: {out} ({c['frames']} frames), drawn by the browser prototype, not by After Effects")
    return out


def cmd_render(proj, shots=None, fmt=None, quiet=False, proto=False):
    """aerender -> Lossless AVI parts -> near-lossless mp4 parts -> one preview mp4. Re-renders only the parts that hold `shots`."""
    import aectl
    c = SP.compile_project(proj, fmt)
    if proto or not aectl.have_ae():
        return render_proto(proj, c)
    aep = aep_path(proj, c)
    if not aep.exists():
        raise SystemExit("no After Effects project yet: run `build.py ae` first")
    pd = proj / "renders" / "_parts" / tag(c); pd.mkdir(parents=True, exist_ok=True)
    plan = parts_plan(c)
    old = jload(pd / "plan.json")
    todo = list(range(len(plan)))
    if shots and old == plan and all((pd / f"part_{i + 1:02d}.mp4").exists() for i in todo):
        hit = [(s["start"], s["start"] + s["frames"]) for s in c["shots"] + ([c["carry"]] if c.get("carry") else []) if s["id"] in shots]
        todo = [i for i, (a, b) in enumerate(plan) if any(a < y and x < b for x, y in hit)]
    jdump(pd / "plan.json", plan)
    t0 = time.time()
    for i in todo:
        a, b = plan[i]
        avi = pd / f"part_{i + 1:02d}.avi"; mp4 = pd / f"part_{i + 1:02d}.mp4"
        for f in (avi, mp4):
            if f.exists():
                f.unlink()
        cmd = [str(aectl.AERENDER), "-project", str(aep), "-comp", main_name(c), "-RStemplate", "Best Settings", "-OMtemplate", "Lossless",
               "-s", str(a), "-e", str(b - 1), "-output", str(avi), "-sound", "OFF"]
        r_ = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
        (pd / f"part_{i + 1:02d}.log").write_text((r_.stdout or "") + (r_.stderr or ""), encoding="utf-8")
        if not avi.exists() or avi.stat().st_size < 10000:
            raise RuntimeError(f"aerender made no file for frames {a}-{b - 1}: see {pd / f'part_{i + 1:02d}.log'}")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(avi), "-vf", "scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p", "-c:v", "libx264", "-crf", "12", "-preset", "fast", "-bf", "0",
                        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-r", str(c["fps"]), str(mp4)], check=True)
        avi.unlink()
        if not quiet:
            log(f"rendered part {i + 1}/{len(plan)}: frames {a}-{b - 1}")
    lst = pd / "list.txt"
    # each part's exact length goes into the list, so a part whose file reports a few ms more cannot open a gap at the join
    lst.write_text("".join(f"file 'part_{i + 1:02d}.mp4'\nduration {(b - a) / c['fps']:.6f}\n" for i, (a, b) in enumerate(plan)), encoding="utf-8")
    out = proj / "renders" / f"{slugify(c['name'], 60)} {tag(c)} preview.mp4"
    (proj / "renders" / f"source_{tag(c)}.txt").write_text("after effects", encoding="utf-8")
    # Parts are encoded without B-frames, so frame N can be stamped at exactly N / fps here. Without this the join can
    # start the picture a fraction of a frame late (seen: 21 ms on the 9:16 file), which puts it out of step with the sound.
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", "-bsf:v", f"setts=ts=N/{c['fps']}/TB",
                    "-movflags", "+faststart", str(out)], check=True)
    n = int(run(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v:0", "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", str(out)]).stdout.strip().split(",")[0] or 0)
    print(f"render: {out} ({n} frames, spec {c['frames']}; {len(todo)} of {len(plan)} parts rendered in {time.time() - t0:.0f}s)")
    if n != c["frames"]:
        print(f"  WARNING: the render has {n} frames but the spec has {c['frames']}")
    st, d = [float(v or 0) for v in (run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=start_time,duration", "-of", "csv=p=0", str(out)]).stdout.strip() or "0,0").split(",")[:2]]
    if abs(st) > 0.001:
        print(f"  WARNING: the picture starts at {st * 1000:.0f} ms, not at 0")
    if abs(d - c["frames"] / c["fps"]) > 0.5 / c["fps"]:
        print(f"  WARNING: the render lasts {d:.3f} s but {c['frames']} frames should last {c['frames'] / c['fps']:.3f} s: there is a gap between parts (a frame would repeat on playback)")
    return out


def cmd_verify(proj, fmt=None, picture=True):
    import aectl
    aectl.need_ae()
    import verify as V
    c = SP.compile_project(proj, fmt)
    vd = proj / "verify"; vd.mkdir(exist_ok=True)
    out = vd / f"ae_values_{tag(c)}.json"
    txt = aectl.run_jsx(HERE / "ae" / "dump_values.jsx", {"lib": str(LIB).replace("\\", "/"), "spec": str(spec_js(proj, c)).replace("\\", "/"), "out": str(out).replace("\\", "/"),
                                                             "aep": str(aep_path(proj, c)).replace("\\", "/")},
                        log=vd / "dump-log.txt", quiet=True)
    ae_ok(txt, "reading values")
    rows = V.check_values(c, json.loads(out.read_text(encoding="utf-8")))
    rep = [f"# Verify: {c['name']} ({c['format']})", "", time.strftime("%Y-%m-%d %H:%M"), "", "## 1. Values in After Effects against the spec", "", V.values_report(rows)]
    res = {"values": {"checked": len(rows), "outside": sum(1 for r_ in rows if not r_["ok"])}, "rows": rows}
    render = proj / "renders" / f"{slugify(c['name'], 60)} {tag(c)} preview.mp4"
    if picture and render.exists():
        pv = proj / "proto" / f"proto_{tag(c)}.mp4"
        page = proj / "proto" / PR.page_name(c)
        PR.build_html(proj, c)
        PR.video(proj, c, pv)
        pic = V.check_picture(c, render, pv, vd / f"compare_{tag(c)}")
        res["picture"] = pic
        rep += ["", "## 2. Render against the prototype", "", V.picture_report(pic), "", f"Side-by-side sheets: `verify/compare_{tag(c)}/compare_<shot>.jpg` (render, prototype, difference x4)."]
    elif picture:
        rep += ["", "## 2. Render against the prototype", "", "No render yet: run `build.py render` first."]
    jdump(vd / f"result_{tag(c)}.json", res)
    (vd / f"report_{tag(c)}.md").write_text("\n".join(rep) + "\n", encoding="utf-8")
    print("\n".join(rep[4:]))
    return res


def opt(argv, name, default=None):
    if name in argv:
        i = argv.index(name); v = argv[i + 1]; del argv[i:i + 2]; return v
    return default


def flag(argv, name):
    if name in argv:
        argv.remove(name); return True
    return False


def main(argv):
    if (len(argv) < 2 and argv[:1] != ["voices"]) or argv[0] in ("-h", "--help", "help"):
        print(__doc__); return
    cmd = argv[0]; argv = argv[1:]
    if cmd == "new":
        look = next((a.split("=", 1)[1].lower() for a in argv if a.startswith("--look=")), "")
        if look not in ("3d", "2d"):
            raise SystemExit('Ask the user first: "2D, 3D or Combined?" 3D: build.py new "<name>" --look=3d. 2D and Combined: load the skill easy-saas-film (starter/new.mjs, for Combined with --style=combined).')
        import film
        name = next(a for a in argv if not a.startswith("--")); fmt = next((a.split("=", 1)[1] for a in argv if a.startswith("--format=")), "16:9")
        if "--storyboard" in argv or not film.ENGINE:              # the older builder: storyboard and spec, flat 2D only
            if look == "3d":
                raise SystemExit("3D needs the skill html-to-ae-video next to mgd; the storyboard builder makes flat 2D only.")
            cmd_new(name); return
        film.new(name, look, fmt); return
    if cmd == "voices":
        import gen_audio
        gen_audio.cmd_voices(argv[0] if argv else None); return
    import film
    try:
        p = SP.project_dir(argv[0])
    except SP.SpecError as e:
        raise SystemExit(f"spec problem: {e}")
    if film.is_film(p):
        film.main(cmd, p, argv[1:]); return
    shots = opt(argv, "--shots"); shots = [s.strip() for s in shots.split(",")] if shots else None
    fmts = opt(argv, "--formats"); fmts = [f.strip() for f in fmts.split(",")] if fmts else None
    fmt = opt(argv, "--format")
    music = opt(argv, "--music"); vo = opt(argv, "--vo"); restore = opt(argv, "--restore")
    video = flag(argv, "--video"); no_render = flag(argv, "--no-render"); proto = flag(argv, "--proto")
    voice = opt(argv, "--voice"); model = opt(argv, "--model"); lines = opt(argv, "--lines"); take = opt(argv, "--take"); only = opt(argv, "--only")
    style = opt(argv, "--style")
    bundled = flag(argv, "--bundled"); no_sfx = flag(argv, "--no-sfx"); risers = flag(argv, "--risers")
    off = opt(argv, "--off"); on = opt(argv, "--on")
    proj = SP.project_dir(argv[0])
    try:
        if cmd == "check":
            cmd_check(proj, fmts)
        elif cmd == "proto":
            cmd_proto(proj, video, fmts)
        elif cmd == "life":
            import life
            life.report(proj, cmd_check(proj)[0], style)
        elif cmd == "board":
            import board
            board.make(proj, cmd_check(proj)[0])
        elif cmd == "ae":
            cmd_ae(proj, shots, fmts)
        elif cmd == "render":
            cmd_render(proj, shots, fmt, proto=proto)
        elif cmd == "verify":
            cmd_verify(proj, fmt)
        elif cmd == "assets":
            import assets_req
            assets_req.request(proj)
        elif cmd == "replace":
            import assets_req
            changed = assets_req.replace(proj, restore.split(",") if restore else None)
            if changed and not no_render:
                cmd_render(proj, changed, None)
                assets_req.request(proj, quiet=True)
        elif cmd == "sound":
            import sound
            sound.run(proj, music=music, vo=vo, bundled=bundled, no_sfx=no_sfx, risers=risers, off=off.split(",") if off else None, on=on.split(",") if on else None)
        elif cmd == "ideas":
            import pictures
            pictures.script(proj)
        elif cmd == "words":
            import vosync
            vosync.words(proj)
        elif cmd == "sync":
            import vosync
            vosync.apply(proj) if flag(argv, "--apply") else vosync.report(proj)
        elif cmd == "voice":
            import gen_audio
            gen_audio.cmd_voice(proj, voice, model, lines.split(",") if lines else None, take)
        elif cmd == "sfx":
            import gen_audio
            gen_audio.cmd_sfx(proj, only.split(",") if only else None)
        elif cmd == "deliver":
            import deliver
            deliver.run(proj)
        elif cmd == "all":
            cmd_proto(proj); cmd_ae(proj); cmd_render(proj); cmd_verify(proj)
            import assets_req
            assets_req.request(proj)
        else:
            print(__doc__)
    except SP.SpecError as e:
        raise SystemExit(f"spec problem: {e}")


if __name__ == "__main__":
    main(sys.argv[1:])

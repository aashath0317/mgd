"""film.py: videos made as an HTML film first, then in After Effects (3D with GLB models, or flat 2D vector).

mgd is the front door; the film itself is built by the skill html-to-ae-video, which sits next to mgd. A film project is a
folder under Projects/ with brief.json (its "look" is 3d or 2d). build.py sends every command on such a project here:

  build.py new "<name>" --look=3d|2d [--format=9:16]   start a film project from the working starter of that look
  build.py ideas <project>            how reference videos pictured lines like each script line -> ideas/
  build.py voice <project> --voice <id> [--lines L1] [--take a]     one clip per line of script.md -> audio/vo/
  build.py words <project>            when each word is spoken -> audio/vo/words.json
  build.py sync <project>             every word on the film's clock (starts from "voice" in brief.json) -> verify/voice_times.md
  build.py film <project> [--sheet=0.5,1,2]            build film.html, then a sheet of moments, or the whole film.mp4 and its check
  build.py check <project>            movement, still and black frames, jumps, loudness; and After Effects against the film
  build.py ae <project> [--replace]   build the After Effects project from ae/scenes.jsx (straight after film.mp4 passes its check)
  build.py render <project> [--sample=40]              frames beside the film, or the whole video from After Effects and its check
  build.py change <project> --list[=comp] | <change.jsx>   look into, or change, the finished After Effects project; the user's edits stay
"""
import json, re, shutil, subprocess
from pathlib import Path
import spec as SP
from mva_common import log, slugify

HERE = Path(__file__).resolve().parent
ENGINE = next((p for p in (HERE.parent.parent / "html-to-ae-video", Path.home() / ".claude/skills/html-to-ae-video") if (p / "scripts/new.mjs").exists()), None)
SIZES = {"16:9": (1920, 1080), "9:16": (1080, 1920), "1:1": (1080, 1080), "4:5": (1080, 1350)}


def is_film(proj):
    b = Path(proj) / "brief.json"
    return b.exists() and not (Path(proj) / "motion_spec.json").exists()


def node(script, *args):
    if not ENGINE:
        raise SystemExit("The skill html-to-ae-video is not installed next to mgd on this PC, so films cannot be built here.")
    if not shutil.which("node"):
        raise SystemExit("Node.js 22 or newer is needed for films and was not found.")
    r = subprocess.run(["node", str(ENGINE / "scripts" / script), *map(str, args)])
    if r.returncode:
        raise SystemExit(f"{script} stopped (see the message above)")


def new(name, look, fmt="16:9"):
    if fmt not in SIZES:
        raise SystemExit(f"unknown format {fmt}: use one of {', '.join(SIZES)}")
    proj = SP.PROJECTS / slugify(name, 60)
    node("new.mjs", proj, f"--look={look}")
    f = proj / "brief.json"; b = json.loads(f.read_text(encoding="utf-8-sig")); b.update(name=proj.name, title=name, width=SIZES[fmt][0], height=SIZES[fmt][1], voice={})
    f.write_text(json.dumps(b, indent=2, ensure_ascii=False), encoding="utf-8")
    (proj / "audio/vo").mkdir(parents=True, exist_ok=True)
    (proj / "script.md").write_text((HERE.parent / "templates/film_script.md").read_text(encoding="utf-8").replace("{{NAME}}", name), encoding="utf-8")
    print(f"new {look} film project: {proj}\nWrite script.md, then replace the starter's scenes in motion.js. Then film, check, After Effects and render in one go; the user gets the video and the project together.")
    return proj


def lines(proj):
    """The voice lines of script.md: table rows that start with L1, L2 ...; the last column is the voice line."""
    f = Path(proj) / "script.md"; out = []
    for row in f.read_text(encoding="utf-8-sig").splitlines() if f.exists() else []:
        c = [x.strip() for x in row.strip().strip("|").split("|")]
        if row.strip().startswith("|") and len(c) >= 2 and re.fullmatch(r"L\d+[a-z]?", c[0]) and c[-1] and c[-1].lower() != "none":
            out.append({"id": c[0], "text": c[-1]})
    return out


def voice(proj, vid, model=None, only=None, take=None):
    import gen_audio as G
    if not vid:
        raise SystemExit("name the voice: `--voice <id>` (see `build.py voices`). The voice is the user's choice: offer two on one line first.")
    todo = [l for l in lines(proj) if not only or l["id"] in only]
    if not todo:
        raise SystemExit("no voice lines found in script.md (rows L1, L2 ... with the line in the last column)")
    out = Path(proj) / "audio/vo"; out.mkdir(parents=True, exist_ok=True); model = G.pick_model(model)
    print(f"voice {vid}, model {model}: {len(todo)} line(s), {sum(len(l['text']) for l in todo)} characters")
    for l in todo:
        p = out / f"{l['id']}{'_' + take if take else ''}.mp3"
        if not p.exists():
            p.write_bytes(G.call(f"/v1/text-to-speech/{vid}?output_format=mp3_44100_128", {"text": l["text"], "model_id": model}, accept="audio/mpeg"))
        print(f"  {l['id']:5s} {G.seconds(p):5.2f} s   {p.name}")


def sync(proj):
    """Word times on the film's own clock, and lines that overlap or run past the end."""
    proj = Path(proj); b = json.loads((proj / "brief.json").read_text(encoding="utf-8-sig")); st = b.get("voice") or {}; wp = proj / "audio/vo/words.json"
    if not wp.exists():
        raise SystemExit("run `build.py words` first")
    W = json.loads(wp.read_text(encoding="utf-8")); md = ["# When each word is spoken in the film", "", "Seconds in the film. A part that shows a word arrives with it: from 0.4 s before to 0.24 s after.", "", "| Line | Starts | Ends | Words |", "|---|---|---|---|"]; bad = []; prev = None
    for k in sorted((k for k in W if k in st), key=lambda k: st[k]):
        t = st[k]; e = t + W[k]["seconds"]; said = max([t + w["e"] for w in W[k]["words"]] or [e])
        md.append(f"| {k} | {t:.2f} | {said:.2f} | " + " ".join(f"{w['w']}@{t + w['s']:.2f}" for w in W[k]["words"]) + " |")
        if prev and t < prev[1]: bad.append(f"{k} starts at {t:.2f} s, before {prev[0]} has finished ({prev[1]:.2f} s)")
        if said > b["duration"] - .3: bad.append(f"{k} ends at {said:.2f} s; the film is {b['duration']} s long")
        prev = (k, said)
    miss = [k for k in W if k not in st and "_" not in k]
    if miss: bad.append('no start time in brief.json "voice" for: ' + ", ".join(miss))
    (proj / "verify").mkdir(exist_ok=True); md += ["", "## To fix" if bad else "Nothing overlaps and nothing runs past the end."] + [f"- {x}" for x in bad]
    (proj / "verify/voice_times.md").write_text("\n".join(md) + "\n", encoding="utf-8"); print("\n".join(md[5:]))
    return bad


def ae_video(proj):
    b = json.loads((Path(proj) / "brief.json").read_text(encoding="utf-8-sig")); return Path(proj) / "ae" / f"{b.get('name') or 'film'}.mp4"


def main(cmd, proj, argv):
    proj = Path(proj); rest = [a for a in argv if a.startswith("--")]

    def opt(n):
        for i, a in enumerate(argv):
            if a == n and i + 1 < len(argv): return argv[i + 1]
            if a.startswith(n + "="): return a.split("=", 1)[1]
    split = lambda s: [x.strip() for x in s.split(",")] if s else None
    if cmd == "ideas":
        import pictures; pictures.script(proj)
    elif cmd == "voice":
        voice(proj, opt("--voice"), opt("--model"), split(opt("--lines")), opt("--take"))
    elif cmd == "words":
        import vosync; vosync.words(proj)
    elif cmd == "sync":
        sync(proj)
    elif cmd == "film":
        node("build.mjs", proj); node("render.mjs", proj, *rest)
        if not any(a.startswith("--sheet") for a in rest):
            import filmcheck; filmcheck.report(proj, proj / "film.mp4")
    elif cmd == "check":
        import filmcheck
        if not (proj / "film.mp4").exists(): raise SystemExit("no film.mp4 yet: run `build.py film` first")
        a = ae_video(proj); filmcheck.report(proj, proj / "film.mp4", a if a.exists() else None)
    elif cmd == "ae":
        if not (proj / "film.mp4").exists(): raise SystemExit("no film.mp4 yet: run `build.py film` first.")
        node("export.mjs", proj); node("ae-build.mjs", proj, *rest)
    elif cmd == "change":
        node("ae-edit.mjs", proj, *argv)
    elif cmd == "render":
        node("ae-render.mjs", proj, *rest)
        if not any(a.startswith("--sample") for a in rest):
            import filmcheck; filmcheck.report(proj, proj / "film.mp4", ae_video(proj))
    else:
        raise SystemExit(f"`{cmd}` belongs to the storyboard builder. This is a film project; its commands are:\n{__doc__}")
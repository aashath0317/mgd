"""pack.py: one zip of the skill that works on another PC.

  python pack.py [--out "<file.zip>"]      default: <work folder>/Portable/mgd.zip
  python pack.py --public --dir "<folder>" the same files as a folder (a git checkout), for a PUBLIC place: the storyboards
                                           carry structure and word counts only, none of the reference videos' wording

The zip holds the skill folder plus what build mode reads from this PC: a snapshot of the knowledge base
(PLAYBOOK.md, STATS.md, SCRIPTS.md, storyboard outlines, eases.json) and the face model. It does not hold this PC's settings,
the reference videos, their analyses or clips, or any project. On the other PC: unzip into <home>/.claude/skills/
and run `setup.py` (see INSTALL.md in the zip).
"""
import json, sys, time, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mva_config as C

NAME = "mgd"
SKIP_DIRS = {"__pycache__", ".git"}
SKIP_FILES = {"config.local.json"}
KNOWLEDGE = ("PLAYBOOK.md", "STATS.md", "SCRIPTS.md", "eases.json", "life.json", "layout.json")      # layout.json: numbers only

README = """# Knowledge snapshot

Packed {date} from a library of {videos} analysed motion-graphics videos. These three files are what build mode reads:

| File | Use it for |
|---|---|
| `eases.json` | Eases by name (`"ease": "kb:entrance/expo-out"`), default lengths, pacing, sound levels, how often scenes are linked. The scripts read it. |
| `STATS.md` | Medians: shot length, pacing, entrances, stagger, text, sound. Read it before writing a storyboard. |
| `SCRIPTS.md` | How scripts are built per style: length, words, beats, where the brand and the call to action fall, end cards. Read with `references/scripts.md`. |
| `storyboards/<slug>.md` | The script and storyboard of every reference video as an outline (voice lines cut to their first words; in a public copy no wording at all, only word counts): scenes, beats, moves, how each scene leaves. |
| `PLAYBOOK.md` | Every technique once, with its measured numbers: easing library, transitions, how scenes are linked (section 2b), entrances, exits, stagger, camera, text, colour, sound. Search it, do not read it whole. |

The links in the playbook point at frame sheets and clips of the reference videos. Those stay on the PC where the
library was analysed and are not in this package: the numbers are. A PC that analyses its own library gets its own
`Knowledge/` folder in the work folder, and the scripts then use that one.
"""

INSTALL = """# Install on another PC

This package makes Claude Code able to turn a script into a motion-graphics video: storyboard first, then the build.

## What the PC needs

| Thing | Needed for | Notes |
|---|---|---|
| Claude Code (desktop app or terminal), any account | everything | The skill is a folder on the PC, not part of an account. |
| Windows 10 or 11 | the After Effects build | The scripts that drive After Effects are Windows only. |
| Python 3.10 or newer | all scripts | python.org or `winget install Python.Python.3.12` |
| ffmpeg | video and sound files | `winget install Gyan.FFmpeg`, then open a new terminal |
| Microsoft Edge or Google Chrome | the browser prototype | Edge is already on Windows. |
| An ElevenLabs account, with its key in the environment variable `ELEVENLABS_API_KEY` | voiceover and sound effects | You set the key yourself. Without it you give Claude the voice and effect files. |
| Adobe After Effects (made and tested on 2027; other versions are not tested) | the real video and the .aep | Without it the video is drawn by the browser prototype: same timing and layout, no project to hand-edit. |

## Steps

1. Copy `mgd.zip` to the PC.
2. Unzip it into `C:\\Users\\<your name>\\.claude\\skills\\` so that this file exists:
   `C:\\Users\\<your name>\\.claude\\skills\\mgd\\SKILL.md`
3. Start Claude Code (a new session) and say: **"Set up the motion video skill."**
   Claude runs the check, tells you what is missing, and asks before it installs the Python packages (about 200 MB).
4. Then say what you want, for example: **"Make a 30 second video from this script: ..."**
   Claude writes the brief, the script and the storyboard and stops for your approval before it builds anything.

## What is in the package, and what is not

- In: the scripts, the instructions, the measured knowledge ({videos} videos: playbook, statistics, eases, script formulas per style, a script and storyboard outline of every video), templates.
- Not in: the reference videos, their frame sheets and clips, projects, and the settings of the PC it was packed on.
- Analysing new reference videos and the training lessons need the video library and several GB of extra tools. They are not set up by this package.

Packed {date}.
"""


def files(public=False):
    """(path in the zip, source path or text) for everything that goes in."""
    out = {}
    for p in sorted(C.SKILL.rglob("*")):
        if p.is_file() and not (set(p.relative_to(C.SKILL).parts[:-1]) & SKIP_DIRS) and p.name not in SKIP_FILES and p.suffix not in (".tmp", ".pyc"):
            out[p.relative_to(C.SKILL).as_posix()] = p
    cfg = C.load(); videos = "?"
    for n in KNOWLEDGE:                                   # this PC's own knowledge base when there is one, else the copy already in the skill
        src = C.know_file(n, cfg)
        if not src.exists():
            raise SystemExit(f"knowledge file missing: {src} (run `mva.py kb` first)")
        out[f"knowledge/{n}"] = src
        if n == "eases.json":
            videos = json.loads(src.read_text(encoding="utf-8")).get("videos", "?")
    own = Path(cfg["root"]) / cfg.get("knowledge", "Knowledge")
    sj = own / "scripts.json"
    if sj.exists():                                       # the outline of every counted video; the full wording stays with the library
        for f in json.loads(sj.read_text(encoding="utf-8"))["videos"]:
            o = own / "videos" / f["slug"] / ("storyboard_public.md" if public else "storyboard_outline.md")
            if o.exists():
                out[f"knowledge/storyboards/{f['slug']}.md"] = o
    date = time.strftime("%Y-%m-%d")
    out["knowledge/README.md"] = README.format(date=date, videos=videos)
    out["INSTALL.md"] = INSTALL.format(date=date, videos=videos)
    sfx = Path.home() / ".claude" / "skills" / "sound-effects" / "sfx"
    if False and (sfx / "manifest.json").exists():        # not packed any more: effects are generated per project or given by the user
        for p in sorted(sfx.rglob("*")):
            if p.is_file():
                out[f"assets/sfx/{p.relative_to(sfx).as_posix()}"] = p
        lic = sfx.parent / "LICENSES.md"
        if lic.exists():
            out["assets/sfx/LICENSES.md"] = lic
    model = Path(cfg["root"]) / cfg.get("work", ".mva") / "models" / "face_detection_yunet_2023mar.onnx"
    if model.exists():
        out["assets/face_detection_yunet_2023mar.onnx"] = model
    return out, videos


def main(argv):
    cfg = C.load()
    public = "--public" in argv
    fs, videos = files(public)
    if "--dir" in argv:                                   # a folder tree (a git checkout): files that are no longer packed are removed, .git is left alone
        import shutil
        root = Path(argv[argv.index("--dir") + 1]); root.mkdir(parents=True, exist_ok=True)
        keep = {".git", ".gitignore", "README.md", "LICENSE"}
        for p in sorted(root.rglob("*"), reverse=True):
            rel = p.relative_to(root)
            if rel.parts[0] in keep:
                continue
            if p.is_file() and rel.as_posix() not in fs:
                p.unlink()
            elif p.is_dir() and not any(p.iterdir()):
                p.rmdir()
        for name, src in fs.items():
            q = root / name; q.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(src, str):
                q.write_text(src, encoding="utf-8")
            else:
                shutil.copyfile(src, q)
        print(f"wrote {len(fs)} files to {root}" + (" (public copy: storyboards without wording)" if public else ""))
        return
    dst = Path(argv[argv.index("--out") + 1]) if "--out" in argv else Path(cfg["root"]) / "Portable" / f"{NAME}.zip"
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_suffix(".zip.tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, src in fs.items():
            if isinstance(src, str):
                z.writestr(f"{NAME}/{name}", src)
            else:
                z.write(src, f"{NAME}/{name}")
    tmp.replace(dst)
    (dst.parent / "INSTALL.md").write_text(fs["INSTALL.md"], encoding="utf-8")
    kinds = {}
    for n in fs:
        k = n.split("/")[0] if "/" in n else "(top)"; kinds[k] = kinds.get(k, 0) + 1
    print(f"packed {len(fs)} files, {dst.stat().st_size / 1e6:.1f} MB: {dst}")
    print("  " + ", ".join(f"{k} {v}" for k, v in sorted(kinds.items())) + f"; knowledge from {videos} videos")
    print(f"  install notes: {dst.parent / 'INSTALL.md'}")


if __name__ == "__main__":
    main(sys.argv[1:])

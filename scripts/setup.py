"""setup.py: what this PC has, and a one-time install of what build mode needs. Standard library only.

  python setup.py                         check only: what is here, what is missing, what works on this PC
  python setup.py --install [--root "<folder>"] [--music]
                                          make the Python environment for build mode and remember the work folder
                                          (--music adds beat detection for a music track, about 250 MB more)
  python setup.py --root "<folder>"       where projects are kept (default: <home>/Motion Videos)
  python setup.py --ae "<folder>"         the folder that holds AfterFX.exe, when it is not found by itself
  python setup.py --python                print the Python to run the other scripts with

Run it with any Python 3.10 or newer (`python`, or `py -3` on Windows). It downloads only Python packages (about
200 MB; 500 MB on disk) into <work folder>/.mva/venv. It never installs Python, ffmpeg, After Effects, a browser or fonts: it says
what is missing and the person at the PC decides.
"""
import importlib.util, json, os, shutil, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mva_config as C

CORE = ["numpy", "scipy", "pillow", "fonttools", "playwright", "opencv-python-headless"]
MUSIC = ["librosa", "soundfile"]
MODS = {"numpy": "numpy", "scipy": "scipy", "pillow": "PIL", "fonttools": "fontTools", "playwright": "playwright", "opencv-python-headless": "cv2",
        "librosa": "librosa", "soundfile": "soundfile"}


def venv_python(root):
    d = Path(root) / ".mva" / "venv"
    return d / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def the_python(cfg):
    """The Python that has the packages: the configured one, the work folder's environment, else None."""
    for p in (cfg.get("python"), venv_python(cfg["root"])):
        if p and Path(p).exists():
            return Path(p)
    return None


def has(py, mods):
    """Which of `mods` this Python can import."""
    code = "import importlib.util as u, json; print(json.dumps([m for m in %r if u.find_spec(m)]))" % (list(mods),)
    try:
        return set(json.loads(subprocess.run([str(py), "-c", code], capture_output=True, text=True, timeout=120).stdout.strip() or "[]"))
    except Exception:
        return set()


def browser():
    """A browser the prototype can be drawn with, without a download: Edge or Chrome."""
    cands = []
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"), os.environ.get("LOCALAPPDATA")):
        if base:
            cands += [Path(base) / "Microsoft/Edge/Application/msedge.exe", Path(base) / "Google/Chrome/Application/chrome.exe"]
    pw = Path(os.environ.get("PLAYWRIGHT_BROWSERS_PATH") or Path(os.environ.get("LOCALAPPDATA", "")) / "ms-playwright")
    if pw.is_dir() and any(pw.glob("chromium-*")):
        return "Playwright's own Chromium"
    for name in ("Google Chrome", "Microsoft Edge"):
        if Path(f"/Applications/{name}.app").exists():
            return name
    for c in cands:
        if c.exists():
            return c.parent.parent.parent.name + " " + c.parent.parent.name          # "Microsoft Edge"
    return None


def fonts():
    dirs = [Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts", Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft/Windows/Fonts"]
    names = [p.name.lower() for d in dirs if d.exists() for p in d.iterdir()]
    return any(n.startswith("inter_24pt-semibold") or n.startswith("inter24pt-semibold") for n in names), any(n.startswith("seguisb") for n in names)


def check(cfg, quiet=False):
    root = Path(cfg["root"]); py = the_python(cfg); rows = []; ok = lambda b: "yes" if b else "NO"
    got = has(py, MODS.values()) if py else set()
    miss = [k for k in CORE if MODS[k] not in got]
    ff = shutil.which("ffmpeg") and shutil.which("ffprobe")
    br = browser(); ae = C.ae_dir(cfg); inter, segoe = fonts()
    own = (root / cfg.get("knowledge", "Knowledge") / "eases.json").exists(); packed = (C.BUNDLED / "eases.json").exists()
    kb = C.know_file("eases.json", cfg); n_vid = "?"
    try:
        n_vid = json.loads(kb.read_text(encoding="utf-8")).get("videos", "?")
    except (OSError, ValueError):
        pass
    lib = [str(root / l) for l in cfg.get("libraries", []) if (root / l).is_dir()]
    sfx = next((d for d in (Path.home() / ".claude/skills/sound-effects/sfx", C.SKILL / "assets/sfx") if (d / "manifest.json").exists()), None)
    rows += [("Work folder (projects go here)", str(root) + ("" if root.exists() else "  (made on first use)")),
             ("This PC's settings file", str(C.LOCAL if C.LOCAL.exists() else C.HOME_LOCAL if C.HOME_LOCAL.exists() else "none yet: defaults are used")),
             ("Python for the scripts", str(py) if py else "NO: run `setup.py --install`"),
             ("Python packages", "all there" if py and not miss else "missing: " + ", ".join(miss) + "  -> `setup.py --install`"),
             ("Music beat detection (optional)", ok(MODS["librosa"] in got) + ("" if MODS["librosa"] in got else ": a music track then starts at its own beginning; `setup.py --install --music` adds it")),
             ("ffmpeg and ffprobe", shutil.which("ffmpeg") if ff else "NO: the person at the PC installs ffmpeg and puts it on the PATH (for example `winget install Gyan.FFmpeg`, on a Mac `brew install ffmpeg`)"),
             ("Browser for the prototype", br or "NO: install Microsoft Edge or Google Chrome"),
             ("After Effects", str(ae) if ae else "NOT FOUND: videos are then drawn by the browser prototype (no .aep). If it is installed: `setup.py --ae \"<folder>\"`"),
             ("Typeface Inter (starter spec)", "installed" if inter else "not installed: the starter spec uses Segoe UI" + ("" if segoe else " (also missing)") + ". Ask for the brand typeface."),
             ("Knowledge base", (f"this PC's own library, {n_vid} videos: {kb.parent}" if own else f"the snapshot packed with the skill, {n_vid} videos: {kb.parent}") if (own or packed) else "NO: knowledge/ is missing from the skill folder"),
             ("Voice and sound effects", "through the ElevenLabs account connected in the app (first choice, no key; this check cannot see it). A key is also set" if os.environ.get("ELEVENLABS_API_KEY")
              else "through the ElevenLabs account connected in the app (no key needed; this check cannot see it), or files from the user"),
             ("Reference video library", ", ".join(lib) if lib else "not on this PC: analysing new videos and training lessons are not available here")]
    base = bool(py and not miss and ff and br and (own or packed))
    can = [("Brief, script, storyboard (no tools needed)", True),
           ("Spec check and browser prototype", base),
           ("Video drawn by the browser prototype (`build.py render`)", base and not ae),
           ("After Effects project, render and verify", base and bool(ae)),
           ("Sound mix and delivery files", base),
           ("Generating voice with a key (not needed with a connected account)", base and bool(os.environ.get("ELEVENLABS_API_KEY"))),
           ("Analysing new reference videos", bool(lib) and (importlib.util.find_spec("torch") is not None or (py is not None and "torch" in has(py, ["torch"])))),
           ("Training lessons", bool(lib))]
    if not quiet:
        w = max(len(a) for a, _ in rows)
        print("This PC\n" + "\n".join(f"  {a.ljust(w)}  {b}" for a, b in rows))
        print("\nWhat works here\n" + "\n".join(f"  {'yes' if b else 'no '}  {a}" for a, b in can if not (a.startswith("Video drawn") and ae)))
        if py:
            print(f"\nRun the scripts with:\n  \"{py}\"")
    return {"python": py, "missing": miss, "base": base, "ae": ae}


def install(cfg, music=False):
    root = Path(cfg["root"]); py = the_python(cfg)
    if py is None:
        if sys.version_info < (3, 10):
            raise SystemExit(f"Python {sys.version.split()[0]} is too old: run this with Python 3.10 or newer")
        py = venv_python(root); py.parent.parent.parent.mkdir(parents=True, exist_ok=True)
        print(f"making the Python environment: {py.parent.parent}", flush=True)
        subprocess.run([sys.executable, "-m", "venv", str(py.parent.parent)], check=True)
    want = CORE + (MUSIC if music else [])
    need = [k for k in want if MODS[k] not in has(py, [MODS[k] for k in want])]
    if need:
        print("installing: " + ", ".join(need), flush=True)
        subprocess.run([str(py), "-m", "pip", "install", "--disable-pip-version-check", "--no-cache-dir", *need], check=True)
    f = C.save_local({"root": str(root).replace("\\", "/"), "python": str(py).replace("\\", "/")})
    print(f"saved: {f}")


def main(argv):
    if "-h" in argv or "--help" in argv:
        print(__doc__); return
    def opt(name):
        if name in argv:
            i = argv.index(name); v = argv[i + 1]; del argv[i:i + 2]; return v
    root, ae = opt("--root"), opt("--ae")
    if root:
        Path(root).mkdir(parents=True, exist_ok=True)
        print("saved:", C.save_local({"root": str(Path(root).resolve()).replace("\\", "/")}))
    if ae:
        if not ((Path(ae) / "AfterFX.exe").exists() or (Path(ae) / "aerender").exists()):
            raise SystemExit(f"no After Effects in {ae}")
        print("saved:", C.save_local({"after_effects": str(Path(ae).resolve()).replace("\\", "/")}))
    cfg = C.load()
    if "--python" in argv:
        py = the_python(cfg)
        if py is None:
            raise SystemExit("no Python environment yet: run `setup.py --install`")
        print(py); return
    if "--install" in argv:
        install(cfg, "--music" in argv); cfg = C.load(); print()
    check(cfg)


if __name__ == "__main__":
    main(sys.argv[1:])

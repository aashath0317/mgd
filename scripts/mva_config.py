"""Where things live on this PC. Standard library only, so setup.py can use it before anything is installed.

  config.json          the defaults that travel with the skill (no machine paths in it)
  config.local.json    this PC's values (work folder, Python, After Effects), written by setup.py; never packed

Without a config.local.json the work folder is "<home>/Motion Videos" and After Effects is looked for in Program Files.
"""
import json, os, sys
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
LOCAL = SKILL / "config.local.json"
HOME_LOCAL = Path.home() / ".mgd" / "config.json"     # used when the skill folder cannot be written
BUNDLED = SKILL / "knowledge"                                           # the snapshot of the knowledge base packed with the skill


def _read(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}


def load():
    c = _read(SKILL / "config.json")
    for p in (HOME_LOCAL, LOCAL):
        c.update(_read(p))
    if os.environ.get("MVA_ROOT"):
        c["root"] = os.environ["MVA_ROOT"]
    if not c.get("root"):
        c["root"] = str(Path.home() / "Motion Videos")
    return c


def save_local(values):
    """Merge `values` into this PC's config. Returns the file written."""
    for p in (LOCAL, HOME_LOCAL):
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            c = _read(p); c.update(values)
            p.write_text(json.dumps(c, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            return p
        except OSError:
            continue
    raise OSError(f"cannot write {LOCAL} or {HOME_LOCAL}")


def find_ae():
    """The newest installed After Effects ('.../Support Files'; on a Mac its folder in /Applications), or None."""
    if sys.platform == "darwin":
        mac = sorted(d for d in Path("/Applications").glob("Adobe After Effects *") if (d / "aerender").exists())
        return mac[-1] if mac else None
    found = []
    for base in {os.environ.get("ProgramFiles"), os.environ.get("ProgramW6432"), "C:/Program Files"}:
        if base and (Path(base) / "Adobe").is_dir():
            found += [d / "Support Files" for d in (Path(base) / "Adobe").glob("Adobe After Effects *") if (d / "Support Files" / "AfterFX.exe").exists()]
    return sorted(found, key=lambda d: d.parent.name)[-1] if found else None


def ae_dir(cfg=None):
    """The After Effects folder to use: the configured one when it exists, else the newest installed, else None."""
    cfg = cfg if cfg is not None else load()
    d = cfg.get("after_effects")
    if d and ((Path(d) / "AfterFX.exe").exists() or (Path(d) / "aerender").exists()):
        return Path(d)
    return find_ae()


def know_file(name, cfg=None):
    """A knowledge-base file: this PC's own Knowledge folder first (a library was analysed here), else the packed snapshot."""
    cfg = cfg if cfg is not None else load()
    own = Path(cfg["root"]) / cfg.get("knowledge", "Knowledge") / name
    return own if own.exists() else BUNDLED / name

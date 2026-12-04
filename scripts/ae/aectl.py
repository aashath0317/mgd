"""Drive After Effects on Windows: make sure it is running, run a .jsx inside it, wait for the script's log.

Every script writes a log file and ends it with a line `DONE`. Nothing here shows a dialog or waits for a click.
The .jsx that After Effects is given always lives in a folder without spaces (paths with spaces fail silently).
"""
import ctypes, json, os, subprocess, sys, tempfile, time
from ctypes import wintypes
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import mva_config

CFG = mva_config.load()
AE_DIR = mva_config.ae_dir(CFG)                       # the configured After Effects, else the newest one installed, else None
AFTERFX = AE_DIR / "AfterFX.exe" if AE_DIR else None
AERENDER = AE_DIR / "aerender.exe" if AE_DIR else None


def have_ae():
    return AFTERFX is not None


def need_ae():
    if AFTERFX is None:
        raise SystemExit("After Effects was not found on this PC (looked in Program Files/Adobe). If it is installed somewhere else, run "
                         "`setup.py --ae \"<folder with AfterFX.exe>\"`. Without After Effects, `build.py render` makes the video from the browser prototype.")


def _tmp():
    """A temp folder whose path has no space in it: After Effects silently ignores a script given with one."""
    t = tempfile.gettempdir(); cands = [Path(t) / "mva_ae"]
    b = ctypes.create_unicode_buffer(600)
    if ctypes.windll.kernel32.GetShortPathNameW(t, b, 600):
        cands.append(Path(b.value) / "mva_ae")           # C:/Users/JOHNSM~1/... for a user name with a space
    cands += [Path(os.environ.get("PUBLIC", "C:/Users/Public")) / "mva_ae", Path(os.environ.get("ProgramData", "C:/ProgramData")) / "mva_ae"]
    for c in cands:
        if " " not in str(c):
            try:
                c.mkdir(parents=True, exist_ok=True)
                return c
            except OSError:
                continue
    cands[0].mkdir(parents=True, exist_ok=True)
    return cands[0]


TMP = _tmp()

user32 = ctypes.windll.user32
EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


def pids():
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq AfterFX.exe", "/FO", "CSV", "/NH"], capture_output=True, text=True).stdout
    return [int(l.split(",")[1].strip('"')) for l in out.splitlines() if l.lower().startswith('"afterfx.exe"')]


def windows(pid):
    """[(hwnd, title)] of the visible top-level windows of one process."""
    res = []

    def cb(h, _):
        p = wintypes.DWORD(); user32.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value == pid and user32.IsWindowVisible(h):
            b = ctypes.create_unicode_buffer(512); user32.GetWindowTextW(h, b, 512); res.append((h, b.value))
        return True
    user32.EnumWindows(EnumProc(cb), 0)
    return res


def _startup_notice(pid):
    """After Effects 2027 opens a 'System Compatibility Report' on Windows 10 at every start and runs no script until it
    is closed. Press its default button (Continue), the same click the user makes by hand. Off with "ae_dismiss_compat_report": false."""
    for h, t in windows(pid):
        if t == "System Compatibility Report":
            if not CFG.get("ae_dismiss_compat_report", True):
                raise RuntimeError("After Effects is waiting on its System Compatibility Report: click Continue in After Effects")
            user32.PostMessageW(h, 0x0100, 0x0D, 0); user32.PostMessageW(h, 0x0101, 0x0D, 0)
            time.sleep(1.5)
            return True
    return False


def blocking_dialogs(pid):
    """Open dialog boxes (a dialog stops every script). The Home screen is not one."""
    out = []
    for h, t in windows(pid):
        c = ctypes.create_unicode_buffer(256); user32.GetClassNameW(h, c, 256)
        if c.value == "#32770":
            out.append(t or f"untitled dialog (window {h})")
        elif c.value.startswith("AE_CApplication") and not user32.IsWindowEnabled(h):
            out.append("a dialog inside After Effects")
    return out


def capture(hwnd, out):
    """Save a picture of one window (to read a dialog that has no readable title). Needs Pillow."""
    from PIL import ImageGrab
    user32.SetProcessDPIAware()
    r = wintypes.RECT(); user32.GetWindowRect(hwnd, ctypes.byref(r))
    ImageGrab.grab((r.left, r.top, r.right, r.bottom)).save(out)
    return out


def ensure_running(wait_s=240):
    """Start After Effects when it is not open. Returns (pid, started_now)."""
    need_ae()
    p = pids()
    started = False
    if not p:
        subprocess.Popen(["cmd", "/c", "start", "", str(AFTERFX)], creationflags=0x08000000)
        started = True
    t0 = time.time()
    while time.time() - t0 < wait_s:
        p = pids()
        if p:
            if _startup_notice(p[0]):
                continue
            w = windows(p[0])
            if any(t.startswith("Adobe After Effects 20") for _, t in w) and not blocking_dialogs(p[0]):
                if started:
                    time.sleep(4)          # the main window shows a little before scripting is ready
                return p[0], started
        time.sleep(1.5)
    raise RuntimeError("After Effects did not get ready in time" + (f" (open dialog: {blocking_dialogs(p[0])})" if p else ""))


def js(v):
    """A Python value as an ExtendScript literal: ASCII only, no raw newlines (both break .jsx files)."""
    return json.dumps(v, ensure_ascii=True)


def run_jsx(script, args=None, log=None, timeout=900, quiet=False):
    """Run `script` (a .jsx anywhere on disk) inside the open After Effects with $.global.MVA = args.
    The script must write `log` and end it with DONE. Returns the log text."""
    pid, _ = ensure_running()
    script = Path(script)
    log = Path(log) if log else TMP / (script.stem + ".log")
    if log.exists():
        log.unlink()
    a = dict(args or {}); a["log"] = str(log).replace("\\", "/")
    drv = TMP / ("run_" + script.stem + ".jsx")
    run_id = f"{script.stem}-{os.getpid()}-{time.time():.3f}"
    # The id guard makes a second copy of the same request do nothing, so the request can be sent again safely.
    drv.write_text("if ($.global.MVA_RUN_ID !== " + js(run_id) + ") {\n$.global.MVA_RUN_ID = " + js(run_id) + ";\n$.global.MVA = " + js(a) + ";\n$.evalFile(new File(" + js(str(script).replace("\\", "/")) + "));\n}\n", encoding="utf-8")

    def send():
        subprocess.run([str(AFTERFX), "-r", str(drv)], timeout=120, capture_output=True)
    send()
    t0 = time.time(); seen = 0; sent = t0; tries = 1
    while time.time() - t0 < timeout:
        if not log.exists() and time.time() - sent > 40:
            # After Effects refuses a script while another one runs (a panel, a startup script) and shows a warning; nothing is queued.
            d = blocking_dialogs(pid)
            if d:
                raise RuntimeError(f"After Effects shows a message and cannot run scripts: {d}. Close it in After Effects, then run this again.")
            if tries >= 3:
                raise RuntimeError("After Effects did not start the script (sent 3 times). It may be busy with another script or showing a message: "
                                   "look at After Effects, close any message, and run this again.")
            tries += 1; send(); sent = time.time()
        if log.exists():
            txt = log.read_text(encoding="utf-8", errors="replace")
            if not quiet and len(txt) > seen:
                sys.stdout.write(txt[seen:]); sys.stdout.flush(); seen = len(txt)
            if txt.rstrip().endswith("DONE"):
                return txt
        if not pids():
            raise RuntimeError("After Effects closed while the script was running")
        d = blocking_dialogs(pid)
        if d and time.time() - t0 > 20 and not log.exists():
            raise RuntimeError(f"After Effects shows a dialog and cannot run scripts: {d}")
        time.sleep(1.0)
    raise RuntimeError(f"script did not finish in {timeout}s (log: {log})")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        print(run_jsx(sys.argv[1], json.loads(sys.argv[2]) if len(sys.argv) > 2 else None, quiet=True))
    else:
        print(ensure_running())

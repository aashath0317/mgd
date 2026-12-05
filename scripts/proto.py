"""Compiled spec -> an HTML page that plays it (proto/index.html), and frames of that page for checking."""
import base64, functools, http.server, json, shutil, subprocess, threading, time
from pathlib import Path
from mva_common import log

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE / "proto" / "player.html"


def tag(c):
    return c["format"].replace(":", "x")


def page_name(c):
    return "index.html" if c["format"] == c["base_format"] else f"index_{tag(c)}.html"


def build_html(proj, c):
    """Write proto/<page>.html. Fonts are copied next to it, so the page is self-contained apart from placed images."""
    proj = Path(proj); out = proj / "proto"; (out / "fonts").mkdir(parents=True, exist_ok=True)
    faces = []
    for k, f in c["fonts"].items():
        src = Path(f["file"]); dst = out / "fonts" / src.name
        if not dst.exists():
            shutil.copy2(src, dst)
        faces.append(f'@font-face {{ font-family: "F_{k}"; src: url("fonts/{src.name}"); font-feature-settings: "calt" 0; }}')
    spec = dict(c, stamp=int(time.time()))
    html = TEMPLATE.read_text(encoding="utf-8").replace("__TITLE__", c["name"]).replace("__FONTFACES__", "\n".join(faces))
    html = html.replace("__SPEC__", json.dumps(spec, ensure_ascii=True, separators=(",", ":")).replace("</", "<" + chr(92) + "/"))
    p = out / page_name(c)
    p.write_text(html, encoding="utf-8")
    return p


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def _launch(pw):
    """Playwright's own Chromium when it was downloaded, else the Edge or Chrome already on the PC (nothing to download)."""
    first = None
    for kw in ({}, {"channel": "msedge"}, {"channel": "chrome"}):
        try:
            return pw.chromium.launch(**kw)
        except Exception as e:
            first = first or e
    raise RuntimeError("no browser to draw the prototype with: install Edge or Chrome, or run `python -m playwright install chromium`") from first


class Page:
    """The prototype page open in a headless browser, served from the project folder."""

    def __init__(self, proj, c):
        from playwright.sync_api import sync_playwright
        self.c = c
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Quiet, directory=str(proj)))
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.pw = sync_playwright().start()
        self.browser = _launch(self.pw)
        self.page = self.browser.new_page(viewport={"width": c["W"], "height": c["H"]}, device_scale_factor=1)
        self.errors = []
        self.page.on("pageerror", lambda e: self.errors.append(str(e)))
        self.page.goto(f"http://127.0.0.1:{self.srv.server_address[1]}/proto/{page_name(c)}?capture=1")
        self.page.evaluate("window.ready")

    def jpeg(self, f, q=0.96, blur=True):
        """One frame. blur=False draws it sharp even when the spec has motion blur (8 times faster: for measuring)."""
        return base64.b64decode(self.page.evaluate("([f, q, sharp]) => window.frameJpeg(f, q, sharp)", [f, q, not blur]))

    def slot_boxes(self):
        return self.page.evaluate("window.slotBoxes()")

    def close(self):
        self.browser.close(); self.pw.stop(); self.srv.shutdown()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


def video(proj, c, out=None, frames=None, blur=True):
    """Render the prototype to an mp4, frame for frame (frame N of the file is frame N of the spec)."""
    proj = Path(proj)
    out = Path(out) if out else proj / "proto" / f"proto_{tag(c)}.mp4"
    frames = list(frames) if frames is not None else list(range(c["frames"]))
    t0 = time.time()
    with Page(proj, c) as pg:
        ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", str(c["fps"]), "-i", "-",
                               "-vf", "scale=in_range=full:in_color_matrix=bt601:out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int+full_chroma_inp,format=yuv420p", "-c:v", "libx264", "-crf", "12", "-preset", "veryfast",
                               "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
        for f in frames:
            ff.stdin.write(pg.jpeg(f, blur=blur))
        ff.stdin.close(); ff.wait()
        if pg.errors:
            raise RuntimeError("the prototype page raised errors: " + "; ".join(pg.errors[:3]))
    log(f"prototype video: {len(frames)} frames in {time.time() - t0:.0f}s -> {out}")
    return out


def stills(proj, c, frames, out_dir, prefix="f"):
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    res = []
    with Page(proj, c) as pg:
        for f in frames:
            p = out_dir / f"{prefix}{f:05d}.jpg"; p.write_bytes(pg.jpeg(f)); res.append(p)
        if pg.errors:
            raise RuntimeError("the prototype page raised errors: " + "; ".join(pg.errors[:3]))
    return res

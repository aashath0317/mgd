"""Asset slots: tell the user which images to send, then put the images they send into the build.

request(proj)  -> asset_request.md and one picture per slot (the placeholder as it sits in the video)
replace(proj)  -> check each image in assets/inbox (size, crop, face), crop it to its slot, swap it into After Effects
"""
import math, shutil, time
from pathlib import Path
import numpy as np
import spec as SP
import proto as PR
from mva_common import MODELS, packed, frames, jdump, jload, log, slugify, tc

HERE = Path(__file__).resolve().parent
EXT = (".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp")
SHAPE = {"circle": "circle", "rounded": "rounded rectangle", "none": "no mask"}


def _ratio(w, h):
    g = math.gcd(int(round(w)), int(round(h))) or 1
    a, b = int(round(w)) // g, int(round(h)) // g
    return f"{a}:{b}" if a <= 40 and b <= 40 else f"{w / h:.2f}:1"


def _preview(proj, c):
    p = proj / "renders" / f"{slugify(c['name'], 60)} {c['format'].replace(':', 'x')} preview.mp4"
    return p if p.exists() else None


def request(proj, quiet=False):
    """Write asset_request.md: one row per slot, with where it appears, what to send, and a picture of it in context."""
    from PIL import Image, ImageDraw
    proj = Path(proj)
    c = SP.compile_project(proj)
    PR.build_html(proj, c)
    out = proj / "assets" / "request"; out.mkdir(parents=True, exist_ok=True)
    (proj / "assets" / "inbox").mkdir(parents=True, exist_ok=True)
    with PR.Page(proj, c) as pg:
        boxes = pg.slot_boxes()
        by = {}
        for b in boxes:
            by.setdefault(b["slot"], []).append(b)
        render = _preview(proj, c)
        want = sorted({max(bs, key=lambda b: b["score"])["frame"] for bs in by.values()})
        if render:
            got = {}
            for i, f in enumerate(frames(render, c["W"], c["H"], "bgr24", "area+accurate_rnd+full_chroma_int")):
                if i in want:
                    got[i] = Image.fromarray(f[:, :, ::-1].copy())
                if i >= want[-1]:
                    break
        else:
            import io
            got = {f: Image.open(io.BytesIO(pg.jpeg(f, blur=False))).convert("RGB") for f in want}
    placed = SP.placed_assets(proj)
    fps = c["fps"]; rows = []; pics = []
    for sid, S in c["slots"].items():
        bs = sorted(by.get(sid, []), key=lambda b: b["first"])
        if not bs:
            continue
        best = max(bs, key=lambda b: b["score"])
        x, y, w, h = best["box"]; m = max(60, 0.45 * max(w, h))
        box = [int(max(0, x - m)), int(max(0, y - m)), int(min(c["W"], x + w + m)), int(min(c["H"], y + h + m))]
        im = got[best["frame"]].crop(box)
        d = ImageDraw.Draw(im); d.rectangle([x - box[0] - 3, y - box[1] - 3, x + w - box[0] + 3, y + h - box[1] + 3], outline=(255, 64, 96), width=3)
        if im.width > 720:
            im = im.resize((720, round(im.height * 720 / im.width)))
        pic = out / f"{S['name']}.jpg"; im.save(pic, quality=90)
        where = "; ".join(f"{b['shot']} / layer `{b['layer']}`, {tc(b['first'], fps)} to {tc(b['last'], fps)} (frames {b['first']}-{b['last']})" for b in bs)
        px = S["px"]; shape = SHAPE.get(S["shape"], S["shape"])
        fname = f"`{S['name']}.png`, transparent background" if S["kind"] == "logo" else f"`{S['name']}.jpg` or `.png`"
        status = f"placed: {placed[sid]['source']}" + (f" ({len(placed[sid]['warnings'])} warning(s))" if placed.get(sid, {}).get("warnings") else "") if sid in placed else "placeholder"
        rows.append(f"| `{S['name']}` | {where} | {S['shows'] or '(say what it shows in the spec)'} | at least {px[0]} x {px[1]} px, {_ratio(*px)} "
                    f"(shown up to {round(S['max'][0])} x {round(S['max'][1])} px) | {shape}; {S['crop'] or 'centred'} | {S['background'] or 'any'} | {S['treatment']} | "
                    f"{fname} | {status} |")
        pics.append(f"**{S['name']}** at {tc(best['frame'], fps)} (frame {best['frame']}), outlined in red:\n\n![{S['name']}](assets/request/{S['name']}.jpg)\n")
    L = [f"# Images to send: {c['name']}", "", f"Made {time.strftime('%Y-%m-%d %H:%M')} from the build. {len(rows)} slot(s); {sum(1 for s in c['slots'] if s in placed)} already have a real image.", "",
         "Each slot is a placeholder in the After Effects project, already masked and animated. Send one image per slot, named as in the last column.", "",
         "| Slot | Where it appears (comp / layer, time) | What it shows | Size and aspect | Mask and crop | Background | Colour treatment | File name | Status |", "|---|---|---|---|---|---|---|---|---|"] + rows
    L += ["", "## How to send them", "",
          f"1. Put the files in `{(proj / 'assets' / 'inbox').as_posix()}/`. The file name must match the slot name (for example `{next(iter(c['slots'].values()))['name']}.jpg`).",
          "2. Run `build.py replace <project>`. It checks each image (size, crop, face position), crops it to the slot, swaps it into After Effects and re-renders the shots that changed.",
          "3. A bigger image than asked is fine. A smaller one works but is reported as soft.",
          "4. To go back to a placeholder: `build.py replace <project> --restore SLOT_NAME`.", "",
          "Only send images you have the right to use. Logos and product screens must be the real files; none are invented here.", "", "## Each slot in the video", ""] + pics
    (proj / "asset_request.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    if not quiet:
        print("\n".join(L[:8 + len(rows)]))
        print(f"\nasset request: {proj / 'asset_request.md'} (pictures in assets/request/, drop folder assets/inbox/)")
    return proj / "asset_request.md"


# ---------------------------------------------------------------- checking and cropping what the user sent
_FD = None


def faces(im):
    """[(x, y, w, h, eye_x, eye_y, score)] in the image's own pixels (OpenCV YuNet)."""
    global _FD
    import cv2
    a = np.asarray(im.convert("RGB"))[:, :, ::-1]
    k = 640 / max(a.shape[:2]) if max(a.shape[:2]) > 640 else 1.0
    s = cv2.resize(a, (round(a.shape[1] * k), round(a.shape[0] * k))) if k != 1.0 else a
    model = MODELS / "face_detection_yunet_2023mar.onnx"
    if not model.exists():
        model = packed("face_detection_yunet_2023mar.onnx")       # the copy that travels with the skill
    if model is None:
        return None
    _FD = cv2.FaceDetectorYN.create(str(model), "", (s.shape[1], s.shape[0]), 0.7, 0.3, 50)
    _, f = _FD.detect(s)
    out = []
    for r_ in (f if f is not None else []):
        x, y, w, h = r_[:4] / k
        out.append((x, y, w, h, (r_[4] + r_[6]) / 2 / k, (r_[5] + r_[7]) / 2 / k, float(r_[14])))
    return sorted(out, key=lambda t: -t[2] * t[3])


def fit_image(im, S):
    """Crop / fit one image to its slot. -> (image exactly slot-sized, warnings, info)"""
    from PIL import Image
    pw, ph = S["px"]; iw, ih = im.size; warn = []; info = {"source_px": [iw, ih]}
    if S["fit"] == "contain":
        im = im.convert("RGBA")
        if im.getextrema()[3][0] == 255:
            warn.append("no transparent background: the logo will sit in a box of its own background colour")
        else:
            bb = im.getbbox()
            if bb:
                im = im.crop(bb); iw, ih = im.size
        pad = 0.04
        k = min(pw * (1 - 2 * pad) / iw, ph * (1 - 2 * pad) / ih)
        if k > 1.02:
            warn.append(f"too small: {iw} x {ih} px is scaled up {k:.2f}x to fill a {pw} x {ph} px slot and may look soft")
        im2 = im.resize((max(1, round(iw * k)), max(1, round(ih * k))), Image.LANCZOS)
        cv = Image.new("RGBA", (pw, ph), (0, 0, 0, 0)); cv.paste(im2, ((pw - im2.width) // 2, (ph - im2.height) // 2), im2)
        info["scale"] = round(k, 3)
        return cv, warn, info
    im = im.convert("RGB")
    fx, fy = S["focus"]; cx, cy = iw * 0.5, ih * (0.0 if S["kind"] == "screenshot" else 0.5)
    k = max(pw / iw, ph / ih)                                   # cover
    person = S["kind"] in ("avatar", "portrait")
    if person:
        fs = faces(im)
        if fs is None:
            warn.append("face check skipped: the face model is missing (run `mva.py setup`)")
        elif not fs:
            warn.append("no face found: cropped around the middle. Check the crop by eye")
        else:
            if len(fs) > 1 and fs[1][2] * fs[1][3] > 0.35 * fs[0][2] * fs[0][3]:
                warn.append(f"{len(fs)} faces found: cropped to the largest one")
            x, y, w, h, ex, ey, _ = fs[0]
            cx, cy = ex, ey
            want = 0.40 if S["kind"] == "avatar" else 0.34            # face height as a share of the slot's height
            share = h * k / ph
            if share < want * 0.8:
                k2 = min(k * want / share, k * 3)
                k = k2
            elif share > 0.72:
                warn.append(f"the face fills {share * 100:.0f} % of the slot's height: the photo is cropped too tight for head and shoulders")
            info["face"] = [round(v) for v in (x, y, w, h)]
    cw, ch = pw / k, ph / k                                        # the crop window in the image's own pixels
    x0 = cx - fx * cw; y0 = cy - fy * ch
    if S["kind"] == "screenshot":
        x0 = (iw - cw) / 2; y0 = 0
    xc = min(max(0, x0), iw - cw); yc = min(max(0, y0), ih - ch)
    if person and info.get("face"):
        dx = (x0 - xc) / cw; dy = (y0 - yc) / ch
        if abs(dx) > 0.08 or abs(dy) > 0.10:
            side = ("left" if dx < 0 else "right") if abs(dx) > 0.08 else ("high" if dy < 0 else "low")
            warn.append(f"face is off-centre: the eyes land {abs(dx if abs(dx) > 0.08 else dy) * 100:.0f} % too far {side} because the photo has no room on that side")
    if cw < pw * 0.98:
        warn.append(f"too small: the crop is {cw:.0f} x {ch:.0f} px for a {pw} x {ph} px slot (scaled up {pw / cw:.2f}x)" +
                    ("; it is smaller than the size it is shown at, so it will look soft" if cw < S["max"][0] else "; fine at the size shown, soft if the camera zooms in"))
    cut = 1 - (cw * ch) / (iw * ih)
    info.update(crop=[round(xc), round(yc), round(cw), round(ch)], cut_away_pct=round(cut * 100))
    out = im.crop((round(xc), round(yc), round(xc + cw), round(yc + ch))).resize((pw, ph), Image.LANCZOS)
    return out, warn, info


def replace(proj, restore=None):
    """Swap every image in assets/inbox into its slot. Returns the ids of the shots that changed."""
    import aectl
    from PIL import Image, ImageOps
    proj = Path(proj)
    c = SP.compile_project(proj)
    inbox = proj / "assets" / "inbox"; pd = proj / "assets" / "placed"; pd.mkdir(parents=True, exist_ok=True); inbox.mkdir(parents=True, exist_ok=True)
    meta = jload(pd / "placed.json", {}) or {}
    files = {p.stem.lower(): p for p in sorted(inbox.iterdir()) if p.suffix.lower() in EXT}
    known = set(); items = []; changed = set(); rep = []
    for sid, S in c["slots"].items():
        f = files.get(S["name"].lower()) or files.get(sid.lower())
        known.update({S["name"].lower(), sid.lower()})
        if not f:
            continue
        sig = [f.name, f.stat().st_size, int(f.stat().st_mtime), S["px"]]
        if meta.get(sid, {}).get("sig") == sig and (pd / meta[sid]["file"]).exists():
            rep.append((S["name"], f.name, "unchanged", meta[sid].get("warnings", []))); continue
        try:
            im = ImageOps.exif_transpose(Image.open(f)); im.load()
        except Exception as e:
            rep.append((S["name"], f.name, f"NOT USED: cannot read the file ({e})", [])); continue
        out, warn, info = fit_image(im, S)
        name = f"{S['name']}.png"
        out.save(pd / name)
        meta[sid] = {"file": name, "source": f.name, "sig": sig, "warnings": warn, **info}
        items.append({"name": S["name"], "file": str(pd / name).replace("\\", "/")})
        changed.update(u["shot"] for u in S["uses"])
        rep.append((S["name"], f.name, f"placed ({info['source_px'][0]} x {info['source_px'][1]} px" + (f", {info['cut_away_pct']} % cut away by the crop" if "cut_away_pct" in info else "") + ")", warn))
    back = []
    for n in restore or []:
        sid = next((k for k, S in c["slots"].items() if n.lower() in (k.lower(), S["name"].lower())), None)
        if sid and sid in meta:
            (pd / meta[sid]["file"]).unlink(missing_ok=True); meta.pop(sid)
            back.append(c["slots"][sid]["name"]); changed.update(u["shot"] for u in c["slots"][sid]["uses"])
            rep.append((c["slots"][sid]["name"], "", "back to the placeholder", []))
    stray = [p.name for k, p in files.items() if k not in known]
    jdump(pd / "placed.json", meta)
    aep = proj / "ae" / f"{slugify(c['name'], 60)}.aep"
    if (items or back) and aep.exists():
        b = aep.parent / "backups"; b.mkdir(exist_ok=True)
        shutil.copy2(aep, b / f"{aep.stem} - before replace {time.strftime('%Y%m%d-%H%M%S')}.aep")
        txt = aectl.run_jsx(HERE / "ae" / "replace_assets.jsx", {"lib": str(HERE / "ae" / "lib.jsx").replace("\\", "/"), "aep": str(aep).replace("\\", "/"), "items": items, "restore": back},
                            log=proj / "ae" / "replace-log.txt")
        bad = [l for l in txt.splitlines() if l.startswith(("ERROR", "ABORT"))]
        if bad:
            raise RuntimeError("replace failed in After Effects: " + bad[0])
    PR.build_html(proj, SP.compile_project(proj))
    L = ["", "| Slot | File | Result | Warnings |", "|---|---|---|---|"] + [f"| {a} | {b} | {r_} | {'; '.join(w) or 'none'} |" for a, b, r_, w in rep]
    if stray:
        L += ["", "Files in the inbox that match no slot name: " + ", ".join(stray)]
    missing = [S["name"] for sid, S in c["slots"].items() if sid not in meta]
    L += ["", f"Slots still on a placeholder: {', '.join(missing) if missing else 'none'}"]
    (proj / "assets" / "replace_report.md").write_text("# Replace report\n" + time.strftime("%Y-%m-%d %H:%M") + "\n" + "\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))
    return sorted(changed)

"""Photo slots: where real photos of people sit in the frame and how they are dressed (circle or rounded card, ring,
glow, how tight the crop is). Faces are found with OpenCV's YuNet; the mask shape is then measured around each face.
Photos without a face (products, screenshots) are not found here: the reader of the sheets adds those."""
import math, urllib.request
import numpy as np, cv2
from mva_common import MODELS, r, log
from color import hexc

YUNET = MODELS / "face_detection_yunet_2023mar.onnx"
YUNET_URL = "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx"
_det = None


def setup():
    MODELS.mkdir(parents=True, exist_ok=True)
    if not YUNET.exists() or YUNET.stat().st_size < 100000:
        try:
            urllib.request.urlretrieve(YUNET_URL, YUNET)
        except Exception as ex:
            log("  could not fetch the face model:", repr(ex)[:80])
    return YUNET.exists() and YUNET.stat().st_size > 100000


def faces(img):
    """[(x, y, w, h, score, eye_y)] in pixels."""
    global _det
    h, w = img.shape[:2]
    if YUNET.exists() and YUNET.stat().st_size > 100000:
        if _det is None:
            _det = cv2.FaceDetectorYN.create(str(YUNET), "", (w, h), 0.75, 0.3, 200)
        _det.setInputSize((w, h))
        _, res = _det.detect(img)
        out = []
        for f in (res if res is not None else []):
            if f[2] >= 26 and f[3] >= 26:
                out.append((float(f[0]), float(f[1]), float(f[2]), float(f[3]), float(f[14]), float((f[5] + f[7]) / 2)))
        return out
    casc = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    return [(float(x), float(y), float(w_), float(h_), 0.5, float(y + 0.4 * h_)) for x, y, w_, h_ in casc.detectMultiScale(g, 1.1, 6, minSize=(32, 32))]


def _ring_profile(img, cx, cy, rad):
    """Mean colour on circles of growing radius around a circular photo: finds a ring and a glow outside it."""
    h, w = img.shape[:2]
    ang = np.linspace(0, 2 * math.pi, 72, endpoint=False)
    prof = []
    for dr in range(-6, int(0.5 * rad) + 12):
        xs = np.clip((cx + (rad + dr) * np.cos(ang)).astype(int), 0, w - 1); ys = np.clip((cy + (rad + dr) * np.sin(ang)).astype(int), 0, h - 1)
        px = img[ys, xs].astype(np.float32)
        prof.append((dr, np.median(px, axis=0), float(px.std(axis=0).mean())))
    return prof


def _slot(img, f):
    """Shape and dressing of the photo around one face."""
    H, W = img.shape[:2]
    x, y, w, h = f[:4]
    cx, cy = x + w / 2, y + h / 2
    side = int(max(w, h) * 4.2)
    x0, y0 = int(max(0, cx - side / 2)), int(max(0, cy - side / 2)); x1, y1 = int(min(W, cx + side / 2)), int(min(H, cy + side / 2))
    roi = img[y0:y1, x0:x1]
    g = cv2.medianBlur(cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY), 5)
    out = {"shape": "unknown / full-bleed"}
    circ = cv2.HoughCircles(g, cv2.HOUGH_GRADIENT, dp=1.2, minDist=8, param1=110, param2=45, minRadius=int(0.6 * max(w, h)), maxRadius=int(1.9 * max(w, h)))
    best = None
    if circ is not None:
        for c in circ[0][:12]:
            ccx, ccy, cr = c[0] + x0, c[1] + y0, c[2]
            if math.hypot(ccx - cx, ccy - cy) < 0.45 * h and (best is None or cr < best[2]):      # the tightest circle around the face is the photo edge
                best = (float(ccx), float(ccy), float(cr))
    if best:
        ccx, ccy, cr = best
        out = {"shape": "circle", "centre_px": [ccx, ccy], "diameter_px": 2 * cr}
        prof = _ring_profile(img, ccx, ccy, cr)
        far = np.median([p[1] for p in prof[-6:]], axis=0)                  # the surface the photo sits on
        ringpx = [p for p in prof if 1 <= p[0] <= 0.12 * cr + 6 and p[2] < 14 and np.abs(p[1] - far).max() > 10]
        if len(ringpx) >= 2:
            col = np.median([p[1] for p in ringpx], axis=0)
            out["ring"] = {"colour": hexc(col), "width_px": len(ringpx), "width_pct_of_diameter": r(100 * len(ringpx) / (2 * cr), 1)}
        glow = [p for p in prof if 0.14 * cr + 6 < p[0] < 0.45 * cr and np.abs(p[1] - far).max() > 8]
        if len(glow) >= 3:
            gc = np.median([p[1] for p in glow[: max(3, len(glow) // 2)]], axis=0)
            hsv = cv2.cvtColor(np.uint8([[gc]]), cv2.COLOR_BGR2HSV)[0, 0]
            out["glow_or_shadow"] = {"colour": hexc(gc), "reach_px": int(glow[-1][0]), "kind": "coloured glow" if hsv[1] > 50 else "shadow" if gc.mean() < far.mean() else "light halo"}
    else:
        e = cv2.Canny(g, 50, 130)
        e = cv2.dilate(e, np.ones((3, 3), np.uint8))
        cnts, _ = cv2.findContours(e, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        cand = None
        for c in cnts:
            bx, by, bw, bh = cv2.boundingRect(c)
            if bw < 1.1 * w or bh < 1.1 * h or bw * bh > 14 * w * h:
                continue
            if bx + x0 <= x and by + y0 <= y and bx + bw + x0 >= x + w and by + bh + y0 >= y + h:
                fill = cv2.contourArea(c) / float(bw * bh)
                if fill > 0.75 and (cand is None or bw * bh < cand[2] * cand[3]):
                    cand = (bx + x0, by + y0, bw, bh, fill)
        if cand:
            bx, by, bw, bh, fill = cand
            rad = (1 - fill) * bw * bh / (4 - math.pi)                 # missing corner area = (4 - pi) r^2
            out = {"shape": "rounded rectangle" if rad > 16 else "rectangle", "box_px": [bx, by, bw, bh], "corner_radius_px": r(math.sqrt(max(rad, 0)), 0)}
    return out


def analyse(frames_full, keys, info, fps):
    H, W = info["height"], info["width"]
    sc = 1080.0 / H
    slots, per_frame = [], {}
    thumbs = []
    for k_ in keys:
        if k_ not in frames_full:
            continue
        img = frames_full[k_]
        fs = faces(img)
        per_frame[int(k_)] = len(fs)
        for f in fs:
            x, y, w, h, score, eye_y = f
            s = _slot(img, f)
            if s["shape"] == "circle":
                d = s["diameter_px"]; cx, cy = s["centre_px"]
                size = [d, d]; top = cy - d / 2
            elif "box_px" in s:
                bx, by, bw, bh = s["box_px"]; cx, cy = bx + bw / 2, by + bh / 2
                size = [bw, bh]; top = by
            else:
                cx, cy = x + w / 2, y + h / 2; size = [w * 2, h * 2]; top = y - h / 2
            rec = {"frame": int(k_), "t": r(k_ / fps), "shape": s["shape"], "centre_pct": [r(100 * cx / W, 1), r(100 * cy / H, 1)],
                   "size_px_1080": [int(size[0] * sc), int(size[1] * sc)], "size_pct_of_height": r(100 * size[1] / H, 1),
                   "face_share_of_slot_height": r(h / max(size[1], 1), 2), "eye_line_in_slot": r((eye_y - top) / max(size[1], 1), 2),
                   "detector_score": r(score, 2)}
            for k2 in ("ring", "glow_or_shadow", "corner_radius_px"):
                if k2 in s:
                    rec[k2] = s[k2]
            if "corner_radius_px" in rec:
                rec["corner_radius_px"] = int(rec["corner_radius_px"] * sc)
            hit = next((q for q in slots if abs(q["centre_pct"][0] - rec["centre_pct"][0]) < 2.5 and abs(q["centre_pct"][1] - rec["centre_pct"][1]) < 2.5
                        and 0.8 < (q["size_px_1080"][0] + 1) / (rec["size_px_1080"][0] + 1) < 1.25 and abs(q["frame"] - k_) < 12 * fps), None)
            if hit:
                hit["seen_frames"].append(int(k_))
                continue
            rec["seen_frames"] = [int(k_)]
            slots.append(rec)
            fx0, fy0 = int(max(0, x)), int(max(0, y))
            t = cv2.resize(cv2.cvtColor(img[fy0:int(y + h), fx0:int(x + w)], cv2.COLOR_BGR2GRAY), (24, 24)).astype(np.float32)
            thumbs.append((t - t.mean()) / (t.std() + 1e-3))
    people = []
    for i, t in enumerate(thumbs):                                # same face shown again counts once
        j = next((p for p in people if float((thumbs[p] * t).mean()) > 0.55), None)
        if j is None:
            people.append(i)
        slots[i]["person"] = people.index(j if j is not None else i) + 1
    shapes = {}
    for s in slots:
        shapes[s["shape"]] = shapes.get(s["shape"], 0) + 1
    sizes = [s["size_px_1080"][1] for s in slots]
    return {"slots": slots, "summary": {"photo_slots": len(slots), "different_faces": len(people), "max_faces_in_one_frame": max(per_frame.values(), default=0),
                                        "shapes": shapes, "with_ring": sum(1 for s in slots if "ring" in s), "with_glow_or_shadow": sum(1 for s in slots if "glow_or_shadow" in s),
                                        "slot_height_px_1080": {"min": min(sizes), "median": int(np.median(sizes)), "max": max(sizes)} if sizes else None,
                                        "note": "faces only; product shots, screenshots and logos are not detected here"}}

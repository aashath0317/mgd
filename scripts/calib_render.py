"""Render the calibration clip: a short motion-graphics video in which every cut, move, easing, stagger, camera move,
sound effect, beat and spoken word is known, plus truth.json describing them.

  python calib_render.py <out_dir> [--blur] [--crf 24]

--blur renders with a 180-degree shutter (5 sub-frames per frame), like After Effects motion blur.
The picture is encoded with x264 at 1080p and AAC audio, like a YouTube download."""
import json, math, subprocess, sys
from pathlib import Path
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from easing import NAMED, bezier

W, H, FPS = 1920, 1080, 25
SR = 44100
LIGHT, DARK = (247, 244, 243), (40, 24, 16)          # BGR
rng = np.random.default_rng(7)


def font(size, bold=False):
    for n in (("arialbd.ttf", "arial.ttf") if bold else ("arial.ttf",)):
        try:
            return ImageFont.truetype(n, size)
        except OSError:
            pass
    return ImageFont.load_default()


def rgba(im):
    return np.asarray(im.convert("RGBA"), np.float32)[..., [2, 1, 0, 3]] / 255.0     # BGRA 0..1


def card(w, h, name="Sophia Bennet", sub="02:38", seed=0, fill=(255, 255, 255), dark_text=True):
    """White rounded card with a soft shadow, a circular photo-like avatar, two text lines and a waveform."""
    pad = 40
    im = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((pad, pad + 10, pad + w, pad + h + 10), 28, fill=(30, 40, 80, 60))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(14)))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((pad, pad, pad + w, pad + h), 28, fill=fill + (255,))
    r = int(h * 0.36); cx, cy = pad + int(h * 0.5), pad + h // 2
    g = np.random.default_rng(seed)
    av = Image.new("RGBA", (2 * r, 2 * r), tuple(int(x) for x in g.integers(60, 200, 3)) + (255,))
    ad = ImageDraw.Draw(av)
    for _ in range(14):
        x, y, s = g.integers(0, 2 * r), g.integers(0, 2 * r), g.integers(r // 6, r // 2)
        ad.ellipse((x - s, y - s, x + s, y + s), fill=tuple(int(v) for v in g.integers(20, 255, 3)) + (255,))
    m = Image.new("L", (2 * r, 2 * r), 0); ImageDraw.Draw(m).ellipse((0, 0, 2 * r - 1, 2 * r - 1), fill=255)
    im.paste(av, (cx - r, cy - r), m)
    d.ellipse((cx - r - 3, cy - r - 3, cx + r + 3, cy + r + 3), outline=(255, 255, 255, 255), width=5)
    tx = cx + r + 26
    col = (20, 28, 48, 255) if dark_text else (240, 244, 255, 255)
    d.text((tx, pad + int(h * 0.16)), name, font=font(int(h * 0.19), True), fill=col)
    d.text((tx, pad + int(h * 0.44)), sub, font=font(int(h * 0.17)), fill=(90, 100, 125, 255) if dark_text else (170, 180, 200, 255))
    for i in range(18):                                        # waveform sits under the text, never over it
        bh = int(g.integers(4, int(h * 0.16)))
        x = tx + int(w * 0.24) + i * 9
        by = pad + int(h * 0.80)
        if x < pad + w - 20:
            d.rounded_rectangle((x, by - bh // 2, x + 5, by + bh // 2), 2, fill=(40, 110, 240, 255))
    return rgba(im)


def flat(w, h, colour=(240, 110, 40), radius=30):
    im = Image.new("RGBA", (w + 8, h + 8), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle((4, 4, 4 + w, 4 + h), radius, fill=colour[::-1] + (255,))
    return rgba(im)


def disc(rad, seed=3):
    im = Image.new("RGBA", (2 * rad + 40, 2 * rad + 40), (0, 0, 0, 0))
    g = np.random.default_rng(seed)
    av = Image.new("RGBA", (2 * rad, 2 * rad), (70, 90, 150, 255)); ad = ImageDraw.Draw(av)
    for _ in range(30):
        x, y, s = g.integers(0, 2 * rad), g.integers(0, 2 * rad), g.integers(rad // 8, rad // 3)
        ad.ellipse((x - s, y - s, x + s, y + s), fill=tuple(int(v) for v in g.integers(20, 255, 3)) + (255,))
    m = Image.new("L", (2 * rad, 2 * rad), 0); ImageDraw.Draw(m).ellipse((0, 0, 2 * rad - 1, 2 * rad - 1), fill=255)
    im.paste(av, (20, 20), m)
    ImageDraw.Draw(im).ellipse((14, 14, 2 * rad + 26, 2 * rad + 26), outline=(255, 255, 255, 255), width=10)
    return rgba(im)


def label(text, size=96, colour=(20, 28, 48), bold=True):
    f = font(size, bold)
    box = f.getbbox(text)
    im = Image.new("RGBA", (box[2] + 20, box[3] + 30), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((10, 10), text, font=f, fill=colour + (255,))
    return rgba(im)


def wall(seed=11):
    """Full-frame layout of small cards: something for the camera to move over."""
    im = np.zeros((H, W, 4), np.float32); im[..., :3] = np.array(LIGHT) / 255; im[..., 3] = 1
    k = 0
    for row in range(4):
        for col in range(5):
            c = card(300, 150, name=["Liam", "Nora", "Ethan", "Chloe", "Marta"][col], sub=f"0{row}:1{col}", seed=seed + k)
            x, y = 40 + col * 368, 80 + row * 250
            h_, w_ = c.shape[:2]
            a = c[..., 3:4]
            im[y:y + h_, x:x + w_, :3] = im[y:y + h_, x:x + w_, :3] * (1 - a) + c[..., :3] * a
            k += 1
    return im


def val(anims, base, f):
    """Value of one property at frame f (float)."""
    v = base
    for a in anims:
        if f <= a["start"]:
            return a["from"] if a is anims[0] else v
        if f >= a["start"] + a["frames"]:
            v = a["to"]
        else:
            return a["from"] + (a["to"] - a["from"]) * float(bezier(a["bezier"], np.array([(f - a["start"]) / a["frames"]]))[0])
    return v


def draw(canvas, sprite, x, y, scale=1.0, rot=0.0, opacity=1.0, clip=None):
    """Composite sprite centred at (x, y) on canvas (BGR float). clip = (x0, x1) visible share of the sprite width (mask reveal)."""
    if opacity <= 0.001 or scale <= 0.001:
        return
    h, w = sprite.shape[:2]
    sp = sprite
    if clip is not None:
        sp = sprite.copy()
        c0, c1 = int(round(clip[0] * w)), int(round(clip[1] * w))
        sp[:, :c0, 3] = 0; sp[:, c1:, 3] = 0
    M = cv2.getRotationMatrix2D((w / 2, h / 2), rot, scale)
    M[0, 2] += x - w / 2; M[1, 2] += y - h / 2
    interp = cv2.INTER_LINEAR if scale >= 0.7 else cv2.INTER_AREA
    prem = sp.copy(); prem[..., :3] *= prem[..., 3:4]
    warped = cv2.warpAffine(prem, M, (W, H), flags=interp, borderValue=0)
    a = warped[..., 3:4] * opacity
    canvas *= (1 - a)
    canvas += warped[..., :3] * opacity


def render_scene(sc, f):
    """One frame (float BGR 0..1) of a scene at local frame f (may be fractional for motion blur)."""
    if sc.get("on") and sc["on"] > 1:
        f = math.floor(f / sc["on"]) * sc["on"]
    canvas = np.empty((H, W, 3), np.float32); canvas[:] = np.array(sc["bg"], np.float32) / 255
    cam = sc.get("camera", {})
    z = val(cam.get("zoom", []), 1.0, f); px = val(cam.get("x", []), 0.0, f); py = val(cam.get("y", []), 0.0, f)
    for L in sc["layers"]:
        an = L.get("anim", {})
        x = val(an.get("x", []), L["x"], f); y = val(an.get("y", []), L["y"], f)
        s = val(an.get("scale", []), L.get("scale", 1.0), f); ro = val(an.get("rot", []), L.get("rot", 0.0), f)
        o = val(an.get("opacity", []), L.get("opacity", 1.0), f)
        clip = None
        if "reveal" in an:
            clip = (0.0, val(an["reveal"], 1.0, f))
        if "text_fn" in L:
            sp = L["text_fn"](val(an.get("count", []), 0.0, f))
        else:
            sp = L["sprite"]
        x = W / 2 + (x - W / 2) * z + px; y = H / 2 + (y - H / 2) * z + py
        draw(canvas, sp, x, y, s * z, ro, o, clip)
    return canvas


def A(prop_from, prop_to, start, frames, name):
    return {"from": prop_from, "to": prop_to, "start": start, "frames": frames, "bezier": list(NAMED[name]), "name": name}


def build():
    """The scenes, the transitions between them, and the truth that follows from them."""
    S = []
    # A: textured card slides in from off-screen right
    S.append({"name": "A slide in from off-screen", "frames": 70, "bg": LIGHT, "layers": [
        {"id": "A.card", "sprite": card(760, 240, seed=1), "x": 960, "y": 540, "anim": {"x": [A(2500, 960, 10, 15, "easeOutExpo")]}}],
        "out": {"type": "hard cut"}})
    # B: flat block rises and fades (different easing per property)
    S.append({"name": "B rise + fade", "frames": 65, "bg": LIGHT, "layers": [
        {"id": "B.block", "sprite": flat(520, 300), "x": 960, "y": 540,
         "anim": {"y": [A(640, 540, 8, 14, "easeOutCubic")], "opacity": [A(0, 1, 8, 8, "linear")]}}],
        "out": {"type": "dissolve", "frames": 12}})
    # C: five cards, staggered rise + fade on a dark background
    cl = []
    for i in range(5):
        cl.append({"id": f"C.card{i}", "sprite": card(300, 150, name=["Liam", "Nora", "Ethan", "Chloe", "Marta"][i], sub="0:4%d" % i, seed=20 + i, fill=(52, 60, 86), dark_text=False),
                   "x": 250 + i * 355, "y": 540,
                   "anim": {"y": [A(600, 540, 10 + 2 * i, 14, "easeOutQuart")], "opacity": [A(0, 1, 10 + 2 * i, 14, "easeOutQuart")]}})
    S.append({"name": "C stagger", "frames": 75, "bg": DARK, "layers": cl, "out": {"type": "flash cut", "frames": 2}})
    # D: avatar pops with overshoot, then a card moves across
    S.append({"name": "D pop + move", "frames": 100, "bg": LIGHT, "layers": [
        {"id": "D.disc", "sprite": disc(150), "x": 520, "y": 420, "anim": {"scale": [A(0, 1, 8, 12, "easeOutBack")]}},
        {"id": "D.card", "sprite": card(560, 200, name="Ethan Brooks", sub="02:08", seed=5), "x": 1400, "y": 760, "anim": {"x": [A(1400, 900, 45, 20, "AE 80/80")]}}],
        "out": {"type": "whip pan", "frames": 8}})
    # E: camera push-in over a wall of cards, then a slow drift
    S.append({"name": "E camera", "frames": 130, "bg": LIGHT, "layers": [{"id": "E.wall", "sprite": wall(), "x": 960, "y": 540}],
              "camera": {"zoom": [A(1.0, 1.15, 12, 30, "AE easy ease (33/33)"), A(1.15, 1.20, 60, 60, "linear")]},
              "out": {"type": "zoom-through", "frames": 10}})
    # F: headline revealed by a mask, and a counter
    S.append({"name": "F reveal + counter", "frames": 90, "bg": LIGHT, "layers": [
        {"id": "F.headline", "sprite": label("Close cases faster", 110), "x": 960, "y": 380, "anim": {"reveal": [A(0, 1, 8, 16, "easeInOutCubic")]}},
        {"id": "F.counter", "text_fn": lambda v: label("%d%%" % round(v), 150, (40, 110, 240)), "x": 960, "y": 680, "anim": {"count": [A(0, 100, 30, 36, "easeOutCubic")]}}],
        "out": {"type": "hard cut"}})
    # G: animation on 2s
    S.append({"name": "G on 2s", "frames": 60, "bg": DARK, "on": 2, "layers": [
        {"id": "G.block", "sprite": flat(240, 240, (90, 200, 250), 50), "x": 400, "y": 540, "anim": {"x": [A(400, 1500, 10, 30, "linear")]}}],
        "out": {"type": "hard cut"}})
    # H: card rotates and scales in place, then a still end card
    S.append({"name": "H rotate + scale", "frames": 85, "bg": LIGHT, "layers": [
        {"id": "H.card", "sprite": card(700, 260, name="Medical report", sub="Cedar ridge", seed=9), "x": 960, "y": 540,
         "anim": {"rot": [A(-15, 0, 10, 18, "AE easy ease (33/33)")], "scale": [A(0.8, 1.0, 10, 18, "AE easy ease (33/33)")]}}],
        "out": None})
    return S


def frame_plan(S):
    """Global frame list: (kind, data) per output frame, and the truth for cuts / transitions / moves."""
    plan, truth = [], {"fps": FPS, "size": [W, H], "scenes": [], "cuts": [], "transitions": [], "moves": [], "camera": [], "stagger": [], "still": []}
    for si, sc in enumerate(S):
        start = len(plan)
        truth["scenes"].append({"name": sc["name"], "start": start, "frames": sc["frames"], "theme": "dark" if sum(sc["bg"]) < 300 else "light"})
        for f in range(sc["frames"]):
            plan.append(("scene", si, f))
        for L in sc["layers"]:
            for prop, anims in L.get("anim", {}).items():
                for a in anims:
                    truth["moves"].append({"id": L["id"], "scene": sc["name"], "property": {"x": "position", "y": "position", "rot": "rotation", "count": "counter"}.get(prop, prop),
                                           "axis": prop if prop in ("x", "y") else None, "from": a["from"], "to": a["to"], "start": start + a["start"], "frames": a["frames"],
                                           "bezier": a["bezier"], "name": a["name"], "on": sc.get("on", 1)})
        for prop, anims in sc.get("camera", {}).items():
            for a in anims:
                truth["camera"].append({"scene": sc["name"], "property": prop, "from": a["from"], "to": a["to"], "start": start + a["start"], "frames": a["frames"], "bezier": a["bezier"], "name": a["name"]})
        o = sc.get("out")
        if not o:
            continue
        a_last = len(plan) - 1
        n = o.get("frames", 0)
        if o["type"] == "hard cut":
            truth["cuts"].append(len(plan))
        elif o["type"] == "dissolve":
            for j in range(n):
                plan.append(("dissolve", si, (j + 1) / (n + 1)))
        elif o["type"] == "flash cut":
            for j in range(n):
                plan.append(("white",))
            truth["cuts"].append(len(plan))
        elif o["type"] == "whip pan":
            for j in range(n):
                plan.append(("whip", si, (j + 1) / (n + 1)))
        elif o["type"] == "zoom-through":
            for j in range(n):
                plan.append(("zoom", si, (j + 1) / (n + 1)))
            truth["cuts"].append(a_last + 1 + n // 2)
        truth["transitions"].append({"type": o["type"], "a": a_last, "b": len(plan), "frames": len(plan) - a_last, "after_scene": sc["name"]})
    truth["stagger"].append({"scene": "C stagger", "count": 5, "gap_frames": 2, "gap_ms": 80, "order": "left to right"})
    return plan, truth


def render(out_dir, blur=False, crf=24, tag="clip"):
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    S = build()
    plan, truth = frame_plan(S)
    sub = [0.0] if not blur else [(-0.25 + 0.5 * (j + 0.5) / 5) for j in range(5)]     # 180-degree shutter centred on the frame
    mp4 = out_dir / f"{tag}.mp4"
    wav = out_dir / "audio.wav"
    truth["audio"] = make_audio(truth, wav, len(plan))
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-i", str(wav), "-c:v", "libx264", "-preset", "medium", "-crf", str(crf), "-pix_fmt", "yuv420p", "-bf", "2", "-g", "50",
                            "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", str(mp4)], stdin=subprocess.PIPE)
    last_static = {}

    def scene_frame(si, f):
        acc = None
        for s_ in sub:
            fr = render_scene(S[si], max(0.0, f + s_))
            acc = fr if acc is None else acc + fr
        return acc / len(sub)

    for gi, p in enumerate(plan):
        if p[0] == "scene":
            fr = scene_frame(p[1], p[2])
        elif p[0] == "white":
            fr = np.ones((H, W, 3), np.float32)
        else:
            si, a = p[1], p[2]
            Af = last_static.setdefault(("a", si), scene_frame(si, S[si]["frames"] - 1))
            Bf = last_static.setdefault(("b", si), scene_frame(si + 1, 0))
            if p[0] == "dissolve":
                fr = Af * (1 - a) + Bf * a
            elif p[0] == "whip":
                e = float(bezier(NAMED["easeInOutCubic"], np.array([a]))[0])
                sh = int(round(e * W))
                fr = np.empty_like(Af)
                fr[:, :W - sh] = Af[:, sh:]; fr[:, W - sh:] = Bf[:, :sh]
                k = int(1 + 220 * math.sin(math.pi * a))
                fr = cv2.blur(fr, (k, 1))
            else:                                    # zoom-through: A blows up, cut, B settles from small
                n = S[si]["out"]["frames"]; j = int(round(a * (n + 1))) - 1
                if j < n // 2:
                    z = 1 + 2.5 * ((j + 1) / (n // 2)) ** 2
                    src = Af
                else:
                    q = (j - n // 2 + 1) / (n - n // 2 + 1)
                    z = 0.45 + 0.55 * float(bezier(NAMED["easeOutCubic"], np.array([q]))[0])
                    src = Bf
                M = cv2.getRotationMatrix2D((W / 2, H / 2), 0, z)
                fr = cv2.warpAffine(src, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
                fr = cv2.GaussianBlur(fr, (0, 0), 1 + 8 * abs(z - 1) if z > 1 else 1 + 10 * (1 - z))
        enc.stdin.write((np.clip(fr, 0, 1) * 255 + 0.5).astype(np.uint8).tobytes())
    enc.stdin.close(); enc.wait()
    truth["frames"] = len(plan); truth["blur"] = blur; truth["crf"] = crf
    (out_dir / f"{tag}.truth.json").write_text(json.dumps(truth, indent=1), encoding="utf-8")
    return mp4, truth


# ---------------------------------------------------------------- audio
def _env(n, a=0.005, d=0.2):
    t = np.arange(n) / SR
    return np.minimum(1, t / a) * np.exp(-t / d)


def kick(n=int(0.25 * SR)):
    t = np.arange(n) / SR
    return np.sin(2 * np.pi * (48 * t + 60 * (1 - np.exp(-t * 28)) / 28)) * np.exp(-t / 0.09)


def hat(n=int(0.05 * SR)):
    return np.random.default_rng(1).normal(0, 1, n) * np.exp(-np.arange(n) / SR / 0.012) * 0.35


def pad_chord(n, freqs):
    t = np.arange(n) / SR
    x = sum(np.sin(2 * np.pi * f * t) + 0.4 * np.sin(2 * np.pi * 2 * f * t) for f in freqs) / len(freqs)
    return x * np.minimum(1, t / 0.08) * np.minimum(1, (n / SR - t) / 0.1)


def load_sfx(name):
    p = Path.home() / ".claude" / "skills" / "sound-effects" / "sfx" / "kit" / f"{name}.ogg"
    if not p.exists():
        return None
    r_ = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
    x = np.frombuffer(r_.stdout, np.float32).copy()
    return x / (np.max(np.abs(x)) or 1.0)


def speak(text, wav):
    """Windows speech synthesis (local, free) for a voice line with a known script."""
    ps = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; $s.Rate = 0; "
          f"$s.SetOutputToWaveFile('{wav}'); $s.Speak('{text}'); $s.Dispose()")
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True)
    if not Path(wav).exists():
        return None
    r_ = subprocess.run(["ffmpeg", "-v", "error", "-i", str(wav), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
    x = np.frombuffer(r_.stdout, np.float32).copy()
    return x / (np.max(np.abs(x)) or 1.0)


def make_audio(truth, wav, n_frames, bpm=110.0):
    n = int(n_frames / FPS * SR) + SR // 2
    beat = 60.0 / bpm
    music = np.zeros(n)
    kk, hh = kick(), hat()
    beats = []
    t = 0.0; i = 0
    chords = [(110, 138.6, 164.8), (98, 123.5, 146.8), (87.3, 110, 130.8), (98, 123.5, 146.8)]
    while t < n / SR - 0.3:
        s = int(t * SR)
        music[s:s + len(kk)] += kk[: n - s] * 0.9
        beats.append(round(t, 4))
        for off in (0.5,):
            s2 = int((t + off * beat) * SR)
            if s2 + len(hh) < n:
                music[s2:s2 + len(hh)] += hh
        if i % 4 == 0:
            L = int(4 * beat * SR)
            pc = pad_chord(min(L, n - s), chords[(i // 4) % 4]) * 0.25
            music[s:s + len(pc)] += pc
        t += beat; i += 1
    music *= 0.35
    # voice line with a known script, music ducked under it
    text = "Close cases faster with one clear report."
    vo_start = truth["scenes"][5]["start"] / FPS + 0.2
    vo = speak(text, str(Path(wav).with_name("vo_raw.wav")))
    duck_db, att, rel = -9.0, 0.12, 0.30
    gain = np.ones(n)
    vo_track = np.zeros(n)
    vo_info = None
    if vo is not None:
        s = int(vo_start * SR); e = min(n, s + len(vo))
        vo_track[s:e] = vo[: e - s] * 0.5
        g = 10 ** (duck_db / 20)
        a0, a1 = s - int(att * SR), s
        r0, r1 = e, min(n, e + int(rel * SR))
        gain[max(0, a0):a1] = np.linspace(1, g, a1 - max(0, a0))
        gain[a1:r0] = g
        gain[r0:r1] = np.linspace(g, 1, r1 - r0)
        vo_info = {"text": text, "start_s": round(vo_start, 3), "end_s": round(e / SR, 3), "duck_db": duck_db, "attack_s": att, "release_s": rel}
    music *= gain
    # sound effects tied to visual events, each with a known lead or lag
    mv = {m["id"] + "." + m["property"]: m for m in truth["moves"]}
    cues = [("whoosh", mv["A.card.position"]["start"], -2), ("pop", mv["B.block.position"]["start"], 0), ("pop", mv["D.disc.scale"]["start"], 0),
            ("whoosh", mv["D.card.position"]["start"], -1), ("click", mv["F.counter.counter"]["start"], 0), ("tick", mv["H.card.rotation"]["start"], 1)]
    for c in truth["cuts"]:
        tr = next((t_ for t_ in truth["transitions"] if t_["a"] < c <= t_["b"]), None)
        if tr and tr["type"] == "flash cut":
            cues.append(("impact", c, 0))
    sfx_track = np.zeros(n); sfx = []
    for kind, frame, lead in cues:
        x = load_sfx(kind)
        if x is None:
            continue
        on = np.argmax(np.abs(x) > 0.1) / SR                      # the file's own lead-in before it gets loud
        t_on = (frame + lead) / FPS
        s = int((t_on - on) * SR)
        if s < 0 or s + len(x) > n:
            x = x[: max(0, n - s)]
        sfx_track[max(0, s):max(0, s) + len(x)] += x * 0.45
        sfx.append({"type": kind, "t": round(t_on, 4), "visual_frame": int(frame), "visual_t": round(frame / FPS, 4), "offset_ms": round(lead * 1000 / FPS, 1)})
    mix = music + vo_track + sfx_track
    mix = np.clip(mix, -0.98, 0.98)
    st = np.stack([mix, mix], axis=1).astype(np.float32)
    import soundfile as sf
    sf.write(str(wav), st, SR)
    return {"bpm": bpm, "beats": beats, "sfx": sfx, "vo": vo_info, "sr": SR}


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        print(__doc__); sys.exit(0)
    mp4, truth = render(a[0], blur="--blur" in a, crf=int(a[a.index("--crf") + 1]) if "--crf" in a else 24, tag="clip_blur" if "--blur" in a else "clip")
    print(mp4, truth["frames"], "frames", len(truth["moves"]), "moves", len(truth["cuts"]), "cuts")

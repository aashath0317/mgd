"""motion_spec.json -> compiled spec.

The motion spec is what a person (or Claude) writes: shots, layers, entrances, tweens, photo slots.
The compiled spec is what the machines read: flat layers, whole-frame keys, one cubic-bezier per key segment.
The HTML prototype and the After Effects builder both read the compiled spec, so they play the same motion.
See references/build.md for the format.
"""
import copy, json, math, os, re
from pathlib import Path
import numpy as np
from mva_common import CFG, ROOT, KNOW, WORK, know_file, jload, jdump, slugify, r
import easing as EZ

PROJECTS = ROOT / CFG.get("projects", "Projects")
LINEAR = [0.3333, 0.3333, 0.6667, 0.6667]         # a bezier whose handles lie on the straight line: exactly linear in After Effects too
FORMATS = {"16:9": (1920, 1080), "9:16": (1080, 1920), "1:1": (1080, 1080), "4:5": (1080, 1350)}
EASES = {k: [float(x) for x in v] for k, v in EZ.NAMED.items()}
EASES.update({"linear": LINEAR, "expo-out": [0.16, 1, 0.3, 1], "expo-in": [0.7, 0, 0.84, 0], "expo-in-out": [0.87, 0, 0.13, 1],
              "back-out": [0.34, 1.56, 0.64, 1], "back-in": [0.36, 0, 0.66, -0.56], "smooth": [0.76, 0, 0.24, 1],
              "soft-out": [0.2, 0.7, 0.2, 1], "sine": [0.37, 0, 0.63, 1], "easy": [0.333, 0, 0.667, 1], "ease-ease": [0.66, 0, 0.34, 1]})
EASE_EASE = EASES["ease-ease"]


def zero_ease(e):
    """The user's rule for every key: the speed graph starts at zero, rises to a high peak and ends at zero.
    A linear stretch becomes ease-ease; any other curve keeps where its peak sits (early, middle, late) but leaves and
    arrives at zero speed, with the two influences adding up to at least 100 % so that the peak is high, not a low hump."""
    if e == "hold" or e is None:
        return e
    x1, y1, x2, y2 = e
    if abs(y1 - x1) < 0.02 and abs(y2 - x2) < 0.02:
        return list(EASE_EASE)
    out = max(x1, 0.15); inn = max(1 - x2, 0.15); tot = out + inn
    if tot < 1.0:
        out = min(1.0, out / tot); inn = min(1.0, inn / tot)
    return [round(out, 4), 0.0, round(1 - inn, 4), 1.0]
VEC = {"scale": ("sx", "sy"), "size": ("w", "h")}   # compiled vector props and the names used when writing a spec
COLOURS = ("fill", "stroke")


class SpecError(Exception):
    pass


# ---------------------------------------------------------------- small helpers
def hex_rgb(h):
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return [round(int(h[i:i + 2], 16) / 255, 4) for i in (0, 2, 4)]


def rgb_hex(c):
    return "#" + "".join(f"{int(round(max(0, min(1, x)) * 255)):02X}" for x in c[:3])


def kb_eases():
    return jload(know_file("eases.json"), {}) or {}


def defaults(fps):
    """Start values for a new video: the medians of the analysed library (Knowledge/eases.json), in whole frames."""
    d = (kb_eases().get("defaults") or {})
    f = lambda ms, alt: max(1, int(round((d.get(ms) or alt) * fps / 1000)))
    return {"enter": f("entrance_ms", 560), "exit": f("exit_ms", 480), "stagger": f("stagger_ms", 170), "transition": 12,
            "ms_per_word": d.get("ms_per_word") or 720}


class Eases:
    def __init__(self, spec):
        self.alias = spec.get("eases") or {}
        self.kb = (kb_eases().get("eases") or {})
        self.used = {}

    def get(self, e, depth=0):
        """A name, 'kb:<move>/<class>[/<length>]', or four numbers -> [x1, y1, x2, y2] (or the string 'hold')."""
        if e is None:
            return LINEAR
        if isinstance(e, (list, tuple)):
            if len(e) != 4:
                raise SpecError(f"an ease needs 4 numbers, got {e}")
            b = [float(x) for x in e]
            if not (0 <= b[0] <= 1 and 0 <= b[2] <= 1):
                raise SpecError(f"ease {e}: x1 and x2 must be between 0 and 1")
            return b
        if e == "hold":
            return "hold"
        if e in self.alias and depth < 5:
            return self.get(self.alias[e], depth + 1)
        if isinstance(e, str) and e.startswith("kb:"):
            k = e[3:]
            hit = self.kb.get(k)
            if not hit:                                            # kb:entrance/expo-out/400-700 ms
                head, _, tail = k.rpartition("/")
                hit = ((self.kb.get(head) or {}).get("lengths") or {}).get(tail)
            if not hit:
                raise SpecError(f"ease {e!r} is not in Knowledge/eases.json (run `mva.py kb`, then look in that file for names)")
            self.used[e] = hit
            return [float(x) for x in hit["bezier"]]
        if e in EASES:
            return list(EASES[e])
        raise SpecError(f"unknown ease {e!r}")


def bez_y(e, t):
    """Progress of a cubic-bezier ease at time fraction t (0..1). Same maths as the browser and After Effects."""
    if t <= 0:
        return 0.0
    if t >= 1:
        return 1.0
    x1, y1, x2, y2 = e
    lo, hi = 0.0, 1.0
    for _ in range(40):
        u = (lo + hi) / 2
        x = 3 * (1 - u) ** 2 * u * x1 + 3 * (1 - u) * u * u * x2 + u ** 3
        if x < t:
            lo = u
        else:
            hi = u
    u = (lo + hi) / 2
    return 3 * (1 - u) ** 2 * u * y1 + 3 * (1 - u) * u * u * y2 + u ** 3


def value_at(prop, f):
    """Value of a compiled property at (fractional) frame f."""
    if "keys" not in prop:
        return prop["v"]
    K = prop["keys"]
    if f <= K[0]["f"]:
        return K[0]["v"]
    if f >= K[-1]["f"]:
        return K[-1]["v"]
    for a, b in zip(K, K[1:]):
        if a["f"] <= f < b["f"]:
            if a["e"] == "hold":
                return a["v"]
            s = bez_y(a["e"], (f - a["f"]) / (b["f"] - a["f"]))
            if isinstance(a["v"], list):
                return [x + (y - x) * s for x, y in zip(a["v"], b["v"])]
            return a["v"] + (b["v"] - a["v"]) * s
    return K[-1]["v"]


# ---------------------------------------------------------------- fonts
_FONTS = None


def font_index():
    """family + style -> PostScript name and file, for the fonts installed on this machine (static fonts only:
    a variable font and its static twin share PostScript names and After Effects then draws garbage)."""
    global _FONTS
    if _FONTS is not None:
        return _FONTS
    cache = WORK / "fonts_index.json"
    dirs = [Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts", Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft/Windows/Fonts"]
    files = sorted(str(p) for d in dirs if d.exists() for p in d.iterdir() if p.suffix.lower() in (".ttf", ".otf"))
    c = jload(cache, {})
    if c.get("n") == len(files):
        _FONTS = c["fonts"]
        return _FONTS
    from fontTools.ttLib import TTFont
    out = {}
    for p in files:
        try:
            t = TTFont(p, lazy=True, fontNumber=0)
            if "fvar" in t:
                continue
            n = t["name"]
            fam = n.getDebugName(16) or n.getDebugName(1); sty = n.getDebugName(17) or n.getDebugName(2); ps = n.getDebugName(6)
            if fam and sty and ps:
                out.setdefault(f"{fam}|{sty}".lower(), {"family": fam, "style": sty, "ps": ps, "file": p.replace("\\", "/")})
        except Exception:
            continue
    jdump(cache, {"n": len(files), "fonts": out})
    _FONTS = out
    return out


def find_font(family, style):
    f = font_index().get(f"{family}|{style}".lower())
    if not f:
        fams = sorted({v["family"] for v in font_index().values() if family.lower().split()[0] in v["family"].lower()})
        raise SpecError(f"font {family} {style} is not installed (static .ttf/.otf). Close matches: {', '.join(fams[:8]) or 'none'}")
    return f


_PIL = {}


def text_width(font_file, size, text, tracking=0):
    from PIL import ImageFont
    k = (font_file, 200)
    if k not in _PIL:
        _PIL[k] = ImageFont.truetype(font_file, 200)
    return _PIL[k].getlength(text) * size / 200 + tracking / 1000 * size * max(0, len(text) - 1)


# ---------------------------------------------------------------- compile
class Compiler:
    def __init__(self, spec, fmt=None, proj=None):
        self.spec = spec; self.proj = Path(proj) if proj else None
        m = spec.get("meta") or {}
        self.fps = int(m.get("fps", 25))
        self.W, self.H = m.get("size", [1920, 1080])
        self.base_fmt = m.get("format") or next((k for k, v in FORMATS.items() if list(v) == [self.W, self.H]), "16:9")
        self.fmt = fmt or self.base_fmt
        self.FW, self.FH = (self.W, self.H) if self.fmt == self.base_fmt else FORMATS[self.fmt]
        self.pal = {k: hex_rgb(v) for k, v in (spec.get("palette") or {}).items()}
        self.E = Eases(spec)
        self.D = defaults(self.fps)
        self.D.update(m.get("defaults") or {})
        self.fonts = {k: find_font(v["family"], v["style"]) for k, v in (spec.get("fonts") or {}).items()}
        self.warn = []
        self.zero = m.get("ease_rule", "zero") != "free"      # every key leaves and arrives at zero speed (the default); "free" keeps eases as written
        self.slot_use = {}

    # ---- values
    def col(self, v):
        """-> {"v": [r, g, b], "pal": name or None}"""
        if v is None or v is False:
            return None
        if isinstance(v, str) and v in self.pal:
            return {"v": self.pal[v], "pal": v}
        if isinstance(v, str) and v.startswith("#"):
            return {"v": hex_rgb(v)}
        if isinstance(v, (list, tuple)) and len(v) == 3:
            return {"v": [float(x) for x in v]}
        raise SpecError(f"colour {v!r} is not a palette name or #hex")

    def colv(self, v):
        c = self.col(v)
        return c["v"] if c else None

    def temp_accent(self, S):
        """The colour temporary graphics are drawn in: the slot's own ("temp_color"), the palette's accent, or its most
        saturated colour."""
        if S.get("temp_color"):
            return self.colv(S["temp_color"])
        for k in ("accent", "brand", "primary"):
            if k in self.pal:
                return self.pal[k]
        best = max(self.pal.values(), key=_sat, default=None)
        return best if best and _sat(best) > 0.08 else None

    # ---- keys from tweens
    def keys(self, v0, tweens, what):
        """One scalar (or colour) property: its rest value and its tweens -> [{"f", "v", "e"}] or None."""
        tw = []
        for t in tweens:
            if "keys" in t:                                         # [[frame, value, ease into this key], ...]
                ks = t["keys"]
                for a, b in zip(ks, ks[1:]):
                    tw.append({"at": a[0], "dur": b[0] - a[0], "from": a[1], "to": b[1], "ease": b[2] if len(b) > 2 else t.get("ease"), "free": t.get("free")})
            else:
                tw.append(t)
        tw.sort(key=lambda t: t["at"])
        K = []; st = {"cur": v0, "end": None}

        def put(a, d, frm, to, e):
            if d < 1:
                raise SpecError(f"{what}: a tween needs a length of at least 1 frame")
            if frm is None:
                raise SpecError(f"{what}: a tween needs a start value")
            if st["end"] is not None and a < st["end"]:
                raise SpecError(f"{what}: two tweens overlap at frame {a}")
            if not K:
                K.append({"f": a, "v": frm, "e": e})
            elif a == st["end"]:
                if frm != st["cur"]:
                    raise SpecError(f"{what}: tween at frame {a} starts at {frm} but the property is at {st['cur']}")
                K[-1]["e"] = e
            else:
                K[-1]["e"] = LINEAR if frm == st["cur"] else "hold"
                K.append({"f": a, "v": frm, "e": e})
            K.append({"f": a + d, "v": to, "e": LINEAR})
            st["cur"] = to; st["end"] = a + d

        for t in tw:
            a = int(round(t["at"])); d = int(round(t["dur"])); frm = t.get("from", st["cur"])
            if isinstance(t.get("ease"), dict) and "spring" in t["ease"]:
                if isinstance(frm, list):
                    raise SpecError(f"{what}: a spring works on numbers, not colours")
                for s0, f0, t0, e0, n0 in self.spring(frm, t["to"], a, d, t["ease"]["spring"]):
                    put(s0, n0, f0, t0, e0)
            else:
                e = self.E.get(t.get("ease"))
                put(a, d, frm, t["to"], zero_ease(e) if self.zero and not t.get("free") else e)
        return K or None

    def spring(self, a, b, at, dur, sp):
        """An overshoot-and-settle as plain keys: to the first peak, then smaller swings. [(start, from, to, ease, frames)]"""
        ov = float(sp.get("overshoot", 10)) / 100; decay = float(sp.get("decay", 0.35))
        n = max(0, min(int(sp.get("bounces", 2)), (dur - 2) // 2))
        first = dur if not n else max(2, int(round(dur * 0.45)))
        each = (dur - first) // n if n else 0
        segs = []; d = b - a; amp = ov; cur = a; t = at; sign = 1
        target = b + d * amp if n else b
        segs.append((t, cur, target, [0.2, 0.8, 0.4, 1], first)); cur = target; t += first
        for i in range(n):
            amp *= decay; sign = -sign
            last = i == n - 1
            target = b if last else b + d * amp * sign
            ln = (at + dur - t) if last else each
            segs.append((t, cur, target, EASES["sine"], ln)); cur = target; t += ln
        return segs

    def prop(self, L, name, tweens, what):
        """Compiled property for one scalar or colour: {"v"} or {"keys"}."""
        v0 = L.get(name)
        K = self.keys(v0, tweens, what)
        if K:
            return {"keys": K}
        return {"v": v0}

    def vec(self, L, comps, tw, what):
        """Two scalars that After Effects stores as one property (scale, rect size): keys must share frames."""
        a = self.prop(L, comps[0], tw.get(comps[0], []), what + "." + comps[0])
        b = self.prop(L, comps[1], tw.get(comps[1], []), what + "." + comps[1])
        if "keys" not in a and "keys" not in b:
            return {"v": [a["v"], b["v"]]}
        if "keys" in a and "keys" in b:
            if [(k["f"], k["e"]) for k in a["keys"]] != [(k["f"], k["e"]) for k in b["keys"]]:
                raise SpecError(f"{what}: {comps[0]} and {comps[1]} must change on the same frames with the same ease")
            return {"keys": [{"f": x["f"], "v": [x["v"], y["v"]], "e": x["e"]} for x, y in zip(a["keys"], b["keys"])]}
        k, s, first = (a, b, True) if "keys" in a else (b, a, False)
        return {"keys": [{"f": x["f"], "v": [x["v"], s["v"]] if first else [s["v"], x["v"]], "e": x["e"]} for x in k["keys"]]}

    # ---- presets
    def enter(self, L, en, tw):
        st = en.get("style", "rise"); at = int(en.get("at", 0)); dur = int(en.get("dur", self.D["enter"]))
        op = L.get("opacity", 100)
        fade = lambda n=None: tw.setdefault("opacity", []).append({"at": at, "dur": max(2, n or dur // 2), "from": 0, "to": op, "ease": en.get("fade_ease", "ease-out")})
        e = en.get("ease")
        if st == "fade":
            tw.setdefault("opacity", []).append({"at": at, "dur": dur, "from": 0, "to": op, "ease": e or "ease-out"})
        elif st in ("rise", "drop"):
            dist = en.get("dist", 60) * (1 if st == "rise" else -1)
            tw.setdefault("y", []).append({"at": at, "dur": dur, "from": L["y"] + dist, "to": L["y"], "ease": e or "kb:entrance/expo-out"})
            if en.get("fade", True):
                fade()
        elif st in ("slide-left", "slide-right"):
            dist = en.get("dist", 160) * (1 if st == "slide-left" else -1)
            tw.setdefault("x", []).append({"at": at, "dur": dur, "from": L["x"] + dist, "to": L["x"], "ease": e or "kb:entrance/expo-out"})
            if en.get("fade", True):
                fade()
        elif st in ("pop", "scale-in"):
            f0 = en.get("from", 0 if st == "pop" else 80)
            for c in ("sx", "sy"):
                tw.setdefault(c, []).append({"at": at, "dur": dur, "from": L[c] * f0 / 100, "to": L[c], "ease": e or ("back-out" if st == "pop" else "kb:entrance/expo-out")})
            fade(3 if st == "pop" else None)
        elif st == "draw":
            tw.setdefault("trimEnd", []).append({"at": at, "dur": dur, "from": 0, "to": L.get("trimEnd", 100), "ease": e or "kb:entrance/strong ease-out"})
        elif st == "wipe":
            tw.setdefault("sx", []).append({"at": at, "dur": dur, "from": 0, "to": L["sx"], "ease": e or "kb:entrance/expo-out"})
        elif st == "type":
            n = len(L["text"])
            tw.setdefault("chars", []).append({"at": at, "dur": int(en.get("dur", max(2, n * 2))), "from": 0, "to": n, "ease": "linear", "free": True})   # typing keeps an even pace
        elif st == "count":
            tw.setdefault("value", []).append({"at": at, "dur": dur, "from": en.get("from", 0), "to": L["value"], "ease": e or "kb:entrance/expo-out"})
        elif st != "reveal-up":
            raise SpecError(f"{L['id']}: unknown entrance style {st!r}")

    def flow_notes(self):
        """Warnings from the rules of references/flow.md: one pointer, leave by scale, cut only when needed."""
        shots = list(self.spec.get("shots") or []); every = []

        def walk(Ls, sid):
            for L in Ls or []:
                every.append((sid, L)); walk(L.get("layers"), sid)
        for s in shots:
            walk(s.get("layers"), s.get("id", "?"))
        walk([dict(c) for c in (self.spec.get("carry") or []) if isinstance(c, dict)], "carry")
        cur = [f"{sid}/{L.get('id')}" for sid, L in every if L.get("type") == "cursor"]
        if len(cur) > 1:
            self.warn.append(f"{len(cur)} pointers ({', '.join(cur[:5])}): use one pointer for the whole video. It comes in once by moving, stays on screen and travels to the next thing; it is not hidden and shown again")
        fades = [f"{sid}/{L.get('id')}" for sid, L in every if (L.get("exit") or {}).get("style") == "fade"]
        if fades:
            self.warn.append(f"{len(fades)} elements leave by fading ({', '.join(fades[:6])}): let them scale down (\"shrink\") while the next element scales up, or let the camera travel past them")
        # scenes: many, each its own place, joined by motion (references/flow.md)
        fps = self.fps; n = len(shots); secs = sum(int(s.get("dur", 0)) for s in shots) / fps
        cuts = sum(1 for s in shots[:-1] if ((s.get("out") or {}).get("type") or "cut") == "cut")
        if n > 1 and cuts * 3 > (n - 1):
            self.warn.append(f"{cuts} of {n - 1} scene changes are plain cuts: carry them with motion (blur, grow, whip, zoom, overlap, a match_cut or a carried element). At most a third may be hard cuts")
        if secs >= 15 and n / secs * 60 < 12:
            self.warn.append(f"{n} scene{'s' if n != 1 else ''} in {secs:.0f} s = {n / secs * 60:.0f} a minute: the references show a new place 14 to 19 times a minute. "
                             "Split the video into scenes of 2 to 5 s, each its own place with its own container, size and layout")
        # the camera inside a scene: it holds its place; at most one slow straight push, or one push in on the part in use
        slides, pumps, fast, keyed = [], [], [], 0
        for s in shots:
            an = (s.get("camera") or {}).get("anim") or []; dd = max(1, int(s.get("dur", 1)))
            K = {p: [k for t in an if t.get("p") == p for k in (t.get("keys") or []) if isinstance(k[1], (int, float))] for p in ("x", "y", "zoom")}
            keyed += 1 if any(len(v) > 1 for v in K.values()) else 0
            tx = (max(k[1] for k in K["x"]) - min(k[1] for k in K["x"])) / self.W * 100 if len(K["x"]) > 1 else 0
            ty = (max(k[1] for k in K["y"]) - min(k[1] for k in K["y"])) / self.H * 100 if len(K["y"]) > 1 else 0
            if max(tx, ty) > 3 and dd / fps < 10:
                slides.append(f"{s.get('id')} ({max(tx, ty):.0f} %)")
            z = [k[1] for k in sorted(K["zoom"], key=lambda k: k[0])]
            steps = [b - a for a, b in zip(z, z[1:]) if abs(b - a) > 0.5]
            if any(a * b < 0 for a, b in zip(steps, steps[1:])):
                pumps.append(str(s.get("id")))
            zk = sorted(K["zoom"], key=lambda k: k[0])
            for a, b in zip(zk, zk[1:]):
                secs_ = (b[0] - a[0]) / fps
                if secs_ >= 1.0 and abs(b[1] - a[1]) / max(1, a[1]) * 100 / secs_ > 3:
                    fast.append(f"{s.get('id')} ({abs(b[1] - a[1]) / max(1, a[1]) * 100 / secs_:.0f} % a second)"); break
        if slides:
            self.warn.append(f"the camera slides across the frame inside {len(slides)} scene{'s' if len(slides) != 1 else ''}: {', '.join(slides[:8])}. Everything on screen drifts with it, text included, and the layout "
                             "ends up against an edge. In the references the camera holds its place inside a scene (the main object moves under 1 % of the frame). Remove the x / y keys; move elements instead")
        if pumps:
            self.warn.append(f"the camera zooms in and then out again inside a scene: {', '.join(pumps[:10])}. One direction per scene (a slow push in, or a slow pull out), or none. The move that carries the scene change belongs to the change ('zoom', 'whip'), not to the camera keys")
        if fast:
            self.warn.append(f"the slow zoom is too fast to be a drift: {', '.join(fast[:8])}. A drift is at most 2 % of scale a second; a push in on the part in use is a real move of 0.4 to 0.6 s followed by a hold")
        if n >= 5 and keyed > 0.6 * n:
            self.warn.append(f"the camera is keyed in {keyed} of {n} scenes. In the references most scenes have no camera move of their own: the elements move, the camera holds. Keep camera keys for the few scenes that push in on the part in use")
        for s in shots:
            d = int(s.get("dur", 0)) / fps
            xs = [k[1] for t in ((s.get("camera") or {}).get("anim") or []) if t.get("p") == "x" for k in (t.get("keys") or []) if isinstance(k[1], (int, float))]
            wide = (max(xs) - min(xs)) / self.W if len(xs) > 1 else 0
            if d > 10 or wide > 2.5:
                self.warn.append(f"{s.get('id')}: " + (f"{d:.0f} s long" if d > 10 else "") + (" and " if d > 10 and wide > 2.5 else "") + (f"the camera travels {wide:.1f} frame widths" if wide > 2.5 else "")
                                 + ". That is a desk with everything laid out on it, not a scene. A scene shows one thing, large, for 2 to 5 s (7 at most); the camera moves inside it")

    def exit(self, L, ex, tw):
        st = ex.get("style", "shrink"); at = int(ex["at"]); dur = int(ex.get("dur", self.D["exit"])); e = ex.get("ease")   # leave by scale, not by opacity
        op = L.get("opacity", 100)
        fade = lambda: tw.setdefault("opacity", []).append({"at": at + dur // 2, "dur": max(2, dur - dur // 2), "to": 0, "ease": "ease-in"})
        if st == "fade":
            tw.setdefault("opacity", []).append({"at": at, "dur": dur, "to": 0, "ease": e or "ease-in"})
        elif st in ("rise", "drop"):
            dist = ex.get("dist", 60) * (-1 if st == "rise" else 1)
            tw.setdefault("y", []).append({"at": at, "dur": dur, "to": L["y"] + dist, "ease": e or "expo-in"}); fade()
        elif st in ("slide-left", "slide-right"):
            dist = ex.get("dist", 160) * (-1 if st == "slide-left" else 1)
            tw.setdefault("x", []).append({"at": at, "dur": dur, "to": L["x"] + dist, "ease": e or "expo-in"}); fade()
        elif st in ("pop", "shrink"):
            for c in ("sx", "sy"):
                tw.setdefault(c, []).append({"at": at, "dur": dur, "to": 0, "ease": e or ("back-in" if st == "pop" else "expo-in")})
        elif st == "wipe":
            tw.setdefault("sx", []).append({"at": at, "dur": dur, "to": 0, "ease": e or "expo-in"})
        else:
            raise SpecError(f"{L['id']}: unknown exit style {st!r}")
        _ = op

    # ---- layers
    def norm(self, L, shot):
        """Fill defaults, apply the per-format override, split `scale` into sx / sy."""
        L = copy.deepcopy(L)
        ov = (L.pop("fmt", None) or {}).get(self.fmt)
        if ov:
            L.update(ov)
        L.setdefault("x", 0); L.setdefault("y", 0); L.setdefault("rot", 0); L.setdefault("opacity", 100)
        s = L.pop("scale", 100)
        L.setdefault("sx", s); L.setdefault("sy", s)
        return L

    def tweens(self, L):
        tw = {}
        for t in L.get("anim") or []:
            p = t["p"]
            for q in (("sx", "sy") if p == "scale" else (p,)):
                tw.setdefault(q, []).append({k: v for k, v in t.items() if k != "p"})
        return tw

    def add(self, shot, L, parent, out):
        """Compile one written layer (and what it expands to) into flat layers appended to `out`."""
        L = self.norm(L, shot)
        if L.get("hide"):
            return
        typ = L.get("type")
        if not L.get("id"):
            shot["_n"] = shot.get("_n", 0) + 1
            L["id"] = f"{typ} {shot['_n']}"
        if typ == "group":
            return self.group(shot, L, parent, out)
        if typ == "text" and (isinstance(L.get("text"), list) or (L.get("enter") or {}).get("style") == "reveal-up"):
            return self.text_block(shot, L, parent, out)
        if typ == "photo":
            return self.photo(shot, L, parent, out)
        if typ == "cursor":
            return self.cursor(shot, L, parent, out)
        if typ == "counter":
            L["type"] = typ = "text"; L["counter"] = {k: L.get(k) for k in ("prefix", "suffix", "decimals", "thousands") if L.get(k) is not None}
            L.setdefault("text", ""); L.setdefault("value", 0)
        if typ not in ("rect", "ellipse", "path", "text", "null"):
            raise SpecError(f"{L['id']}: unknown layer type {typ!r}")
        what = f"{shot['id']} / {L['id']}"
        tw = self.tweens(L)
        if L.get("enter"):
            self.enter(L, L["enter"], tw)
        if L.get("enter") and L["enter"].get("style") not in ("count", "type"):      # counters and typing add their own cue below
            shot["_events"].append({"f": int(L["enter"].get("at", 0)), "style": L["enter"].get("style", "rise"), "layer": L["id"], "kind": "enter",
                                    "dur": int(L["enter"].get("dur", self.D["enter"])), "sfx": L.get("sfx"), "big": self.big(L)})
        if L.get("exit"):
            self.exit(L, L["exit"], tw)
        o = {"id": L["id"], "type": typ, "parent": parent, "in": int(L.get("in", 0)), "out": int(L["out"]) if L.get("out") is not None else None, "p": {}}
        ox, oy = L.get("origin", [0, 0])
        o["p"]["anchor"] = {"v": [ox, oy]}
        Lp = dict(L); Lp["x"] = L["x"] + ox; Lp["y"] = L["y"] + oy            # the layer's position is where its pivot sits
        for c in ("x", "y"):
            sh = ox if c == "x" else oy
            tws = [dict(t, **{k: t[k] + sh for k in ("from", "to") if k in t}, **({"keys": [[k[0], k[1] + sh] + list(k[2:]) for k in t["keys"]]} if "keys" in t else {})) for t in tw.get(c, [])]
            o["p"][c] = self.prop(Lp, c, tws, what + "." + c)
        o["p"]["scale"] = self.vec(L, ("sx", "sy"), tw, what + ".scale")
        o["p"]["rot"] = self.prop(L, "rot", tw.get("rot", []), what + ".rot")
        o["p"]["opacity"] = self.prop(L, "opacity", tw.get("opacity", []), what + ".opacity")
        if "blur" in L or "blur" in tw:
            L.setdefault("blur", 0); o["p"]["blur"] = self.prop(L, "blur", tw.get("blur", []), what + ".blur")
        if L.get("shadow"):
            s = L["shadow"]
            o["shadow"] = {"color": self.colv(s.get("color", "#000000")), "opacity": s.get("opacity", 20), "blur": s.get("blur", 30), "x": s.get("x", 0), "y": s.get("y", 10)}
        if typ in ("rect", "ellipse"):
            L.setdefault("w", 100); L.setdefault("h", L["w"])
            o["p"]["size"] = self.vec(L, ("w", "h"), tw, what + ".size")
            if typ == "rect":
                L.setdefault("radius", 0); o["p"]["radius"] = self.prop(L, "radius", tw.get("radius", []), what + ".radius")
        if typ in ("rect", "ellipse", "path", "text"):
            for c in COLOURS:
                if typ == "text" and c == "stroke":
                    continue
                base = self.col(L.get(c)) if L.get(c) is not None else None
                if base is None and c not in tw:
                    o["p"][c] = None
                    continue
                tws = [dict(t, **{k: self.colv(t[k]) for k in ("from", "to") if k in t}, **({"keys": [[k[0], self.colv(k[1])] + list(k[2:]) for k in t["keys"]]} if "keys" in t else {}))
                       for t in tw.get(c, [])]
                K = self.keys(base["v"] if base else None, tws, what + "." + c)
                o["p"][c] = {"keys": K} if K else dict(base)
            if typ != "text":
                L.setdefault("strokeWidth", 2 if L.get("stroke") else 0)
                o["p"]["strokeWidth"] = self.prop(L, "strokeWidth", tw.get("strokeWidth", []), what + ".strokeWidth")
        if typ == "path":
            o["path"] = self.path(L, what)
            if any(k in L or k in tw for k in ("trimStart", "trimEnd")):
                L.setdefault("trimStart", 0); L.setdefault("trimEnd", 100)
                o["p"]["trimStart"] = self.prop(L, "trimStart", tw.get("trimStart", []), what + ".trimStart")
                o["p"]["trimEnd"] = self.prop(L, "trimEnd", tw.get("trimEnd", []), what + ".trimEnd")
            o["cap"] = L.get("cap", "round")
        if typ == "text":
            f = self.fonts.get(L.get("font") or next(iter(self.fonts), None))
            if not f:
                raise SpecError(f"{what}: font {L.get('font')!r} is not in the spec's fonts")
            o["text"] = {"text": L["text"], "ps": f["ps"], "fontKey": L.get("font") or next(iter(self.fonts)), "size": L.get("size", 48),
                         "align": L.get("align", "left"), "tracking": L.get("tracking", 0)}
            o["w_est"] = round(text_width(f["file"], o["text"]["size"], L["text"] or "0000", o["text"]["tracking"]), 1)
            if L.get("counter") is not None:
                o["counter"] = dict({"prefix": "", "suffix": "", "decimals": 0, "thousands": ","}, **L["counter"])
                o["p"]["value"] = self.prop(L, "value", tw.get("value", []), what + ".value")
                shot["_events"].append({"f": o["p"]["value"]["keys"][0]["f"] if "keys" in o["p"]["value"] else 0, "style": "count", "layer": L["id"], "kind": "count",
                                        "dur": (o["p"]["value"]["keys"][-1]["f"] - o["p"]["value"]["keys"][0]["f"]) if "keys" in o["p"]["value"] else 0, "sfx": L.get("sfx")})
            if "chars" in tw:
                L.setdefault("chars", len(L["text"])); o["p"]["chars"] = self.prop(L, "chars", tw["chars"], what + ".chars")
                k = o["p"]["chars"]["keys"]
                shot["_events"].append({"f": k[0]["f"], "style": "type", "layer": L["id"], "kind": "type", "dur": k[-1]["f"] - k[0]["f"], "sfx": L.get("sfx"), "n": len(L["text"])})
        for k in ("matte", "matteOnly", "cover", "note", "match_cut"):
            if L.get(k) is not None:
                o[k] = L[k]
        extra = set(tw) - {"x", "y", "sx", "sy", "rot", "opacity", "blur", "w", "h", "radius", "fill", "stroke", "strokeWidth", "trimStart", "trimEnd", "value", "chars"}
        if extra:
            raise SpecError(f"{what}: cannot animate {sorted(extra)}")
        out.append(o)
        return o

    def big(self, L):
        if L.get("type") == "text":
            return L.get("size", 0) >= 0.06 * self.H
        return max(L.get("w", 0), L.get("h", 0)) >= 0.3 * self.W

    def path(self, L, what):
        if L.get("points"):
            v = [[float(a), float(b)] for a, b in L["points"]]
            z = [[0, 0] for _ in v]
            return {"v": v, "i": z, "o": z, "closed": bool(L.get("closed"))}
        if L.get("d"):                                                     # a small subset of SVG path data: M, L, C, Z (absolute)
            tok = re.findall(r"[MLCZ]|-?\d*\.?\d+(?:e-?\d+)?", L["d"])
            v, ti, to = [], [], []; i = 0; closed = False
            num = lambda n: [float(tok[i + 1 + k]) for k in range(n)]
            while i < len(tok):
                c = tok[i]
                if c in "ML":
                    x, y = num(2); v.append([x, y]); ti.append([0, 0]); to.append([0, 0]); i += 3
                elif c == "C":
                    a = num(6); to[-1] = [a[0] - v[-1][0], a[1] - v[-1][1]]; v.append([a[4], a[5]]); ti.append([a[2] - a[4], a[3] - a[5]]); to.append([0, 0]); i += 7
                elif c == "Z":
                    closed = True; i += 1
                else:
                    raise SpecError(f"{what}: path data supports only M, L, C, Z with absolute numbers")
            return {"v": v, "i": ti, "o": to, "closed": closed}
        raise SpecError(f"{what}: a path needs points or d")

    def group(self, shot, L, parent, out):
        kids = L.pop("children", [])
        st = L.get("stagger")
        if st:
            order = list(range(len(kids)))
            key = st.get("order", "index")
            if key == "left-to-right":
                order.sort(key=lambda i: kids[i].get("x", 0))
            elif key == "right-to-left":
                order.sort(key=lambda i: -kids[i].get("x", 0))
            elif key == "top-to-bottom":
                order.sort(key=lambda i: kids[i].get("y", 0))
            elif key == "centre-out":
                cx = sum(k.get("x", 0) for k in kids) / max(1, len(kids)); order.sort(key=lambda i: abs(kids[i].get("x", 0) - cx))
            gap = int(st.get("gap", self.D["stagger"]))
            for n, i in enumerate(order):
                if "enter" not in kids[i]:
                    kids[i] = dict(kids[i], enter=dict(st.get("enter") or {"style": "rise"}, at=int(st.get("at", 0)) + n * gap))
            shot["_stagger"].append({"group": L["id"], "gap": gap, "order": key, "n": len(kids)})
        g = dict(L, type="null")
        g.pop("stagger", None)
        o = self.add(shot, g, parent, out)
        for k in kids:
            self.add(shot, k, o["id"], out)
        return o

    def text_block(self, shot, L, parent, out):
        """Several lines, or a reveal from behind a mask: one text layer per line, each under its own static matte."""
        lines = L["text"] if isinstance(L["text"], list) else [L["text"]]
        size = L.get("size", 48); lead = L.get("leading", round(size * 1.18))
        en = L.get("enter"); reveal = en and en.get("style") == "reveal-up"
        gap = int((en or {}).get("lineGap", self.D["stagger"]))
        g = {k: L[k] for k in ("id", "x", "y", "sx", "sy", "rot", "opacity", "anim", "exit", "in", "out", "origin", "blur") if k in L}
        g["type"] = "null"
        if en and not reveal:
            g["enter"] = en
        grp = self.add(shot, g, parent, out)
        for i, t in enumerate(lines):
            lid = f"{L['id']} L{i + 1}" if len(lines) > 1 else f"{L['id']} text"
            y = i * lead
            ln = {"id": lid, "type": "text", "text": t, "x": 0, "y": y, "sfx": False if i else L.get("sfx"),
                  **{k: L[k] for k in ("font", "size", "align", "tracking", "fill") if k in L}}
            if reveal:
                at = int(en.get("at", 0)) + i * gap; dur = int(en.get("dur", self.D["enter"]))
                m = {"id": lid + " matte", "type": "rect", "x": 0, "y": y - 0.36 * size, "w": self.W * 3, "h": round(size * 1.3), "fill": "#FFFFFF", "matteOnly": True}
                self.add(shot, m, grp["id"], out)
                ln["matte"] = m["id"]
                ln["anim"] = [{"p": "y", "at": at, "dur": dur, "from": y + round(size * 1.2), "to": y, "ease": en.get("ease") or "kb:entrance/expo-out"}]
                shot["_events"].append({"f": at, "style": "reveal-up", "layer": lid, "kind": "enter", "dur": dur, "sfx": ln["sfx"], "big": size >= 0.06 * self.H})
            self.add(shot, ln, grp["id"], out)
        return grp

    def cursor(self, shot, L, parent, out):
        s = L.get("size", round(self.H * 0.1)) / 44            # a big pointer by default: about 9 % of the frame height, as in the user's reference
        pts = [[0, 0], [0, 34], [8.5, 26], [14.5, 40], [20, 37.5], [14, 24], [25, 24]]
        g = {k: v for k, v in L.items() if k not in ("click", "size")}
        g.update(type="path", points=[[a * s, b * s] for a, b in pts], closed=True, fill=L.get("fill", "#111111"), stroke=L.get("stroke", "#FFFFFF"), strokeWidth=L.get("strokeWidth", 2.5 * s), cap="round")
        g.setdefault("shadow", {"color": "#000000", "opacity": 25, "blur": 12, "y": 4})
        an = list(g.get("anim") or [])
        for f in L.get("click") or []:
            an.append({"p": "scale", "keys": [[f - 2, 100], [f, 86, "ease-in"], [f + 4, 100, "ease-out"]]})
            shot["_events"].append({"f": f, "style": "click", "layer": L["id"], "kind": "click", "dur": 2, "sfx": L.get("sfx")})
        g["anim"] = an
        return self.add(shot, g, parent, out)

    def photo(self, shot, L, parent, out):
        """A photo slot: a group that carries the motion, with glow, backing, the PHOTO_ placeholder (masked) and ring inside."""
        sid = L["slot"]
        S = (self.spec.get("slots") or {}).get(sid)
        if not S:
            raise SpecError(f"{shot['id']} / {L['id']}: slot {sid!r} is not defined under slots")
        name = slot_name(sid, S)
        w = L.get("w", S.get("w", 200)); h = L.get("h", w * S.get("h", S.get("w", 1)) / S.get("w", 1))
        shape = L.get("shape", S.get("shape", "circle" if S.get("kind") == "avatar" else "rounded" if S.get("kind") != "logo" else "none"))
        rad = L.get("radius", S.get("radius", 24)) if shape == "rounded" else 0
        u = self.slot_use.setdefault(sid, {"name": name, "kind": S.get("kind", "photo"), "max_w": 0, "max_h": 0, "uses": []})
        u["max_w"] = max(u["max_w"], w); u["max_h"] = max(u["max_h"], h)
        n = sum(1 for x in out if x.get("slot") == sid)
        suf = f" ({n + 1})" if n else ""
        g = {k: v for k, v in L.items() if k not in ("slot", "w", "h", "shape", "radius", "ring", "glow", "shadow", "type", "plate", "blur")}
        g["type"] = "null"
        grp = self.add(shot, g, parent, out)
        mk = lambda d: self.add(shot, d, grp["id"], out)
        base = {"x": 0, "y": 0}
        prim = "ellipse" if shape == "circle" else "rect"
        if L.get("glow"):
            G = L["glow"]; sp = G.get("spread", 1.0)
            mk(dict(base, id=f"{name}{suf} glow", type=prim, w=w * sp, h=h * sp, radius=rad * sp, fill=G.get("color", "#FFFFFF"), opacity=G.get("opacity", 60), blur=G.get("blur", 80), y=G.get("y", 0)))
        if L.get("shadow") or L.get("plate"):
            mk(dict(base, id=f"{name}{suf} plate", type=prim, w=w, h=h, radius=rad, fill=L.get("plate", "#FFFFFF"), shadow=L.get("shadow")))
        u["uses"].append({"shot": shot["id"], "layer": f"{name}{suf}", "group": grp["id"], "w": w, "h": h})
        o = {"id": f"{name}{suf}", "type": "slot", "slot": sid, "parent": grp["id"], "in": 0, "out": None, "w": w, "h": h, "mask": {"shape": shape, "radius": rad},
             "p": {"anchor": {"v": [0, 0]}, "x": {"v": 0}, "y": {"v": 0}, "scale": {"v": [100, 100]}, "rot": {"v": 0}, "opacity": {"v": 100}}}
        if L.get("blur"):
            o["p"]["blur"] = {"v": L["blur"]}
        out.append(o)
        if L.get("ring"):
            R = L["ring"]; rw = R.get("width", 6); gp = R.get("gap", 0)
            mk(dict(base, id=f"{name}{suf} ring", type=prim, w=w + rw + 2 * gp, h=h + rw + 2 * gp, radius=rad + rw / 2 + gp if rad else 0, stroke=R.get("color", "#FFFFFF"), strokeWidth=rw))
        return grp

    # ---- shots
    def rest_box(self, layers, f):
        """Rough box of what matters in a shot at rest, in base coordinates (for re-framing to another format)."""
        by = {l["id"]: l for l in layers}
        def origin(l):
            an = value_at(l["p"]["anchor"], f); x = value_at(l["p"]["x"], f) - an[0]; y = value_at(l["p"]["y"], f) - an[1]
            p = by.get(l["parent"])
            if p and not p.get("cam"):
                ox, oy = origin(p); x += ox; y += oy
            return x, y
        boxes = []
        for l in layers:
            if l.get("cover") or l.get("matteOnly") or l["type"] == "null" or l["id"].endswith(" glow"):
                continue
            x, y = origin(l)
            if l["type"] in ("rect", "ellipse"):
                w, h = value_at(l["p"]["size"], f)
            elif l["type"] == "slot":
                w, h = l["w"], l["h"]
            elif l["type"] == "text":
                w, h = l["w_est"], l["text"]["size"]
                x += {"left": w / 2, "center": 0, "right": -w / 2}[l["text"]["align"]]; y -= h * 0.35
            else:
                xs = [p[0] for p in l["path"]["v"]]; ys = [p[1] for p in l["path"]["v"]]
                w, h = max(xs) - min(xs), max(ys) - min(ys); x += (max(xs) + min(xs)) / 2; y += (max(ys) + min(ys)) / 2
            if w > self.W * 1.5 or h > self.H * 1.5:
                continue
            boxes.append((x - w / 2, y - h / 2, x + w / 2, y + h / 2))
        if not boxes:
            return [0, 0, self.W, self.H]
        x0 = max(0, min(b[0] for b in boxes)); y0 = max(0, min(b[1] for b in boxes)); x1 = min(self.W, max(b[2] for b in boxes)); y1 = min(self.H, max(b[3] for b in boxes))
        return [x0, y0, max(1, x1 - x0), max(1, y1 - y0)]

    def shot(self, S, start, tr_out):
        S = copy.deepcopy(S)
        ov = (S.pop("fmt", None) or {}).get(self.fmt)
        if ov:
            S.update(ov)
        dur = int(S["dur"]); tail = int(tr_out["dur"]) if tr_out and tr_out.get("type") not in ("grow", "whip") else 0   # grow and whip finish on the cut
        sh = {"id": S["id"], "name": S.get("name", ""), "start": start, "dur": dur, "frames": dur + tail, "bg": self.colv(S.get("bg", (self.spec.get("meta") or {}).get("bg", "#FFFFFF"))),
              "layers": [], "_events": [], "_stagger": []}
        sh["moments"] = sorted(({"at": int(m["at"]), "name": m.get("name", ""), "next": m.get("next", "")} for m in S.get("moments") or []), key=lambda m: m["at"])
        cam = dict({"x": self.W / 2, "y": self.H / 2, "zoom": 100, "rot": 0}, **(S.get("camera") or {}))
        tw = {}
        for t in cam.get("anim") or []:
            tw.setdefault(t["p"], []).append({k: v for k, v in t.items() if k != "p"})
            lin = [f"{k[0]}" for k in (t.get("keys") or [])[1:] if len(k) > 2 and k[2] == "linear"] + ([f"{t.get('at', 0)}"] if t.get("ease") == "linear" else [])
            if lin and not self.zero:
                self.warn.append(f"{S['id']} / camera.{t['p']}: linear camera move arriving at frame " + ", ".join(lin[:6]) + ('. Every camera move eases in and out: use "ease-ease", "sine" or "smooth" (references/flow.md)'))
        if cam.get("drift") and "zoom" not in tw:
            tw["zoom"] = [{"at": 0, "dur": sh["frames"], "from": cam["zoom"], "to": cam["zoom"] + cam["drift"], "ease": "linear"}]
        what = f"{S['id']} / camera"
        z = self.prop(cam, "zoom", tw.get("zoom", []), what + ".zoom")
        zz = {"keys": [dict(k, v=[k["v"], k["v"]]) for k in z["keys"]]} if "keys" in z else {"v": [z["v"], z["v"]]}
        # The camera is two nulls so that nothing spatial is ever keyed (After Effects eases a 2-D path its own way):
        # CAM zooms and turns about the frame centre; CAM pan slides the scene so the look-at point sits on that centre.
        sh["layers"].append({"id": "CAM", "type": "null", "parent": None, "in": 0, "out": None, "cam": True,
                             "p": {"anchor": {"v": [self.W / 2, self.H / 2]}, "x": {"v": self.W / 2}, "y": {"v": self.H / 2}, "scale": zz,
                                   "rot": self.prop(cam, "rot", tw.get("rot", []), what + ".rot"), "opacity": {"v": 100}}})
        pan = {}
        for c_, half in (("x", self.W / 2), ("y", self.H / 2)):
            flip = lambda v, h=half: h - v
            tws = [dict(t, **{k: flip(t[k]) for k in ("from", "to") if k in t}, **({"keys": [[k[0], flip(k[1])] + list(k[2:]) for k in t["keys"]]} if "keys" in t else {})) for t in tw.get(c_, [])]
            pan[c_] = self.prop({c_: flip(cam[c_])}, c_, tws, what + "." + c_)
        sh["layers"].append({"id": "CAM pan", "type": "null", "parent": "CAM", "in": 0, "out": None, "cam": True,
                             "p": {"anchor": {"v": [0, 0]}, "x": pan["x"], "y": pan["y"], "scale": {"v": [100, 100]}, "rot": {"v": 0}, "opacity": {"v": 100}}})
        for L in S.get("layers") or []:
            self.add(sh, L, "CAM pan", sh["layers"])
        ids = [l["id"] for l in sh["layers"]]
        dup = sorted({i for i in ids if ids.count(i) > 1})
        if dup:
            raise SpecError(f"{S['id']}: layer ids used twice: {dup}")
        for l in sh["layers"]:
            if l.get("matte") and l["matte"] not in ids:
                raise SpecError(f"{S['id']} / {l['id']}: matte {l['matte']!r} is not a layer in this shot")
            if l["out"] is None:
                l["out"] = sh["frames"]
            for pn, p in l["p"].items():
                if p and "keys" in p and p["keys"][-1]["f"] > sh["frames"]:
                    self.warn.append(f"{S['id']} / {l['id']}.{pn}: the last key (frame {p['keys'][-1]['f']}) is after the shot ends (frame {sh['frames']})")
        # the frame: identity in the base format; in another format, zoom on what matters
        focus = S.get("focus") or self.rest_box(sh["layers"], dur * 0.6)
        sh["focus"] = [round(v, 1) for v in focus]
        if self.fmt == self.base_fmt:
            sh["frame"] = {"ax": self.W / 2, "ay": self.H / 2, "x": self.FW / 2, "y": self.FH / 2, "s": 100, "cover": 100}
        else:
            m = S.get("margin", 0.07)
            s = min(self.FW * (1 - 2 * m) / focus[2], self.FH * (1 - 2 * m) / focus[3], S.get("max_zoom", 1.5))
            sh["frame"] = {"ax": focus[0] + focus[2] / 2, "ay": focus[1] + focus[3] / 2, "x": self.FW / 2, "y": self.FH * S.get("focus_y", 0.5), "s": round(s * 100, 3),
                           "cover": round(max(self.FW / self.W, self.FH / self.H) * 100, 3)}
            F = sh["frame"]
            nul = lambda i, ax, ay, x, y, sc: {"id": i, "type": "null", "parent": None, "in": 0, "out": sh["frames"], "rig": True,
                                              "p": {"anchor": {"v": [ax, ay]}, "x": {"v": x}, "y": {"v": y}, "scale": {"v": [sc, sc]}, "rot": {"v": 0}, "opacity": {"v": 100}}}
            for l in sh["layers"]:
                if l["id"] == "CAM":
                    l["parent"] = "FRAME"
                elif l.get("cover") and l["parent"] == "CAM pan":
                    l["parent"] = "COVER"
            sh["layers"][:0] = [nul("FRAME", F["ax"], F["ay"], F["x"], F["y"], F["s"]), nul("COVER", self.W / 2, self.H / 2, self.FW / 2, self.FH / 2, F["cover"])]
        return sh

    def run(self):
        spec = self.spec; m = spec.get("meta") or {}
        shots = spec.get("shots") or []
        if not shots:
            raise SpecError("the spec has no shots")
        out = {"name": m.get("name", "Untitled"), "fps": self.fps, "W": self.FW, "H": self.FH, "baseW": self.W, "baseH": self.H, "format": self.fmt, "base_format": self.base_fmt,
               "bg": self.colv(m.get("bg", "#FFFFFF")), "palette": {k: v for k, v in self.pal.items()}, "motion_blur": bool(m.get("motion_blur", True)), "one_comp": m.get("comps", "one") != "shots", "palette_controls": bool(m.get("palette_controls", True)),
               "fonts": {k: {"ps": f["ps"], "family": f["family"], "style": f["style"], "file": f["file"]} for k, f in self.fonts.items()}, "shots": [], "slots": {}}
        start = 0
        for i, S in enumerate(shots):
            tr = S.get("out") if i < len(shots) - 1 else None
            decl = {k: tr[k] for k in ("link", "why") if k in tr} if tr else {}
            if tr and tr.get("type", "cut") == "cut":
                tr = None
            if tr:
                tr = dict(tr); tr.setdefault("dur", 16 if tr.get("type") in ("grow", "whip") else self.D["transition"])
            sh = self.shot(S, start, tr)
            sh["tr_out_spec"] = tr
            if decl:
                sh["link_decl"] = decl
            out["shots"].append(sh); start += sh["dur"]
        out["frames"] = start
        # transitions: keys on the shot layers of MAIN, in global frames, around the frame centre
        for a, b in zip(out["shots"], out["shots"][1:]):
            tr = a.pop("tr_out_spec");
            if not tr:
                continue
            s = b["start"]; T = int(tr["dur"]); typ = tr["type"]; e = self.E.get(tr.get("ease") or ("linear" if typ == "dissolve" else "smooth"))
            k2 = lambda v0, v1: {"keys": [{"f": s, "v": v0, "e": e}, {"f": s + T, "v": v1, "e": LINEAR}]}
            a.setdefault("main", {}); b.setdefault("main", {})
            if typ == "dissolve":
                b["main"]["opacity"] = k2(0, 100)
            elif typ == "push":
                dx, dy = {"left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1)}[tr.get("dir", "left")]
                if dx:
                    a["main"]["x"] = k2(self.FW / 2, self.FW / 2 + dx * self.FW); b["main"]["x"] = k2(self.FW / 2 - dx * self.FW, self.FW / 2)
                else:
                    a["main"]["y"] = k2(self.FH / 2, self.FH / 2 + dy * self.FH); b["main"]["y"] = k2(self.FH / 2 - dy * self.FH, self.FH / 2)
            elif typ == "zoom":
                # the old shot grows and fades; the new shot's own content grows into place under its still background,
                # so no edge of the new frame ever shows
                zo = tr.get("amount", 180); T2 = max(2, T * 2 // 3)
                a["main"]["scale"] = {"keys": [{"f": s, "v": [100, 100], "e": self.E.get(tr.get("ease") or "expo-in")}, {"f": s + T, "v": [zo, zo], "e": LINEAR}]}
                a["main"]["opacity"] = {"keys": [{"f": s + T // 3, "v": 100, "e": LINEAR}, {"f": s + T, "v": 0, "e": LINEAR}]}
                b["main"]["opacity"] = {"keys": [{"f": s, "v": 0, "e": LINEAR}, {"f": s + T2, "v": 100, "e": LINEAR}]}
                r0 = round(10000 / zo, 3)
                rig = {"id": "ZOOM IN", "type": "null", "parent": None, "in": 0, "out": b["frames"], "rig": True,
                       "p": {"anchor": {"v": [b["frame"]["x"], b["frame"]["y"]]}, "x": {"v": b["frame"]["x"]}, "y": {"v": b["frame"]["y"]}, "rot": {"v": 0}, "opacity": {"v": 100},
                             "scale": {"keys": [{"f": 0, "v": [r0, r0], "e": self.E.get(tr.get("ease_in") or "expo-out")}, {"f": T + T // 2, "v": [100, 100], "e": LINEAR}]}}}
                for l in b["layers"]:
                    if l["parent"] is None and l["id"] in ("CAM", "FRAME"):
                        l["parent"] = "ZOOM IN"
                b["layers"].insert(0, rig)
            elif typ in ("overlap", "blur"):
                # blur: an overlap whose new background always fades in, under a whole-frame blur that rises before the
                # change, peaks in its middle and clears after it. No comp of its own is needed: it works in the one main comp.
                # No cut: the old shot plays on underneath for T frames while its elements leave and the new ones arrive.
                # The new shot's background is a layer of its own here: absent until the overlap ends when both shots share
                # a background colour (nothing pops), faded in when they do not.
                same = typ == "overlap" and max(abs(x - y) for x, y in zip(a["bg"], b["bg"])) < 0.004
                b["overlay"] = True
                if typ == "blur":
                    amt = float(tr.get("amount", 110)); pre = int(tr.get("out_dur", max(2, T // 2))); post = max(2, T // 2); f0 = max(0, s - pre); f1 = min(out["frames"], s + T + post)
                    out.setdefault("fx", []).append({"id": f"BLUR {a['id']} to {b['id']}", "in": f0, "out": f1,
                                                     "p": {"blur": {"keys": [{"f": f0, "v": 0, "e": list(EASE_EASE)}, {"f": s + T // 2, "v": amt, "e": list(EASE_EASE)}, {"f": f1, "v": 0, "e": LINEAR}]}}})
                b["layers"].insert(0, {"id": "BG", "type": "rect", "parent": None, "in": 0, "out": b["frames"], "bgfill": True,
                                       "p": {"anchor": {"v": [0, 0]}, "x": {"v": self.FW / 2}, "y": {"v": self.FH / 2}, "scale": {"v": [100, 100]}, "rot": {"v": 0},
                                             "opacity": {"keys": [{"f": 0, "v": 0, "e": "hold" if same else e}, {"f": T, "v": 100, "e": LINEAR}]},
                                             "size": {"v": [self.FW, self.FH]}, "radius": {"v": 0}, "fill": {"v": list(b["bg"])}, "stroke": None, "strokeWidth": {"v": 0}}})
            elif typ == "grow":
                self.grow(a, b, tr, T)
            elif typ == "whip":
                self.whip(a, b, tr, T)
            else:
                raise SpecError(f"{a['id']}: unknown transition {typ!r} (cut, dissolve, blur, overlap, push, zoom, grow, whip)")
            a["tr_out"] = {"type": typ, "dur": T, "at": s - (T if typ == "grow" else int(tr.get("out_dur", T // 2)) if typ == "whip" else 0),
                           **{k: tr[k] for k in ("dir", "from") if tr.get(k)}}
        out["shots"][-1].pop("tr_out_spec", None)
        self.resolve_matches(out)
        out["carry"] = self.carry(out, spec.get("carry") or [])
        # slots
        for sid, S in (spec.get("slots") or {}).items():
            u = self.slot_use.get(sid)
            if not u:
                self.warn.append(f"slot {sid} is defined but no layer uses it"); continue
            kind = S.get("kind", "photo")
            px = S.get("px") or [int(math.ceil(u["max_w"] * 2 / 2) * 2), int(math.ceil(u["max_h"] * 2 / 2) * 2)]
            out["slots"][sid] = {"name": u["name"], "kind": kind, "px": px, "shape": S.get("shape", "circle" if kind == "avatar" else "none" if kind == "logo" else "rounded"),
                                 "shows": S.get("shows", ""), "crop": S.get("crop", ""), "background": S.get("background", ""), "treatment": S.get("treatment", "full colour"),
                                 "fit": S.get("fit", "contain" if kind == "logo" else "cover"), "focus": S.get("focus", [0.5, 0.4] if kind in ("avatar", "portrait") else [0.5, 0.5]),
                                 "uses": u["uses"], "max": [u["max_w"], u["max_h"]],
                                 "temp": temp_kind(kind, S),
                                 "placeholder": placeholder(kind, px, u["name"], next(iter(self.fonts), None), self.colv(S.get("placeholder", "#C9CEDA")), S,
                                                            self.temp_accent(S), bool(spec.get("meta", {}).get("placeholder_labels")))}
        # markers, script lines, sound cues
        out["script"] = [{"id": l.get("id", f"L{i + 1}"), "text": l["text"], "at": int(l["at"]), "dur": int(l.get("dur", 50)), "vo": bool(l.get("vo", True))} for i, l in enumerate(spec.get("script") or [])]
        out["cues"] = self.cues(out, spec)
        every = out["shots"] + ([out["carry"]] if out["carry"] else [])
        out["stagger"] = [dict(s, shot=sh["id"]) for sh in every for s in sh.pop("_stagger")]
        for sh in every:
            sh.pop("_events", None); sh.pop("_n", None)
        out["eases_used"] = self.E.used
        self.flow_notes()
        out["warnings"] = self.warn
        import scene_links as SL
        out["link_rules"] = m.get("links") or {}
        out["links"] = SL.boundary_links(out)
        return out

    # ---- scene links: what carries from one shot into the next (see scene_links.py for the check)
    def _rig(self, sh, name, props):
        """A null above the camera (and above the frame of another format): it moves the whole scene, never its background."""
        rig = {"id": name, "type": "null", "parent": None, "in": 0, "out": sh["frames"], "rig": True,
               "p": dict({"anchor": {"v": [0, 0]}, "x": {"v": 0}, "y": {"v": 0}, "scale": {"v": [100, 100]}, "rot": {"v": 0}, "opacity": {"v": 100}}, **props)}
        for l in sh["layers"]:
            if l["parent"] is None and l["id"] != "COVER" and not l.get("bgfill"):
                l["parent"] = name
        sh["layers"].insert(0, rig)
        return rig

    def whip(self, a, b, tr, T):
        """Motion carries across a cut: the old scene leaves fast in one direction, the new one arrives from the other side still moving."""
        d = {"left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1)}.get(tr.get("dir", "left"))
        if not d:
            raise SpecError(f"{a['id']}: whip dir must be left, right, up or down")
        T1 = int(tr.get("out_dur", T // 2)); T2 = int(tr.get("in_dur", T - T1)); amt = float(tr.get("amount", 60)) / 100
        if T1 < 2 or T2 < 2 or T1 > a["dur"] or T2 > b["dur"]:
            raise SpecError(f"{a['id']}: a whip needs at least 2 frames on each side of the cut, inside both shots")
        c = "x" if d[0] else "y"; dist = round((self.FW if d[0] else self.FH) * amt * (d[0] or d[1]), 2)
        self._rig(a, "WHIP OUT", {c: {"keys": [{"f": a["dur"] - T1, "v": 0, "e": self.E.get(tr.get("ease") or "expo-in")}, {"f": a["dur"], "v": dist, "e": LINEAR}]}})
        self._rig(b, "WHIP IN", {c: {"keys": [{"f": 0, "v": -dist, "e": self.E.get(tr.get("ease_in") or "expo-out")}, {"f": T2, "v": 0, "e": LINEAR}]}})

    def grow(self, a, b, tr, T):
        """A shape of the old scene grows until it is the background of the new one; the cut then lands on a full frame of that colour."""
        import scene_links as SL
        f0, f1 = a["dur"] - T, a["dur"] - 1
        if f0 < 0 or T < 4:
            raise SpecError(f"{a['id']}: a grow needs at least 4 frames and must fit inside the shot")
        by = {l["id"]: l for l in a["layers"]}
        col_to = list(b["bg"])
        if tr.get("from"):
            src = by.get(tr["from"])
            if src is None:
                raise SpecError(f"{a['id']}: grow from {tr['from']!r}: no such layer. Layers here: {', '.join(i for i in by if i not in ('CAM', 'CAM pan'))[:400]}")
            box = SL.local_box(src, f0) or [0, 0, 0, 0]
            M = SL.local_matrix(src, f0)
            cx, cy = [float(v) for v in (M @ [(box[0] + box[2]) / 2, (box[1] + box[3]) / 2, 1])[:2]]
            ls = math.sqrt(abs(M[0, 0] * M[1, 1] - M[0, 1] * M[1, 0]))
            w0, h0 = (box[2] - box[0]) * ls, (box[3] - box[1]) * ls
            parent = src["parent"]
            circle = src["type"] == "ellipse" or (src["type"] == "slot" and src["mask"]["shape"] == "circle")
            shape = tr.get("shape") or ("rect" if src["type"] in ("rect", "slot") and not circle else "ellipse")
            rad0 = (value_at(src["p"]["radius"], f0) if src["type"] == "rect" else src["mask"]["radius"] if src["type"] == "slot" else 0) * ls
            col_from = list(value_at(src["p"]["fill"], f0)) if src["p"].get("fill") else col_to
        else:
            cx, cy = [float(v) for v in (tr.get("at") or [self.W / 2, self.H / 2])]
            parent = "CAM pan"; w0 = h0 = float(tr.get("size", 2)); shape = tr.get("shape", "ellipse"); rad0 = 0.0; col_from = col_to
        if tr.get("color") is not None:
            col_from = self.colv(tr["color"])
        # how far it must reach: the corners of the frame, seen from the shape's own parent, at both ends of the move
        rx = ry = 0.0
        for f in (f0, f1):
            Mi = np.linalg.inv(SL.world(a, by[parent], f)[0]) if parent else np.eye(3)
            for X, Y in ((0, 0), (self.FW, 0), (0, self.FH), (self.FW, self.FH)):
                q = Mi @ [X, Y, 1]; rx = max(rx, abs(q[0] - cx)); ry = max(ry, abs(q[1] - cy))
        size1 = [round(2 * math.hypot(rx, ry) * 1.03, 1)] * 2 if shape == "ellipse" else [round(2 * rx * 1.03, 1), round(2 * ry * 1.03, 1)]
        e = self.E.get(tr.get("ease") or "smooth")
        k2 = lambda v0, v1: {"keys": [{"f": f0, "v": v0, "e": e}, {"f": f1, "v": v1, "e": LINEAR}]}
        same = max(abs(x - y) for x, y in zip(col_from, col_to)) < 0.004
        L = {"id": "LINK grow", "type": shape, "parent": parent, "in": f0, "out": a["frames"], "link": True, "note": f"grows into the background of {b['id']}",
             "p": {"anchor": {"v": [0, 0]}, "x": {"v": round(cx, 3)}, "y": {"v": round(cy, 3)}, "scale": {"v": [100, 100]}, "rot": {"v": 0}, "opacity": {"v": 100},
                   "size": k2([round(max(w0, 2), 2), round(max(h0, 2), 2)], size1),
                   "fill": {"v": col_to} if same else {"keys": [{"f": f0, "v": col_from, "e": LINEAR}, {"f": f0 + max(2, int(T * 0.6)), "v": col_to, "e": LINEAR}]},
                   "stroke": None, "strokeWidth": {"v": 0}}}
        if shape == "rect":
            L["p"]["radius"] = k2(round(min(rad0, max(w0, 2) / 2, max(h0, 2) / 2), 2), 0) if rad0 > 0 else {"v": 0}
        a["layers"].append(L)

    def resolve_matches(self, out):
        """match_cut: a rect or ellipse that starts exactly where a layer of an earlier shot ended (same place, same size),
        in every format, and can then move to its own written place."""
        import scene_links as SL
        for b in out["shots"]:
            for l in b["layers"]:
                ref = l.get("match_cut")
                if not ref:
                    continue
                ref = {"layer": ref} if isinstance(ref, str) else ref
                what = f"{b['id']} / {l['id']}: match_cut"
                if l["type"] not in ("rect", "ellipse"):
                    raise SpecError(f"{what} works on rect and ellipse layers (match a plain shape, then bring pictures and text in over it)")
                A, src = SL.find(out, ref["layer"], what)
                if A["start"] >= b["start"]:
                    raise SpecError(f"{what}: {ref['layer']} must be in an earlier shot")
                fa = int(ref.get("f", A["dur"] - 1))
                box = SL.world_box(A, src, fa)
                by = {x["id"]: x for x in b["layers"]}
                Mi = np.linalg.inv(SL.world(b, by[l["parent"]], 0)[0]) if l["parent"] else np.eye(3)
                k = math.sqrt(abs(Mi[0, 0] * Mi[1, 1] - Mi[0, 1] * Mi[1, 0]))
                cx, cy = [float(v) for v in (Mi @ [(box[0] + box[2]) / 2, (box[1] + box[3]) / 2, 1])[:2]]
                sc = value_at(l["p"]["scale"], 0); an = value_at(l["p"]["anchor"], 0)
                w = (box[2] - box[0]) * k / (sc[0] / 100); h = (box[3] - box[1]) * k / (sc[1] / 100)
                start = {"x": round(cx + an[0] * sc[0] / 100, 3), "y": round(cy + an[1] * sc[1] / 100, 3), "size": [round(w, 3), round(h, 3)]}
                if l["type"] == "rect":
                    round_src = src["type"] == "ellipse" or (src["type"] == "slot" and src["mask"]["shape"] == "circle")
                    Ms = SL.world(A, src, fa)[0]; sws = math.sqrt(abs(Ms[0, 0] * Ms[1, 1] - Ms[0, 1] * Ms[1, 0]))
                    r0 = min(w, h) / 2 if round_src else (value_at(src["p"]["radius"], fa) if src["type"] == "rect" else src["mask"]["radius"] if src["type"] == "slot" else None)
                    if r0 is not None:
                        start["radius"] = round(r0 if round_src else r0 * sws * k / (sc[0] / 100), 3)
                dur = ref.get("dur"); at = int(ref.get("at", 0)); e = self.E.get(ref.get("ease") or "smooth")
                for nm, v0 in start.items():
                    p = l["p"][nm]
                    if dur:
                        if "keys" in p:
                            raise SpecError(f"{what} with a dur moves x, y, size and radius itself; take the {nm} tween out of anim")
                        rest = p["v"]
                        if rest != v0:
                            l["p"][nm] = {"keys": [{"f": at, "v": v0, "e": e}, {"f": at + int(dur), "v": rest, "e": LINEAR}]}
                    elif "keys" in p:
                        p["keys"][0]["v"] = v0
                    else:
                        p["v"] = v0
                l["match_cut"] = {"layer": ref["layer"], "frame": fa, "box": [round(v, 1) for v in box]}

    def carry(self, out, items):
        """Elements that live above every shot, timed in frames of the whole video: what stays on screen while the scenes change."""
        if not items:
            return None
        N = out["frames"]
        cs = {"id": "CARRY", "name": "carried elements", "start": 0, "dur": N, "frames": N, "bg": None, "overlay": True, "layers": [], "_events": [], "_stagger": []}
        for L in items:
            L = copy.deepcopy(L)
            ov = (L.pop("fmt", None) or {}).get(self.fmt)
            if ov:
                L.update(ov)
            path = L.pop("path", None); pos = L.pop("pos", None)
            f_in = int(L.get("in", 0)); f_out = int(L["out"]) if L.get("out") is not None else N
            keyed = pos is not None or bool(path)
            if keyed:
                kx, ky = self.carry_keys(out, L.get("id", "carry"), pos if pos is not None else [L.get("x", 0), L.get("y", 0)], path or [], f_in, f_out)
                L["x"], L["y"] = kx[0]["v"], ky[0]["v"]
            n0 = len(cs["layers"])
            o = self.add(cs, L, None, cs["layers"])
            if o is None:
                continue
            if keyed:
                if "keys" in o["p"]["x"] or "keys" in o["p"]["y"]:
                    raise SpecError(f"CARRY / {o['id']}: its place comes from pos / path; give it a fade, pop or scale entrance, not one that slides")
                an = o["p"]["anchor"]["v"]
                for c_, K, sh_ in (("x", kx, an[0]), ("y", ky, an[1])):
                    o["p"][c_] = {"keys": [dict(k, v=round(k["v"] + sh_, 3)) for k in K]} if len(K) > 1 else {"v": round(K[0]["v"] + sh_, 3)}
            for l in cs["layers"][n0:]:                                 # a group's in and out reach its children too
                if l is not o and l["in"] == 0 and l["out"] is None:
                    l["in"], l["out"] = o["in"], o["out"]
        ids = [l["id"] for l in cs["layers"]]
        dup = sorted({i for i in ids if ids.count(i) > 1})
        if dup:
            raise SpecError(f"CARRY: layer ids used twice: {dup}")
        for l in cs["layers"]:
            if l.get("matte") and l["matte"] not in ids:
                raise SpecError(f"CARRY / {l['id']}: matte {l['matte']!r} is not a carried layer")
            if l["out"] is None:
                l["out"] = N
        if self.fmt != self.base_fmt and any("fmt" not in L and "pos" not in L and not L.get("path") for L in items):
            self.warn.append(f"a carried element has no place of its own for {self.fmt}: give it a pos / path that points at layers, or a fmt override")
        return cs

    def carry_keys(self, out, name, start, path, f_in, f_out):
        """Position keys of a carried element. A place is [x, y] in frame pixels or {"layer": "S02/Title", "anchor": [0, 0.5], "dx": -30, "dy": 0}:
        a point on that layer's box where it rests. While the element sits on a layer it rides with that shot's camera."""
        import scene_links as SL
        what = f"CARRY / {name}"

        def at(ref, F):
            if isinstance(ref, (list, tuple)):
                return float(ref[0]), float(ref[1])
            sh, l = SL.find(out, ref["layer"], what)
            f = min(max(F - sh["start"], SL.settle(sh)), sh["frames"] - 1)
            return SL.anchor_point(sh, l, f, int(ref["f"]) if ref.get("f") is not None else int(sh["dur"] * 0.6), ref.get("anchor", [0.5, 0.5]), ref.get("dx", 0), ref.get("dy", 0))
        K = [[f_in, at(start, f_in), LINEAR]]

        def follow(ref, f0, f1):
            if f1 <= f0:
                return
            if not isinstance(ref, (list, tuple)):
                sh, _ = SL.find(out, ref["layer"], what)
                g0, g1 = max(f0, sh["start"] + SL.settle(sh)), min(f1, sh["start"] + SL.leave(sh))

                def seg(a, pa, b, pb, depth):
                    m = (a + b) // 2
                    if b - a > 1 and depth < 6:
                        pm = at(ref, m); t = (m - a) / (b - a)
                        if math.hypot(pm[0] - (pa[0] + (pb[0] - pa[0]) * t), pm[1] - (pa[1] + (pb[1] - pa[1]) * t)) > 0.5:
                            seg(a, pa, m, pm, depth + 1); seg(m, pm, b, pb, depth + 1); return
                    K.append([b, pb, LINEAR])
                if g1 > g0:
                    if g0 > K[-1][0]:
                        K.append([g0, K[-1][1], LINEAR])
                    seg(g0, at(ref, g0), g1, at(ref, g1), 0)
            if f1 > K[-1][0]:
                K.append([f1, K[-1][1], LINEAR])
        cur, f = start, f_in
        for wp in sorted(path, key=lambda w: w["at"]):
            a0, d = int(wp["at"]), int(wp["dur"])
            if a0 < f or d < 1:
                raise SpecError(f"{what}: the path step at frame {a0} starts before the one before it ends (frame {f})")
            follow(cur, f, a0)
            K[-1][2] = self.E.get(wp.get("ease") or "smooth")
            cur, f = wp["to"], a0 + d
            K.append([f, at(cur, f), LINEAR])
        follow(cur, f, f_out)
        res = []
        for c_ in (0, 1):
            ks = [{"f": int(k[0]), "v": round(k[1][c_], 3), "e": k[2]} for k in K]
            i = 1
            while i < len(ks) - 1:                                      # a key between two equal neighbours says nothing
                if ks[i - 1]["v"] == ks[i]["v"] == ks[i + 1]["v"]:
                    del ks[i]
                else:
                    i += 1
            if len(ks) == 2 and ks[0]["v"] == ks[1]["v"]:
                ks = ks[:1]
            res.append(ks)
        return res

    def cues(self, out, spec):
        """Sound cues from the motion itself: what moves, when, and which kind of sound fits."""
        kind = {"pop": "appear", "scale-in": "appear", "rise": "movement", "drop": "movement", "slide-left": "movement", "slide-right": "movement", "reveal-up": "movement",
                "fade": None, "draw": "hover_or_small_ui", "wipe": "hover_or_small_ui", "type": "typing", "count": "hover_or_small_ui", "click": "click"}
        cues = []
        for sh in out["shots"] + ([out["carry"]] if out.get("carry") else []):
            for ev in sh["_events"]:
                if ev.get("sfx") is False:
                    continue
                t = ev.get("sfx") if isinstance(ev.get("sfx"), str) else kind.get(ev["style"])
                if t == "movement" and not ev.get("big"):
                    t = "hover_or_small_ui"
                if not t:
                    continue
                cues.append({"f": sh["start"] + ev["f"], "type": t, "dur": ev.get("dur", 0), "desc": f"{sh['id']} {ev['layer']} {ev['style']}", "auto": True, **({"n": ev["n"]} if ev.get("n") else {})})
            if sh.get("tr_out"):
                cues.append({"f": sh["tr_out"]["at"], "type": "scene_cut", "dur": sh["tr_out"]["dur"], "desc": f"{sh['id']} {sh['tr_out']['type']} to next shot", "auto": True})
        for c in spec.get("cues") or []:
            cues.append({"f": int(c["at"]), "type": c["type"], "dur": int(c.get("dur", 0)), "desc": c.get("desc", ""), "auto": False})
        cues.sort(key=lambda c: c["f"])
        return cues


def _mix(a, b, t):
    return [round(a[i] + (b[i] - a[i]) * t, 4) for i in range(3)]


def _sat(c):
    return max(c) - min(c)


def temp_kind(kind, S):
    """Which temporary graphic a slot gets: said by the slot ("temp": ...), or read from its kind and its "shows" text."""
    t = (S or {}).get("temp")
    if t:
        return t
    if kind in ("avatar", "portrait"):
        return "person"
    if kind == "logo":
        return "mark"
    if kind == "screenshot":
        return "screen"
    if kind == "product":
        return "product"
    w = ((S or {}).get("shows") or "").lower()
    for key, words in (("person", ("person", "people", "face", "portrait", "presenter", "founder", "customer", "team")),
                       ("building", ("building", "tower", "skyline", "city", "property", "office", "district", "apartment", "villa", "house")),
                       ("screen", ("screen", "dashboard", "interface", "website", "app ")),
                       ("product", ("product", "bottle", "box", "device", "package"))):
        if any(x in w for x in words):
            return key
    return "plain" if kind == "background" else "landscape"


def placeholder(kind, px, name, font, bg, S=None, accent=None, labels=False):
    """What stands in for a missing image: a temporary graphic in the video's own colours, as plain shapes in the slot's
    own pixels (a person, a building, a screen, a product, a landscape, a logo mark). It should look like finished art
    in the storyboard and the first render, and the user swaps in their own file later (`replace`). No file name and
    no pixel size are written on the picture unless `labels` is on (meta "placeholder_labels": true): the name is on
    the layer, in the asset request and under the storyboard card. The prototype and the After Effects build both draw
    this list, so it looks the same in both."""
    S = S or {}
    pw, ph = px; m = min(pw, ph); W = [1.0, 1.0, 1.0]; K = [0.0, 0.0, 0.0]
    acc = accent if accent and _sat(accent) > 0.08 else _mix(bg, K, 0.45)
    sky = _mix(acc, W, 0.82); soft = _mix(acc, W, 0.62); mid = _mix(acc, W, 0.30); deep = _mix(acc, K, 0.35); ink = _mix(acc, K, 0.62)
    out = []
    R = lambda x, y, w, h, fill, r=0: out.append({"t": "rect", "x": round(x, 1), "y": round(y, 1), "w": round(w, 1), "h": round(h, 1), "r": round(r, 1), "fill": fill})
    E = lambda x, y, w, h, fill: out.append({"t": "ellipse", "x": round(x, 1), "y": round(y, 1), "w": round(w, 1), "h": round(h, 1), "fill": fill})
    what = temp_kind(kind, S)
    if what == "mark":
        # a logo stand-in: a plain mark and two words. Never a made-up logo for a real brand: it says what it is
        # light ink only when the logo is meant for a dark ground ("for a white ground" asks for the dark logo)
        light = S.get("temp_ink") == "light" or (S.get("temp_ink") is None and bool(
            re.search(r"_white|white (logo|version|letters|wordmark)|light version|for (a )?dark|on (a )?dark", (name + " " + (S.get("shows") or "")).lower())))
        col = W if light else ink; h = min(ph * 0.62, pw * 0.2); x0 = pw * 0.5 - h * 2.1
        R(x0 + h / 2, ph / 2, h, h, acc if not light else _mix(acc, W, 0.25), h * 0.26)
        E(x0 + h / 2, ph / 2, h * 0.46, h * 0.46, W if not light else ink)
        if font:
            out.append({"t": "text", "x": round(x0 + h * 2.8, 1), "y": round(ph / 2 + h * 0.15, 1), "text": S.get("temp_text", "YOUR LOGO"), "size": round(h * 0.42, 1), "font": font, "fill": col})
    elif what == "person":
        R(pw / 2, ph / 2, pw, ph, sky)
        E(pw / 2, ph * 0.08, pw * 1.5, ph * 0.9, _mix(sky, W, 0.45))
        E(pw / 2, ph * 1.08, pw * 0.86, ph * 0.80, deep)                      # shoulders
        R(pw / 2, ph * 0.655, m * 0.15, m * 0.2, _mix(soft, K, 0.12))            # neck
        E(pw / 2, ph * 0.365, m * 0.40, m * 0.38, ink)                         # hair
        E(pw / 2, ph * 0.455, m * 0.34, m * 0.40, soft)                        # face
        E(pw / 2, ph * 0.86, m * 0.20, m * 0.30, _mix(deep, W, 0.85))          # collar
    elif what == "building":
        R(pw / 2, ph / 2, pw, ph, sky)
        E(pw * 0.76, ph * 0.26, m * 0.2, m * 0.2, _mix(sky, W, 0.7))           # sun
        for x, w, h, c in ((0.14, 0.16, 0.42, soft), (0.30, 0.14, 0.62, mid), (0.47, 0.18, 0.80, deep), (0.66, 0.15, 0.54, mid), (0.84, 0.20, 0.36, soft)):
            R(pw * x, ph * (0.90 - h / 2), pw * w, ph * h, c, m * 0.012)
            n = int(h / 0.085)
            for k in range(1, n):                                               # floors
                R(pw * x, ph * (0.90 - h + k * h / n), pw * w * 0.66, ph * 0.012, _mix(c, W, 0.55), ph * 0.006)
        R(pw / 2, ph * 0.95, pw, ph * 0.10, ink)
    elif what == "screen":
        R(pw / 2, ph / 2, pw, ph, _mix(sky, W, 0.6))
        R(pw / 2, ph * 0.045, pw, ph * 0.09, W)                                # top bar
        for k in range(3):
            E(pw * (0.03 + k * 0.022), ph * 0.045, m * 0.018, m * 0.018, soft)
        R(pw * 0.09, ph * 0.545, pw * 0.18, ph * 0.91, _mix(deep, K, 0.1))       # side bar
        for k in range(5):
            R(pw * 0.09, ph * (0.18 + k * 0.085), pw * 0.12, ph * 0.026, _mix(deep, W, 0.35 if k else 0.8), ph * 0.013)
        for k in range(3):                                                      # three cards
            R(pw * (0.335 + k * 0.265), ph * 0.25, pw * 0.235, ph * 0.20, W, m * 0.02)
            R(pw * (0.275 + k * 0.265), ph * 0.21, pw * 0.09, ph * 0.022, soft, ph * 0.011)
            R(pw * (0.295 + k * 0.265), ph * 0.285, pw * 0.13, ph * 0.045, deep if k == 0 else mid, ph * 0.012)
        R(pw * 0.60, ph * 0.67, pw * 0.765, ph * 0.52, W, m * 0.02)              # chart card
        for k, h in enumerate((0.16, 0.24, 0.20, 0.31, 0.27, 0.38, 0.34)):
            R(pw * (0.30 + k * 0.10), ph * (0.88 - h / 2), pw * 0.05, ph * h, acc if k == 5 else soft, pw * 0.008)
    elif what == "product":
        R(pw / 2, ph / 2, pw, ph, sky)
        E(pw / 2, ph * 0.80, pw * 0.72, ph * 0.16, _mix(sky, K, 0.10))           # floor shadow
        R(pw / 2, ph * 0.50, m * 0.36, m * 0.56, deep, m * 0.06)                 # the object
        R(pw / 2 - m * 0.10, ph * 0.50, m * 0.05, m * 0.44, _mix(deep, W, 0.35), m * 0.025)   # highlight
        R(pw / 2, ph * 0.50 - m * 0.31, m * 0.16, m * 0.08, ink, m * 0.02)       # cap
        R(pw / 2, ph * 0.55, m * 0.24, m * 0.14, _mix(acc, W, 0.9), m * 0.02)    # label
    elif what == "plain":
        R(pw / 2, ph / 2, pw, ph, bg)
        E(pw * 0.2, ph * 0.25, m * 0.9, m * 0.9, _mix(bg, W, 0.10))
        E(pw * 0.85, ph * 0.8, m * 1.1, m * 1.1, _mix(bg, K, 0.08))
    else:                                                                       # landscape
        R(pw / 2, ph / 2, pw, ph, sky)
        E(pw * 0.72, ph * 0.30, m * 0.22, m * 0.22, _mix(sky, W, 0.7))
        E(pw * 0.25, ph * 1.02, pw * 1.0, ph * 0.80, soft)
        E(pw * 0.80, ph * 1.06, pw * 1.1, ph * 0.70, mid)
        R(pw / 2, ph * 0.96, pw, ph * 0.08, deep)
    if font and labels:
        size = round(min(pw * 0.085, ph * 0.16), 1); y = ph * (0.5 if what != "person" else 0.80)
        out.append({"t": "text", "x": pw / 2, "y": round(y, 1), "text": name, "size": size, "font": font, "fill": ink if what != "plain" else W})
        out.append({"t": "text", "x": pw / 2, "y": round(y + size * 1.25, 1), "text": f"{pw} x {ph} px", "size": round(size * 0.7, 1), "font": font, "fill": ink if what != "plain" else W})
    return out


def slot_name(sid, S):
    """PHOTO_avatar_01, LOGO_main, SHOT_dashboard: the name on the layer, the placeholder comp and the file to send."""
    pre = {"logo": "LOGO", "screenshot": "SCREEN", "product": "PRODUCT", "background": "BG"}.get(S.get("kind", "photo"), "PHOTO")
    if re.match(r"^[A-Z]+_", sid):
        return sid
    return pre + sid[len(pre):] if sid.lower().startswith(pre.lower() + "_") else f"{pre}_{sid}"


def compile_spec(spec, fmt=None, proj=None):
    return Compiler(spec, fmt, proj).run()


def load(proj):
    p = Path(proj) / "motion_spec.json"
    if not p.exists():
        raise SpecError(f"no motion_spec.json in {proj}")
    return json.loads(p.read_text(encoding="utf-8"))


def project_dir(name):
    p = Path(name)
    if p.exists() and ((p / "motion_spec.json").exists() or (p / "brief.json").exists()):
        return p
    p = PROJECTS / name
    if p.exists():
        return p
    p = PROJECTS / slugify(name, 60)
    if p.exists():
        return p
    raise SpecError(f"project {name!r} not found under {PROJECTS}")


def placed_assets(proj):
    """slot id -> file under assets/placed (already cropped to the slot), for the slots that have a real image."""
    j = jload(Path(proj) / "assets" / "placed" / "placed.json", {}) or {}
    return {k: v for k, v in j.items() if (Path(proj) / "assets" / "placed" / v["file"]).exists()}


def compile_project(proj, fmt=None, write=True):
    proj = Path(proj)
    c = compile_spec(load(proj), fmt, proj)
    pl = placed_assets(proj)
    for sid, s in c["slots"].items():
        s["placed"] = pl[sid]["file"] if sid in pl else None
    if write:
        (proj / "build").mkdir(exist_ok=True)
        tag = c["format"].replace(":", "x")
        jdump(proj / "build" / f"compiled_{tag}.json", c)
    return c


def report(c):
    """What a person checks before building: lengths, reading time, warnings."""
    fps = c["fps"]; L = []
    L.append(f"{c['name']}: {c['frames']} frames = {c['frames'] / fps:.2f} s at {fps} fps, {c['W']}x{c['H']} ({c['format']}), {len(c['shots'])} shots, "
             f"{sum(len(s['layers']) for s in c['shots'])} layers, {len(c['slots'])} asset slots, {len(c['cues'])} sound cues")
    for s in c["shots"]:
        tr = s.get("tr_out")
        L.append(f"  {s['id']} {s['name']:<18} frames {s['start']}-{s['start'] + s['dur'] - 1} ({s['dur'] / fps:.2f} s), {len(s['layers'])} layers" + (f", {tr['type']} {tr['dur']} f into the next shot" if tr else ", cut"))
    if c.get("carry"):
        L.append(f"  CARRY {'carried elements':<16} frames 0-{c['frames'] - 1}, above every shot: " + ", ".join(l["id"] for l in c["carry"]["layers"] if l["type"] != "null" or l["parent"] is None)[:160])
    import scene_links as SL
    L += SL.report(c)
    mpw = defaults(fps)["ms_per_word"]
    for s in c["shots"]:
        for l in s["layers"]:
            if l["type"] == "text" and "counter" not in l and l["text"]["text"].strip():
                words = max(1, len(l["text"]["text"].split())); vis = (min(l["out"], s["frames"]) - l["in"]) / fps * 1000 / words
                if vis < mpw * 0.45:
                    c["warnings"].append(f"{s['id']} / {l['id']}: {vis:.0f} ms on screen per word; the library's median is {mpw:.0f} ms")
    for w in c["warnings"]:
        L.append("  warning: " + w)
    return "\n".join(L)

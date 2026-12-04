"""Sound pass for a build: cues from the motion itself, real recorded effects, a measured mix.

Cues come from the compiled spec (every entrance, click, counter, typed line, transition), so they sit on the exact frames.
Effects are the project's own files in audio/sfx/<kind>.wav: generated with ElevenLabs (`build.py sfx`) or given by the
user. The CC0 kit of the `sound-effects` skill is used only when asked for (`--bundled`). Nothing is synthesised here.
Levels follow the rule that worked in `ae-code-motion-ad`: each effect peaks a fixed number of dB under whatever plays
beneath it (voice + music), never at a fixed gain. Loudness is measured on the exported mp4.
Claude cannot hear: this script measures, and SOUND.md lists the moments a person should check by ear.
"""
import json, re, subprocess, time
from pathlib import Path
import numpy as np
import spec as SP
from mva_common import SKILL, jdump, jload, log, slugify, tc

SR = 48000
_SFX = [Path.home() / ".claude" / "skills" / "sound-effects" / "sfx", SKILL / "assets" / "sfx"]   # the sound-effects skill, else the copy packed with this skill
SFX_DIR = next((d for d in _SFX if (d / "manifest.json").exists()), _SFX[0])
REL = {"whoosh": -8, "pop": -7, "click": -4, "tick": -11, "impact": -5, "riser": -8, "typing": -10}      # dB under the bed's peak around the hit
SOLO = {"whoosh": -16, "pop": -15, "click": -17, "tick": -23, "impact": -11, "riser": -18, "typing": -24}  # peak dBFS when nothing plays underneath
PRI = {"reveal": 0, "scene_cut": 1, "click": 2, "typing": 2, "appear": 3, "success": 3, "build_up": 4, "movement": 5, "hover_or_small_ui": 6}
TARGET_LUFS, PEAK_DB = -16.0, -3.0
CMAP = {"movement": "whoosh", "scene_cut": "whoosh", "appear": "pop", "click": "click", "typing": "typing", "build_up": "riser", "reveal": "impact",
        "success": "pop", "error_or_tech": "glitch", "hover_or_small_ui": "tick"}                # kind of cue -> kind of sound
AUDIO_EXT = (".wav", ".flac", ".ogg", ".mp3", ".m4a")


def project_kit(ad):
    """audio/sfx/<kind>.<ext>: the effects made or given for this project."""
    d = Path(ad) / "sfx"; src = jload(d / "source.json", {}) or {}; kit = {}
    for ext in AUDIO_EXT:
        for p in sorted(d.glob("*" + ext)) if d.is_dir() else []:
            s = src.get(p.name) or {}
            kit.setdefault(p.stem, {"file": f"audio/sfx/{p.name}", "path": p, "credit": s.get("credit") or f"{p.name}: file given for this project",
                                    "license": s.get("license") or "confirm with whoever supplied it", "source_url": ""})
    return kit


def db(g):
    return 10 ** (g / 20)


def load(p):
    b = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True).stdout
    return np.frombuffer(b, np.float32).reshape(-1, 2).copy()


def save(x, p):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-c:a", "pcm_s24le", str(p)], input=np.clip(x, -1, 1).astype(np.float32).tobytes())


def loudness(p):
    """(integrated LUFS, true peak dBFS) of a file, by ffmpeg ebur128."""
    r_ = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(p), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True, errors="replace").stderr
    i = re.findall(r"I:\s+(-?[\d.]+) LUFS", r_); pk = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", r_)
    return (float(i[-1]) if i else -70.0), (float(pk[-1]) if pk else -70.0)


def pitch(x, f):
    if abs(f - 1) < 1e-3:
        return x
    n = int(len(x) / f); t = np.linspace(0, len(x) - 1, n)
    return np.stack([np.interp(t, np.arange(len(x)), x[:, ch]) for ch in range(2)], 1).astype(np.float32)


def fade(x, a=0.004, b=0.03):
    x = x.copy(); na = min(len(x) // 2, int(a * SR)); nb = min(len(x) // 2, int(b * SR))
    if na:
        x[:na] *= np.linspace(0, 1, na)[:, None]
    if nb:
        x[-nb:] *= np.linspace(1, 0, nb)[:, None]
    return x


def plan(c, per_min=None, risers=False):
    """The cue list: the spec's own cues, thinned to a sensible density by priority. A riser into each reveal only when asked
    for (`risers`): the user found the automatic one unpleasant."""
    fps = c["fps"]; cues = [dict(q) for q in c["cues"]]
    for q in list(cues):
        if q["type"] == "reveal" and risers:
            n = int(round(1.2 * fps))
            if q["f"] - n >= 0:
                cues.append({"f": q["f"] - n, "type": "build_up", "dur": n, "desc": "riser into: " + q["desc"], "auto": True})
    cap = int(round((per_min or (SP.kb_eases().get("defaults") or {}).get("sfx_per_min") or 56) * 1.25 * c["frames"] / fps / 60))
    cues.sort(key=lambda q: (PRI.get(q["type"], 9), q["f"]))
    keep = cues[:max(cap, 4)]; dropped = cues[max(cap, 4):]
    keep.sort(key=lambda q: q["f"])
    return keep, dropped


def typing_keys(take, n):
    """Single key presses cut from a typing take (loudest separate hits), each faded and normalised."""
    env = np.abs(take).max(1); win = int(0.005 * SR)
    pk = np.array([env[i:i + win].max() for i in range(0, len(env) - win, win)])
    idx = []
    for i in np.argsort(-pk):
        if pk[i] < pk.max() * 0.08:
            break
        if all(abs(i - j) * win > 0.07 * SR for j in idx):
            idx.append(int(i))
        if len(idx) >= 10:
            break
    out = []
    for i in sorted(idx):
        a = max(0, i * win - int(0.003 * SR)); k = fade(take[a:a + int(0.07 * SR)], 0.001, 0.02)
        out.append(k / max(np.abs(k).max(), 1e-6))
    return out


def beat_start(music, cuts, dur):
    """Where to start the music so that hard cuts land on beats. -> (start s, bpm, [error ms per cut], note)"""
    try:
        import librosa
        from scipy.signal import butter, sosfiltfilt, find_peaks
    except Exception:
        return 0.0, None, [], "librosa is not available: the music starts at its own beginning"
    y = music.mean(1)
    tempo, bf = librosa.beat.beat_track(y=y, sr=SR); beats = librosa.frames_to_time(bf, sr=SR)
    if len(beats) < 8:
        return 0.0, None, [], "no steady beat found: the music starts at its own beginning"
    period = float(np.median(np.diff(beats)))
    low = np.abs(sosfiltfilt(butter(4, 120, "low", fs=SR, output="sos"), y)); hop = 240
    env = low[:len(low) // hop * hop].reshape(-1, hop).max(1); te = np.arange(len(env)) * hop / SR
    pk, _ = find_peaks(env, height=env.max() * 0.5, distance=max(1, int(period * 0.6 * SR / hop)))
    note = ""
    if len(pk) > 4:
        kicks = te[pk]; off = np.array([kicks[np.argmin(np.abs(kicks - b))] - b for b in beats]); med = float(np.median(off))
        if abs(med) > 0.03 and abs(med) < period / 2:
            beats = beats + med; note = f"beat grid shifted {med * 1000:+.0f} ms to sit on the kick drums; "
    if not cuts:
        return 0.0, float(np.atleast_1d(tempo)[0]), [], note + "no hard cuts to line up"
    best = None
    for s in np.arange(0, max(0.01, min(period * 8, len(y) / SR - dur - 0.1)), 0.005):
        e = sum(float(np.min(np.abs((beats - s) - t))) for t in cuts)
        if best is None or e < best[0]:
            best = (e, float(s))
    errs = [round(float(np.min(np.abs((beats - best[1]) - t))) * 1000) for t in cuts]
    return best[1], float(np.atleast_1d(tempo)[0]), errs, note + f"music starts {best[1]:.3f} s into the track"


def run(proj, music=None, vo=None, bundled=False, no_sfx=False, risers=False, off=None, on=None):
    proj = Path(proj)
    c = SP.compile_project(proj); fps = c["fps"]; dur = c["frames"] / fps; N = int(round(dur * SR))
    ad = proj / "audio"; mx = ad / "mix"; mx.mkdir(parents=True, exist_ok=True)
    cmap = CMAP
    cues, dropped = plan(c, risers=risers)
    # effects the user switched off, by frame: kept in audio/sfx_off.json so they stay off on the next run
    offs = set(jload(ad / "sfx_off.json", []) or [])
    offs = (set() if on == ["all"] else offs - {int(f) for f in (on or [])}) | {int(f) for f in (off or [])}
    jdump(ad / "sfx_off.json", sorted(offs))
    unknown = sorted(offs - {q["f"] for q in cues})
    switched_off = [q for q in cues if q["f"] in offs]; cues = [q for q in cues if q["f"] not in offs]
    kit = project_kit(ad)
    if bundled and (SFX_DIR / "manifest.json").exists():                 # only on request: the user finds these poor
        man = json.loads((SFX_DIR / "manifest.json").read_text(encoding="utf-8"))
        for e in [e for e in man["default_kit"] if e.get("file")] + [e for e in man["bundled"] if e["category"] == "typing"]:
            kit.setdefault(e["category"], dict(e, path=SFX_DIR / e["file"]))
    missing = sorted({cmap.get(q["type"], "pop") for q in cues} - set(kit))
    if no_sfx:
        dropped = cues + dropped; cues = []
    elif missing:
        raise SystemExit("no sound for: " + ", ".join(missing) + ". Effects are not taken from the bundled kit. Choose with the user:\n"
                         "  build.py sfx <project>            generate them with ElevenLabs (needs ELEVENLABS_API_KEY, uses the user's credits)\n"
                         f"  or the user puts files into {ad / 'sfx'} named " + ", ".join(m + ".wav" for m in missing) + "\n"
                         "  build.py sound <project> --no-sfx  voice and music only\n"
                         "  build.py sound <project> --bundled the CC0 kit of the sound-effects skill (only if the user asks for it)")
    typing = kit.get("typing")
    notes = []; fit = lambda x: np.concatenate([x[:N], np.zeros((max(0, N - len(x)), 2), np.float32)])
    # ---- voice: one file for the whole video, or audio/vo/<line id>.wav placed at each script line
    V = np.zeros((N, 2), np.float32); has_vo = False
    vo = Path(vo) if vo else next((p for p in (ad / "vo.wav", ad / "vo.mp3") if p.exists()), None)
    if vo and Path(vo).exists():
        V = fit(load(vo)); has_vo = True; notes.append(f"voice: {Path(vo).name}")
    elif (ad / "vo").is_dir():
        for l in c["script"]:
            f = next((p for p in (ad / "vo").glob(l["id"] + ".*")), None)
            if f:
                x = load(f); i = int(l["at"] / fps * SR); V[i:i + len(x)] += x[:max(0, N - i)]; has_vo = True
                if len(x) / SR > l["dur"] / fps + 0.25:
                    notes.append(f"voice line {l['id']} is {len(x) / SR:.2f} s but its slot is {l['dur'] / fps:.2f} s: re-time the shot, never stretch the voice")
    if has_vo:
        save(V, mx / "_v.wav"); i0, _ = loudness(mx / "_v.wav"); V *= db(-17 - i0); (mx / "_v.wav").unlink()
    # ---- music
    M = np.zeros((N, 2), np.float32); has_music = False; bpm = None; beat_err = []
    music = Path(music) if music else next((p for p in sorted(ad.glob("music.*"))), None)
    if music and Path(music).exists():
        raw = load(music); has_music = True
        cuts = [q["f"] / fps for q in cues if q["type"] in ("scene_cut", "reveal")] + [s["start"] / fps for s in c["shots"][1:] if not any(abs(q["f"] - s["start"]) < 2 for q in cues if q["type"] == "scene_cut")]
        start, bpm, beat_err, bn = beat_start(raw, sorted(cuts), dur)
        notes.append(f"music: {Path(music).name}; " + bn + (f"; tempo {bpm:.1f} bpm" if bpm else "") + (f"; cut-to-beat error {', '.join(str(e) for e in beat_err)} ms" if beat_err else ""))
        M = fit(raw[int(start * SR):])
        t = np.arange(N) / SR
        M *= np.clip((dur - t) / 1.5, 0, 1)[:, None].astype(np.float32)                     # fade over the last 1.5 s
        save(M, mx / "_m.wav"); i0, _ = loudness(mx / "_m.wav"); (mx / "_m.wav").unlink()
        lu = (SP.kb_eases().get("defaults") or {}).get("voice_over_music_lu") or 9.0
        M *= db((-17 - lu + 3 if has_vo else -20) - i0)                                      # 3 dB above the library's gap, then ducked 3-4 dB under speech
        if has_vo:
            env = np.abs(V).max(1); w = int(0.05 * SR); e2 = np.convolve(env, np.ones(w) / w, "same") > db(-38)
            g = np.where(e2, db(-4), 1.0); k = int(0.25 * SR); g = np.convolve(g, np.hanning(k) / np.hanning(k).sum(), "same")
            M *= g[:, None].astype(np.float32)
    BG = V + M
    # ---- effects
    S = np.zeros((N, 2), np.float32); rows = []; last = {}; cache = {}
    def sound(cat):
        e = kit.get(cat)
        if cat == "typing":
            e = typing
        if not e:
            return None, None
        if e["file"] not in cache:
            cache[e["file"]] = load(e["path"])
        return cache[e["file"]], e
    def place(x, t, cat, what):
        i = int(round(t * SR))
        if i < 0:
            x = x[-i:]; i = 0
        x = x[:max(0, N - i)]
        if not len(x):
            return None
        bed = float(np.abs(BG[i:i + max(len(x), int(0.3 * SR))]).max()) if (has_vo or has_music) else 0.0
        peak = min(bed * db(REL.get(cat, -8)), db(-6)) if bed > db(-40) else db(SOLO.get(cat, -18))
        y = x * (peak / max(float(np.abs(x).max()), 1e-6))
        S[i:i + len(x)] += y; cur.append((i, y))
        return 20 * np.log10(peak)
    used = {}; cur = []; parts = []
    pdir = ad / "parts"; pdir.mkdir(exist_ok=True)
    for old_ in pdir.glob("*.wav"):
        old_.unlink()
    for n, q in enumerate(cues):
        cur.clear()
        cat = cmap.get(q["type"], "pop"); x, e = sound(cat)
        if x is None:
            rows.append((q, cat, "(no sound for this kind)", None, None)); continue
        t = q["f"] / fps; lvl = None
        if cat == "typing":
            keys = typing_keys(x, 8); nch = max(1, int(q.get("n") or round(q["dur"] / 2)))
            for k in range(nch):
                lvl = place(pitch(keys[k % len(keys)], 1 + 0.04 * ((k * 7) % 5 - 2)), t + (k + 0.63) * q["dur"] / nch / fps - 0.004, cat, q) or lvl
            what = f"{nch} single key presses cut from {e['file']}"
        elif cat == "riser":
            ln = min(len(x), int(q["dur"] / fps * SR)); seg = fade(x[len(x) - ln:] if len(x) > ln else x, 0.15, 0.02)
            lvl = place(seg, t + q["dur"] / fps - len(seg) / SR, cat, q); what = f"{e['file']} (last {len(seg) / SR:.2f} s, ends on the hit)"
        else:
            rep = n - last.get(cat, (-99, 0))[0] <= 3 and q["f"] - last.get(cat, (0, -999))[1] < 1.5 * fps
            step = (used.get(cat, 0) + 1) % 4 if rep else 0
            used[cat] = step; last[cat] = (n, q["f"])
            f = [1.0, 1.06, 1.12, 0.94][step]; seg = pitch(x, f)
            lead = 2 / fps if cat == "whoosh" else 0.0
            if cat == "whoosh" and q.get("dur"):
                seg = fade(seg[:int(max(0.35, q["dur"] / fps + 0.25) * SR)], 0.004, 0.12)
            lvl = place(fade(seg), t - lead, cat, q); what = e["file"] + (f" at pitch x{f}" if f != 1 else "") + (", 2 frames early" if lead else "")
        rows.append((q, cat, what, lvl, e))
        if cur:                                              # this one effect as its own file, at its level in the mix, so it can be moved or removed by hand
            a = min(i for i, _ in cur); b = max(i + len(y) for i, y in cur); one = np.zeros((b - a, 2), np.float32)
            for i, y in cur:
                one[i - a:i - a + len(y)] += y
            name = f"{len(parts) + 1:02d} f{q['f']:04d} {cat}.wav"; save(one, pdir / name)
            parts.append({"file": name, "start_s": round(a / SR, 4), "frame": q["f"], "kind": cat, "desc": q["desc"]})
    jdump(pdir / "parts.json", parts)
    # ---- mix, level, limit
    for x, name in ((V, "voice"), (M, "music"), (S, "sfx")):
        save(x, mx / f"stem {name}.wav")
    pre = V + M + S; save(pre, mx / "_pre.wav"); i0, p0 = loudness(mx / "_pre.wav")
    gain = (TARGET_LUFS - i0) if (has_vo or has_music) and i0 > -60 else 0.0
    final = mx / "final.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(mx / "_pre.wav"), "-af", f"volume={gain:.2f}dB,alimiter=limit={db(PEAK_DB - 0.5):.3f}:level=false:attack=3:release=60",
                    "-ar", str(SR), "-c:a", "pcm_s24le", str(final)], check=True)
    (mx / "_pre.wav").unlink()
    # ---- mux onto the picture and measure the exported file
    pv = proj / "renders" / f"{slugify(c['name'], 60)} {c['format'].replace(':', 'x')} preview.mp4"; out = None; meas = loudness(final); mono = None
    if pv.exists():
        out = proj / "renders" / f"{slugify(c['name'], 60)} {c['format'].replace(':', 'x')} with sound.mp4"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(pv), "-i", str(final), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af", "apad", "-c:a", "aac", "-b:a", "256k", "-shortest", "-movflags", "+faststart", str(out)], check=True)
        meas = loudness(out)
        r_ = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(out), "-ac", "1", "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True, errors="replace").stderr
        mi = re.findall(r"I:\s+(-?[\d.]+) LUFS", r_); mono = float(mi[-1]) if mi else None
    jdump(ad / "cues.json", [{"t": round(q["f"] / fps, 3), "frame": q["f"], "type": q["type"], "category": cat, "sound": what, "peak_dbfs": None if lvl is None else round(lvl, 1), "desc": q["desc"]} for q, cat, what, lvl, e in rows])
    # ---- the report a person reads
    bed = "voice + music" if has_vo and has_music else "voice only" if has_vo else "music only" if has_music else "no voice and no music yet: effects only"
    L = [f"# Sound: {c['name']}", "", time.strftime("%Y-%m-%d %H:%M"), "", f"Bed: {bed}. {len(rows)} sound effects on {dur:.2f} s ({len(rows) / dur * 60:.0f} per minute; the analysed library's median is "
         f"{(SP.kb_eases().get('defaults') or {}).get('sfx_per_min', 56)}).", ""]
    L += ["- " + n for n in notes]
    L += ["", f"Measured on {'the exported mp4' if out else 'final.wav'}: {meas[0]:.1f} LUFS integrated, true peak {meas[1]:.1f} dBFS" + (f", mono fold-down {mono:.1f} LUFS" if mono is not None else "") + ". "
          + (f"Target {TARGET_LUFS} LUFS, peak under {PEAK_DB} dBFS." if has_vo or has_music else "No loudness target applies to effects alone; add music or voice, then run again."), "",
          "| time | frame | cue | sound | peak (dBFS) | what moves |", "|---|---|---|---|---|---|"]
    for q, cat, what, lvl, e in rows:
        L.append(f"| {tc(q['f'], fps)} | {q['f']} | {q['type']} -> {cat} | {what} | {'' if lvl is None else f'{lvl:.1f}'} | {q['desc']} |")
    L += ["", f"**Every effect is its own file** in `audio/parts/` (`<number> f<frame> <kind>.wav`, at its level in the mix), and its own layer in the After Effects project after `deliver`. "
          "To remove one: `build.py sound <project> --off <frame>[,<frame>]` (it stays off; `--on <frame>` or `--on all` brings it back)."]
    if switched_off:
        L += ["", "Switched off: " + "; ".join(f"{tc(q['f'], fps)} (frame {q['f']}) {q['desc']}" for q in switched_off)]
    if unknown:
        L += ["", "Switched-off frames with no effect on them (check the frame numbers): " + ", ".join(str(f) for f in unknown)]
    if dropped:
        L += ["", f"Left out to keep the density sensible ({len(dropped)}): " + "; ".join(f"{tc(q['f'], fps)} {q['desc']}" for q in dropped[:12])]
    risky = sorted(rows, key=lambda r_: (PRI.get(r_[0]["type"], 9), -(r_[3] or -99)))[:5]
    L += ["", "## Check these by ear (I cannot hear)", ""] + [f"{i + 1}. {tc(q['f'], fps)} (frame {q['f']}): {q['desc']} -> {cat}" for i, (q, cat, what, lvl, e) in enumerate(sorted(risky, key=lambda r_: r_[0]['f']))]
    L += ["", "The kind of each sound is chosen by rule from the kind of move. Swap any of them by editing the cue's `sfx` in the spec (`\"sfx\": \"click\"`, or `false` for none).", "",
          "## Sources", "", "Effects are this project's files in `audio/sfx/` (generated with ElevenLabs, or given by the user)" + (", and the CC0 kit of the `sound-effects` skill where asked for" if bundled else "") + ". Check the terms of each source before publishing.", ""]
    seen = {}
    for q, cat, what, lvl, e in rows:
        if e and e.get("file") not in seen:
            seen[e["file"]] = e; L.append(f"- {e['file']}: {e.get('credit') or e.get('attribution') or ''} ({e.get('license', '')}) {e.get('source_url', '')}")
    if has_music:
        L.append(f"- music: {Path(music).name}: LICENCE NOT CONFIRMED here. Say where the track came from before publishing.")
    (proj / "SOUND.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (ad / "CREDITS.txt").write_text("\n".join(f"{e.get('credit') or e.get('attribution') or e['file']}" for e in seen.values()) + "\n", encoding="utf-8")
    print("\n".join(L[:10 + len(notes)]))
    print(f"... {len(rows)} cues in SOUND.md; mix: {final}" + (f"; video with sound: {out}" if out else ""))
    res = {"lufs": meas[0], "peak": meas[1], "cues": len(rows), "out": str(out) if out else None, "has_vo": has_vo, "has_music": has_music, "music": Path(music).name if has_music else None}
    jdump(mx / "result.json", res)
    return res

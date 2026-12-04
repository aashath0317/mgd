"""Delivery: the master with sound, the other formats, captions, and a QA checklist with the measured checks filled in."""
import subprocess, time
from pathlib import Path
import spec as SP
import scene_links as SL
from mva_common import jload, run as sh, slugify

HERE = Path(__file__).resolve().parent


def _frames(p):
    return int(sh(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v:0", "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", str(p)]).stdout.strip().split(",")[0] or 0)


def _stamp(f, fps, sep):
    s = f / fps; h = int(s // 3600); m = int(s % 3600 // 60); sec = s % 60
    return f"{h:02d}:{m:02d}:{int(sec):02d}{sep}{int(round((sec % 1) * 1000)) % 1000:03d}"


def captions(c, out, name):
    """captions.srt and .vtt from the script lines in the spec (times in frames)."""
    fps = c["fps"]; lines = [l for l in c["script"] if l["text"].strip()]
    srt = "".join(f"{i + 1}\n{_stamp(l['at'], fps, ',')} --> {_stamp(l['at'] + l['dur'], fps, ',')}\n{l['text']}\n\n" for i, l in enumerate(lines))
    vtt = "WEBVTT\n\n" + "".join(f"{_stamp(l['at'], fps, '.')} --> {_stamp(l['at'] + l['dur'], fps, '.')}\n{l['text']}\n\n" for l in lines)
    (out / f"{name}.srt").write_text(srt, encoding="utf-8"); (out / f"{name}.vtt").write_text(vtt, encoding="utf-8")
    return len(lines)


def run(proj):
    import build as B
    import sound as SND
    import aectl
    proj = Path(proj)
    base = SP.compile_project(proj); slug = slugify(base["name"], 60); name = base["name"]
    out = proj / "deliver"; out.mkdir(exist_ok=True)
    fmts = B.formats(proj)
    aep = B.aep_path(proj, base)
    audio = proj / "audio" / "mix" / "final.wav"
    rows = []; notes = []
    extra = [f for f in fmts if f]
    if extra and aectl.have_ae():                              # make sure the project has the other formats' comps (adds what is missing only)
        B.cmd_ae(proj, shots=["(only what is missing)"], fmts=extra)
    for f in fmts:
        c = SP.compile_project(proj, f); tg = c["format"].replace(":", "x")
        pv = proj / "renders" / f"{slug} {tg} preview.mp4"
        if f or not pv.exists() or _frames(pv) != c["frames"]:
            pv = B.cmd_render(proj, None, f, quiet=True)
        dst = out / (f"{name} {tg} master.mp4" if not f else f"{name} {tg}.mp4")
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(pv)] + (["-i", str(audio)] if audio.exists() else []) + ["-map", "0:v"] + (["-map", "1:a", "-af", "apad", "-c:a", "aac", "-b:a", "256k", "-shortest"] if audio.exists() else []) + \
              ["-c:v", "copy", "-movflags", "+faststart", str(dst)]
        subprocess.run(cmd, check=True)
        n = _frames(dst); lu = SND.loudness(dst) if audio.exists() else None
        # a gap in the timestamps (a frame that repeats on playback) shows as a picture track longer than its frames
        st, dsec = [float(v or 0) for v in (sh(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=start_time,duration", "-of", "csv=p=0", str(dst)]).stdout.strip() or "0,0").split(",")[:2]]
        steady = abs(dsec - c["frames"] / c["fps"]) <= 0.5 / c["fps"] and abs(st) <= 0.001
        rows.append({"file": dst.name, "format": c["format"], "size": f"{c['W']}x{c['H']}", "frames": n, "ok_frames": n == c["frames"] and steady, "seconds": round(dsec, 2),
                     "mb": round(dst.stat().st_size / 1e6, 1), "lufs": lu[0] if lu else None, "peak": lu[1] if lu else None})
    ncap = captions(base, out, name)
    src = proj / "renders" / f"source_{base['format'].replace(':', 'x')}.txt"
    if src.exists() and src.read_text(encoding="utf-8").strip() == "prototype":
        notes.append("**The picture was drawn by the browser prototype, not by After Effects.** Timing, layout and eases are the spec's; there is no After Effects project to hand-edit.")
    snd0 = jload(audio.parent / "result.json", {}) or {}
    if audio.exists() and aep.exists() and aectl.have_ae():
        try:
            txt = aectl.run_jsx(HERE / "ae" / "add_audio.jsx", {"lib": str(HERE / "ae" / "lib.jsx").replace("\\", "/"), "aep": str(aep).replace("\\", "/"), "audio": str(audio).replace("\\", "/"),
                                                                    "parts": [dict(p, file=str(audio.parent.parent / "parts" / p["file"]).replace("\\", "/")) for p in (jload(audio.parent.parent / "parts" / "parts.json", []) or [])],
                                                                    "voice": str(audio.parent / "stem voice.wav").replace("\\", "/") if snd0.get("has_vo") else None,
                                                                    "music": str(audio.parent / "stem music.wav").replace("\\", "/") if snd0.get("has_music") else None},
                                log=proj / "ae" / "audio-log.txt", quiet=True)
            notes.append("The sound is in the After Effects project in each MAIN comp: one layer per effect (`AUDIO sfx ...`), `AUDIO voice`, `AUDIO music`, and the finished mix as `AUDIO mix` (muted). Delete or move any effect layer by hand." if "ERROR" not in txt and "ABORT" not in txt else "The mix was not added to the After Effects project: " + txt.strip().splitlines()[0])
        except Exception as e:
            notes.append(f"The mix was not added to the After Effects project ({e}).")
    # ---- QA checklist: measured lines are filled in, the rest is for a person
    placed = SP.placed_assets(proj)
    slots = base["slots"]; missing = [S["name"] for sid, S in slots.items() if sid not in placed]
    warn = [f"{slots[sid]['name']}: {w}" for sid, m in placed.items() if sid in slots for w in m.get("warnings", [])]
    ver = jload(proj / "verify" / f"result_{base['format'].replace(':', 'x')}.json") or {}
    snd = jload(proj / "audio" / "mix" / "result.json") or {}
    tick = lambda ok: "[x]" if ok else "[ ]"
    L = [f"# QA: {name}", "", time.strftime("%Y-%m-%d %H:%M"), "", "## Files", "", "| file | format | size | frames | seconds | MB | loudness (LUFS) | true peak (dBFS) |", "|---|---|---|---|---|---|---|---|"]
    for r_ in rows:
        L.append(f"| {r_['file']} | {r_['format']} | {r_['size']} | {r_['frames']}{'' if r_['ok_frames'] else ' (WRONG: frame count, start or length differs from the spec)'} | {r_['seconds']} | {r_['mb']} | {'' if r_['lufs'] is None else r_['lufs']} | {'' if r_['peak'] is None else r_['peak']} |")
    L += ["", f"Captions: `{name}.srt` and `.vtt`, {ncap} line(s), from the script lines in the spec."] + [""] + notes
    L += ["", "## Measured", "",
          f"- {tick(all(r_['ok_frames'] for r_ in rows))} Every file has exactly the frames of its spec, and its picture starts at 0 in step with the sound.",
          f"- {tick(all(l['ok'] for l in base.get('links') or []) and sum(1 for l in base.get('links') or [] if l['content']) >= SL.content_need(base)[0])} Every scene change is linked to the next scene"
          + (f" ({sum(1 for l in base['links'] if l['content'])} of {len(base['links'])} carry content, {sum(1 for l in base['links'] if l['motion'] and not l['content'])} by motion only, "
             f"{sum(1 for l in base['links'] if l['declared_none'])} left unlinked on purpose)." if base.get("links") else " (one shot: nothing to link)."),
          f"- {tick(bool(ver) and ver.get('values', {}).get('outside') == 0)} Keyframes and eases in After Effects match the spec" + (f" ({ver['values']['checked']} properties checked, {ver['values']['outside']} outside limits)." if ver else " (verify has not been run)."),
          f"- {tick(bool(ver.get('picture', {}).get('ok')))} Render matches the prototype" + (f" (median difference {ver['picture']['diff_median_pct']} %, timing {ver['picture']['lag_frames']} frames apart)." if ver.get("picture") else " (no picture check yet)."),
          f"- {tick(not missing)} Every asset slot has a real image" + (f". Still placeholders: {', '.join(missing)}." if missing else "."),
          f"- {tick(not warn)} No warnings on the placed images" + ("." if not warn else ": " + "; ".join(warn) + "."),
          f"- {tick(audio.exists())} Sound mix present" + ("." if audio.exists() else " (run `build.py sound`)."),
          f"- {tick(bool(snd.get('has_vo')))} Voice in the mix" + ("." if snd.get("has_vo") else " (none yet, or the video is music-led)."),
          f"- {tick(bool(snd.get('has_music')))} Music in the mix" + (f" ({snd.get('music')}). Confirm its licence by hand." if snd.get("has_music") else " (none yet)."),
          f"- {tick(all(r_['lufs'] is not None and -17.5 <= r_['lufs'] <= -14 and r_['peak'] <= -1 for r_ in rows))} Loudness near -16 LUFS and true peak under -1 dBFS.",
          f"- {tick(not base['warnings'])} No spec warnings" + ("." if not base["warnings"] else ": " + "; ".join(base["warnings"][:6]) + "."),
          "", "## For a person to check", "",
          "- [ ] Watch each file once at full size, start to finish. Nothing pops, nothing is cut off at the edges.",
          "- [ ] In the tall and square files every line of text is inside the frame and big enough to read on a phone.",
          "- [ ] Listen with headphones to the five moments listed in SOUND.md. No sound covers a word.",
          "- [ ] Logo, product screens and photos are the real, approved files, and you have the right to use every photo.",
          "- [ ] Spelling of the product name, the web address and the call to action.",
          "- [ ] Captions read correctly and match the voice.",
          "- [ ] The first 3 seconds make sense with the sound off."]
    (out / "QA.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L[:len(rows) + 24]))
    print(f"\ndelivery folder: {out}")
    return rows

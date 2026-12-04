"""gen_audio.py: voice and sound effects for a project, generated with ElevenLabs. Standard library and ffmpeg only.

  build.py voices [<search>]                 the voices on the account (name, id, labels)
  build.py voice <project> --voice <id> [--model <id>] [--lines L1,L3] [--take b]
                                             one clip per script line -> audio/vo/<line id>.mp3
  build.py sfx <project> [--only whoosh,pop] one effect per kind the video's cues need -> audio/sfx/<kind>.wav

The key is read from the environment variable ELEVENLABS_API_KEY, which the user sets. It is never printed or written.
Every call uses the user's ElevenLabs credits: say what will be generated before running, and generate once.
Files that exist are kept. To make one again, delete it (or change its prompt in audio/sfx/prompts.json) and run again.
"""
import json, os, subprocess, sys, urllib.error, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import spec as SP
from mva_common import jdump, jload, log

API = "https://api.elevenlabs.io"
MODELS = ["eleven_v4", "eleven_v3", "eleven_multilingual_v2", "eleven_turbo_v2_5"]     # first one the account offers is used
# Concrete, literal prompts work; vague ones ("subtle tap") come back silent. (kind: [prompt, seconds])
PROMPTS = {
    "whoosh": ["Short fast whoosh sound effect, soft air swish passing by, clean, dry, no music", 0.7],
    "pop": ["Single soft bubble pop sound effect, short and round, clean user interface sound, dry", 0.5],
    "click": ["Single computer mouse click sound effect, crisp and close, dry", 0.5],
    "tick": ["Single small light switch click sound effect, short and crisp, close, dry", 0.5],
    "impact": ["Soft deep impact hit sound effect, warm low thump with a short tail, modern logo reveal, no music", 1.5],
    "riser": ["Smooth rising whoosh riser sound effect, air building up steadily to a peak, then stops, no music", 1.6],
    "typing": ["Keyboard typing sound effect, ten separate key presses on a quiet laptop keyboard, close and dry", 2.5],
    "glitch": ["Short digital glitch sound effect, quick data stutter, clean, dry", 0.6],
}


# Very small sounds tend to come back silent. Such a kind is then made from another generated one (source, pitch factor): no further credits.
DERIVE = {"tick": ("click", 1.5)}


def key():
    k = os.environ.get("ELEVENLABS_API_KEY")
    if not k:
        raise SystemExit("ELEVENLABS_API_KEY is not set on this PC. The user sets it themselves (Windows: `setx ELEVENLABS_API_KEY \"...\"` in their own terminal, "
                         "then a new session). Or the user gives the files: voice as audio/vo.wav or audio/vo/<line id>.wav, effects as audio/sfx/<kind>.wav.")
    return k


def call(path, body=None, accept="application/json"):
    req = urllib.request.Request(API + path, data=None if body is None else json.dumps(body).encode("utf-8"),
                                 headers={"xi-api-key": key(), "accept": accept, "content-type": "application/json"}, method="GET" if body is None else "POST")
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        try:
            d = json.loads(e.read().decode("utf-8", "replace")).get("detail")
            msg = d.get("message") if isinstance(d, dict) else str(d)
        except Exception:
            msg = ""
        raise SystemExit(f"ElevenLabs refused the request ({e.code}): {msg or e.reason}")
    except urllib.error.URLError as e:
        raise SystemExit(f"could not reach ElevenLabs: {e.reason}")


def seconds(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)], capture_output=True, text=True).stdout.strip()
    try:
        return float(r or 0)
    except ValueError:                       # "N/A": an empty file
        return 0.0


def peak_db(p):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(p), "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True, errors="replace").stderr
    import re
    m = re.findall(r"max_volume:\s*(-?[\d.]+) dB", r)
    return float(m[-1]) if m else -99.0


def cmd_voices(search=None):
    vs = json.loads(call("/v1/voices"))["voices"]
    for v in sorted(vs, key=lambda v: v["name"].lower()):
        lab = v.get("labels") or {}
        line = f"{v['name']:28s} {v['voice_id']}  {v.get('category', '')}  " + ", ".join(str(lab[k]) for k in ("gender", "age", "accent", "description", "use_case") if lab.get(k))
        if not search or search.lower() in line.lower():
            print(line)
    print(f"{len(vs)} voices on the account. Test two of them on one line before the full run: `build.py voice <project> --voice <id> --lines L1 --take a`.")


def pick_model(want=None):
    if want:
        return want
    have = {m["model_id"] for m in json.loads(call("/v1/models")) if m.get("can_do_text_to_speech", True)}
    return next((m for m in MODELS if m in have), None) or "eleven_multilingual_v2"


def cmd_voice(proj, voice, model=None, lines=None, take=None):
    """One clip per script line, so each can sit on its own beat. Lines that run longer than their slot are reported: re-time the shot, never stretch a voice."""
    if not voice:
        raise SystemExit("name the voice: `--voice <id>` (see `build.py voices`). The voice is the user's choice: offer two on one line first.")
    c = SP.compile_project(proj); fps = c["fps"]; out = Path(proj) / "audio" / "vo"; out.mkdir(parents=True, exist_ok=True)
    model = pick_model(model); todo = [l for l in c["script"] if l["text"].strip() and (not lines or l["id"] in lines)]
    print(f"voice {voice}, model {model}: {len(todo)} line(s), {sum(len(l['text']) for l in todo)} characters")
    rows = []
    for l in todo:
        p = out / (f"{l['id']}{'_' + take if take else ''}.mp3")
        if not p.exists():
            p.write_bytes(call(f"/v1/text-to-speech/{voice}?output_format=mp3_44100_128", {"text": l["text"], "model_id": model}, accept="audio/mpeg"))
        s = seconds(p); slot = l["dur"] / fps
        rows.append({"id": l["id"], "file": p.name, "seconds": round(s, 2), "slot_s": round(slot, 2), "fits": s <= slot + 0.25, "words": len(l["text"].split())})
        print(f"  {l['id']:5s} {s:5.2f} s in a slot of {slot:5.2f} s" + ("" if s <= slot + 0.25 else f"   <- {s - slot:.2f} s too long: lengthen the shot or shorten the line") + f"   {p.name}")
    if not take:
        jdump(out / "voice.json", {"voice": voice, "model": model, "service": "ElevenLabs", "lines": rows})
    else:
        print("a test take: files named <line>_<take>.mp3 are not used by the mix. Let the user listen and choose.")
    return rows


def cmd_sfx(proj, only=None):
    """The effect kinds the cue list needs, one file each, with silence before the sound cut off so it starts on its frame."""
    import sound as SND
    c = SP.compile_project(proj); cues, _ = SND.plan(c)
    need = sorted({SND.CMAP.get(q["type"], "pop") for q in cues})
    d = Path(proj) / "audio" / "sfx"; (d / "_raw").mkdir(parents=True, exist_ok=True)
    pf = d / "prompts.json"; prompts = jload(pf) or {}
    for k in need:
        prompts.setdefault(k, PROMPTS.get(k, [f"{k} sound effect, short, clean, dry", 0.8]))
    jdump(pf, prompts)
    src = jload(d / "source.json", {}) or {}
    print(f"effects needed by the {len(cues)} cues: {', '.join(need)}")
    for k in need:
        if only and k not in only:
            continue
        wav = d / f"{k}.wav"; text, dur = prompts[k]
        if wav.exists() and (src.get(wav.name) or {}).get("prompt") in (None, text):
            print(f"  {k:8s} kept ({wav.name})"); continue
        raw = d / "_raw" / f"{k}.mp3"
        raw.write_bytes(call("/v1/sound-generation?output_format=mp3_44100_128", {"text": text, "duration_seconds": max(0.5, float(dur)), "prompt_influence": 0.6}, accept="audio/mpeg"))
        keep_all = k in ("typing", "riser")                # their timing is inside the take
        af = "areverse,silenceremove=start_periods=1:start_threshold=-50dB,areverse" + ("" if keep_all else ",silenceremove=start_periods=1:start_threshold=-42dB")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-af", af, "-ar", "48000", "-ac", "2", "-c:a", "pcm_s24le", str(wav)], check=True)
        s, pk = seconds(wav), peak_db(wav)
        bad = s < 0.05 or pk < -30
        src[wav.name] = {"credit": "generated with ElevenLabs sound effects", "license": "ElevenLabs terms of the user's plan", "prompt": text}
        print(f"  {k:8s} {s:4.2f} s, peak {pk:5.1f} dB" + ("   <- silent or too quiet: change its prompt in audio/sfx/prompts.json and run again" if bad else ""))
        if bad:
            wav.unlink(missing_ok=True); src.pop(wav.name, None)
            base, f = DERIVE.get(k, (None, 1))
            if base and (d / f"{base}.wav").exists():
                subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(d / f"{base}.wav"), "-af", f"asetrate={int(48000 * f)},aresample=48000", "-c:a", "pcm_s24le", str(wav)], check=True)
                src[wav.name] = {"credit": f"made from the generated {base} (ElevenLabs), pitched up x{f}", "license": "ElevenLabs terms of the user's plan", "prompt": text}
                print(f"  {k:8s} made from {base}.wav pitched up x{f} instead ({seconds(wav):.2f} s)")
        jdump(d / "source.json", src)
    print(f"effects folder: {d}  (a file the user puts there under the same name is used instead; delete a file to make it again)")

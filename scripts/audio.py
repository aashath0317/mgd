"""Sound: split voice from the rest (Demucs), find the beat grid, find sound effects and what kind they are,
measure loudness, music ducking under the voice, panning, silences and drops.

Nothing here is judged by ear. Sound effects are whatever does not repeat with the music (nearest-neighbour
filtering of the spectrogram), so a track that never repeats lowers the confidence, and the result says so."""
import math, os, re, subprocess, tempfile
from pathlib import Path
import numpy as np
from scipy import signal
from mva_common import WORK, r, log, runs

SR = 44100
HOP_S = 0.02
_demucs = None


def separate(x):
    """x: (n, 2) float32 at 44.1 kHz -> {'vocals', 'drums', 'bass', 'other'} each (n, 2). Needs PyTorch + Demucs."""
    import torch
    from demucs.pretrained import get_model
    from demucs.apply import apply_model
    global _demucs
    if _demucs is None:
        _demucs = get_model("htdemucs"); _demucs.eval()
    model = _demucs
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    wav = torch.from_numpy(np.ascontiguousarray(x.T))
    ref = wav.mean(0)
    mu, sd = ref.mean(), ref.std() + 1e-8
    with torch.no_grad():
        out = apply_model(model, ((wav - mu) / sd)[None].to(dev), device=dev, shifts=0, split=True, overlap=0.25, progress=False)[0]
    out = (out * sd + mu).cpu().numpy()
    if dev == "cuda":
        torch.cuda.empty_cache()
    return {name: out[i].T for i, name in enumerate(model.sources)}


def db(x):
    return 20 * np.log10(np.maximum(x, 1e-7))


def envelope(x, hop=int(SR * HOP_S), win=None):
    """RMS level in dBFS every 20 ms."""
    m = x.mean(axis=1) if x.ndim == 2 else x
    win = win or 2 * hop
    n = max(1, (len(m) - win) // hop + 1)
    sq = np.concatenate([[0.0], np.cumsum(m.astype(np.float64) ** 2)])
    idx = np.arange(n) * hop
    return db(np.sqrt((sq[idx + win] - sq[idx]) / win))


def loudness(x, tmp_name="lufs"):
    """Integrated loudness (LUFS), loudness range and true peak, from ffmpeg's ebur128."""
    import soundfile as sf
    tmp = WORK / "tmp"; tmp.mkdir(parents=True, exist_ok=True)
    p = tmp / f"{tmp_name}_{os.getpid()}.wav"
    sf.write(str(p), x, SR)
    out = subprocess.run(["ffmpeg", "-nostats", "-hide_banner", "-i", str(p), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True, errors="replace").stderr
    p.unlink(missing_ok=True)
    tail = out[out.rfind("Summary:"):] if "Summary:" in out else out[-600:]
    def grab(pat):
        m = re.search(pat, tail)
        return float(m.group(1)) if m else None
    return {"lufs": grab(r"I:\s+(-?[\d.]+) LUFS"), "range_lu": grab(r"LRA:\s+(-?[\d.]+) LU"), "true_peak_dbfs": grab(r"Peak:\s+(-?[\d.]+) dBFS")}


def beat_grid(music):
    """Tempo and beat times, checked against the kick drum (librosa sometimes locks onto the off-beat)."""
    import librosa
    y = music.mean(axis=1).astype(np.float32)
    if np.sqrt((y ** 2).mean()) < 1e-4:
        return {"bpm": None, "beats": [], "note": "no music"}
    tempo, beats = librosa.beat.beat_track(y=y, sr=SR, units="time", hop_length=512)
    tempo = float(np.atleast_1d(tempo)[0])
    beats = np.asarray(beats, float)
    out = {"bpm": r(tempo, 1), "shifted_ms": 0.0}
    if len(beats) >= 8:
        sos = signal.butter(4, 120, "low", fs=SR, output="sos")
        low = signal.sosfiltfilt(sos, y)
        env = librosa.onset.onset_strength(y=low.astype(np.float32), sr=SR, hop_length=256)
        pk = librosa.util.peak_pick(env, pre_max=6, post_max=6, pre_avg=20, post_avg=20, delta=float(env.max()) * 0.15, wait=20)
        kt = pk * 256 / SR
        if len(kt) >= 6:
            off = np.array([kt[np.argmin(np.abs(kt - b))] - b for b in beats])
            period = 60.0 / tempo
            off = off[np.abs(off) < period / 2]
            if len(off) >= 6:
                med = float(np.median(off)); mad = float(np.median(np.abs(off - med)))
                out["kick_offset_ms"] = r(med * 1000, 1); out["kick_spread_ms"] = r(mad * 1000, 1)
                # kicks that do not sit on the grid = the tempo or the grid is unsure (or the music has no steady kick)
                out["confidence"] = "high" if mad < 0.025 else "medium" if mad < 0.05 else "low"
                if abs(med) > 0.03 and mad < 0.04:
                    beats = beats + med; out["shifted_ms"] = r(med * 1000, 1)
                iv = np.diff(beats)
                out["bpm_from_grid"] = r(60.0 / float(np.median(iv)), 2)
    if len(beats) >= 4:                                     # carry the grid to both ends of the track
        period = float(np.median(np.diff(beats)))
        head = np.arange(beats[0] - period, -1e-6, -period)[::-1]
        tail = np.arange(beats[-1] + period, len(y) / SR, period)
        beats = np.concatenate([head, beats, tail])
    out["beats"] = [r(b, 3) for b in beats]
    return out


SFX_LIB = Path.home() / ".claude" / "skills" / "sound-effects" / "sfx"
SFX_GROUPS = {"click": "click / tick", "tick": "click / tick", "ui-blip": "blip (UI)", "pop": "pop", "ding": "chime / ding", "whoosh": "whoosh",
              "transition": "whoosh / transition", "riser": "riser / build", "impact": "impact / boom", "glitch": "glitch"}
_ref = None


def _shape(blk, ft, freqs):
    """Numbers that describe one sound's shape: length, attack, brightness, how tonal, how much bass, pitch movement."""
    blk = blk + 1e-9
    e = np.sqrt((blk ** 2).sum(axis=0))
    pk = int(np.argmax(e))
    spec = blk.mean(axis=1)
    cen = (freqs[:, None] * blk).sum(axis=0) / blk.sum(axis=0)
    c0 = float(np.median(cen))
    bw = float(np.sqrt(((freqs - c0) ** 2 * spec).sum() / spec.sum()))
    conc = float(np.sort(spec)[::-1][:20].sum() / spec.sum())
    low = float(spec[freqs < 150].sum() / spec.sum())
    slope = float(np.polyfit(np.arange(len(cen)), cen, 1)[0] / ft) if len(cen) >= 3 else 0.0
    d = len(e) * ft
    return [math.log(max(d, 0.01)), math.log(max(pk * ft, 0.005)), pk / max(len(e) - 1, 1), math.log(max(c0, 50)), math.log(max(bw, 50)), conc, low,
            float(np.sign(slope) * math.log1p(abs(slope) / 500))]


def _reference():
    """Shape numbers for the labelled sound effects that ship with the sound-effects skill (about 100 real sounds).
    The six 'kit' sounds are left out, so the calibration clip, which uses them, is an honest test."""
    global _ref
    if _ref is not None:
        return _ref
    cache = WORK / "models" / "sfx_reference.json"
    if cache.exists():
        import json
        _ref = json.loads(cache.read_text())
        return _ref
    import hashlib, json, librosa
    if not SFX_LIB.exists():
        _ref = {"X": [], "y": []}
        return _ref
    kit = {hashlib.md5(p.read_bytes()).hexdigest() for p in (SFX_LIB / "kit").glob("*.ogg")} if (SFX_LIB / "kit").exists() else set()
    X, y = [], []
    freqs = librosa.fft_frequencies(sr=SR, n_fft=2048)
    for cat, label in SFX_GROUPS.items():
        for p in sorted((SFX_LIB / cat).glob("*.ogg")):
            if hashlib.md5(p.read_bytes()).hexdigest() in kit:
                continue
            raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True).stdout
            w = np.frombuffer(raw, np.float32)
            if len(w) < 2048:
                continue
            S_, _ = librosa.magphase(librosa.stft(np.concatenate([np.zeros(4096, np.float32), w, np.zeros(4096, np.float32)]), n_fft=2048, hop_length=512))
            e = np.sqrt((S_ ** 2).sum(axis=0)); pk = int(np.argmax(e))
            st = pk
            while st > 0 and e[st - 1] > 0.1 * e[pk]:
                st -= 1
            en = pk
            while en < len(e) - 1 and e[en + 1] > 0.2 * e[pk]:
                en += 1
            X.append(_shape(S_[:, st:en + 1], 512 / SR, freqs)); y.append(label)
    _ref = {"X": X, "y": y}
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(_ref))
    return _ref


def _classify(feat):
    """Nearest labelled sounds by shape. Returns (label, share of the 5 nearest that agree, second label)."""
    ref = _reference()
    if len(ref["X"]) < 20:
        return None
    X = np.array(ref["X"]); mu, sd = X.mean(axis=0), X.std(axis=0) + 1e-6
    d = np.linalg.norm((X - mu) / sd - (np.array(feat) - mu) / sd, axis=1)
    idx = np.argsort(d)[:5]
    votes = {}
    for i in idx:
        votes[ref["y"][i]] = votes.get(ref["y"][i], 0) + 1.0 / (d[i] + 0.3)
    rank = sorted(votes.items(), key=lambda kv: -kv[1])
    return rank[0][0], rank[0][1] / sum(votes.values()), rank[1][0] if len(rank) > 1 else None


def sfx(rest, beat=None):
    """Sound effects in the non-voice audio: whatever does not repeat with the music, with a class guess.
    The music is modelled as the median of each moment's most similar other moments (it repeats, effects do not)."""
    import librosa
    y = rest.mean(axis=1).astype(np.float32)
    dur = len(y) / SR
    hop = 512 if dur < 240 else 1024
    S, _ = librosa.magphase(librosa.stft(y, n_fft=2048, hop_length=hop))
    if S.shape[1] < 40:
        return {"hits": [], "runs": [], "confidence": "low", "note": "too short"}
    ft = hop / SR
    Sf = librosa.decompose.nn_filter(S, aggregate=np.median, metric="cosine", width=int(1.0 / ft), k=max(3, min(9, int(dur / 6))))
    Sf = np.minimum(S, Sf)
    fg = librosa.util.softmask(S - Sf, 4 * Sf, power=2) * S
    share = float((fg ** 2).sum() / max((S ** 2).sum(), 1e-9))
    e_fg = np.sqrt((fg ** 2).sum(axis=0)); e_bg = np.sqrt((Sf ** 2).sum(axis=0))
    freqs = librosa.fft_frequencies(sr=SR, n_fft=2048)
    L, R = rest[:, 0].astype(np.float64), rest[:, 1].astype(np.float64)
    logF = np.log1p(fg)
    period = None
    if beat and beat.get("beats") and len(beat["beats"]) > 4:
        period = float(np.median(np.diff(beat["beats"])))
    peak_all = float(np.percentile(e_fg, 99.9)) or 1.0
    floor = float(np.median(e_fg))
    lo, hi = max(0.03 * peak_all, 4 * floor), max(0.06 * peak_all, 8 * floor)
    # candidate hits: stretches where the non-repeating part stands above its floor, split at deep valleys
    cands = []
    for a0, b0 in runs(e_fg > lo):
        seg = e_fg[a0:b0 + 1]
        if seg.max() < hi:
            continue
        cuts = [0]
        for q in range(1, len(seg) - 1):
            if seg[q] <= seg[q - 1] and seg[q] < seg[q + 1] and seg[q] < 0.3 * min(seg[cuts[-1]:q + 1].max(), seg[q:].max()):
                cuts.append(q)
        cuts.append(len(seg))
        for c in range(len(cuts) - 1):
            if seg[cuts[c]:cuts[c + 1]].max() >= hi:
                cands.append((a0 + cuts[c], a0 + cuts[c + 1] - 1))
    hits, dropped = [], []
    for a0, b0 in cands:
        pk = a0 + int(np.argmax(e_fg[a0:b0 + 1]))
        amp = float(e_fg[pk])
        st = pk
        while st > a0 and e_fg[st - 1] > 0.1 * amp:             # audible start: back to 10 % of its peak
            st -= 1
        end = pk
        while end < b0 and e_fg[end + 1] > 0.2 * amp:
            end += 1
        d = (end - st + 1) * ft
        prom = float(db(amp) - db(max(float(np.median(e_bg[st:end + 1])), 1e-7)))
        if prom < -6.0:
            dropped.append((r(st * ft, 2), f"under the music by {-prom:.0f} dB")); continue
        if period:                                               # the same sound one or two beats or bars away = music
            wn = max(2, int(0.12 / ft))
            v0 = logF[:, st:min(S.shape[1], st + wn)].mean(axis=1)
            na = float(np.linalg.norm(v0)) + 1e-9
            same = 0
            for mult in (-8, -4, -2, -1, 1, 2, 4, 8):
                q = st + int(round(mult * period / ft))
                if 0 <= q < S.shape[1] - wn:
                    v1 = logF[:, max(0, q - 1):q + wn + 1].mean(axis=1)
                    nb = float(np.linalg.norm(v1)) + 1e-9
                    if float((v0 * v1).sum() / (na * nb)) > 0.9 and nb > 0.5 * na:
                        same += 1
            if same >= 2:
                dropped.append((r(st * ft, 2), f"repeats with the beat ({same}x)")); continue
        blk = fg[:, st:end + 1] + 1e-9
        spec = blk.mean(axis=1)
        cen = (freqs[:, None] * blk).sum(axis=0) / blk.sum(axis=0)
        conc = float(np.sort(spec)[::-1][:20].sum() / spec.sum())      # energy in the strongest 2 % of bins: high = tonal, low = noise-like
        low = float(spec[freqs < 150].sum() / spec.sum())
        s0, s1 = int(st * hop), int(min(len(L), (end + 1) * hop))
        l_, r_ = float(np.sqrt((L[s0:s1] ** 2).mean() + 1e-12)), float(np.sqrt((R[s0:s1] ** 2).mean() + 1e-12))
        slope = float(np.polyfit(np.arange(len(cen)), cen, 1)[0] / ft) if len(cen) >= 3 else 0.0
        attack = (pk - st) * ft
        c0 = float(np.median(cen))
        if d > 0.6 and attack > 0.6 * d:
            kind = "riser / build"
        elif low > 0.35 and d > 0.15:
            kind = "impact / boom"
        elif d < 0.1:
            kind = "click / tick"
        elif d < 0.25 and attack < 0.06:
            kind = "pop / thud" if c0 < 2200 else "tick / blip"
        elif conc < 0.4 and d <= 1.8:
            kind = "whoosh / swoosh"
        elif conc > 0.6 and c0 > 1000 and d > 0.25:
            kind = "chime / ding"
        else:
            kind = "whoosh / sweep" if attack >= 0.06 else "hit"
        rule = kind
        cls = _classify(_shape(fg[:, st:end + 1], ft, freqs))
        if cls:
            kind = cls[0]
        if hits and st * ft - hits[-1]["t"] < 0.15 and amp / peak_all < hits[-1]["strength"]:     # tail of the previous sound, not a new one
            hits[-1]["dur_ms"] = r((end * ft - hits[-1]["t"]) * 1000 + ft * 1000, 0)
            continue
        hits.append({"t": r(st * ft, 3), "peak_t": r(pk * ft, 3), "dur_ms": r(d * 1000, 0), "attack_ms": r(attack * 1000, 0), "kind": kind,
                     "kind_agreement": r(cls[1], 2) if cls else None, "kind_second": cls[2] if cls else None, "kind_by_rule": rule,
                     "strength": r(min(1.0, amp / peak_all), 2), "over_music_db": r(prom, 1), "centroid_hz": r(c0, 0),
                     "pitch_move": "rising" if slope > 1500 else "falling" if slope < -1500 else "flat",
                     "tonal": r(conc, 2), "low_share": r(low, 2), "pan": r((r_ - l_) / (r_ + l_), 2)})
    ts = np.array([h["t"] for h in hits if h["dur_ms"] < 250])
    groups = []
    if len(ts) >= 4:
        gap = np.diff(ts)
        s_ = 0
        for q in range(len(gap) + 1):
            if q == len(gap) or gap[q] > 0.3:
                if q - s_ + 1 >= 4:
                    groups.append({"t": r(ts[s_], 3), "end": r(ts[q], 3), "count": int(q - s_ + 1), "per_second": r((q - s_) / max(ts[q] - ts[s_], 1e-3), 1), "kind": "typing / ticking run"})
                s_ = q + 1
    per_min = len(hits) / max(dur / 60, 0.1)
    conf = "high" if share < 0.25 and dur > 12 and per_min < 90 else "medium" if share < 0.45 and per_min < 150 else "low"
    return {"hits": hits, "runs": groups, "non_repeating_share": r(share, 2), "hits_per_minute": r(per_min, 0), "confidence": conf, "dropped": dropped[:200],
            "note": None if conf != "low" else "the music does not repeat enough to tell it apart from effects: many 'hits' may be music"}


def analyse(path_audio, want_stems=True):
    """path_audio: (n, 2) float32. Returns the measurements plus the stems for speech and the timeline."""
    x = path_audio
    out = {"duration_s": r(len(x) / SR, 2)}
    out["mix"] = loudness(x, "mix")
    stems = None
    if want_stems:
        try:
            stems = separate(x)
        except Exception as ex:
            log("  Demucs failed, continuing without stems:", repr(ex)[:120])
            out["stems_error"] = repr(ex)[:200]
    if stems:
        vo = stems["vocals"]; rest = stems["drums"] + stems["bass"] + stems["other"]
    else:
        vo = np.zeros_like(x); rest = x
    env_mix, env_vo, env_rest = envelope(x), envelope(vo), envelope(rest)
    n = min(len(env_mix), len(env_vo), len(env_rest))
    env_mix, env_vo, env_rest = env_mix[:n], env_vo[:n], env_rest[:n]
    # voice activity: the voice stem is clearly present
    act = signal.medfilt((env_vo > max(-45.0, float(np.percentile(env_vo, 95)) - 28)).astype(float), 11) > 0.5
    segs = [(s, e) for s, e in runs(act) if (e - s + 1) * HOP_S >= 0.25]
    merged = []
    for s, e in segs:
        if merged and (s - merged[-1][1]) * HOP_S < 0.35:
            merged[-1] = (merged[-1][0], e)
        else:
            merged.append((s, e))
    vo_share = sum(e - s + 1 for s, e in merged) / max(n, 1)
    out["voice"] = {"present": bool(vo_share > 0.04 and stems is not None), "active_share": r(vo_share, 3),
                    "segments": [[r(s * HOP_S, 2), r((e + 1) * HOP_S, 2)] for s, e in merged]}
    if stems:
        out["voice"]["loudness"] = loudness(vo, "vo") if vo_share > 0.04 else None
        out["music_and_effects"] = loudness(rest, "rest")
    # ducking: music level while the voice speaks against just before / after
    duck = None
    if stems and vo_share > 0.04 and vo_share < 0.97:
        on = np.zeros(n, bool)
        for s, e in merged:
            on[s:e + 1] = True
        near = np.zeros(n, bool)
        k = int(1.5 / HOP_S)
        for s, e in merged:
            near[max(0, s - k):s] = True; near[e + 1:e + 1 + k] = True
        near &= ~on
        loud = env_rest > -55
        if (on & loud).sum() > 20 and (near & loud).sum() > 20:
            dip = float(np.median(env_rest[on & loud]) - np.median(env_rest[near & loud]))
            duck = {"music_under_voice_db": r(dip, 1), "music_level_with_voice_db": r(float(np.median(env_rest[on & loud])), 1),
                    "music_level_without_voice_db": r(float(np.median(env_rest[near & loud])), 1)}
            w = int(0.6 / HOP_S)
            starts = [s for i, (s, e) in enumerate(merged) if s > w and (i == 0 or (s - merged[i - 1][1]) * HOP_S > 0.8) and s + w < n]
            ends = [e for i, (s, e) in enumerate(merged) if e + w < n and (i == len(merged) - 1 or (merged[i + 1][0] - e) * HOP_S > 0.8) and e > w]
            def ramp(points, sign):
                if len(points) < 1 or abs(dip) < 2:
                    return None
                c = np.mean([env_rest[p - w:p + w] for p in points], axis=0)
                lo, hi = (np.median(c[-w // 2:]), np.median(c[: w // 2])) if sign < 0 else (np.median(c[: w // 2]), np.median(c[-w // 2:]))
                if abs(hi - lo) < 2:
                    return None
                p10, p90 = lo + 0.1 * (hi - lo), lo + 0.9 * (hi - lo)
                xs = np.where((c - p10) * (c - p90) < 0)[0]
                return r(len(xs) * HOP_S * 1000, 0) if len(xs) else None
            duck["attack_ms"] = ramp(starts, -1); duck["release_ms"] = ramp(ends, +1)
            duck["note"] = "the voice stem leaks a little into the music stem, so the real dip is at least this deep"
    out["ducking"] = duck
    out["beat"] = beat_grid(rest)
    out["sfx"] = sfx(rest, out["beat"])
    # silences and drops
    quiet = env_mix < -50
    out["silences"] = [[r(s * HOP_S, 2), r((e - s + 1) * HOP_S, 2)] for s, e in runs(quiet) if (e - s + 1) * HOP_S >= 0.2 and s * HOP_S > 0.1 and (e + 2) < n]
    sm = np.convolve(env_rest, np.ones(25) / 25, mode="same")
    ref = np.array([np.median(sm[max(0, i - 150):i + 1]) for i in range(len(sm))])
    drop = (ref - sm > 12) & (ref > -40)
    out["music_drops"] = [[r(s * HOP_S, 2), r((e - s + 1) * HOP_S, 2)] for s, e in runs(drop) if 0.15 <= (e - s + 1) * HOP_S <= 4 and s * HOP_S > 0.5]
    step = int(1.0 / HOP_S)
    out["energy_per_second_db"] = [r(float(np.mean(env_rest[i:i + step])), 1) for i in range(0, n, step)]
    k = 3 if n > 6 * step else 1
    e3 = out["energy_per_second_db"]
    out["energy_shape"] = {"start_db": r(float(np.mean(e3[:k])), 1), "middle_db": r(float(np.mean(e3[len(e3) // 2 - 1:len(e3) // 2 + k])), 1), "end_db": r(float(np.mean(e3[-k:])), 1),
                           "loudest_second": int(np.argmax(e3)) if e3 else None}
    tl = {"hop_s": HOP_S * 3, "rms_db": [float(v) for v in env_mix[::3]], "vo_db": [float(v) for v in env_vo[::3]] if stems else None,
          "music_db": [float(v) for v in env_rest[::3]] if stems else None, "beats": out["beat"]["beats"], "sfx": out["sfx"]["hits"]}
    return out, stems, tl


def cuts_on_beat(cut_times, beats, tol=0.06):
    """How many cuts land on a beat or an 8th note, against what chance alone would give."""
    b = np.asarray(beats, float)
    if len(b) < 4 or not len(cut_times):
        return None
    period = float(np.median(np.diff(b)))
    eighth = np.sort(np.concatenate([b, b[:-1] + np.diff(b) / 2]))
    c = np.asarray([t for t in cut_times if b[0] - period <= t <= b[-1] + period], float)
    if not len(c):
        return None
    db_ = np.array([np.min(np.abs(b - t)) for t in c]); de = np.array([np.min(np.abs(eighth - t)) for t in c])
    return {"cuts_checked": int(len(c)), "tolerance_ms": tol * 1000, "on_beat_share": r(float((db_ <= tol).mean()), 2), "on_8th_share": r(float((de <= tol).mean()), 2),
            "chance_beat_share": r(min(1.0, 2 * tol / period), 2), "chance_8th_share": r(min(1.0, 4 * tol / period), 2),
            "median_error_to_beat_ms": r(float(np.median(db_)) * 1000, 0), "median_error_to_8th_ms": r(float(np.median(de)) * 1000, 0)}


def pair_with_picture(hits, visual, tol=0.3):
    """Match each sound effect to the nearest picture event. offset_ms < 0 means the sound comes first."""
    v = np.asarray(sorted(visual), float)
    out, used = [], set()
    for h in hits:
        if not len(v):
            break
        j = int(np.argmin(np.abs(v - h["t"])))
        if abs(v[j] - h["t"]) <= tol:
            out.append({"sfx_t": h["t"], "kind": h["kind"], "picture_t": r(float(v[j]), 3), "offset_ms": r((h["t"] - float(v[j])) * 1000, 0)})
            used.add(j)
    offs = np.array([p["offset_ms"] for p in out], float)
    return {"pairs": out, "sfx_total": len(hits), "sfx_matched": len(out), "picture_events": int(len(v)), "picture_events_with_sound_share": r(len(used) / max(len(v), 1), 2),
            "median_offset_ms": r(float(np.median(offs)), 0) if len(offs) else None,
            "within_one_frame_share": r(float((np.abs(offs) <= 45).mean()), 2) if len(offs) else None,
            "sound_leads_share": r(float((offs < -20).mean()), 2) if len(offs) else None}

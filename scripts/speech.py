"""Voiceover: transcript with word times (faster-whisper on the separated voice), language, an English translation
for other languages, pace, pauses, stressed words, and how the picture lines up with the voice."""
import os, re
from pathlib import Path
import numpy as np
from scipy import signal
from mva_common import CFG, r, log

_model = None


def _load():
    """faster-whisper needs the CUDA libraries: borrow the ones that ship inside PyTorch."""
    global _model
    if _model is not None:
        return _model
    try:
        import torch
        lib = Path(torch.__file__).parent / "lib"
        if lib.exists():
            os.add_dll_directory(str(lib)); os.environ["PATH"] = str(lib) + os.pathsep + os.environ.get("PATH", "")
    except Exception:
        pass
    from faster_whisper import WhisperModel
    name = CFG.get("whisper_model", "medium")
    try:
        _model = (WhisperModel(name, device="cuda", compute_type="float16"), "cuda")
    except Exception as ex:
        log("  whisper on GPU failed, using CPU:", repr(ex)[:100])
        _model = (WhisperModel(name, device="cpu", compute_type="int8"), "cpu")
    return _model


def transcribe(vo, sr=44100, translate=True):
    """vo: (n, 2) or (n,) float32 voice stem. Returns words with times, language, pace and pauses."""
    y = vo.mean(axis=1) if vo.ndim == 2 else vo
    y16 = signal.resample_poly(y.astype(np.float32), 160, 441).astype(np.float32)
    model, dev = _load()

    def run(task):
        try:
            segs, info = model.transcribe(y16, task=task, word_timestamps=(task == "transcribe"), vad_filter=True,
                                          vad_parameters=dict(min_silence_duration_ms=300), beam_size=5, condition_on_previous_text=False)
            return list(segs), info
        except Exception as ex:
            log("  whisper failed:", repr(ex)[:160])
            return [], None

    segs, info = run("transcribe")
    if info is None and dev == "cuda":                       # GPU libraries missing at run time: fall back once
        global _model
        from faster_whisper import WhisperModel
        _model = (WhisperModel(CFG.get("whisper_model", "medium"), device="cpu", compute_type="int8"), "cpu")
        model, dev = _model
        segs, info = run("transcribe")
    words, sentences = [], []
    for s in segs:
        if s.no_speech_prob > 0.8 and (s.avg_logprob or 0) < -1.0:
            continue
        sentences.append({"start": r(s.start, 2), "end": r(s.end, 2), "text": s.text.strip()})
        for w in (s.words or []):
            words.append({"word": w.word.strip(), "start": r(w.start, 3), "end": r(w.end, 3), "prob": r(w.probability, 2)})
    out = {"device": dev, "model": CFG.get("whisper_model", "medium"), "language": getattr(info, "language", None),
           "language_prob": r(getattr(info, "language_probability", 0.0), 2), "words": words, "sentences": sentences,
           "text": " ".join(s["text"] for s in sentences)}
    if len(words) < 3:
        out["has_voiceover"] = False
        return out
    out["has_voiceover"] = True
    gaps = [(words[i]["end"], words[i + 1]["start"] - words[i]["end"]) for i in range(len(words) - 1)]
    speaking = sum(w["end"] - w["start"] for w in words) + sum(g for _, g in gaps if g < 0.35)
    pauses = [{"t": r(t, 2), "dur_ms": r(g * 1000, 0)} for t, g in gaps if g >= 0.35]
    lev = []
    for w in words:
        a, b = int(w["start"] * sr), max(int(w["end"] * sr), int(w["start"] * sr) + 200)
        lev.append(20 * np.log10(np.sqrt(np.mean(y[a:b] ** 2)) + 1e-7))
    lev = np.array(lev); med = float(np.median(lev))
    for w, l in zip(words, lev):
        if l - med > 3.0 and len(re.sub(r"\W", "", w["word"])) > 2:
            w["stressed"] = True
    out.update({"word_count": len(words), "first_word_s": words[0]["start"], "last_word_s": words[-1]["end"],
                "speaking_s": r(speaking, 2), "words_per_second": r(len(words) / max(speaking, 0.1), 2),
                "words_per_minute_overall": r(len(words) / max(words[-1]["end"] - words[0]["start"], 0.1) * 60, 0),
                "pauses": pauses, "pause_count": len(pauses), "longest_pause_ms": max([p["dur_ms"] for p in pauses], default=0),
                "stressed_words": [w["word"] for w in words if w.get("stressed")],
                "sentence_count": len(sentences), "words_per_sentence": r(len(words) / max(len(sentences), 1), 1)})
    try:
        import librosa
        f0 = librosa.yin(y16[: 16000 * 60], fmin=65, fmax=400, sr=16000, frame_length=1024)
        rms = librosa.feature.rms(y=y16[: 16000 * 60], frame_length=1024, hop_length=256)[0]
        m = min(len(f0), len(rms)); f0, rms = f0[:m], rms[:m]
        v = f0[(rms > 0.3 * np.percentile(rms, 90)) & (f0 > 70) & (f0 < 380)]
        if len(v) > 30:
            out["pitch"] = {"median_hz": r(float(np.median(v)), 0), "spread_semitones": r(float(np.std(12 * np.log2(v / np.median(v)))), 1),
                            "range_guess": "lower voice range" if np.median(v) < 155 else "higher voice range"}
    except Exception:
        pass
    if translate and out["language"] not in (None, "en"):
        tsegs, _ = run("translate")
        out["english"] = " ".join(s.text.strip() for s in tsegs)
    return out


def _n(t):
    return re.sub(r"[^\w]", "", t.lower())


def sync(sp, text_lines, cut_times, event_times, fps):
    """How picture and voice line up: on-screen text against the spoken word, cuts against phrase starts,
    stressed words against picture events."""
    if not sp.get("has_voiceover"):
        return None
    words = sp["words"]
    ws = np.array([w["start"] for w in words])
    out = {}
    offs = []
    for ln in text_lines:
        toks = [_n(t) for t in ln["text"].split() if len(_n(t)) > 2]
        if not toks:
            continue
        t_txt = ln["readable_from"] / fps
        best = None
        for i, w in enumerate(words):
            if abs(w["start"] - t_txt) > 4:
                continue
            if _n(w["word"]) == toks[0] and (len(toks) < 2 or any(_n(x["word"]) == toks[1] for x in words[i + 1:i + 4])):
                if best is None or abs(w["start"] - t_txt) < abs(best - t_txt):
                    best = w["start"]
        if best is not None:
            offs.append({"text": ln["text"][:40], "text_readable_s": r(t_txt, 2), "word_spoken_s": r(best, 2), "text_minus_voice_ms": r((t_txt - best) * 1000, 0)})
    if offs:
        d = np.array([o["text_minus_voice_ms"] for o in offs])
        out["text_vs_voice"] = {"matches": offs[:40], "count": len(offs), "median_ms": r(float(np.median(d)), 0),
                                "text_first_share": r(float((d < 0).mean()), 2), "note": "negative = the text is readable before the word is spoken"}
    starts = [words[0]["start"]] + [words[i + 1]["start"] for i in range(len(words) - 1) if words[i + 1]["start"] - words[i]["end"] >= 0.3]
    if len(cut_times) and starts:
        st = np.array(starts)
        dp = np.array([np.min(np.abs(st - c)) for c in cut_times]); dw = np.array([np.min(np.abs(ws - c)) for c in cut_times])
        out["cuts_vs_voice"] = {"cuts": int(len(cut_times)), "phrase_starts": len(starts),
                                "cut_within_200ms_of_phrase_start_share": r(float((dp <= 0.2).mean()), 2),
                                "cut_within_80ms_of_a_word_start_share": r(float((dw <= 0.08).mean()), 2),
                                "median_ms_to_phrase_start": r(float(np.median(dp)) * 1000, 0)}
    st_w = [w["start"] for w in words if w.get("stressed")]
    if st_w and len(event_times):
        ev = np.asarray(event_times, float)
        d = np.array([np.min(np.abs(ev - t)) for t in st_w])
        out["stressed_words_vs_picture"] = {"stressed": len(st_w), "with_a_picture_event_within_150ms_share": r(float((d <= 0.15).mean()), 2)}
    return out

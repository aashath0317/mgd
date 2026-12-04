"""scriptboard.py: the script and the storyboard of every analysed video, and how scripts are built per style.

  python scriptboard.py                 every analysed video -> Knowledge/videos/<slug>/storyboard.md (+ .json, + outline)
                                        then Knowledge/SCRIPTS.md: script structure per style (category), openings, end cards
  python scriptboard.py <slug-part>     one video only (no SCRIPTS.md)

Everything comes from analysis.json (no new decode): the voice transcript with word times, the measured scene changes,
the on-screen text, the moves, the camera and what links each scene to the next. Beat names (hook, problem, product
intro, feature, proof, call to action, end card) are guesses from keywords and position, and are marked as guesses.
The outline (`storyboard_outline.md`) is the same table with each voice line cut to its first words: that is the one
`pack.py` puts into the skill for other PCs. The full wording stays with the library.
"""
import difflib, re, statistics as st, sys, time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mva_common import KNOW, jdump, jload, log, slugify, tc
import kb

PROBLEM = re.compile(r"\b(but|problems?|struggl\w*|challeng\w*|hard|difficult\w*|complex\w*|complicated|costly|expensive|wast\w+|tired|manual\w*|slow\w*|messy|chaos|overwhelm\w*|"
                     r"frustrat\w*|stress\w*|pain\w*|risks?|lost|lose|losing|errors?|mistakes?|time-consuming|scattered|endless|juggl\w*|hassle|headache|stuck|"
                     r"miss\w*|fail\w*|can't|cannot|never|too many|too much|outdated|confus\w*|tedious|boring|worr\w*|difficulty)\b", re.I)
CTA = re.compile(r"\b(book|demo|try|sign up|signup|get started|start (?:now|today|your|free|for)|visit|download|join|learn more|contact|request|schedule|subscribe|free trial|"
                 r"get (?:it|yours|the app)|available (?:now|on)|app store|google play)\b", re.I)
URL = re.compile(r"\b(?:www\.)?[a-z0-9-]{2,}\.(?:com|io|ai|co|app|net|org|am|de|dev|tech|so|me|eu|uk|us|ru)\b|www\.", re.I)
PROOF = re.compile(r"\d+\s?(?:%|x\b|percent)|\b(customers?|clients?|trusted|companies|teams worldwide|users|rated|reviews?|results?|proven|award\w*|million|billion|thousands?)\b", re.I)
INTRO = re.compile(r"\b(meet|introducing|say hello|that's where|this is where|the answer is|welcome to|with)\b", re.I)
BEATS = ["hook", "setup", "problem", "product intro", "feature", "proof", "call to action", "end card"]


def letters(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def brand_key(meta):
    b = meta.get("brand") or ""
    b = re.sub(r"\b(part|pt|v|version|vol)\.?\s*\d+\b|\(.*?\)", "", b, flags=re.I)
    return letters(b)


def has_brand(words, key):
    """Index of the first word (list of str) where the brand is said or shown; speech-to-text spells names its own way, so near matches count."""
    if len(key) < 3:
        return None
    need = 0.74 if len(key) <= 5 else 0.8
    w = [letters(re.sub(r"'s$", "", x)) for x in words]
    for i in range(len(w)):
        for n in (1, 2, 3):
            j = "".join(w[i:i + n])
            if j and abs(len(j) - len(key)) <= 2 and (j == key or difflib.SequenceMatcher(None, j, key).ratio() >= need):
                return i
    return None


def sentences(sp):
    """Real sentences (split at . ? !) with the times of their first and last word."""
    out = []; cur = []
    for w in sp.get("words") or []:
        cur.append(w)
        if re.search(r"[.?!]['\")]?$", w["word"].strip()):
            out.append(cur); cur = []
    if cur:
        out.append(cur)
    return [{"start": s[0]["start"], "end": s[-1]["end"], "text": " ".join(x["word"].strip() for x in s), "words": len(s)} for s in out]


def scenes_of(d):
    fps = d["specs"]["fps"]; n = int(d["specs"]["frames_est"]); cuts = {}
    for t in d.get("transitions") or []:
        l = t.get("link") or {}
        if l.get("scene_change"):
            f = t["cut"] if t.get("cut") is not None else int(round((t["a"] + t["b"]) / 2))
            cuts[f] = t
    for f in d.get("cuts") or []:
        cuts.setdefault(f, None)
    bounds = [0]; how = {}
    for f in sorted(cuts):
        if 0 < f < n and f - bounds[-1] >= 12:
            bounds.append(f); how[f] = cuts[f]
    if n - bounds[-1] < 12 and len(bounds) > 1:
        how.pop(bounds.pop(), None)
    out = []
    for i, a in enumerate(bounds):
        b = bounds[i + 1] if i + 1 < len(bounds) else n
        t = how.get(b)
        out.append({"i": i + 1, "start": a, "end": b, "t0": a / fps, "t1": b / fps, "dur_s": round((b - a) / fps, 2),
                    "leaves": None if b >= n else ("hard cut" if t is None else (t.get("type_guess") or "cut")),
                    "link": None if (b >= n or t is None) else (t.get("link") or {}).get("primary"),
                    "link_strong": bool(t and (t.get("link") or {}).get("strong"))})
    return out


def screen_text(d, a, b, limit=5):
    """The largest readable lines first seen in frames a..b (OCR). Small interface text is left out."""
    ls = [l for l in d["text"]["lines"] if a <= l.get("readable_from", l["first_frame"]) < b and l["conf"] >= 80 and l["chars"] >= 3
          and l.get("on_screen_ms", 0) >= 400 and re.search(r"[A-Za-zЀ-֏]{2}", l["text"])
          and not re.search(r"burnw|createdby|videoby", letters(l["text"]))]          # the channel's own corner mark is not part of the video's text
    if not ls:
        return [], 0
    top = max(l["height_px_1080"] for l in ls)
    ls = [l for l in ls if l["height_px_1080"] >= max(26, 0.45 * top)]
    seen = set(); out = []
    for l in sorted(ls, key=lambda l: (-l["height_px_1080"], l["readable_from"])):
        k = letters(l["text"])
        if k and not any(k in s or s in k for s in seen):
            seen.add(k); out.append(l)
    out = sorted(out[:limit], key=lambda l: l["readable_from"])
    return [l["text"].strip() for l in out], sum(l["words"] for l in out)


def what_moves(d, a, b):
    c = Counter()
    for m in d.get("moves") or []:
        if a <= m["frames"][0] < b and m.get("kind") in ("entrance", "exit", "move / change") and m.get("style"):
            c[m["style"].replace("move / change: ", "").replace("entrance: ", "in: ").replace("exit: ", "out: ")] += 1
    bits = [f"{k} x{v}" if v > 1 else k for k, v in c.most_common(3)]
    fps = d["specs"]["fps"]
    sg = [g for g in d.get("stagger_groups") or [] if a <= g["t"] * fps < b]
    if sg:
        bits.append(f"stagger of {max(g['count'] for g in sg)} ({round(st.median(g['stagger_ms'] for g in sg))} ms apart)")
    ph = sum(1 for s in (d.get("photo_slots") or {}).get("slots") or [] if a <= (s.get("first_frame") or s.get("frame") or -1) < b)
    if ph:
        bits.append(f"{ph} photo slot(s)")
    if any(a <= (c_.get("frames") or [c_.get("first_frame", -1)])[0] < b for c_ in (d["text"].get("counters") or [])):
        bits.append("number counts up")
    cam = Counter(cm.get("what") or cm.get("kind") for cm in d.get("camera_moves") or [] if a <= cm["start"] < b and cm.get("dur_ms", 0) >= 300)
    return "; ".join(bits), ", ".join(k for k, _ in cam.most_common(2) if k)


def board(d):
    """One video as scenes with voice, on-screen text, motion and a guessed beat; plus the numbers SCRIPTS.md is built from."""
    m = d["meta"]; fps = d["specs"]["fps"]; dur = d["specs"]["duration"]
    sp = (d.get("audio") or {}).get("speech") or {}
    words = sp.get("words") or []; vo = bool(sp.get("has_voiceover")) and len(words) >= 8
    en = (sp.get("language") or "en") == "en"
    key = brand_key(m); sc = scenes_of(d)
    for s in sc:
        ws = [w for w in words if s["t0"] <= w["start"] < s["t1"]] if vo else []
        s["voice"] = " ".join(w["word"].strip() for w in ws); s["voice_words"] = len(ws)
        s["text"], s["text_words"] = screen_text(d, s["start"], s["end"])
        s["moves"], s["camera"] = what_moves(d, s["start"], s["end"])
    # where the brand is first named, by voice and on screen
    bi = has_brand([w["word"] for w in words], key) if vo else None
    brand_voice_s = words[bi]["start"] if bi is not None else None
    brand_text_s = next((s["t0"] for s in sc if has_brand(" ".join(s["text"]).split(), key) is not None), None)
    intro_s = min([x for x in (brand_voice_s, brand_text_s if (brand_text_s or 0) > 0.05 * dur else None) if x is not None], default=None)
    # beats
    last_voice = words[-1]["end"] if vo else 0
    for s in sc:
        both = s["voice"] + " | " + " ".join(s["text"]); pos = s["t0"] / dur
        shows_brand = has_brand(" ".join(s["text"]).split(), key) is not None or bool(URL.search(" ".join(s["text"])))
        if s is sc[-1] and len(sc) > 1 and (shows_brand or s["voice_words"] <= 6) and s["dur_s"] <= 0.25 * dur + 4:
            beat = "end card"
        elif pos >= 0.7 and (CTA.search(both) or URL.search(both)) and en:
            beat = "call to action"
        elif s is sc[0]:
            beat = "hook"
        elif intro_s is not None and s["t0"] <= intro_s < s["t1"]:
            beat = "product intro"
        elif intro_s is not None and s["t0"] > intro_s:
            beat = "proof" if (en and PROOF.search(both)) else "feature"
        elif en and PROBLEM.search(both):
            beat = "problem"
        else:
            beat = "setup" if intro_s is not None else "feature"
        s["beat"] = beat
    if sc and sc[-1]["beat"] == "end card" and len(sc) > 2 and sc[-2]["beat"] not in ("call to action",) and en and (CTA.search(sc[-2]["voice"] + " " + " ".join(sc[-2]["text"]))):
        sc[-2]["beat"] = "call to action"
    sents = sentences(sp) if vo else []
    for x in sents:
        x["beat"] = next((s["beat"] for s in sc if s["t0"] <= x["start"] < s["t1"]), sc[-1]["beat"] if sc else "")
    share = Counter()
    for s in sc:
        share[s["beat"]] += s["dur_s"]
    order = []
    for s in sc:
        if not order or order[-1] != s["beat"]:
            order.append(s["beat"])
    end = sc[-1] if sc and sc[-1]["beat"] == "end card" else None
    cta_s = next((s["t0"] for s in sc if s["beat"] == "call to action"), None)
    if vo and en:
        late = [i for i, w in enumerate(words) if w["start"] >= 0.6 * dur]
        hit = next((words[i]["start"] for i in late if CTA.match(" ".join(x["word"].strip() for x in words[i:i + 3]))), None)
        cta_s = hit if hit is not None else cta_s
    small_tail = " ".join(l["text"] for l in d["text"]["lines"] if l["conf"] >= 70 and l.get("readable_from", l["first_frame"]) >= 0.8 * dur * fps)
    prob_s = next((s["t0"] for s in sc if s["beat"] == "problem"), None)
    tail = " ".join(w["word"] for w in words if w["start"] >= 0.8 * dur) + " " + " ".join(t for s in sc if s["t0"] >= 0.8 * dur for t in s["text"])
    facts = {"slug": m["slug"], "name": d["_name"], "category": m.get("category", ""), "role": d["_role"], "dup": bool(d.get("_dup_of")), "dur_s": round(dur, 1), "fps": fps,
             "voiceover": vo, "language": sp.get("language"), "words": len(words) if vo else 0, "wps": sp.get("words_per_second") if vo else None,
             "sentences": len(sents), "first_sentence": sents[0]["text"] if sents else None, "first_sentence_words": sents[0]["words"] if sents else None,
             "opens_with_question": bool(sents and sents[0]["text"].strip().endswith("?")), "question_in_first_3": any(x["text"].strip().endswith("?") for x in sents[:3]),
             "voice_starts_s": round(words[0]["start"], 2) if vo else None, "voice_ends_before_end_s": round(dur - last_voice, 2) if vo else None,
             "scenes": len(sc), "scene_median_s": round(st.median(s["dur_s"] for s in sc), 2) if sc else None, "first_scene_s": sc[0]["dur_s"] if sc else None,
             "first_scene_text": sc[0]["text"] if sc else [], "opens_with_brand": bool(sc and has_brand(" ".join(sc[0]["text"]).split(), key) is not None),
             "brand_voice_pct": round(100 * brand_voice_s / dur, 1) if brand_voice_s is not None else None,
             "brand_text_pct": round(100 * brand_text_s / dur, 1) if brand_text_s is not None else None,
             "problem_pct": round(100 * prob_s / dur, 1) if prob_s is not None else None, "cta_pct": round(100 * cta_s / dur, 1) if cta_s is not None else None,
             "cta_words": sorted({x.group(0).lower() for x in CTA.finditer(tail)}) if en else [], "ends_with_url": bool(URL.search(tail) or URL.search(small_tail)),
             "end_card": None if end is None else {"s": end["dur_s"], "pct": round(100 * end["dur_s"] / dur, 1), "text": end["text"], "text_words": end["text_words"], "voice_words": end["voice_words"],
                                                   "moves": end["moves"], "arrives_by": sc[-2]["leaves"] if len(sc) > 1 else None, "arrives_link": sc[-2]["link"] if len(sc) > 1 else None},
             "beat_share": {k: round(100 * v / max(dur, 0.01), 1) for k, v in share.items()}, "order": order,
             "text_words_per_scene": round(st.median([s["text_words"] for s in sc if s["text"]] or [0]), 1) if sc else None,
             "scenes_with_text_pct": round(100 * sum(1 for s in sc if s["text"]) / max(1, len(sc))) if sc else None,
             "voice_words_per_scene": round(st.median(s["voice_words"] for s in sc), 1) if (sc and vo) else None}
    return {"facts": facts, "scenes": sc, "sentences": sents}


def cut_words(s, n=9, count=True):
    w = s.split()
    return s if len(w) <= n + 2 else " ".join(w[:n]) + (f" ... ({len(w)} words)" if count else " ...")


def cell(s):
    return (s or "").replace("|", "/").replace("\n", " ").strip()


def markdown(d, B, outline=False, public=False):
    """`outline`: voice lines cut to their first words. `public`: no wording of the video at all, only counts (for a public copy)."""
    wc = lambda s: f"({len(s.split())} words)" if s.strip() else ""
    f = B["facts"]; m = d["meta"]; fps = f["fps"]; sp = (d.get("audio") or {}).get("speech") or {}
    L = [f"# Script and storyboard: {f['name']}", "",
         f"{m.get('title', '')}. Style folder: {f['category']}. {m.get('date', '')}. {f['dur_s']} s, {d['specs']['width']}x{d['specs']['height']} at {round(fps, 2)} fps.", ""]
    if f["voiceover"]:
        L.append(f"Voiceover: {f['words']} words, {f['wps']} words per second while speaking, {f['sentences']} sentences, language `{f['language']}` (speech-to-text: names and rare words can be misspelt).")
    else:
        L.append("No voiceover: the script is the on-screen text.")
    L += ["", "Measured by scripts from the video. Scenes are split at the measured scene changes. **Beat names are guesses** from keywords and position. On-screen text is read by OCR (largest lines only).",
          "This is a reference to learn structure from. Do not reuse its wording or its design.", ""]
    if public:
        L += ["*Structure only: the wording of the video is left out, word counts stand in for it.*", ""]
    elif outline:
        L += ["*Outline: each voice line is cut to its first words. The full wording is with the library on the PC that analysed it.*", ""]
    if B["sentences"]:
        L += ["## Script", "", "| # | time | beat (guess) | voice line | words |", "|---|---|---|---|---|"]
        for i, x in enumerate(B["sentences"], 1):
            L.append(f"| {i} | {tc(round(x['start'] * fps), fps)} | {x['beat']} | {'' if public else cell(cut_words(x['text']) if outline else x['text'])} | {x['words']} |")
        L.append("")
    L += ["## Storyboard", "", "| scene | time (frame) | length | beat (guess) | voice during the scene | on-screen text | what moves | camera | how it leaves, and what carries |", "|---|---|---|---|---|---|---|---|---|"]
    for s in B["scenes"]:
        leaves = "end of video" if s["leaves"] is None else s["leaves"] + (f"; {s['link']}" + ("" if s["link_strong"] else " (weak)") if s["link"] else "")
        L.append(f"| {s['i']} | {tc(s['start'], fps)} (#{s['start']}) | {s['dur_s']} s | {s['beat']} | {(wc(s['voice']) if public else cell(cut_words(s['voice'], 12) if outline else s['voice'])) or '-'} | "
                 f"{((str(s['text_words']) + ' words in ' + str(len(s['text'])) + ' line(s)') if (public and s['text']) else cell(' / '.join(s['text']))) or '-'} | {cell(s['moves']) or '-'} | {cell(s['camera']) or '-'} | {cell(leaves)} |")
    pct = lambda v: "-" if v is None else f"{v} % of the length"
    e = f["end_card"]
    L += ["", "## Structure", "",
          f"- Order of beats (guess): {' > '.join(f['order'])}.",
          "- Share of the length per beat (guess): " + ", ".join(f"{k} {v} %" for k, v in sorted(f["beat_share"].items(), key=lambda kv: BEATS.index(kv[0]) if kv[0] in BEATS else 9)) + ".",
          f"- Opening: first scene {f['first_scene_s']} s" + ((f"; first sentence: {f['first_sentence_words']} words" + (", a question" if f["opens_with_question"] else "")) if (public and f["first_sentence"]) else
                                                                 (f"; first sentence ({f['first_sentence_words']} words): \"{cell(cut_words(f['first_sentence'], 14, count=False))}\"" if f["first_sentence"] else ""))
          + (f"; on screen: {cell(' / '.join(f['first_scene_text']))}" if (f["first_scene_text"] and not public) else "") + ".",
          f"- Brand first said at {pct(f['brand_voice_pct'])}; first shown as text at {pct(f['brand_text_pct'])}.",
          f"- Call to action starts at {pct(f['cta_pct'])}" + (f" (words: {', '.join(f['cta_words'])})" if f["cta_words"] else "") + ("; a web address is shown or said at the end." if f["ends_with_url"] else "."),
          ("- End card: " + f"{e['s']} s ({e['pct']} % of the length), text: {(str(e['text_words']) + ' words') if public else (cell(' / '.join(e['text'])) or 'none read')}, {e['voice_words']} spoken words over it, arrives by {e['arrives_by']}"
           + (f" ({e['arrives_link']})" if e["arrives_link"] else "") + (f"; moves: {e['moves']}" if e["moves"] else "") + ".") if e else "- End card: none found as its own scene.",
          "", f"Frames: `sheets/overview.jpg` and `sheets/shot_NN.jpg` in the video's folder; every number: `digest.md`.", ""]
    return "\n".join(L)


# ---------------------------------------------------------------- per style
def med(v, n=1):
    v = [x for x in v if x is not None]
    return "-" if not v else round(st.median(v), n)


def rng(v, n=0):
    v = sorted(x for x in v if x is not None)
    if len(v) < 4:
        return ""
    q = st.quantiles(v, n=4)
    return f" (middle half {round(q[0], n) if n else round(q[0])} to {round(q[2], n) if n else round(q[2])})"


def share(v):
    v = list(v)
    return "-" if not v else f"{round(100 * sum(1 for x in v if x) / len(v))} %"


def style_block(cat, F):
    V = [f for f in F if f["voiceover"] and (f["language"] or "en") == "en"]
    n = len(F); L = [f"## {cat}", "", f"{n} videos; {len([f for f in F if f['voiceover']])} with a voiceover ({len(V)} in English, used for the wording numbers)."]
    L += ["", "| | median |", "|---|---|",
          f"| length | {med([f['dur_s'] for f in F])} s{rng([f['dur_s'] for f in F])} |",
          f"| scenes | {med([f['scenes'] for f in F], 0)}{rng([f['scenes'] for f in F])}, each {med([f['scene_median_s'] for f in F])} s |",
          f"| first scene | {med([f['first_scene_s'] for f in F])} s |",
          f"| on-screen text | large text in {med([f['scenes_with_text_pct'] for f in F], 0)} % of the scenes, {med([f['text_words_per_scene'] for f in F if f['text_words_per_scene']])} words in a scene that has text |"]
    if V:
        L += [f"| voiceover | {med([f['words'] for f in V], 0)} words{rng([f['words'] for f in V])}, {med([f['wps'] for f in V], 2)} words per second, {med([f['sentences'] for f in V], 0)} sentences |",
              f"| first sentence | {med([f['first_sentence_words'] for f in V], 0)} words; a question in {share(f['opens_with_question'] for f in V)} of the videos (in the first three sentences: {share(f['question_in_first_3'] for f in V)}) |",
              f"| voice starts / stops | {med([f['voice_starts_s'] for f in V], 2)} s after the start; the last word is {med([f['voice_ends_before_end_s'] for f in V])} s before the end |",
              f"| spoken words per scene | {med([f['voice_words_per_scene'] for f in V])} |",
              f"| brand first said | at {med([f['brand_voice_pct'] for f in V], 0)} % of the length{rng([f['brand_voice_pct'] for f in V])}; found in {share(f['brand_voice_pct'] is not None for f in V)} |"]
    L += [f"| brand first shown as text | at {med([f['brand_text_pct'] for f in F], 0)} % of the length; found in {share(f['brand_text_pct'] is not None for f in F)}; in the very first scene in {share(f['opens_with_brand'] for f in F)} |",
          f"| call to action starts (first call-to-action words in the voice) | at {med([f['cta_pct'] for f in F], 0)} % of the length{rng([f['cta_pct'] for f in F])}; found in {share(f['cta_pct'] is not None for f in F)} |",
          f"| web address at the end | {share(f['ends_with_url'] for f in F)} |"]
    E = [f["end_card"] for f in F if f["end_card"]]
    L += [f"| end card (own last scene) | found in {share(f['end_card'] for f in F)}; {med([e['s'] for e in E])} s{rng([e['s'] for e in E], 1)}, {med([e['pct'] for e in E])} % of the length; {med([e['text_words'] for e in E], 0)} words on it; {med([e['voice_words'] for e in E], 0)} spoken words over it |", ""]
    if E:
        arr = Counter(e["arrives_by"] for e in E if e["arrives_by"]); lk = Counter(e["arrives_link"] for e in E if e["arrives_link"])
        mv = Counter(x.split(" x")[0] for e in E for x in (e["moves"] or "").split("; ") if x)
        L += ["End card: it arrives by " + ", ".join(f"{k} ({v})" for k, v in arr.most_common(4)) + ". Carried into it: " + (", ".join(f"{k} ({v})" for k, v in lk.most_common(4)) or "-")
              + ". Moves on it: " + (", ".join(f"{k} ({v})" for k, v in mv.most_common(5)) or "-") + ".", ""]
    cw = Counter(w for f in V for w in f["cta_words"])
    if cw:
        L += ["Call-to-action words in the last fifth (videos): " + ", ".join(f"{k} ({v})" for k, v in cw.most_common(10)) + ".", ""]
    bs = {b: [f["beat_share"].get(b, 0) for f in F] for b in BEATS}
    L += ["Share of the length per beat (guess; median, and in how many videos the beat was found):", "", "| " + " | ".join(BEATS) + " |", "|" + "---|" * len(BEATS),
          "| " + " | ".join(f"{med([x for x in bs[b] if x > 0])} % ({sum(1 for x in bs[b] if x > 0)})" for b in BEATS) + " |", ""]
    orders = Counter(" > ".join(f["order"]) for f in F)
    L += ["Most common orders of beats (guess):", ""] + [f"- {v} videos: {k}" for k, v in orders.most_common(5)] + [""]
    # examples: complete structure first, then closest to the median length
    md = st.median(f["dur_s"] for f in F)
    def score(f):
        return (-(f["voiceover"] + (f["end_card"] is not None) + (f["cta_pct"] is not None) + (f["brand_voice_pct"] is not None or f["brand_text_pct"] is not None)), abs(f["dur_s"] - md))
    ex = sorted(F, key=score)[:8]
    L += ["Examples to read (full structure found, length near the median): " + ", ".join(f"`{f['slug']}` ({f['name']}, {f['dur_s']} s)" for f in ex) + ".", ""]
    return L


def scripts_md(all_facts):
    F = [f for f in all_facts if f["role"] == "strong" and not f["dup"]]
    cats = sorted({f["category"] for f in F})
    L = ["# Scripts and storyboards (measured)", "",
         f"Rebuilt {time.strftime('%Y-%m-%d %H:%M')} from {len(F)} videos (reposts, showreels and the contrast set are left out). For every video there is a script and a storyboard:",
         "`videos/<slug>/storyboard.md` on the PC with the library, `storyboards/<slug>.md` (outline) in the snapshot packed with the skill.", "",
         "How to read this: lengths, word counts, scene counts and where the brand or a web address appears are measured. **Beat names are guesses** from keywords and position",
         "(English voiceovers only for the keywords), so the beat shares show the usual shape, not exact truth. The style formulas written from these numbers and from",
         "reading examples are in the skill: `references/scripts.md`. A logo drawn as a picture is not read as text, so \"brand first shown as text\" counts typed names only.", ""]
    L += ["## All styles", ""] + style_block("All styles together", F)[2:]
    for c in cats:
        L += style_block(c, [f for f in F if f["category"] == c])
    L += ["## Every video", "", "| video | style | length | voice words | scenes | order of beats (guess) |", "|---|---|---|---|---|---|"]
    for f in sorted(F, key=lambda f: (f["category"], f["name"].lower())):
        L.append(f"| `{f['slug']}` {f['name']} | {f['category'][:2]} | {f['dur_s']} s | {f['words'] or '-'} | {f['scenes']} | {' > '.join(f['order'])} |")
    (KNOW / "SCRIPTS.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    jdump(KNOW / "scripts.json", {"built": time.strftime("%Y-%m-%d %H:%M"), "videos": F})
    return len(F), cats


def main(argv):
    only = argv[0].lower() if argv else None
    recs = kb.load(); facts = []; n = 0
    for d in recs:
        if only and only not in d["meta"]["slug"].lower():
            continue
        try:
            B = board(d)
        except Exception as e:
            log(f"skipped {d['meta']['slug']}: {type(e).__name__}: {e}")
            continue
        facts.append(B["facts"])
        (d["_dir"] / "storyboard.md").write_text(markdown(d, B), encoding="utf-8")
        (d["_dir"] / "storyboard_outline.md").write_text(markdown(d, B, outline=True), encoding="utf-8")
        (d["_dir"] / "storyboard_public.md").write_text(markdown(d, B, public=True), encoding="utf-8")
        jdump(d["_dir"] / "storyboard.json", B)
        n += 1
    log(f"{n} storyboards written")
    if not only:
        k, cats = scripts_md(facts)
        log(f"SCRIPTS.md: {k} videos in {len(cats)} styles -> {KNOW / 'SCRIPTS.md'}")


if __name__ == "__main__":
    main(sys.argv[1:])

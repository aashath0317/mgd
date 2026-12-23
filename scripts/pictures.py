"""pictures.py: how did the reference videos picture a sentence like this one?

The storyboard problem this answers (2026-12-19): the skill planned every scene as "title, card, picture, caption", so
every scene had one layout. Professional explainers picture each spoken sentence with its own image. This file pairs
every sentence spoken in the reference videos with the frame on screen while it is said, and lets a new script line
look up the pictures of the most similar lines.

  python pictures.py build                          # sentences + frames + embeddings -> Knowledge/pictures/
  python pictures.py find "we match the property to your purpose" [--look 2dc,2dm] [-n 12] [--out sheet.jpg]
  python pictures.py show "a handshake"             # search by what is in the picture, not by what was said
  python pictures.py script <project>               # one sheet per script line -> <project>/ideas/

A sheet is for looking, to pick an idea (a metaphor, an arrangement, what fills the frame). Never copy a frame: the
drawing, the characters and the brand in it belong to that video.
"""
import json, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from mva_common import ROOT, KNOW, log

P = KNOW / "pictures"; INTAKE = KNOW / "_intake"
os.environ.setdefault("HF_HOME", str(ROOT / ".mva" / "models" / "hf"))
SKIP_LOOKS = ("reel", "live")            # not one piece, or camera footage: no pictures to learn from
WEAK = 0.40                              # best match under this: the references have nothing close (seen on the first real script)
AT = 0.72                                # where in the sentence the frame is taken: late enough for the picture to have arrived
END = re.compile(r"[.!?。？！]+[\"')\]]*$")


def sentences(words):
    """[[start, end, word], ...] -> [{"a", "b", "t"}]: cut at sentence ends and at pauses over 0.9 s; long ones at commas."""
    out, cur = [], []
    def flush():
        if cur:
            t = re.sub(r"\s+([-.,%'’])", r"\1", " ".join(w[2] for w in cur)).strip()      # Whisper splits "all -in -one", "2 .4"
            out.append({"a": cur[0][0], "b": cur[-1][1], "t": t})
            cur.clear()
    for i, w in enumerate(words):
        if cur and w[0] - cur[-1][1] > 0.9:
            flush()
        cur.append(w)
        if END.search(w[2]) or (len(cur) >= 18 and w[2].endswith((",", ";", ":"))) or len(cur) >= 30:
            flush()
    flush()
    return [s for s in out if len(s["t"].split()) >= 3 and s["b"] - s["a"] >= 0.6]


def _frame(job):
    src, t, dst = job
    if not (dst.exists() and dst.stat().st_size > 500):
        dst.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", src, "-frames:v", "1", "-vf", "scale=480:-2", "-q:v", "5", str(dst)], capture_output=True)
    return dst.exists() and dst.stat().st_size > 500


def build():
    cat = {r["id"]: r for r in json.loads((INTAKE / "catalog.json").read_text(encoding="utf-8"))}
    rows, jobs = [], []
    for f in sorted((INTAKE / "heard_words").glob("*.json")):
        o = json.loads(f.read_text(encoding="utf-8")); r = cat.get(o.get("id"))
        if "error" in o or not r or r["look"] in SKIP_LOOKS or o.get("language") != "en":
            continue
        for k, s in enumerate(sentences(o["words"])):
            t = min(r["seconds"] - 0.2, s["a"] + AT * (s["b"] - s["a"])); rel = f"frames/{r['id']}/{k:03d}.jpg"
            rows.append({"video": r["id"], "n": k, "a": s["a"], "b": s["b"], "at": round(t, 2), "text": s["t"], "look": r["look"], "channel": r["channel"],
                         "title": r["title"], "year": r["date"][:4], "frame": rel})
            jobs.append((r["path"], t, P / rel))
    log(f"pictures: {len(rows)} sentences in {len({r['video'] for r in rows})} videos; pulling frames")
    with ThreadPoolExecutor(10) as ex:
        ok = list(ex.map(_frame, jobs))
    rows = [r for r, good in zip(rows, ok) if good]
    import torch, open_clip
    from PIL import Image
    from sentence_transformers import SentenceTransformer
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    st = SentenceTransformer("all-MiniLM-L6-v2", device=dev)
    T = st.encode([r["text"] for r in rows], batch_size=256, normalize_embeddings=True, show_progress_bar=False).astype(np.float32)
    m, _, pre = open_clip.create_model_and_transforms("ViT-B-32", pretrained="laion2b_s34b_b79k"); m = m.to(dev).eval()
    I = []
    for k in range(0, len(rows), 128):
        b = torch.stack([pre(Image.open(P / r["frame"]).convert("RGB")) for r in rows[k:k + 128]]).to(dev)
        with torch.no_grad():
            e = m.encode_image(b); e = e / e.norm(dim=-1, keepdim=True)
        I.append(e.float().cpu().numpy())
    np.save(P / "text_emb.npy", T); np.save(P / "img_emb.npy", np.concatenate(I))
    (P / "index.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    log(f"pictures: {len(rows)} sentence-and-picture pairs from {len({r['video'] for r in rows})} videos -> {P}")


_C = {}


def missing():
    """Why the lookup cannot run on this PC, or None. The library is not part of the skill: it is copied to Knowledge/pictures."""
    need = [f for f in ("index.json", "text_emb.npy", "img_emb.npy", "frames") if not (P / f).exists()]
    if need:
        return f"the picture library is not on this PC ({P} has no {', '.join(need)})"
    import importlib.util
    if importlib.util.find_spec("sentence_transformers") is None:
        return f"the search tool is missing: \"{sys.executable}\" -m pip install sentence-transformers (large: ask the user first)"


def _load():
    if not _C:
        _C["rows"] = json.loads((P / "index.json").read_text(encoding="utf-8")); _C["T"] = np.load(P / "text_emb.npy"); _C["I"] = np.load(P / "img_emb.npy")
    return _C["rows"], _C["T"], _C["I"]


def _pick(score, rows, n, looks, per_video=1):
    out, seen = [], {}
    for k in np.argsort(-score):
        r = rows[k]
        if looks and r["look"] not in looks:
            continue
        if seen.get(r["video"], 0) >= per_video:
            continue
        seen[r["video"]] = seen.get(r["video"], 0) + 1; out.append((float(score[k]), r))
        if len(out) >= n:
            break
    return out


def find(line, n=12, looks=None):
    """The reference sentences closest in meaning to `line`, one per video, with their pictures."""
    rows, T, _ = _load()
    if "st" not in _C:
        from sentence_transformers import SentenceTransformer
        _C["st"] = SentenceTransformer("all-MiniLM-L6-v2")
    q = _C["st"].encode([line], normalize_embeddings=True)[0]
    return _pick(T @ q, rows, n, looks)


def show(what, n=12, looks=None):
    """The reference frames that look most like `what` (a few words describing a picture)."""
    rows, _, I = _load()
    if "clip" not in _C:
        import open_clip
        m, _, _ = open_clip.create_model_and_transforms("ViT-B-32", pretrained="laion2b_s34b_b79k"); _C["clip"] = (m.eval(), open_clip.get_tokenizer("ViT-B-32"))
    import torch
    m, tok = _C["clip"]
    with torch.no_grad():
        q = m.encode_text(tok([what])); q = (q / q.norm(dim=-1, keepdim=True))[0].float().numpy()
    return _pick(I @ q, rows, n, looks)


def sheet(hits, title, out, cols=4):
    from PIL import Image, ImageDraw, ImageFont
    tw, th, cap = 400, 225, 62
    try:
        f1 = ImageFont.truetype("arialbd.ttf", 17); f2 = ImageFont.truetype("arial.ttf", 14)
    except Exception:
        f1 = f2 = ImageFont.load_default()
    n = -(-len(hits) // cols); im = Image.new("RGB", (cols * tw, 34 + n * (th + cap)), (17, 19, 24)); d = ImageDraw.Draw(im)
    d.text((8, 7), title[:150], fill=(255, 214, 120), font=f1)
    for k, (s, r) in enumerate(hits):
        x, y = (k % cols) * tw, 34 + (k // cols) * (th + cap)
        try:
            t = Image.open(P / r["frame"]).convert("RGB"); t.thumbnail((tw - 6, th)); im.paste(t, (x + (tw - t.width) // 2, y))
        except Exception:
            pass
        words = r["text"].split(); l1 = ""; l2 = ""
        for w in words:
            if d.textlength(l1 + " " + w, font=f2) < tw - 14 and not l2:
                l1 = (l1 + " " + w).strip()
            elif d.textlength(l2 + " " + w, font=f2) < tw - 24:
                l2 = (l2 + " " + w).strip()
            else:
                l2 += "..."; break
        d.text((x + 6, y + th + 3), f"{k + 1}. {r['look']} {s:.2f} | {r['title'][:38]}", fill=(150, 158, 176), font=f2)
        d.text((x + 6, y + th + 21), l1, fill=(236, 238, 244), font=f2); d.text((x + 6, y + th + 39), l2, fill=(236, 238, 244), font=f2)
    Path(out).parent.mkdir(parents=True, exist_ok=True); im.save(out, quality=86)
    return out


def script(proj):
    """One sheet per voice or script line of a project -> <project>/ideas/L01.jpg ... and ideas.md."""
    why = missing()
    if why:
        log(f"ideas: skipped, {why}. Plan the picture for each line yourself and tell the user once."); return
    d = Path(proj) if Path(proj).exists() else ROOT / "Projects" / proj
    lines = []
    if (d / "script.md").exists():                                   # the script table: | L1 | ... | text |
        for row in (d / "script.md").read_text(encoding="utf-8").splitlines():
            c = [x.strip() for x in row.strip().strip("|").split("|")]
            if row.strip().startswith("|") and len(c) >= 2 and re.match(r"^[A-Za-z]{0,3}\d+[a-z]?$", c[0]) and len(c[-1].split()) >= 3:
                lines.append({"id": c[0], "text": c[-1]})
    if not lines and (d / "motion_spec.json").exists():
        spec = json.loads((d / "motion_spec.json").read_text(encoding="utf-8"))
        lines = [{"id": l.get("id", f"L{k + 1}"), "text": l["text"]} for k, l in enumerate(spec.get("script") or []) if l.get("text", "").strip()]
    parts = []                                                       # a long line holds several pictures: one search per clause
    for l in lines:
        cl = [c.strip() for c in re.split(r"[,;:]\s+|\s+(?:and|or|although|so that|but)\s+(?=\w+\s+\w+\s+\w+)", l["text"]) if len(c.split()) >= 3]
        if len(l["text"].split()) > 12 and len(cl) > 1:
            parts += [{"id": f"{l['id']}{chr(97 + k)}", "text": c, "of": l["text"]} for k, c in enumerate(cl)]
        else:
            parts.append(l)
    out = d / "ideas"; md = [f"# Picture ideas per script line: {d.name}", "",
                             "How reference videos pictured similar lines (the frame on screen while each was spoken). For ideas only: pick a metaphor, "
                             "an object or an arrangement, never copy a frame.", ""]
    for l in parts:
        hits = find(l["text"], 8); weak = not hits or hits[0][0] < WEAK
        p = sheet(hits, f"{l['id']}: {l['text']}" + ("   (weak: nothing close in the references)" if weak else ""), out / f"{l['id']}.jpg")
        md += [f"## {l['id']}: {l['text']}", f"Sheet: `{Path(p).name}`" + ("  **Weak matches: the references have no line close to this one. Plan this picture yourself.**" if weak else ""), ""] + [f"- {s:.2f} {r['look']}: \"{r['text'][:110]}\" ({r['title'][:50]}, {r['at']} s)" for s, r in hits] + [""]
    (out / "ideas.md").write_text("\n".join(md), encoding="utf-8")
    log(f"ideas: {len(parts)} lines and clauses -> {out}")


if __name__ == "__main__":
    a = sys.argv[1:]
    def opt(name, default=None):
        return a[a.index(name) + 1] if name in a else default
    if a[0] == "build":
        build()
    elif a[0] == "script":
        script(a[1])
    else:
        if missing():
            raise SystemExit(f"pictures: {missing()}")
        looks = set(opt("--look").split(",")) if opt("--look") else None; n = int(opt("-n", 12))
        hits = (find if a[0] == "find" else show)(a[1], n, looks)
        for s, r in hits:
            print(f"{s:.2f} {r['look']:4} {r['video']} {r['at']:6.1f}s  {r['text'][:100]}")
        print(sheet(hits, f"{a[0]}: {a[1]}", opt("--out", str(P / "last_search.jpg"))))

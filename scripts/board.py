"""board.py: the storyboard as pictures, for the user's approval before anything is built in After Effects.

  build.py board <project>     -> <project>/storyboard/storyboard.html (open in a browser), storyboard.jpg (one sheet),
                                  S01.jpg ... (one still per scene), S01_out.jpg (the frame in the middle of the change to the next scene)

The stills are drawn by the browser prototype from motion_spec.json, so they show the real layout, colours, type and
placeholders of the spec: what is approved is what gets built. Each card also carries the scene's time and length,
the script lines spoken or shown in it, what moves, and what carries into the next scene.
"""
import base64, html, time
from pathlib import Path
import proto as PR
from mva_common import log, tc


def scene_rows(c):
    fps = c["fps"]; rows = []
    links = {l["from"]: l for l in c.get("links") or []}
    n = 0
    for s in c["shots"]:
        ms = s.get("moments") or []
        if len(ms) > 1:                          # one continuous shot: a card per named moment instead of one card for the whole shot
            for i, m in enumerate(ms):
                last = i == len(ms) - 1; n += 1
                a = s["start"] + m["at"]; b = s["start"] + (s["frames"] if last else ms[i + 1]["at"]); l = links.get(s["id"]) if last else None
                cues = [q["desc"].replace(s["id"] + " ", "", 1) for q in c["cues"] if a <= q["f"] < b and q["type"] not in ("scene_cut", "build_up")]
                rows.append({"id": f"M{n:02d}", "name": m.get("name") or "", "start": a, "end": b, "seconds": round((b - a) / fps, 2), "still": min(b - 1, a + int(round(0.82 * (b - a)))),
                             "out": min(c["frames"] - 1, b) if not last else (None if l is None else min(c["frames"] - 1, max(a, l["at"] - 1))),
                             "lines": [x for x in c["script"] if x["text"].strip() and a <= x["at"] < b],
                             "moves": cues[:8] + ([f"and {len(cues) - 8} more"] if len(cues) > 8 else []),
                             "slots": [], "link": l if last else {"moment": m.get("next") or ""}})
            continue
        a, b = s["start"], s["start"] + s["frames"]; l = links.get(s["id"])
        tr = (s.get("tr_out") or {}).get("dur") or 0
        still = min(b - 1, max(a, a + int(round(0.82 * max(1, s["frames"] - tr)))))
        cues = [q["desc"].replace(s["id"] + " ", "", 1) for q in c["cues"] if a <= q["f"] < b and q["type"] not in ("scene_cut", "build_up")]
        rows.append({"id": s["id"], "name": s.get("name") or "", "start": a, "end": b, "seconds": round(s["frames"] / fps, 2), "still": still,
                     "out": None if l is None else min(c["frames"] - 1, max(a, l["at"] - (1 if (l.get("transition") or "cut") == "cut" else 0))),
                     "lines": [x for x in c["script"] if x["text"].strip() and a <= x["at"] < b],
                     "moves": cues[:8] + ([f"and {len(cues) - 8} more"] if len(cues) > 8 else []),
                     "slots": sorted({y.get("slot") for y in s["layers"] if y.get("slot")}), "link": l})
    return rows


def _link_text(l):
    if l is None:
        return "End of the video."
    if "moment" in l:
        return "No cut. " + (l["moment"] or "The camera and the elements carry on into the next moment.")
    how = {"cut": "hard cut", "whip": "whip pan", "grow": "a shape grows into the next background", "match_cut": "match cut", "overlap": "overlap", "blur": "blur swap", "push": "push", "zoom": "zoom"}.get(l.get("transition"), l.get("transition") or "cut")
    carries = (l.get("content") or []) + (l.get("motion") or [])
    notes = "; ".join(l.get("notes") or [])
    return f"{how[:1].upper() + how[1:]}. Carries into the next scene: " + (", ".join(carries) if carries else "nothing strong" + (" (" + ", ".join(l.get("weak") or []) + ")" if l.get("weak") else "")) + (f". {notes}." if notes else ".")


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Storyboard: __NAME__</title><style>
:root{--bg:#f4f5f8;--card:#fff;--ink:#14162b;--mute:#6a7088;--line:#dfe2ec;--acc:#3d5afe}
@media(prefers-color-scheme:dark){:root{--bg:#101218;--card:#1a1d27;--ink:#eef0f7;--mute:#9aa0b8;--line:#2b2f3e;--acc:#8fa2ff}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,Segoe UI,sans-serif}
header{padding:28px 16px 8px;max-width:1280px;margin:0 auto}h1{margin:0 0 6px;font-size:26px}header p{margin:2px 0;color:var(--mute)}
main{max-width:1280px;margin:0 auto;padding:8px 16px 60px;display:grid;gap:18px;grid-template-columns:repeat(auto-fill,minmax(360px,1fr))}
article{background:var(--card);border:1px solid var(--line);border-radius:14px;overflow:hidden}
article img.main{display:block;width:100%;height:auto;border-bottom:1px solid var(--line)}
.b{padding:12px 14px 14px}.t{display:flex;justify-content:space-between;gap:8px;align-items:baseline}
.t b{font-size:17px}.t span{color:var(--mute);font-variant-numeric:tabular-nums;white-space:nowrap}
h3{margin:12px 0 2px;font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:var(--mute)}p,ul{margin:0}ul{padding-left:18px}
.say{font-size:16px}.out{display:flex;gap:10px;align-items:flex-start}.out img{width:120px;height:auto;border:1px solid var(--line);border-radius:6px;flex:none}
.note{max-width:1280px;margin:0 auto;padding:0 16px;color:var(--mute)}header p.warn{color:#c2410c}
</style></head><body><header><h1>Storyboard: __NAME__</h1><p>__META__</p>
<p>Each picture is drawn from the motion spec. Where a real image is still missing, a temporary graphic stands in for it; the card lists those under "Your images here". Nothing is built in After Effects until you approve this.</p>
<p class="__SAMECLASS__"><b>Layout variety:</b> __SAME__</p>
<p><b>To change something</b>, say it by the number on the card, for example: "S03 shorter", "M02: other words", "swap M04 and M05".</p></header><main>
__CARDS__</main></body></html>"""


def make(proj, c):
    proj = Path(proj); out = proj / "storyboard"; out.mkdir(exist_ok=True)
    for old in list(out.glob("S*.jpg")) + list(out.glob("M*.jpg")):
        old.unlink()
    uri = lambda p: "data:image/jpeg;base64," + base64.b64encode(Path(p).read_bytes()).decode()      # one file: the page works wherever it is opened
    rows = scene_rows(c); fps = c["fps"]
    PR.build_html(proj, c)
    want = sorted({r["still"] for r in rows} | {r["out"] for r in rows if r["out"] is not None})
    got = {f: p for f, p in zip(want, PR.stills(proj, c, want, out / "_frames"))}
    from PIL import Image, ImageDraw, ImageFont
    cards = []
    for r in rows:
        Image.open(got[r["still"]]).convert("RGB").resize((960, round(960 * c["H"] / c["W"]))).save(out / f"{r['id']}.jpg", quality=88)
        if r["out"] is not None:
            Image.open(got[r["out"]]).convert("RGB").resize((360, round(360 * c["H"] / c["W"]))).save(out / f"{r['id']}_out.jpg", quality=82)
        e = html.escape
        say = "".join(f"<p class='say'>{'&#128483; ' if x.get('vo') else ''}{e(x['text'])}</p>" for x in r["lines"]) or "<p>No words in this scene.</p>"
        cards.append(f"<article><img class='main' src='{uri(out / (r['id'] + '.jpg'))}' alt='{e(r['id'])}'><div class='b'><div class='t'><b>{e(r['id'])} {e(r['name'])}</b>"
                     f"<span>{tc(r['start'], fps)} &middot; {r['seconds']} s</span></div><h3>Words</h3>{say}"
                     + (f"<h3>What moves</h3><ul>{''.join('<li>' + e(m) + '</li>' for m in r['moves'])}</ul>" if r["moves"] else "")
                     + (f"<h3>Your images here</h3><p>{e(', '.join(r['slots']))}</p>" if r["slots"] else "")
                     + f"<h3>How it leaves</h3><div class='out'>" + (f"<img src='{uri(out / (r['id'] + '_out.jpg'))}' alt=''>" if r["out"] is not None else "") + f"<p>{e(_link_text(r['link']))}</p></div></div></article>")
    meta = f"{len(rows)} {'moments' if rows and rows[0]['id'].startswith('M') else 'scenes'}, {c['frames'] / fps:.1f} s, {c['W']}x{c['H']} at {fps} fps. Made {time.strftime('%Y-%m-%d %H:%M')}."
    import sameness
    same = sameness.measure([out / f"{r['id']}.jpg" for r in rows], [r["id"] for r in rows]); same_text, same_bad = sameness.verdict(same)
    (out / "layout_variety.json").write_text(__import__("json").dumps(same, indent=1), encoding="utf-8")
    log(("  warning: layout: " if same_bad else "layout: ") + same_text)
    (out / "storyboard.html").write_text(PAGE.replace("__NAME__", html.escape(c["name"])).replace("__META__", meta).replace("__SAME__", html.escape(same_text))
                                         .replace("__SAMECLASS__", "warn" if same_bad else "").replace("__CARDS__", "\n".join(cards)), encoding="utf-8")
    # one sheet: every scene's still with its number, time and first line, to look at in chat
    cols = 3 if len(rows) > 4 else 2; tw = 640; th = round(tw * c["H"] / c["W"]); cap = 74; pad = 14
    n = -(-len(rows) // cols); sheet = Image.new("RGB", (cols * (tw + pad) + pad, n * (th + cap + pad) + pad + 46), "#14161d"); d = ImageDraw.Draw(sheet)
    ff = next(iter(c["fonts"].values()))["file"]; f1 = ImageFont.truetype(ff, 24); f2 = ImageFont.truetype(ff, 18)
    d.text((pad, 10), f"Storyboard: {c['name']}   ({meta})", fill="#e8ebf5", font=f1)
    for i, r in enumerate(rows):
        x = pad + (i % cols) * (tw + pad); y = 46 + pad + (i // cols) * (th + cap + pad)
        sheet.paste(Image.open(out / f"{r['id']}.jpg").resize((tw, th)), (x, y))
        d.text((x, y + th + 6), f"{r['id']} {r['name']}   {tc(r['start'], fps)}, {r['seconds']} s", fill="#ffffff", font=f1)
        line = (r["lines"][0]["text"] if r["lines"] else "")
        while line and d.textlength(line, font=f2) > tw:
            line = line[:-4].rstrip() + "..."
        d.text((x, y + th + 38), line, fill="#aab1c8", font=f2)
    sheet.save(out / "storyboard.jpg", quality=88)
    for p in (out / "_frames").glob("*.jpg"):
        p.unlink()
    (out / "_frames").rmdir()
    log(f"visual storyboard: {len(rows)} scenes -> {out / 'storyboard.html'} and {out / 'storyboard.jpg'}")
    return out

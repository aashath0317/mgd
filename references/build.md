# The older builder: storyboard and spec

New videos are made the way `film.md` describes. This file is for projects with a `motion_spec.json`, or when the user asks for a storyboard.

One file, `motion_spec.json`, describes the whole video. The browser prototype and the After Effects project are both
generated from it, so they play the same motion. Checks compare what After Effects really plays with that file.

```bash
S="$HOME/.claude/skills/mgd/scripts"; PY="$(python "$S/setup.py" --python)"; B="$S/build.py"
"$PY" "$B" new "Product name" --look=2d --storyboard   # Projects/<slug>/ with brief.md, script.md, storyboard.md, a starter spec
"$PY" "$B" check <project>              # compile the spec: lengths, warnings, reading time per word
"$PY" "$B" proto <project> [--video]    # proto/index.html (open it in a browser); --video also writes an mp4
"$PY" "$B" ae <project> [--shots S02,S05]   # build the After Effects project, or rebuild only those shots
"$PY" "$B" render <project> [--shots ..] [--format 9:16] [--proto]
"$PY" "$B" verify <project> [--format 9:16]
"$PY" "$B" assets <project>             # asset_request.md: which images to send
"$PY" "$B" replace <project> [--restore SLOT] [--no-render]
"$PY" "$B" sound <project> [--music file] [--vo file]
"$PY" "$B" deliver <project>
```

`<project>` is the folder name under `ROOT/Projects/` (`ROOT` is the work folder `setup.py` prints). Speed on the PC
this was made on: build 3 s, render about 6 frames per second, verify about 40 s for a 15 s video.

`Knowledge/...` below means the knowledge base: `ROOT/Knowledge/` when a library was analysed on this PC, otherwise
the snapshot in `<skill>/knowledge/` (PLAYBOOK.md, STATS.md, eases.json). The scripts pick the right one themselves.

**One main comp.** `ae` builds every scene's layers into the MAIN comp (layer names `<scene id> <layer id>`, keys at
the scene's start, in and out points at the scene's ends, one marker per scene). Only a scene whose whole picture
moves or fades as one piece (push, whip, zoom, overlap) and the asset slots get comps of their own.
`"meta": {"comps": "shots"}` returns to one comp per scene. `verify` reads either layout.

**Scene changes.** `check` lists for every scene change what carries across. A match or a carried element smaller
than 2 % of the frame is reported as "only a small marker" and does not count. A cut into a scene that shows under
30 % of its later content 4 frames in is reported as STARTS EMPTY and stops `ae`: put the scene's main elements on
screen at the cut, or let them move in from the old scene's elements.

**A PC without After Effects.** `render` draws the video with the browser prototype (also with `--proto`): the same
spec, frame for frame, in the same preview file, so `assets`, `replace --no-render` then `render`, `sound` and
`deliver` work as usual. `ae` and `verify` stop with a message. Say in your report that the picture came from the
prototype; `deliver` writes it into QA.md. Anything only After Effects draws (motion blur, effects added by hand)
is not in it.

## Order of work

| # | Step | What is made | Gate |
|---|---|---|---|
| 1 | Brief | `brief.md`. Ask for the logo, real screens, fonts, photos, voice and music up front. | |
| 2 | Script | `script.md`, with word count and seconds. Read `references/scripts.md` first: the formula for the brief's style, its numbers, two or three example scripts. A script the user wrote keeps its words. | |
| 3 | Storyboard in words | `storyboard.md`, one row per scene, every asset slot named, and for every scene change what carries into the next scene. | |
| 4 | Design | Palette, type, shapes, motif. | |
| 5 | Motion spec | `motion_spec.json` with every scene laid out. Run `check` and read its scene-link table. | `ae` refuses a spec whose scene changes are not linked. |
| 4a | Voice first | As soon as the script is approved: the voice clips (`voice`, or the user's files in `audio/vo/`), then `words`. Scene lengths and the arrival of every part come from `audio/vo/words.json`. | No timing from a words-per-second guess. |
| 5 s | Voice against picture | `sync`: every part that shows a spoken word against that word, every scene change against the end of its sentence. Fix (`--apply`, or by design), run again. | Do not show a storyboard, and do not run `ae`, with parts out of step or changes that cut the voice, without saying so. |
| 5a | Alive or rigid | `life`: motion measured on the prototype against the library, scene by scene. Fix every scene it calls rigid, run again. | Do not show a storyboard whose measures are on the rigid side without saying so. |
| 5b | Storyboard in pictures | `board`: `storyboard/storyboard.html` and `storyboard.jpg`, one still per scene drawn from the spec. Look at the sheet, fix what is wrong, send it to the user. Changes: edit the spec, run `board` again. | **Stop. The user approves the pictures, in words, before `ae`.** |
| 6 | Prototype | `proto`. Scrub it frame by frame in the browser; fix timing here, it is the cheapest place. | |
| 7 | After Effects build | `ae`. | |
| 8 | Render and verify | `render`, then `verify`. Fix the largest difference, repeat, at most 5 rounds. | Never loosen a limit to pass. |
| 9 | Asset request | `assets`. Give the user the table and the drop folder. | Wait for the files. |
| 10 | Replace | `replace`. Read every warning to the user. | |
| 11 | Sound | Voice and effects from ElevenLabs (`voices`, `voice`, `sfx`) or files from the user: ask which at the brief. Then `sound`. Give the user the five moments to check by ear. | |
| 12 | Delivery | `deliver`. Go through `deliver/QA.md` with the user. | |

Use the playbook for the numbers: `Knowledge/SCRIPTS.md` for script structure per style, `Knowledge/STATS.md` for pacing, `Knowledge/PLAYBOOK.md` for techniques,
`Knowledge/eases.json` for eases by name. `new` prints the library medians into the brief.

## The project folder

```
Projects/<slug>/
  brief.md  script.md  storyboard.md  motion_spec.json
  asset_request.md  SOUND.md
  proto/index.html (+ index_9x16.html, proto_16x9.mp4)
  ae/<slug>.aep  ae/backups/  ae/build-log.txt
  renders/<slug> 16x9 preview.mp4, ... with sound.mp4
  verify/report_16x9.md  verify/compare_16x9/compare_S01.jpg
  assets/inbox/ (the user drops files here)  assets/placed/ (cropped copies)  assets/request/ (pictures of each slot)
  audio/mix/final.wav + stems  audio/cues.json
  deliver/ (masters, captions, QA.md)
```

## The motion spec

All times are **whole frames**. Inside a shot they count from the start of that shot. Positions are pixels in the
base frame (1920 x 1080 unless `meta.size` says otherwise), origin top-left.

```json
{
  "meta": {"name": "...", "fps": 25, "size": [1920, 1080], "bg": "bg", "formats": ["9:16"], "motion_blur": true},
  "palette": {"bg": "#F5F6FA", "ink": "#12142B", "brand": "#3D5AFE"},
  "fonts": {"head": {"family": "Inter 24pt", "style": "SemiBold"}},
  "eases": {"in": "kb:entrance/expo-out", "move": "smooth"},
  "slots": {"avatar_01": {"kind": "avatar", "w": 190, "h": 190, "shows": "...", "crop": "...", "background": "..."}},
  "script": [{"id": "L1", "text": "...", "at": 6, "dur": 62}],
  "shots": [{"id": "S01", "name": "Hook", "dur": 80, "bg": "bg", "camera": {"drift": 3}, "out": {"type": "push", "dir": "left", "dur": 14}, "layers": []}],
  "cues": [{"at": 120, "type": "success", "desc": "an extra sound"}]
}
```

### Layers

Layers are listed back to front. Every layer has `id` (unique in its shot; it becomes the layer name in After Effects),
`type`, `x`, `y`, and optionally `scale` (or `sx`, `sy`), `rot`, `opacity`, `origin` ([x, y] offset of the pivot from the
centre), `in` / `out` (frames it is visible), `blur`, `shadow`, `enter`, `exit`, `anim`, `sfx`, `fmt`.

| type | Extra fields |
|---|---|
| `rect` | `w`, `h`, `radius`, `fill`, `stroke`, `strokeWidth` |
| `ellipse` | `w`, `h`, `fill`, `stroke`, `strokeWidth` |
| `path` | `points` [[x, y], ...] or `d` (SVG path with M, L, C, Z only), `closed`, `stroke`, `strokeWidth`, `fill`, `trimStart`, `trimEnd` |
| `text` | `text` (a string, or a list of lines), `font` (a key of `fonts`), `size`, `fill`, `align` (left / center / right), `tracking`, `leading`. `y` is the baseline. |
| `counter` | a text whose number counts: `value`, `prefix`, `suffix`, `decimals`, `thousands` |
| `photo` | an asset slot: `slot`, `w`, `h`, `shape` (circle / rounded / none), `radius`, `ring` {width, color, gap}, `glow` {color, blur, opacity, spread}, `shadow`, `plate` |
| `group` | `children` (positions relative to the group), `stagger` {gap, at, order, enter} |
| `cursor` | `size`, `click` [frames] (adds the press dip and a click sound) |

Colours are palette names or `#hex`. `shadow` is {color, opacity, blur, x, y}. `blur` is in After Effects Gaussian Blur units.
A layer with `"matte": "<id of a rect, ellipse or path layer>"` is only visible inside that shape; give the shape `"matteOnly": true`.

### Motion

```json
"enter": {"style": "rise", "at": 12, "dur": 14, "dist": 60, "ease": "in"},
"exit":  {"style": "fade", "at": 70, "dur": 10},
"anim": [
  {"p": "y", "to": 500, "at": 30, "dur": 12, "ease": "move"},
  {"p": "scale", "keys": [[84, 100], [87, 96, "ease-in"], [95, 100, "back-out"]]},
  {"p": "fill", "at": 85, "dur": 6, "to": "brand", "ease": "ease-out"}
]
```

- A tween goes from the current value (or `from`) to `to`, starting at `at`, over `dur` frames. Two tweens on one
  property may not overlap. In `keys`, the ease on a key is the ease of the stretch arriving at it.
- Properties: `x`, `y`, `scale`, `sx`, `sy`, `rot`, `opacity`, `w`, `h`, `radius`, `fill`, `stroke`, `strokeWidth`,
  `trimStart`, `trimEnd`, `blur`, `value` (counter).
- Entrance styles: `fade`, `rise`, `drop`, `slide-left`, `slide-right`, `pop`, `scale-in`, `reveal-up` (text rises from
  behind a mask, one line after another with `lineGap`), `draw` (a stroke draws on), `wipe` (grows from its `origin`),
  `type` (letters appear one by one), `count` (a counter runs up). Exit styles: `fade`, `rise`, `drop`, `slide-left`,
  `slide-right`, `pop`, `wipe`.
- Lengths left out take the library medians (entrance 14 frames, exit 12, stagger gap 4, at 25 fps).

### Eases

| Write | Meaning |
|---|---|
| `[0.16, 1, 0.3, 1]` | a cubic-bezier, as in CSS |
| `"expo-out"`, `"back-out"`, `"smooth"`, `"ease-in"`, `"linear"`, ... | built-in names (`spec.EASES`) |
| `"kb:entrance/expo-out"` | the measured median curve from `Knowledge/eases.json`; add `/400-700 ms` for one length band |
| `"in"` | a name defined under the spec's own `eases` |
| `{"spring": {"overshoot": 9, "bounces": 2}}` | overshoot and settle, written out as plain keys |
| `"hold"` | jump at the next key |

Prefer the well-supported library rows (`entrance/expo-out`, `entrance/strong ease-out`, `move/ease-in-out`). A few rows
are medians of very different curves and look odd: read the four numbers before using one.

### Camera, transitions, formats

- `camera`: {`x`, `y` (the point that sits in the middle of the frame), `zoom`, `rot`, `anim`, `drift`}. `drift: 3`
  is a slow 3 % push over the shot (optional; one direction only). Inside a scene the camera holds its place: no `x` / `y`
  keys, no zoom in and then out (`references/flow.md`, rule 4). Camera keys are for the few scenes that push in on the part in use.
- **Ease rule** (`meta.ease_rule`, default `"zero"`): every stretch between two keys, on every layer and the
  camera, leaves and arrives at zero speed with a high peak. `linear` becomes `ease-ease` ([0.66, 0, 0.34, 1]);
  other curves keep where their peak sits (`expo-out` becomes about [0.19, 0, 0.19, 1]: zero start, early peak,
  long settle). An overshoot ease (`back-out`) loses its overshoot: use a `spring` for that. Typed text is
  exempt; `"free": true` on one `anim` entry exempts it; `"ease_rule": "free"` in `meta` turns the rule off.
- `meta.motion_blur` is on unless set to `false`: every layer, 180-degree shutter, in the prototype's renders
  (8 moments per frame, so a render takes about 8 times longer) and in After Effects.
- `exit` without a `style` is `shrink` (scale to 0). `fade` still exists; `check` warns about it.
- `out` on a shot: `cut` (default), `dissolve`, `overlap`, `push` (`dir`), `zoom` (`amount`), `grow` (`from`), `whip` (`dir`),
  each with `dur` and `ease`. `dissolve`, `blur`, `overlap`, `push` and `zoom` take their frames from the start of the next
  shot while the outgoing shot plays on underneath; `grow` and `whip` finish on the cut. See Scene links below.
- `meta.formats` lists the other formats to build. Each shot is re-framed to its `focus` box ([x, y, w, h] in base
  pixels; worked out from the layers when left out). **That is only a fit.** For a real tall layout add overrides:
  `"fmt": {"9:16": {"x": 960, "y": -330, "align": "center"}}` on a layer, `"fmt": {"9:16": {"focus": [...]}}` on a shot.

### Scene links

In the analysed library something nearly always carries from one scene into the next (`Knowledge/PLAYBOOK.md`,
section 2b, has the counts and examples; `Knowledge/eases.json` holds the numbers the check uses). Four separate
scenes joined by pushes look like four unrelated videos. So every scene change in a spec needs a link, and some of
them must carry content.

| Class | Link | How to write it |
|---|---|---|
| content | an element stays on screen | top-level `"carry": [ ... ]`: layers that live above every shot, timed in frames of the whole video |
| content | a shape grows into the next background | `"out": {"type": "grow", "from": "<layer id>", "dur": 16}` |
| content | match on position and size | a rect or ellipse in the next shot with `"match_cut": {"layer": "S03/<layer id>", "dur": 18}` |
| motion | motion carries across the cut | `"out": {"type": "whip", "dir": "left", "dur": 16}` |
| motion | old leaves while new arrives, no cut | `"out": {"type": "overlap", "dur": 12}` |
| motion | camera travels to the next scene | `"out": {"type": "push", ...}` or `{"type": "zoom", ...}` |
| none | a hard break on purpose | `"out": {"type": "cut", "link": "none", "why": "..."}` |

- **`carry`**: a layer like any other (any type, `enter`, `exit`, `anim`), plus `in` / `out` in whole-video frames.
  `"pos"` is where it starts and `"path"` is where it goes: `[{"at": 72, "dur": 22, "to": <place>, "ease": "smooth"}]`.
  A place is `[x, y]` in frame pixels, or a point on a layer of a shot:
  `{"layer": "S02/Title", "anchor": [0, 0.5], "dx": -34, "dy": 0}` (`anchor` 0, 0 = the layer's top left, 1, 1 = its
  bottom right; a text's box runs from its baseline up; `dx`, `dy` in that layer's own pixels). The place is worked
  out per format, so the element lands on the right spot in 9:16 too, and while it rests on a layer it rides with
  that shot's camera. Layer ids are the compiled ones: a text block's lines are `Headline L1`, `Headline L2`; a
  single line with a reveal is `Title text`; a photo slot is `PHOTO_...`. Carried elements are drawn above every
  shot, so they cannot pass behind anything. Start a path step when the old scene starts to leave.
- **`grow`**: the shape starts on the layer named in `from` (same place, size, radius and colour), covers the frame
  in `dur` frames and turns into the next shot's background colour; the cut lands on a full frame of that colour.
  Without `from`, give `at` [x, y], `size`, `shape` and `color`.
- **`match_cut`**: the shape starts exactly on the box of the named layer at the last frame of that earlier shot.
  The layer's own `x`, `y`, `w`, `h`, `radius` are where it ends up; with `dur` it travels there by itself
  (do not also tween those in `anim`). To hide the change of background, put a full-frame `"cover": true` rectangle
  of the old background colour under it and fade it out.
- **`whip`**: the old scene leaves fast in `dir` (expo-in, half of `dur`), the new one arrives from the other side
  still moving (expo-out). `amount` is the travel in % of the frame (default 60). The new shot must have something
  on screen from its first frame, or the whip moves an empty picture.
- **`overlap`**: no cut. The old shot plays on underneath for `dur` frames; give its layers exits that end inside
  that time. With the same background colour in both shots nothing pops; with different colours the new background fades in.
- **`blur`**: a blur swap, the default soft change between two different places. The new background fades in
  over the old scene for `dur` frames while the whole frame blurs: rising for `out_dur` frames before the change
  (default half of `dur`), peaking in its middle at `amount` (default 110), clearing after it. It is one adjustment
  layer in the main comp, so no scene needs a comp of its own. The picture check is close, not exact, on those frames.
- **A video is many shots** (`references/flow.md`): 18 to 22 scenes a minute, each with its own `bg`, camera and
  layout. One long shot with the camera keyed from area to area is the "desk" the user rejected; `check` names it.
  A shot can still carry `moments` (`[{"at": 0, "name": "Hook", "next": "what carries on"}, ...]`) when it has two
  beats: they do not change the picture, and `board` draws one storyboard card per moment.

`build.py check` prints, per scene change, the content links, the motion links, the weak ones (background colour
kept, a colour carried, the focus point kept) and the numbers behind them (a match's centre distance in px, speeds).
It also warns about stretches where a shot shows nothing but its background. `build.py ae` stops when a scene
change has neither a content nor a motion link and is not marked `"link": "none"`, and when fewer scene changes carry
content than the share three quarters of the library's videos reach (never fewer than one;
`"meta": {"links": {"content_share": 0}}` turns that second rule off for a test).

### Asset slots

Every real image is a slot under `slots`, used by `photo` layers. Kinds: `avatar`, `portrait`, `logo`, `screenshot`,
`product`, `background`. One slot used in several shots is one temporary graphic and one file to send. The slot's
name in After Effects and on disk is `PHOTO_avatar_01`, `LOGO_main`, `SCREEN_dashboard` and so on.

Until the file arrives the slot shows a **temporary graphic**: flat art drawn from rectangles, ellipses and one line of
text, in the palette's accent colour (`accent`, `brand` or `primary`, else the most saturated palette colour; per slot
`"temp_color"`). Which one: `"temp": "person" | "building" | "screen" | "product" | "landscape" | "plain" | "mark"`,
or left out, then from the kind and the `shows` text. A logo slot draws a plain mark and "YOUR LOGO" (`"temp_text"`
changes the words, `"temp_ink": "light"` for dark grounds). Nothing is written on the picture; `"placeholder_labels":
true` in `meta` writes the slot name and pixel size on it again, for a technical check.
Never draw a logo for a real brand: make a slot and ask for the file. A product screen is different: rebuild it as
layers (cards, rows, text, chart lines, buttons, cursor) **from the real screenshot the user gave**, so its parts can
animate like in the reference videos; keep the real layout, labels and colours, add nothing the product does not
have. Without a real screen to copy, use a `screenshot` slot and ask for the file.

## What the build makes in After Effects

- Folders `01 MAIN`, `02 Shots`, `03 Asset slots`, `04 Assets`, `05 Audio`. One comp per shot (`S01 Hook`), lined up
  in `MAIN - <name>`; other formats get `S01 Hook 9x16` and `MAIN 9x16 - <name>`.
- Each layer is named by its `id`. Groups and the camera are empty shape layers used as nulls. The camera is two
  nulls: `CAM` (zoom, rotation about the frame centre) and `CAM pan` (slides the scene).
- Position is always split into X and Y, so every ease is exact per axis and can overshoot.
- `CONTROL` in MAIN holds one Colour Control per palette colour; still shape fills and strokes link to it, so a colour
  changes everywhere from one place.
- Markers: shot starts and script lines on MAIN; every sound cue on the guide layer `CUES (sound)`.
- Carried elements are one more comp, `CARRY carried elements`, the top layer of MAIN. `LINK grow` is the growing
  shape at the top of the outgoing shot. `WHIP OUT`, `WHIP IN` and `ZOOM IN` are nulls above the camera. A shot that
  overlaps the one before it has its background as a normal layer named `BG` with opacity keys.
- A slot comp holds layers named `PLACEHOLDER ...`. `replace` adds the image as `IMG` and switches the placeholder
  off. Masks, rings, glows, shadows and keys sit outside the slot comp, so they never change.

Rules the scripts follow (from `ae-code-motion-ad/references/lessons.md`): no dialogs, everything logged; the driver
.jsx lives in a folder without spaces; the project is saved only at the end; a backup goes to `ae/backups/` first.
**The build stops if the project open in After Effects has unsaved changes.** A full `ae` run makes the project
anew: hand edits are lost (the backup has them). `ae --shots S03` rebuilds only those shots and leaves the rest.

After Effects 2027 opens a "System Compatibility Report" on Windows 10 at every start; `aectl.py` presses its
Continue button so scripts can run (`"ae_dismiss_compat_report": false` in config.json turns that off).
Never kill AfterFX.exe while it starts: the next start then waits on a crash dialog.

## Verify

`verify` runs two checks and writes `verify/report_<format>.md`.

| Check | How | Limit |
|---|---|---|
| Values | After Effects is asked for every animated property at every frame (`ae/dump_values.jsx`); compared with the spec's curves | 0.5 % of the move's travel, 0.25 frames |
| Colour changes | same | 6 % (After Effects eases colour by influence only) |
| Counter and typed text | the text After Effects shows at every frame | every frame equal |
| Picture | render against the prototype video, frame for frame, at 480 px | median 1.5 %, worst frame 5 % |
| Motion timing | the two activity curves, per shot | 0 frames apart |

On the test project: 78 of 78 properties within limits, largest error 0.066 % of travel and 0.004 frames; picture
difference median 0.13 %, worst frame 1.2 % (the zoom transition); timing 0 frames in every shot.
`verify/compare_<format>/compare_<shot>.jpg` shows render, prototype and difference side by side: look at them.

## Asset request and replace

`assets` writes `asset_request.md`: slot, where it appears (comp, layer, time), what it shows, size and aspect, mask
and crop, background, colour treatment, file name, status, and a picture of each placeholder in the video.

`replace` takes every file in `assets/inbox/` named after a slot and:

1. checks it: readable, big enough, a face found for avatars and portraits (largest face wins), not cropped too tight;
2. crops it to the slot (eyes at the slot's focus point, head and shoulders) into `assets/placed/`;
3. swaps it into the slot comp, saves, re-renders the shots that use it, and updates the request's status column.

Warnings it gives: too small (with the scale-up), no face found, several faces, face off-centre because the photo
has no room, face too tight, logo without transparency. Read them to the user; do not hide them.

## Sound

`sound` builds the cue list from the spec (entrances, clicks, counters, typed text, transitions, a riser into each
`reveal`), takes each kind of sound from the project's `audio/sfx/<kind>.wav` (made with ElevenLabs by `build.py sfx`, or given by the user; never
the bundled kit unless the user asks for `--bundled`; it stops and lists the kinds that are missing), and mixes:

- voice at -17 LUFS (`audio/vo.wav`, or one file per script line in `audio/vo/L1.wav`);
- music levelled under the voice by the library's gap and ducked under speech, started so that cuts land on beats;
- each effect peaks a set number of dB under whatever plays beneath it (never a fixed gain);
- the whole to -16 LUFS, true peak under -3 dBFS, measured on the exported mp4.

`SOUND.md` has the cue sheet, the measured loudness, the sources and five moments to check by ear.
A cue's sound follows a rule from the kind of move. Override per layer with `"sfx": "click"` or `"sfx": false`.
No music file and no voice means an effects-only track with no loudness target: say so, and ask for the music.

## Delivery

`deliver` writes `deliver/`: the 16:9 master with sound, each other format, `<name>.srt` and `.vtt` from the script
lines, and `QA.md` with the measured checks ticked and the checks only a person can do left open.

## Limits

- **Exact:** key times, eases on numbers (position, scale, rotation, opacity, size, radius, trim, counters), text
  position and tracking with static fonts, layer order, masks.
- **Scene links:** the check reads the spec's own geometry: boxes of layers, not pixels. It does not know that two
  different layers are "the same thing" unless they are one carried element or a match_cut, and it cannot judge
  whether a link reads well. Watch the prototype around every scene change.
- **Close, not exact:** blur and glow (After Effects' Gaussian blur against the browser's), drop shadows, colour eases
  with a hard start or end, the edges of scaled shots inside a transition.
- **Motion blur** is drawn by both. The prototype averages 8 moments of a 180-degree shutter that opens on the frame;
  After Effects is set to the same shutter. Fast moves can still differ a little in the picture check.
- **Not built yet:** gradients, 3D layers, characters, particles, per-character text animators, mask feather, effects
  other than Gaussian blur and drop shadow, sound panning. Build those by hand in After Effects on top of the project.
- A tall or square format from re-framing alone is small and plain. It needs `fmt` overrides and a person's eye.
- Sound kinds come from a rule. Claude cannot hear; the user checks the listed moments.

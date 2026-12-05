# One continuous piece: how a video is designed

Read this before the storyboard. It replaces "a list of scenes joined by transitions" as the way to plan a video.

## Why

The user's first finished video (fydblock, 68 s, 14 scenes) passed every check and the user rated it 30 % against
the references. What was wrong, in the user's words and by measurement:

- Each scene had its own elements. At a scene change the old ones vanished and new ones built up from nothing.
- Motion stopped while the camera still moved: 62 % of the frames had nothing moving (references: 13 to 16 %).
- Elements and the pointer were hidden with opacity, then other ones appeared.
- Putting every scene in one comp changed nothing, because the design was still scene by scene.

The same first 20 seconds, redesigned by the rules below as one shot with no cut, measured 14 % still frames and
the user accepted the direction ("looks good"). That project is the worked example: `Projects/fydblock-flow` on the
PC it was made on (its spec is a single shot of 500 frames).

## The rules

1. **One shot, one canvas.** The whole video (or each long stretch of it) is one shot. Everything sits on one large
   canvas, laid out left to right or along a path, and the camera travels over it. A canvas several frames wide is
   normal (the example is 4 frames wide for 20 s).
2. **Cut only when it is needed.** A cut is for a real break: a new place, a change of mood, the end card. A 60 s
   video needs about 0 to 3 cuts, not 13. When a cut is used, the new picture is already there on the first frame.
3. **Elements are reused, not replaced.** Before adding a layer, ask what is already on screen that could become it.
   A layer stays alive across "scenes" and changes: position, `w`, `h`, `radius`, `fill`, `stroke`. In the example
   one rounded rectangle is first the head of the price line (22 px), then grows into the logo badge (340 px,
   radius 170), then becomes the first step card (760 x 560, radius 32). One line is drawn through the whole piece.
4. **Leave by scale or by the camera, not by opacity.** An element that is done scales down to 0 (`"exit": {"style":
   "shrink"}`) while the next one scales up nearby, or the camera simply travels past it. Opacity is for soft
   things only (a glow, a shadow, a dim).
5. **One pointer.** One `cursor` layer for the whole video. It comes in once, by moving in from outside the frame,
   and then stays: it travels to the next thing, waits near it, clicks. It is never hidden and shown again.
6. **Motion never stops, least of all during a camera move.** While the camera moves, elements move too, and
   the motion is **real work**: a line keeps drawing, a number counts, a chart fills, parts arrive one after
   another, the pointer travels. A decorative pulse or float is the last resort (`plan.md`). A title that is
   being read holds still; the motion is elsewhere in the frame. While elements rest, the camera
   still drifts. Plan every 2 seconds: what is moving now?
7. **Every key is ease-ease: in After Effects' speed graph each move starts at zero, rises to a high peak
   and ends at zero.** The user showed this in the graph editor: flat steps (linear keys) are wrong, low humps
   are wrong. This holds for every property of every layer and the camera: position, scale, a line's trim, colour.
   The build enforces it (`meta.ease_rule`, default `"zero"`): a `linear` stretch becomes `ease-ease`
   ([0.66, 0, 0.34, 1]); any other curve keeps where its peak sits but leaves and arrives at zero speed, with
   the two influences adding up to at least 100 %. Only typed text keeps an even pace. So do not chain many short
   keys to fake a constant speed: each key is a visible stop and start; use fewer, longer moves.
   For the camera, key `x`, `y` and `zoom` at different frames (offset by 10 to 30 frames) so that the three never
   stop on the same frame: the camera then never stands still.
8. **Motion blur on everything.** `meta.motion_blur` is on by default, in the prototype and in After Effects.

## How to write it in the spec

```json
{"meta": {"fps": 25, "size": [1920, 1080], "bg": "bg"},
 "shots": [{"id": "S01", "name": "Flow", "dur": 500, "bg": "bg",
   "moments": [{"at": 0,   "name": "Hook",    "next": "The line runs on; the camera follows its head."},
               {"at": 205, "name": "Turn",    "next": "The head of the line grows into the logo badge."},
               {"at": 320, "name": "Product", "next": "The badge changes shape into the first step card."},
               {"at": 465, "name": "Steps"}],
   "camera": {"anim": [
     {"p": "x",    "keys": [[0, 760], [60, 960, "sine"], [205, 2000, "sine"], [342, 3400, "sine"], [499, 3880, "easy"]]},
     {"p": "y",    "keys": [[0, 600], [74, 540, "sine"], [180, 620, "sine"], [300, 560, "sine"], [356, 680, "easy"]]},
     {"p": "zoom", "keys": [[0, 106], [88, 100, "sine"], [228, 104, "sine"], [326, 99, "sine"], [462, 110, "sine"]]}]},
   "layers": [
     {"id": "Line", "type": "path", "points": [[200, 640], [520, 600], [900, 660]], "stroke": "brand", "strokeWidth": 6,
      "anim": [{"p": "trimEnd", "keys": [[2, 0], [60, 45, "linear"], [100, 100, "linear"]]}]},
     {"id": "Head", "type": "rect", "x": 200, "y": 640, "w": 22, "h": 22, "radius": 11, "fill": "brand",
      "anim": [{"p": "x", "keys": [[2, 200], [60, 520, "linear"], [100, 900, "linear"], [338, 3400, "easy"], [481, 3500, "smooth"]]},
               {"p": "w", "keys": [[320, 22], [338, 340, "back-out"], [465, 340, "hold"], [481, 760, "smooth"]]},
               {"p": "h", "keys": [[320, 22], [338, 340, "back-out"], [465, 340, "hold"], [481, 560, "smooth"]]},
               {"p": "radius", "keys": [[320, 11], [338, 170, "back-out"], [465, 170, "hold"], [481, 32, "smooth"]]}]},
     {"id": "Claim", "type": "text", "text": "One short claim.", "x": 3400, "y": 870, "size": 88, "fill": "ink",
      "enter": {"style": "reveal-up", "at": 352, "dur": 15}, "exit": {"style": "shrink", "at": 457, "dur": 10}},
     {"id": "Cursor", "type": "cursor", "x": 4300, "y": 1300,
      "anim": [{"p": "x", "keys": [[356, 4300], [392, 3640, "easy"], [488, 3420, "smooth"]]},
               {"p": "y", "keys": [[356, 1300], [392, 900, "easy"], [488, 800, "smooth"]]}]}]}]}
```

- `moments` name the beats inside a shot (`at` in the shot's frames, `name`, and `next`: what carries on into the
  following moment). They change nothing in the picture. `build.py board` draws one storyboard card per moment
  (M01, M02 ...), so a one-shot video still gets a storyboard the user can read and change by number.
- A line that an element rides: give the line `trimEnd` keys at each corner and the rider `x` / `y` keys at the
  same frames with the same ease name. Both get the same ease-ease curve, so the rider stays on the end of the line.
- A change of shape: key `w`, `h`, `radius`, `fill`, `stroke` on the same layer at the same frames. Content that
  belongs to the new shape (a card's title and button) is separate layers that scale up from 0 as the shape arrives.
- The element a change starts from and the one it ends as should be the same layer wherever possible; `match_cut`
  and `carry` are for the few real cuts.

## Checking it

- `build.py check`: warns about more than one pointer, fade exits, and many scenes joined by cuts. Treat each warning as a fault to fix, or say why it stays.
- `build.py life`: the share of still frames must be in the library's range (13 to 16 % for SaaS), with no long
  stretch where the camera moves and nothing else does.
- Look at stills taken mid-move (`board` gives one per moment boundary): is something other than the camera moving,
  is the next thing already visible, is anything covered?
- Numbers are not enough. The user judges by watching; say which parts were not looked at.

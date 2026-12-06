# Flow: many scenes, each its own place, joined by motion

Read this before the storyboard. It says how a video is divided into scenes and how one scene becomes the next.

## Why this file was rewritten twice

1. **Scene by scene with hard cuts** (fydblock, 68 s, 14 scenes). At every change the old elements vanished and the
   new ones built up from nothing; 62 % of the frames had nothing moving. The user rated it 30 %.
2. **One desk** (bybit-card, 45 s, one shot on a canvas 13,100 px wide). To avoid cuts, everything was laid out
   on one canvas and the camera slid from spot to spot. One background for 45 s, the card at the same size in
   nearly every frame, "card left, text right" again and again. The user: "every video looks like a desk with
   everything placed on it and the camera only moving between places. We need to show more scenes."
3. **This version** follows the reference the user picked (a 58 s product launch video, measured frame by frame)
   and the library's own numbers. The camera movement stays. The desk goes.

Both failures came from fixing one symptom. The user's rule was never "no scenes"; it was "no dead changes".

## What the reference does (measured)

| | Reference launch video, 58 s | Library, SaaS videos | The desk video, 45 s |
|---|---|---|---|
| Scenes | about 18 places, 29 measured shots | about 21 scene changes a minute (middle half 18 to 26) | 1 |
| Scene length | median 1.6 s per shot, about 3 s per place, longest 6.7 s | | 45 s |
| Backgrounds | 7 | | 1 |
| Hard cuts | 4 of 39 changes; the rest take about half a second | | 0 |
| Camera moves | 31 (32 a minute), all inside scenes | 18 to 26 a minute | 15, all across the desk |
| Things starting to move | 1.8 a second | 0.8 to 1.0 | 1.2 |
| Frames with nothing moving | 13.5 % | 13 to 16 % | 30 % |

Its places, in order: three keyboard keys close up on a dark blur; a frosted toolbar on a blue gradient; a white
page where that whole scene has become a small card with tags; a folder icon and four words on white; a dark
website being marked up, close; a grid of background pictures; the marked-up screenshot on a gradient with sliders,
then tilted; one giant button filling the frame; an editor with a timeline; a recording control; a forest desktop;
the recording inside the editor; a small thumbnail beside very large type; a chat; the library window; a full
frame of brand blue; the wordmark on white; the logo on black.

## The rules

1. **Many scenes.** Plan 14 to 22 scenes a minute: 2 to 5 s each, 8 s at most. A scene is a shot in the spec.
   `check` warns under 14 a minute and names any shot that is a desk (over 10 s, or a camera that travels more than
   2.5 frame widths).
2. **Each scene is its own place.** Its own container, its own size of things, its own layout. Decide the list of
   places from the brand and the idea, so every video gets its own variety: the product's real screen, the brand
   colour as a full frame, a light page, a dark screen, a photograph the user supplies, a close-up of one control,
   the object alone (a card, a phone), very large type. Never the same layout twice in a row. Background colour is not what
   makes a place: two of the three references keep one quiet ground for three quarters of the video and change what
   stands on it, with a large brand-colour shape, a panel or a picture moving behind the content (`scenes.md`).
3. **One thing per scene.** In a working scene the real screen fills 60 to 93 % of the frame width, or one corner
   of it is pushed in. In a chapter scene one icon or control and a few words sit on the quiet home ground for
   1.3 to 2.5 s. The two alternate (`scenes.md`). Nothing from other scenes is on screen. Vary the size on purpose: a close-up of three keys, then a whole window, then
   one button filling the frame.
4. **Inside a scene the camera holds its place. The elements do the moving.** Checked frame by frame against a
   fixed grid: in the references the main object of a scene moves under 1 % of the frame width while the scene
   plays. In the bybit-card v2 video it moved 5 to 13 %: every scene had the camera sliding sideways and zooming in,
   then out again, so the text slid while it was being read and the layout drifted to an edge. The user: "the
   camera looks not good". So, inside a scene:
   - **No sideways or up-down travel.** No `x` / `y` camera keys. (`check` warns over 3 % of the frame.)
   - **At most one slow straight push in, or pull out**, centred, in one direction only, up to 2 % of scale a
     second. Never in and then out. Many scenes have none.
   - **A push in on the part being used** is a real move: 0.4 to 0.6 s, then a hold. 0 to 8 times in a video.
   - **Text that is being read does not move.**
   - The life comes from elements: a container growing, parts arriving, a number counting, a line drawing, cards
     fanning, the pointer travelling. A row sliding past or a page scrolling is keyed on the row, not the camera.
   **At a scene change the camera does move:** the fast pull out, tilt, pan or blur that the change lands in. That
   move belongs to the change (`"out": {"type": "zoom" | "whip" | "blur" ...}`), not to camera keys at the end of
   the scene. Never move the camera to make a still scene look alive: move something in the scene.
   A warning about measuring: the analyzer's "camera moves" count only clear moves. It reported that video as
   "camera still 83 % of the time" while the camera drifted in every scene. Judge the camera on frames with a
   fixed grid, not on that number.
5. **No dead changes.** At most a third of the scene changes are hard cuts, and a hard cut lands in the middle of
   motion with the new scene already on screen. The others are carried by motion (table below).
6. **The product's output carries the story from scene to scene.** What one scene makes is what the next scene
   starts with: the screenshot becomes a card in the library, the card gets a background, the recording goes into
   the editor, the finished clip goes into a chat. That is the link between scenes: not a position on a canvas and
   not a decoration threaded through. Use `match_cut`, `carry` or `grow` for these (they count as content links;
   `check` requires some).
7. **Inside a scene, elements are reused and change shape** (a pill widens into a toolbar, a button becomes a
   menu): `w`, `h`, `radius`, `fill` on the same layer. Elements leave by scaling down or with the scene change,
   not by fading one by one.
8. **One pointer, big.** One `cursor` in `carry`, so it lives across scene changes. It is on screen only while it
   has a job: it moves in from outside the frame, clicks or drags, and its click causes the next thing; when it has
   nothing to do for a scene or more it moves off the frame. It never fades and never wanders over a type or brand
   scene (in the launch reference it is on screen in 11 of 13 beats and absent from the type and logo scenes).
9. **Motion never stops**, and it is real work: a toolbar growing, a slider moving, a line drawing, a number
   counting, words arriving one at a time. A title being read holds still while something else moves.
10. **Every key is ease-ease** (speed starts at zero, rises to a high peak, ends at zero). The build enforces it
    (`meta.ease_rule`). Use fewer, longer moves instead of many short keys.
11. **Motion blur on everything** (`meta.motion_blur`, on by default).
12. **Words are short and sit with the action:** 1 to 4 words, arriving word by word, in different sizes from
    scene to scene, never the same text block beside the same object.

## How one scene becomes the next

| Change | In the spec (`"out"` on the shot) | Use it when |
|---|---|---|
| Blur swap | `{"type": "blur", "dur": 14}` | the default soft change between two different places |
| A shape grows into the next background | `{"type": "grow", "from": "<layer>", "dur": 16}` | a button, card or colour of this scene is the ground of the next |
| Whip | `{"type": "whip", "dir": "left"}` | a fast change of subject |
| Zoom through | `{"type": "zoom", "amount": 180}` | going into a detail, or into a screen |
| Overlap | `{"type": "overlap", "dur": 12}` | same background, old parts leave while new ones arrive |
| Match | `match_cut` on a layer of the new scene | the same object in a new place or size |
| Carried element | `carry` | the pointer; the product's output travelling on |
| Cut on a move | `{"type": "whip"}`, or `{"type": "cut"}` with both scenes' cameras keyed | the commonest change in the two explainer references: the scene ends on a fast pull out, tilt or pan that accelerates, the cut lands in it, the next scene decelerates in |
| Hard cut inside motion | `{"type": "cut"}` | a punch-in within the same place; at most a third of all changes |

- **Blur swap** needs no comp of its own: the new background fades in over the old scene while one adjustment
  layer in the main comp blurs the whole frame (rising before the change, peaking in its middle, clearing after).
  `amount` sets the peak (default 110).
- Use 3 to 5 kinds in a video. A change has a cause on screen where possible: the click, the thing that grows.
- Not built yet: a whole scene shrinking into a card of the next scene (the reference does this once). Until it
  is, end the scene on a framed result and `match_cut` it to a card of the same size in the next scene.

## How to write it in the spec

```json
{"meta": {"fps": 25, "size": [1920, 1080], "bg": "page"},
 "carry": [{"id": "Cursor", "type": "cursor", "x": 2100, "y": 1200, "in": 30, "out": 400,
            "anim": [{"p": "x", "keys": [[30, 2100], [58, 1180, "ease-ease"], [140, 760, "ease-ease"]]},
                     {"p": "y", "keys": [[30, 1200], [58, 560, "ease-ease"], [140, 610, "ease-ease"]]}], "click": [62, 148]}],
 "shots": [
  {"id": "S01", "name": "Keys, close", "dur": 45, "bg": "night", "camera": {"zoom": 140, "anim": [{"p": "zoom", "keys": [[0, 150], [45, 138, "ease-ease"]]}]},
   "out": {"type": "blur", "dur": 12}, "layers": ["..."]},
  {"id": "S02", "name": "Toolbar on the brand colour", "dur": 110, "bg": "brand", "camera": {"anim": [{"p": "zoom", "keys": [[0, 100], [110, 112, "ease-ease"]]}]},
   "out": {"type": "grow", "from": "Result card", "dur": 16}, "layers": ["..."]},
  {"id": "S03", "name": "The result in the library", "dur": 60, "bg": "page", "out": {"type": "whip", "dir": "left"}, "layers": ["..."]},
  {"id": "S04", "name": "One giant button", "dur": 40, "bg": "page", "camera": {"zoom": 220}, "out": {"type": "blur", "dur": 12}, "layers": ["..."]}]}
```

- Give each scene a `name` that says the place and the size ("Keys, close", "One giant button").
- `moments` still exist for a scene with two beats, but a moment is not a substitute for a scene: a new place is a
  new shot with its own `bg` and camera.
- After Effects still builds everything into the one main comp; scenes are stretches of layers with a marker at
  each start.

## Checking it

- `build.py check` warns about: too few scenes a minute, a shot that is a desk, more than a third hard cuts, more than one pointer, fade exits. Fix each, or say why it stays.
- `build.py life`: scene changes a minute, whole-frame moves a minute and the share of still frames against the
  library.
- On the storyboard sheet, before the user sees it: do the stills look like different places? Cover the words:
  can you still tell the scenes apart? Is the main thing a different size from the scene before?
- Numbers are not enough. The user judges by watching; say which parts were not looked at.

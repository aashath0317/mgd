# Storyboard: {{NAME}}

The video is many scenes, each its own place, joined by motion (`<skill>/references/flow.md`): one row per **scene**
(S01, S02 ...), 18 to 22 a minute. For each scene write the place (background, what fills the frame and how large), what the
viewer reads and when, what the camera does inside it, how it changes into the next scene, and what it hands on
(`<skill>/references/plan.md`, section 7). Times in seconds and frames at the video's frame rate. The example storyboards of the brief's style
(`<skill>/references/scripts.md` says where they are) show how many scenes, how long, and how each one leaves. This is the plan in words. After it comes the spec and `build.py board`, which draws it as pictures: **the user approves the pictures before anything is built in After Effects.**

| # | Time (frames) | Length | Kind (chapter / working) | Place (background; the one thing that fills the frame; how large) | Words (voice / on screen) | Reads (what, with its window in s) | Camera inside the scene | The one main move | Change into the next (blur, grow, whip, zoom, overlap, match, cut) | Hands on (the output the next scene starts with) | Sound | Assets (slot names) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S01 | 0:00.00 (0-74) | 3.0 s | | | | | | | | | | |

Before the spec, read the Place column from top to bottom: are two neighbours the same background, the same size or the same layout? Change one.

## Asset slots in this storyboard

Every real image the video needs, named now so the build makes a placeholder for it.

| Slot | Kind (avatar, portrait, logo, screenshot, product, background) | Used in shots | What it shows | Shape |
|---|---|---|---|---|
| `PHOTO_avatar_01` | avatar | S02 | | circle |

## Scene links

Four scenes joined by pushes look like four unrelated videos. Decide here what ties them together; the build checks it.

- **The thread:** one element that is on screen from the first scene to the last (a dot, a line, a cursor, a card, the
  logo mark). Say what it is in each scene (the full stop of the headline, the bullet of a title, the button) and how it ends.
- **Per scene change**, in the table's "Link to next scene" column, name the link and the element:
  an element stays on screen (`carry`); a shape of this scene grows into the next background (`grow`, from which
  layer); the next scene starts on a shape exactly where one of this scene's was (`match_cut`, which two); the scene
  whips out and the next whips in (`whip`, direction); old leaves while new arrives with no cut (`overlap`);
  a push or a zoom (motion only: the scenes still need something in common). A hard break is allowed on purpose: say why.
- **Background:** most scene changes in the library keep the background colour. Say where it changes and what makes
  the change (a shape that grows, a panel) rather than a bare cut.
- Check against `Knowledge/PLAYBOOK.md`, section 2b: the share of scene changes that carry content, and examples of each link.

## Design

- Palette (hex and the role of each colour), with the ratio of background to brand colour.
- Type: families, weights, sizes as a share of frame height, tracking.
- Shapes: corner radius, stroke widths, shadow (blur, offset, opacity).
- The motif that recurs, and how it ends as the logo.
- 3 to 5 styleframes: describe each in two lines (or build them as stills with `build.py proto`).

## Motion rules for this video

- Entrance: ___ frames, ease ___ . Exit: ___ frames, ease ___ . Stagger gap ___ frames, order ___ .
- Camera: what drifts during holds, and by how much.
- Transitions: which type between which shots, and what carries across each one.
- Where this video departs from the library medians in the brief, and why.

## Other formats

For each format beyond the first: what is re-framed, what is stacked, what is dropped.

## Approval

- [ ] Every scene change has its link written in the table, and at least one of them carries content.
- [ ] The user has approved this storyboard (date, any notes).

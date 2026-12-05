# Storyboard: {{NAME}}

The video is one continuous piece (`<skill>/references/flow.md`): one row per **moment** of the shot (M01, M02 ...), and a new
scene (S02 ...) only where a real cut is needed. For each moment also write what the viewer reads and when, and the object that
opens the next moment (`<skill>/references/plan.md`, section 7). Times in seconds and frames at the video's frame rate. The example storyboards of the brief's style
(`<skill>/references/scripts.md` says where they are) show how many scenes, how long, and how each one leaves. This is the plan in words. After it comes the spec and `build.py board`, which draws it as pictures: **the user approves the pictures before anything is built in After Effects.**

| # | Time (frames) | Length | Words (voice / on screen) | Reads (what, with its window in s) | Picture | Framing and camera (with ease) | What stays, and what it becomes | The one main move | Hands off to next (the object that opens it) | Sound | Assets (slot names) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| M01 | 0:00.00 (0-74) | 3.0 s | | | | | | | | | |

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

# Planning a video: story, direction, storyboard, review

Read this after the brief and before the script is fixed. `flow.md` says how the picture moves; this file says what
the video is about, what it looks like in numbers, and how to judge it before the user sees it.

The method is adapted from the planning references of HyperFrames (HeyGen, Apache 2.0), rewritten for After
Effects and for this user's rules. Where the two differ, the user's rules win; the differences are listed at the end.

`scenes.md` has the two story shapes (launch video, explainer) and the anatomy of a scene, measured on three
references the user chose. Where this file's beat shares differ from it, `scenes.md` wins.

## Order of work

1. Brief (`brief.md`).
2. **Three story options** (`storylines.md`). The user picks one. Skip when the user handed over a finished script
   or storyboard: then follow theirs.
3. Script (`script.md`, `references/scripts.md` for the style's formula).
4. **Direction in numbers** (`direction.md`).
5. **Picture ideas** (`build.py ideas`): one sheet of reference frames per script line. Look at each and note the
   idea taken, per line, in `storyboard.md`.
6. Storyboard in words (`storyboard.md`), spec, `check`, `life`, `board` (with its layout-variety line, section 7a).
   The user approves the pictures.
7. Build, verify.
8. **Review** (`REVIEW.md`) before the user is shown the video.

## 1. The one thing

Before any story option, write in `storylines.md`:

- **What it is**, in one line a stranger understands ("You can now ...").
- **The one thing to remember** after the video, in the viewer's words, not the slogan.
- **One viewer doing one real task**, from the moment they need the product to the result. That task is the spine.
  One real piece of data (a price, a file, a message, a number) travels through it from the first second to the payoff.
- Facts apart from creative choices. Every claim on screen comes from the user, their site or their screenshots, in
  their own wording. Do not derive a claim they did not make. A number that is only an example is marked as one.

A list of features, three cards in a row, a logo and a web address is not a story. Most weak videos are good
motion around no story.

## 2. Three story options, then one

Write three options that are three different videos, not three titles for one. Each has its own **device** (what
the story is) and its own **form** (how the camera carries it). Sketch five or more pairs first, drop what the
product cannot carry, keep the three that differ most, and make one of them the bold one.

| Device | What the viewer sees |
|---|---|
| A moment in someone's day | a person, a time, the message that creates the need |
| The pointer does the work | one cursor carries, drags, draws and clicks; every change has a cause |
| The feature as the hook | the feature already working on something recognisable in the first half second |
| The result first | the finished output plays, then the camera pulls back to where it came from |
| One object across the video | the thing being made travels through every stage and keeps changing |
| Before and after | the old way as a scene, then the new way; the new side is calm while the old side churns |
| Type carries the argument | very large moving type and colour fields |
| A number lands | one real number, earned by what came before, then made physical |

| Form | What the viewer sees |
|---|---|
| One continuous take | the camera never cuts; it pushes, pulls and travels from one place into the next |
| Object-to-object chain | every part ends on the thing that opens the next: a button becomes a card becomes a phone |
| An endless zoom | the camera dives into a detail that turns out to be the next place |
| A flight across one canvas | each idea is a stop on the route |
| One frame that rebuilds | one composition keeps rearranging itself and never leaves the frame |
| Match on a shape | one shape holds while everything around it changes |

Whatever the form, the video is many scenes, each its own place, joined by motion (`flow.md`). "One continuous
take" means no dead cut, not one canvas with everything laid out on it: the camera goes into a detail and comes out
in the next place. Each option also lists its **places** in one line (the backgrounds and what fills the frame in
each), so the user can see the variety before picking.

Each option says: its name; device and form; in two sentences what the viewer sees and feels; the first two
seconds exactly; its beats in one line; its look in one line; its sound in one line. Words only: build nothing for
an option before one is picked. Put your recommendation first with the reason in one clause. Show the three, stop,
and wait for the pick. A mix ("A's opening with C's middle") is one option.

## 3. Hook and beats

- The first two seconds are the densest of the video. Frame 0 is the thumbnail: never empty, never a logo alone.
- Open on the feature working, on the real moment that creates the need, or on the problem itself. Let the old way
  fail on screen before the product brings relief.
- A common shape (scale it; `references/scripts.md` has the measured shape per style):

| Beat | Share | Job |
|---|---|---|
| Hook | about 8 % | the need, or the feature already working |
| Tension | about 12 % | the old way failing on screen |
| Reveal | about 8 % | the product named, 20 to 30 % in |
| Proof | about 40 % | the real task in the real interface as 3 to 6 verbs, one each |
| Payoff | about 20 % | the result arrives, the biggest moment, once, 60 to 80 % in |
| Claim | about 8 % | the one thing, in one line |
| End card | about 8 % | the logo carried in, name and call to action, held 2 to 3 s |

- In each proof step keep only what the pointer touches and what proves the line. Delete the rest of the screen.
- Titles: at most 6 words a line, one line at a time. A line stays about 0.3 s per word plus 0.5 s; the last line
  at least 2 s. Too many words: cut words, never shrink the type.
- Avoid the worn words: unlock, seamless, supercharge, game-changer, revolutionize, effortless, "in seconds"
  unless measured. Do not open on "Introducing" or "Meet".
- With a voice, the screen never repeats the spoken sentence word for word.

## 4. The product on screen

- Everything that claims to be the product is rebuilt from the user's real screens (SKILL.md, "Product screens").
- **Establish, isolate, return.** Show enough of the real interface to locate the task; bring the one chart, field
  or result forward at 1.6 to 2 times its real size and let it work (a line draws, a result fills in); then carry it
  back into its place or pull back to show where the result is used. A video made only of floating close-ups loses
  the product they belong to. A camera move over a frozen screen is not the product doing something.
- Never a small window in the middle of an empty frame. The main thing of each part fills at least 40 % of the
  frame's width or height.
- **The pointer is big:** about 9 % of the frame height (the default size), enters from outside the frame, and its
  click causes the next thing on the same frame.
- The logo lands once, with weight, on the end card: carried in, wiped in or clicked into place, never faded in and
  never docked small in a corner before that. The accent colour is rationed: one word, the payoff, the end card.

## 5. Direction in numbers (`direction.md`)

Adjectives are where the default look comes from. "Premium, modern, clean" produces the same video every time.
Write a number wherever an adjective would stand:

```text
GOAL:    what the viewer feels or does at the end, one sentence
OUTPUT:  size, frames per second, length in frames
LOOK:    background (hex), text colour, one accent and where it may appear;
         headline typeface, weight, size in px, tracking; body the same;
         corner radius, stroke width, shadow (offset, blur, opacity)
OBJECTS: every thing the viewer must recognise without a label, and what makes it readable
MOTION:  the ease for arriving, moving, leaving and for the camera (all start and end at zero speed);
         lengths and stagger gaps in frames
MOMENTS: one line each: frames, the one main move, what the viewer reads and when, the sound,
         and what it hands to the next moment
BANNED:  the defaults below, plus what this video must not become
CHECK:   the frames to look at, and what each must show
```

| The word | Becomes |
|---|---|
| premium | a material with numbers: a shadow of 0 / 24 px / 18 %, one accent on one word per moment |
| modern | a camera and a type system: a 30-frame push, headline at 9 % of frame height, tracking -2 % |
| clean | a grid and a ration: 96 px margins, the accent once per moment |
| dynamic | one main move per moment, a new thing every 2 to 4 s, changes on the music's bar |
| playful | springs on position and scale (never on opacity or colour), poses exaggerated 10 to 30 % |

- One main move per moment. Supporting moves travel 50 to 70 % as far and start 100 to 200 ms after it.
- Text meant to be read is at least 28 px at 1080.
- The next element starts when the one before is 30 to 50 % done. Fully one-after-another looks robotic; all at
  once looks cheap. Leaving takes about half as long as arriving.

### Banned by default

These are where a machine-made video lands when nothing is decided. Each is banned unless the brand's own
material uses it, and then only as the brand uses it (FydBlock's brand is dark: its dark background stays):

- a dark empty background with small things floating in the middle;
- glow, neon, glowing rings and floating particles as decoration;
- purple or blue gradients and glass cards with no reason;
- everything centred; everything fading in at once; every element fading and sliding up;
- text that moves while it is being read; a title that keeps drifting after it lands;
- corner labels, frame borders and readouts as decoration;
- three cards in a row, a grid of numbers, a title over a dimmed screenshot;
- the logo docked in a corner;
- every part entering the same way.

After the first render, name every default it used anyway, add it to the BANNED line and fix it.

## 6. Changes with a cause

Use 3 to 5 kinds in a video, each caused by something on screen. All of these can be built today (`build.md`).

| Change | How it is built here |
|---|---|
| Zoom through a button | the camera travels to the button, then the button's own layer scales past the frame and its fill becomes the next background |
| An object becomes the place | a pill or card grows past the frame while its corner radius shrinks; the new content scales up while it still grows |
| Morph | one container widens into the next (`w`, `h`, `radius` on the same layer) |
| Carry across | the result shrinks, travels and lands inside the next thing as that builds around it |
| Colour flood | the main object stays while the background rect changes colour in about 10 frames |
| Whip | a fast camera travel of 4 to 8 frames; motion blur does the smear |
| Match on the click | the click's rebound opens the next thing from the button; it arrives slightly large and settles |

## 7. Storyboard additions

Each moment in `storyboard.md` also says:

- **Place:** the background, the one thing that fills the frame and how large it is. No two neighbours alike.
- **Reads:** what the viewer must understand, in order, each with its window: `the pointer finds the button
  (0.4-1.2 s); "Create Account" lands (1.2-2.6 s)`. Windows do not overlap and each is long enough for its words.
- **Sound:** the music's state and the effects on visible actions.
- **Hands off:** the object that opens the next moment.

Notes from the user on one card change only that moment; the others stay as approved.

### 7a. No two neighbours with the same layout (measured)

The third finished storyboard (a property reel, 21 scenes) passed every number and the user still said "every scene
looks the same layout": the title top left, a card on the left, the presenter circle on the right, the caption pill
under it, the map behind, 21 times. `board` now measures it. A scene's layout is where its edges are on a 16-column
grid; two scenes are compared from 0 (nothing in the same place) to 1 (everything in the same place).

| | Next scene alike (median) | Scene changes that keep the layout |
|---|---|---|
| Reference videos (736, 7,304 pairs) | 0.21; three in four under 0.40 | 10 in 100 |
| the property reel, rejected | 0.48 | 5 of 20 |
| bybit-card, fydblock | 0.18 | 0 and 1 of 13 |

`board` prints the line, writes it at the top of the storyboard page (red when it fails) and saves
`storyboard/layout_variety.json`. It fails when a scene is more alike to the next than 0.40 (median), when a quarter
of the changes keep the layout, or when one layout is used by more than a third of the scenes. Do not show a
storyboard that fails without saying so.

How to get variety without losing the brand:

- **Give every scene a layout from this list, and never the same one twice in a row:** one object filling the frame;
  type alone, centred and large; a split (object one side, words the other), then mirrored; a row or stack of cards;
  a close-up of one part at 1.6 to 2 times; a wide view of the whole; an object scene with no card at all; a full-
  frame picture with one label.
- **Change size before you change content.** The same card at 30 % of the frame and at 80 % are two layouts.
- **Fixed elements stay small and few.** A logo, a presenter circle or captions that the brief requires in every
  scene are fine, but they are the only things allowed to repeat, and the presenter or caption can change side or
  size between chapters. Chapter tags and titles do not sit in the same corner for the whole video.
- **The home ground can repeat; the arrangement on it cannot.** One background for half the video is what the
  references do (`scenes.md`). The same arrangement on it is a template.
- `python scripts/sameness.py <project>` measures the stills again without redrawing them;
  `python scripts/sameness.py calibrate` rebuilds the reference numbers (`Knowledge/layout.json`).

## 8. Review before the user sees it (`REVIEW.md`)

You wrote the timeline, so you know what happens. The viewer sees it once, at full speed. After `check`, `life`
and (with After Effects) `verify`:

1. Take stills: each moment just after it starts and at its middle (`board` gives these), plus frames just before
   and after every change.
2. Describe each still in one sentence as a stranger would, naming every object. An object you would have to
   explain is a top fault.
3. Read the stills in order. Does each cause the next? Cover the words: do the pictures still tell the story?
4. Go through them once per question: does it read as what it is; does the main thing stand out from the
   background; is anything cropped, covered or floating; is any line on screen too briefly for its words; which
   banned defaults are on screen.
5. Write each fault as one line: `t=4.2 s, where, problem -> exact change, what stays`. Rank: **P0** breaks the
   read (unreadable, wrong, broken), **P1** weakens it (a dead stretch, a soft payoff, a jump), **P2** polish.
6. Fix every P0 and the P1s worth the time: text first, then timing, then detail. Look again only at what changed.
7. Never score the video out of 10. A score finds nothing to fix.

`REVIEW.md` in the project, and its short form in the reply to the user: the choices you made and the story
options not built; what was measured and what was only looked at; what nobody checked (the sound was measured, not
heard; the motion was judged from stills); the weakest moment and what you would change; warnings kept on purpose.

## Where this user's rules differ from HyperFrames

- **Ease.** HyperFrames lets an arrival start fast. Here every move starts and ends at zero speed with a high peak.
- **Constant motion.** HyperFrames wants a landed title dead still and calls pulsing rings and breathing loops
  machine-made. Here motion never stops, so keep things moving with **real work**: a number counting, a chart
  drawing, rows arriving, the pointer travelling, the camera easing on. A decorative pulse or float is the last
  resort, not the plan. A title that is being read does hold still; the motion is elsewhere.
- **Cuts.** The same as HyperFrames: at most a third of the changes are hard cuts, and worlds change through
  motion or through an object on screen (`flow.md`).

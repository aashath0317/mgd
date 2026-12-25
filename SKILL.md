---
name: mgd
description: MGD, the motion graphic designer. Makes finished SaaS, product and promo motion-graphics videos in 3D, flat 2D or Combined (2D story with 3D objects where needed) from a short brief. It asks which look first (2D and Combined are then made by easy-saas-film, 3D here), writes the script, makes voice, music and effects, builds an HTML film and rebuilds it in After Effects in one go (3D with GLB models and environment light, 2D with vector layers). Use when the user wants a new video, product promo, explainer or ad (a logo promo or logo animation: use logo-promo), or wants one changed, needs a storyboard, voice, sound or delivery in other formats, or says "use mgd". Also use to analyse or break down a reference video (cuts, moves with After Effects ease values, camera, text, colour, beats, voiceover), to answer how a move, transition or pacing was done, to add videos to the library, update the playbook or stats, or search techniques. Lessons, practice checks and quizzes only when the user asks to be taught.
---

# MGD: Motion Graphic Designer

The skill's name is `mgd` (until 2026-12-04 it was `motion-video-analyzer`). The user starts it with "use mgd" or `/mgd`.

**What this skill is for, in this order:**

1. **Making videos (the main job).** The user says what it is about; you do the work: script, voice, HTML film,
   After Effects, checks, delivery. Go to "Making a video". The user does not animate anything by hand.
2. **Analysing reference videos** and keeping the knowledge base that build mode takes its numbers from.
3. **Training mode**, only when the user asks to be taught. Never offer a lesson, a practice or a quiz when the user
   asked for a video, and never make the user study before a video is made.

Scripts measure; you read the result and write. A model cannot watch a video, so never describe timing, easing or
sound from looking at frames alone: run the analyzer and quote its numbers, with frame numbers.

**Is it about the logo itself?** Logo promo, logo animation, logo reveal, intro, outro, sting, ident: **load the skill `logo-promo` and follow it** (the user, 2026-12-25: a logo promo made here came out "saas like"). It is not a short product film. Nothing below applies to it.

**A company, event or anniversary film in 3D?** "3D brand film", "corporate video", "event opener", "broadcast design", a camera that flies through a world: **load the skill `3d-brand-film` and follow it** (Blender). Also offer it in one line when the user picks 3D with Blender and the product is not a screen: logistics, energy, industry, building, finance, telecom.

**The look comes first.** Before any new video ask the user "2D, 3D or Combined?" (skip it only when they already said) and wait for the answer. Say what they are in one line each:
2D = flat drawings; 3D = solid objects; Combined = the 2D story, with a real 3D object only in the few scenes that need it.
For 3D and Combined ask in the same question **"Blender or built-in 3D?"**: built-in = soft matte objects, live and turnable in After Effects; Blender = real glass, metal, marble or a dark cyber look, slower, each object a finished clip.
Both are optional and the user picks (2026-12-24); skip it when they said it. No Blender on this PC: say so and use built-in.
**2D or Combined: load the skill `easy-saas-film` and follow it from start to finish (Combined: with its `references/combined.md`). 3D built-in: carry on here. 3D with Blender: load `easy-saas-film` and follow its `references/blender-look.md` (`--style=blender`).** (The user's rules, 2026-12-23 and 24.) 2D projects that were
started with mgd stay in mgd; without `easy-saas-film` on the PC, mgd makes the 2D film itself (`--look=2d`).

## In ChatGPT or Codex

This skill also runs in the ChatGPT desktop app and Codex. The commands below use `$HOME/.claude/skills`; `install.cmd` puts the skills there and in
`$HOME/.agents/skills`, so they work unchanged. If only one of the folders exists, use that one. "Load the skill X" means: read `X/SKILL.md` next to this
folder and follow it. After Effects, the browser and ffmpeg run outside the sandbox: ask the user to approve those commands.

## First, on any PC: what is here

The skill is a folder, so it works on any PC and with any Claude account. What a PC can do depends on what is
installed on it. Find out before anything else, with any Python 3.10 or newer (`python`, or `py -3` on Windows, `python3` on a Mac):

```bash
S="$HOME/.claude/skills/mgd/scripts"
python "$S/setup.py"                 # check only: what this PC has, what works here, the work folder, the Python to use
python "$S/setup.py" --install       # once per PC: the Python packages for build mode (200 MB download, 500 MB on disk) into <work folder>/.mva/venv
python "$S/setup.py" --root "<folder>"   # where projects are kept (default: <home>/Motion Videos)
PY="$(python "$S/setup.py" --python)"    # the Python to run every other script with
```

- **A new PC** (the check says the Python or its packages are missing): tell the user what is missing and that
  `--install` downloads about 200 MB of Python packages, and wait for a yes. Python itself, ffmpeg, a browser,
  After Effects and fonts are the user's to install: say which are missing, with the command the check prints.
- **No After Effects on this PC:** say so once, before the build. `build.py render` then draws the video with the
  browser prototype: the same spec, timing and layout, but no After Effects project to hand-edit, and `ae` and
  `verify` are not available. Script, storyboard, sound and delivery work the same.
- **No reference video library on this PC:** videos are made from the knowledge packed with the skill
  (`<skill>/knowledge/`: PLAYBOOK.md, STATS.md, eases.json, measured on about 200 videos). Analysing new videos and
  training mode are not available there; say so if asked, do not try.
- **Names used below.** `ROOT` is the work folder the check prints. `Projects/` and `Knowledge/` are folders in it.
  Where this file says `Knowledge/PLAYBOOK.md` and the PC has no library of its own, read `<skill>/knowledge/PLAYBOOK.md`.
- Settings: `<skill>/config.json` holds the defaults; `<skill>/config.local.json` holds this PC's own values (work
  folder, Python, After Effects folder, library folders) and is written by `setup.py`.
- Keep heavy files in the work folder, not in the user profile. Ask before installing anything large.

## Commands (analyzer: needs the reference library and its tools on this PC)

```bash
"$PY" "$S/mva.py" setup                       # once: OCR languages, face model, Demucs weights
"$PY" "$S/mva.py" analyze "<video.mp4>"       # one video (add --force to redo, --no-audio to skip sound)
"$PY" "$S/mva.py" batch                        # every video in the library not analysed yet; resumes; run in the background
"$PY" "$S/mva.py" index                        # rebuild Knowledge/INDEX.md
"$PY" "$S/mva.py" links                        # what ties each scene to the next, for every analysed video (no new decode; run kb after)
"$PY" "$S/mva.py" kb --clips 6                 # rebuild STATS.md, PLAYBOOK.md, techniques.json, gallery.html (+ 6 loop clips per technique)
"$PY" "$S/scriptboard.py"                      # script + storyboard of every analysed video, and Knowledge/SCRIPTS.md (structure per style)
"$PY" "$S/mva.py" find "zoom transition"       # technique search: every example with time, frame sheet and clip (add --clips 6 to cut clips)
"$PY" "$S/calibrate.py" --blur                 # accuracy check against a clip with known answers -> Knowledge/_calibration/report.md
```

Speed: about 2 seconds of work per second of video (first video in a run is slower: models load once). The moves
stage runs on several processor cores (`"workers"` in config.json, default 5) while the sound stage runs on the graphics card.
Run `batch` in the background; it skips videos that already have `analysis.json` and keeps Windows awake while it runs.

## The knowledge base (Knowledge/)

`kb` rebuilds everything from the `analysis.json` files and the lessons in each `breakdown.md`, so run it after new
videos or new breakdowns. Nothing is appended twice: a technique is one row with "seen in N videos".

| File | What it is |
|---|---|
| `INDEX.md` | Every analysed video. |
| `STATS.md` | Medians overall, per category, per year, strong against the contrast set; reposts and showreels listed. |
| `PLAYBOOK.md` | Easing library, transitions, how scenes are linked (section 2b), entrances, exits, stagger, camera, text, photo slots, colour, sound, lessons. The notes block at the top is hand-written and kept. |
| `SCRIPTS.md`, `videos/<slug>/storyboard.md` | How scripts are built per style (length, words, beats, brand and call-to-action timing, end cards), and the script and storyboard of every video. Built by `scriptboard.py`; beat names are guesses. |
| `gallery.html` | Browse techniques with frames and loop clips. Open it in a browser. |
| `techniques.json`, `clips/`, `reels.json` | The search index, the loop clips, and which showreel shot came from which video. |

Reposts (same picture, same length) count once. Showreels and compilations are matched back to their sources and kept
out of the numbers. The contrast set is only used for the strong-against-weak table.

## Making a video

**Read `references/film.md` and follow it. It is the way the user approved, and the default for every new video:**

```
"2D, 3D or Combined?" -> script -> voice and word times -> HTML film -> check -> After Effects -> check -> deliver video and project together
changes afterwards: inside the After Effects project (`build.py change`)
```

`build.py new "<name>" --look=3d|2d` starts it, and `build.py` runs every step. The film and the After Effects project are built by the skill
`html-to-ae-video`, which must sit next to `mgd`; the user never has to call it. When a rule below disagrees with `film.md`, `film.md` wins.

What still holds from below for a film: the script and voice rules, "Real first", every sentence has its own picture, no two neighbouring
scenes share a layout, words arrive with the voice, ease-ease, motion blur, no riser, and nothing invented for a real brand.

## The older builder: storyboard and spec (existing projects, or when the user asks for a storyboard)

Read `references/build.md` first: it has the order of work, the spec format and the limits. Short version:

```bash
B="$S/build.py"
"$PY" "$B" new "Product name" --look=2d --storyboard   # Projects/<slug>/: brief.md, script.md, storyboard.md, starter motion_spec.json
"$PY" "$B" check <project>          # compile the spec; lengths, scene links, empty frames, warnings
"$PY" "$B" board <project>          # the storyboard as pictures (storyboard/storyboard.html + .jpg): the user approves this
"$PY" "$B" life <project>           # alive or rigid: motion measured on the prototype against the library, scene by scene
"$PY" "$B" proto <project>          # proto/index.html: scrub the timing in a browser
"$PY" "$B" ae <project>             # build the After Effects project (--shots S03 rebuilds only that shot)
"$PY" "$B" render <project>         # aerender, in parts -> renders/<slug> 16x9 preview.mp4 (no After Effects, or --proto: drawn by the prototype)
"$PY" "$B" verify <project>         # After Effects values against the spec, render against the prototype
"$PY" "$B" assets <project>         # asset_request.md: which images to send, with a picture of each slot
"$PY" "$B" replace <project>        # images from assets/inbox into their slots, with size / crop / face checks
"$PY" "$B" voices                   # the ElevenLabs voices on the user's account
"$PY" "$B" voice <project> --voice <id>   # one voice clip per script line with ElevenLabs -> audio/vo/
"$PY" "$B" ideas <project>          # how reference videos pictured lines like each script line -> ideas/ (before the storyboard)
"$PY" "$B" words <project>          # when every word of every voice clip is spoken -> audio/vo/words.json
"$PY" "$B" sync <project>           # picture against voice, word by word; scene changes against sentence ends (--apply fixes)
"$PY" "$B" sfx <project>            # the effects the cues need, with ElevenLabs -> audio/sfx/<kind>.wav
"$PY" "$B" sound <project>          # cues from the motion, effects from audio/sfx/, measured mix (--music, --vo, --no-sfx)
"$PY" "$B" deliver <project>        # masters, other formats, captions, QA.md
```

- **Design the video as many scenes, each its own place, joined by motion. Read `references/flow.md` before the
  storyboard; it comes before every other design rule here.** Two finished videos failed in opposite ways: the
  first was scene by scene with dead cuts (rated 30 %); the second avoided cuts by laying everything out on one
  canvas and sliding the camera across it ("every video looks like a desk with everything placed on it"). In short:
  - **14 to 22 scenes a minute**, 2 to 5 s each (8 at most). A scene is a shot in the spec.
  - **Each scene is its own place:** its own container, size of things and layout, chosen from the brand and the
    idea so every video gets its own variety. One home ground may run through most of the video; then a large
    brand-colour shape, a panel or a picture changes behind the content. Never the same layout twice in a row.
  - **One thing per scene, large** (at least 40 % of the frame), with nothing from other scenes on screen. Vary the
    size: a close-up, then a whole window, then one button filling the frame.
  - **Inside a scene the camera holds its place; the elements do the moving.** No sideways or up-down camera
    travel inside a scene (in the references the main object moves under 1 % of the frame; in the rejected
    card-film v2 it slid 5 to 13 % in every scene, text included). At most one slow straight push in or pull
    out, one direction only, up to 2 % a second; never in and then out. A push in on the part being used is a
    real 0.4 to 0.6 s move, 0 to 8 times in a video. Text being read does not move. The fast camera move belongs
    to the scene change (`out`), not to camera keys. `check` warns about sliding, pumping, fast drift and a camera
    keyed in most scenes.
  - **No dead changes.** At most a third hard cuts, and those inside motion. The rest are carried: `blur` swap,
    `grow`, `whip`, `zoom`, `overlap`, `match_cut`, a carried element.
  - **The product's output carries the story:** what one scene makes is what the next one starts with (the
    screenshot becomes a card in the library, the clip goes into a chat). That is the link, not a decoration.
  - **Inside a scene, elements are reused and change shape**, and leave by scale or with the scene, not by fading.
  - **One big pointer**, in `carry`, so it lives across scene changes. It is on screen only while it has a job
    (a click, a drag); it comes and goes by moving off the frame, never by fading, and never wanders over a scene
    it does nothing in.
  - **Motion never stops**, and it is real work: something growing, sliding, drawing, counting, typing.
  - **Every key is ease-ease: in After Effects' speed graph each move starts at zero, rises to a high peak
    and ends at zero.** The user showed this in the graph editor: flat steps (linear keys) are wrong, low humps
    are wrong. The build enforces it for every layer and the camera (`meta.ease_rule`, default `"zero"`). Only
    typed text keeps an even pace. Use fewer, longer moves instead of many short keys.
  - **Motion blur is on for everything** (the default, in the prototype's renders and in After Effects).
  - **Words are short and sit with the action:** 1 to 4 words, word by word, in different sizes per scene.
  - `check` warns about too few scenes, a shot that is a desk, too many hard cuts,
    more than one pointer and fade exits. Fix them before the storyboard is shown.
- **How the story flows and how a scene is built: read `references/scenes.md`** (from full breakdowns of three
  references the user chose: one launch video, two explainers). In short:
  - **Pick the story shape from the brief.** *Launch video* when the product can be watched being used: its own
    workflow in order, one verb per step, no problem act, sparse voice (about 115 words a minute), the pointer is
    the hero. *Explainer* when the value is an argument: hook, the problem as objects that misbehave, the reveal,
    what it is in one phrase and 2 or 3 promises, 3 to 6 features or how-it-works beats, life after, the offer;
    dense voice (150 to 165 words a minute, no pause over 1 s), the hero is the logo icon or the brand's colour
    shape, and people's faces.
  - **Every sentence of the voice has its own picture.** A feature is one sentence, one container, one result.
  - **A new place every 3 to 4 s** (14 to 19 a minute). Kinds of scene: working, object, chapter, type, brand.
    Never the same kind more than twice in a row.
  - **One quiet home ground for 50 to 76 % of the time and one accent colour.** Variety comes from the container,
    its size and its layout, and from a large shape in the accent colour moving behind the content, not from many
    background colours.
  - **A scene has at most six layers:** ground, a large brand shape, one container, its contents, a caption, the
    hero that travels. It builds in that order; the container reacts (a number counts, a chart draws, a tag slaps
    on); the camera mostly stays still; a fast move begins and the change lands inside it.
  - **Few captions:** 20 to 40 words in the whole video, 1 to 6 at a time; when one is on screen it is usually the
    picture. Numbers that matter are large and count.
  - **Things come back:** objects and faces from the first 10 s return later, changed. Recap with a place that
    holds the earlier results, not with a list.
  - Follow `scenes.md` section 9 to choose the scenes for a new product.
- **Plan before the script: read `references/plan.md`.** `build.py new` writes the files for it.
  - `storylines.md`: the one thing the video says, then **three story options** that are three different videos
    (a device and a form each), in words only. Show them, recommend one, and stop until the user picks. Skip only
    when the user handed over a finished script or storyboard.
  - `direction.md`: the look and the motion **in numbers** (hex, px, frames, eases), one line per moment, and the
    list of **banned defaults** (small things floating in an empty frame, decoration glow, everything centred,
    everything fading and sliding up, three cards in a row, the logo in a corner, every part entering the same way).
  - Changes between parts have a **cause on screen** (zoom through the button that was clicked, a card grows into
    the next place, a colour flood, a whip); 3 to 5 kinds in a video.
  - The **pointer is big** (about 9 % of the frame height, the default) and enters from outside the frame.
  - Keep motion going with **real work** (numbers counting, charts drawing, rows arriving), not with decorative
    pulses. A title being read holds still; the motion is elsewhere.
  - **Review before the user sees the video** and write `REVIEW.md`: describe each still as a stranger would,
    rank faults P0 / P1 / P2 with the exact change, fix every P0, and say what was only judged from stills.
- **Script and storyboard per style.** Before writing either, read `references/scripts.md`: the script formula for
  each style (SaaS UI, 2D character, 3D and isometric, mobile app promo, collage, kinetic typography and branding,
  logo promo or brand reveal), with word budgets and seconds per beat. The numbers are in `Knowledge/SCRIPTS.md`,
  and every reference video has its own script and storyboard to read as an example
  (`Knowledge/videos/<slug>/storyboard.md`, or `<skill>/knowledge/storyboards/<slug>.md` on a PC without the
  library). Learn structure from them; never reuse their wording or design.
- **The storyboard is shown as pictures, and that is what the user approves.** Order: brief, script, `storyboard.md`
  (the plan in words), then `motion_spec.json` with the layout of every scene, then `build.py board <project>`. It
  writes `storyboard/storyboard.html` (one card per scene: a still drawn from the spec, time, words, what moves, your
  images, how it leaves) and `storyboard/storyboard.jpg` (one sheet). Look at the sheet yourself first and fix what
  is wrong (text outside the frame, an empty scene). Then send the user the sheet and the link to the page, and stop.
  - Ask "What should change in the storyboard?" Do not offer a one-click "approve and build" as the main answer:
    the user once approved by accident before looking. Building starts only after they say in words that it is
    approved.
  - Changes come by scene number ("S03 shorter", "swap S04 and S05"). Change the spec, run `board` again, show it
    again. Repeat until approved.
  - Nothing is built in After Effects (`ae`) before that approval. The spec, the prototype and the stills are
    allowed before it: they are how the storyboard is drawn.
- **Measure whether it is alive, before the user sees it.** `build.py life <project> [--style 01]` draws the
  prototype, measures it like a reference video and compares it with the library's videos of that style
  (`storyboard/life.md`): picture events per second, whole-frame moves per minute, share of still frames, longest
  wait between events, and the same per scene with every rigid scene named. The library's SaaS videos have about 22
  whole-frame moves per minute and 14 % still frames; the user's first storyboard had 1 and 62 %, and looked rigid.
  Fix the scenes it names with element motion (parts arriving one after another, counters, lines that draw, shorter holds), not with extra camera moves,
  run it again, and show the user the storyboard only when no measure is on the rigid side, or say plainly which
  still are. A held end card is expected to be still. Give the user the table with the storyboard.
- **It must look like motion graphics, not like presentation slides.** Before showing the visual storyboard, check
  the sheet against this list and fix the spec where it fails (the user's first storyboard read as slides):
  - Slide look: a title centred at the top with a box centred under it, scene after scene; everything inside the
    frame with even margins; the same size of type everywhere; one flat background throughout.
  - Vary the framing: a close crop of one part of the interface (a single row, one button, one number filling a
    third of the frame), then a wide view. Let panels run off the edge of the frame.
  - Large contrast in size: one hero element per scene, big; supporting text small. In the library large text is in
    only 38 % of the scenes and is about 4 words when present: most scenes need no headline at all.
  - The product's output travels through the video (the thing being made) and each scene is a different place
    with its own background; the camera pushes in or follows inside the scene.
  - Depth: layers at different scales, soft shadows or glow. A slow camera drift (`camera.drift`) is optional.
  - Something new happens every 2 to 3 seconds inside a scene, and it is an element that does it; a scene longer
    than 5 s has a second moment.
  - Say in the storyboard, per scene, the framing (close / medium / wide) and what the camera does.
- **Gates.** The question "2D, 3D or Combined?" (stop: the user answers; nothing is written, searched or built before that), brief, three story options (stop: the user picks), script, `ideas` (a picture idea per line from the references), voice clips and `words`, direction in numbers, spec timed from the words, `check`, `sync`, visual storyboard with its layout-variety line (stop: the user approves), build, review. When the
  user hands over a finished script, keep its words: put it into `script.md`, fill the brief from it (ask only for
  what is missing: product name, length, format, brand colours, typeface), and go to the storyboard.
- **One source.** `motion_spec.json` drives the prototype and After Effects alike. Change the spec, never one side only.
  Take eases and timings from the knowledge base (`"ease": "kb:entrance/expo-out"`, `Knowledge/eases.json`, `STATS.md`).
- **Where a cut is really needed: how one scene becomes the next (the user's first finished video failed here).** That video put a small green
  dot in every scene so that the link check passed. At each change the old scene vanished at a cut, the screen
  showed only the dot, and the new scene then built up from nothing; the dot sat on top of buttons and numbers.
  The user's words: motion looks stopped, it overlaps, the circle is not needed. Do this instead:
  - **The new scene is already there at the cut.** Its main elements are on screen on the first frames, in place
    or moving in from where the old ones were. Entrances that start from an empty frame belong only to the first
    scene. `check` flags a cut into an empty scene as STARTS EMPTY and `ae` stops on it.
  - **Real elements carry the change, by position.** A card of the old scene moves, grows or changes shape into a
    panel of the new one; a headline slides to become the label; a chart line runs on into the next chart; the
    cursor's click opens the next screen from the button it clicked. Use `match_cut` on large elements and `carry`
    with a `path` for an element that travels.
  - **Or motion carries it.** A blur swap, a whip, a zoom through, or a shape that grows into the next background;
    the new scene is visible before the old one has gone.
  - **No marker threaded through the video.** A dot, halo or line added to every scene only to satisfy the check is
    not a link (the check ignores anything under 2 % of the frame) and it covers content. One travelling element
    is fine when it belongs to the story (the price line of a trading product) and when it never sits on text,
    buttons or numbers.
  - Vary the kind of change. Not every scene needs a special transition: a cut inside a camera move, with the new
    scene in place, reads as flow.
  - Look at the frames around every scene change in the storyboard (`S01_out.jpg` ...) before showing it: is the
    new scene visible, is anything covered?
- **One main comp.** The After Effects project is built with every scene's layers in the MAIN comp itself, named
  `<scene> <layer>` ("S03 Headline"), each living for the length of its scene, with a marker at every scene start.
  A scene gets a comp of its own only when the scene has to move or fade as one piece (push, whip, zoom, overlap)
  and for asset slots. This is the default and what the user wants; `"comps": "shots"` in `meta` gives one comp
  per scene (training projects use that). With one comp, `ae --shots` rebuilds all of MAIN: hand edits to layers in
  MAIN are replaced (the backup keeps them), so tell the user first.
- **Scenes are linked (for the few cuts that remain).** In the reference videos something nearly always carries from one scene into the next
  (`PLAYBOOK.md` section 2b). A spec is held to that: `check` prints what carries across every scene change, and `ae`
  stops when a scene change has no link or when too few of them carry content. Use a carried element (`carry`), a
  shape that grows into the next background (`grow`), a `match_cut`, then `whip`, `overlap`, `push`, `zoom`.
  A push or a zoom between two unrelated layouts links by motion only: the scenes still look unrelated.
  Plan the links in the storyboard (its "Link to next scene" column), not afterwards.
- **Product screens are rebuilt as layers, not pasted as flat screenshots.** In the reference videos the product's
  interface is redrawn so that every part can move: panels rise, rows arrive one after another, numbers count, a
  chart draws itself, the cursor clicks a real button. Do the same: build each product screen from shapes, text,
  lines and icons in the spec, and animate its parts (entrance stagger, counters, chart lines, toggles, cursor).
  - **Rebuild from the real thing, never from imagination.** Before the storyboard, get the real screens: ask the
    user for screenshots of every screen the video shows (or, with their OK, open the product or its site in the
    browser and look). Copy the real layout, labels, colours, icons' meaning and wording. Simplify (fewer rows,
    bigger type) but do not add features, numbers or claims the product does not have. Numbers shown on screen are
    the user's to confirm.
  - No real screen to look at yet: draw nothing made up. Use a `screenshot` slot placeholder for that scene, and
    say in the asset request that it will be rebuilt as layers once the screenshot arrives.
  - A flat screenshot in a slot is the fallback, for a screen too dense to rebuild or when the user asks for it.
  - Show the rebuilt screens in the visual storyboard so the user can check them against the product.
- **Every script line gets its own picture, and the references show how.** Before writing the storyboard run
  `build.py ideas <project>`: for each line (long lines are cut into clauses) it writes a sheet of 8 frames from the
  reference videos, each the frame that was on screen while a similar sentence was spoken (`ideas/L1.jpg` ...,
  `ideas/ideas.md`). Look at every sheet (Read the jpg) and write in the storyboard, per line, which idea you took:
  the metaphor, the object, or the arrangement ("stress = a scale tipping", "a count of jobs = a row of workers
  beside the number"). Take the idea, never the drawing: characters, style and brand in a frame belong to that video.
  A line with no usable idea gets one from you; do not fall back to "title + card". `pictures.py find "<line>"`
  searches one line, `pictures.py show "<a picture in words>"` searches by what is in the frame, `--look 2dc,3dp`
  keeps one look. The lookup lives in `Knowledge/pictures/` on this PC (it is not packed with the skill; `ideas` then says so and skips); without it,
  say so and plan the pictures yourself.
- **No two neighbouring scenes share a layout.** The third finished storyboard (a 21-scene property reel) was rejected with "every scene
  looks the same layout" (title top left, card left, presenter right, caption pill, 21 times) although every other
  check passed. `board` measures it against 736 reference videos and writes the result at the top of the
  storyboard: a scene should be about 0.2 alike to the next on a 0 to 1 scale (that storyboard: 0.48), and about 1
  scene change in 10 may keep the layout (it kept 5 of 20). Plan a layout per scene from the list in
  `references/plan.md` 7a (full-frame object, type alone, split and mirrored split, row of cards, close-up, wide,
  object with no card), change size before content, and keep fixed elements small. A storyboard that fails this is
  not shown without saying so.
- **Real first; a temporary graphic only for what cannot be had.** The user's rule (2026-12-20, after a spec
  storyboard showed "YOUR LOGO" for a logo that is public): "if you can, then do it; when you can't, then use a
  placeholder". So before leaving any slot on a temporary graphic, try to get the real thing yourself:
  - a **logo** that is public (the brand's own site or press kit, Wikimedia Commons): say which file and from where,
    ask once for the download, put it in its own new folder, check it is a plain drawing, draw an SVG to a
    transparent PNG at 3 times the slot size, drop it in `assets/inbox/` under the slot's name and run
    `build.py replace <project> --no-render` (works without After Effects), then `board` again;
  - a **product screen** that is public: open it in the browser and rebuild it as layers;
  - a **typeface** the video needs and this PC lacks: when it is free to use (an open licence such as the SIL Open
    Font License, from the maker's own repository), download and install it without asking first; the user made
    that a standing rule ("when font needed, download"). Take the **static** files (.ttf / .otf, one per weight; a
    variable font is skipped by the build), put them in `<work folder>/.mva/fonts_download/<family>/`, check family,
    style and glyphs with fontTools, copy them to `%LOCALAPPDATA%/Microsoft/Windows/Fonts` and add each under
    `HKCU/Software/Microsoft/Windows NT/CurrentVersion/Fonts`, then tell the user which fonts and from where.
    A typeface that has to be bought or licensed (Google Sans, a brand's own face) is not downloaded: name a free
    stand-in and say so. Noto Sans JP static files: github.com/notofonts/noto-cjk, `Sans/SubsetOTF/JP/`.
  Still never hand-draw an imitation of a real logo: use the real file or the temporary mark, nothing in between.
  What stays temporary is what really cannot be had from here (photos of the client's people, a private logo,
  a screen behind a sign-in), and the report to the user lists each one.
- **Logos and photos are real files, and until they arrive the slot shows a temporary graphic, not a grey box.**
  The user rejected the storyboard with grey boxes that carry file names ("it's using placeholder, it's weird: use
  some graphics for temporary so users can add what they want"). A slot with no file draws finished-looking flat art
  in the video's own colours: a person for `avatar` / `portrait`, a building, a screen, a product or a landscape for
  a photo (chosen from the slot's `shows` text, or set with `"temp": "person" | "building" | "screen" | "product" |
  "landscape" | "plain"`), and a plain mark with the words "YOUR LOGO" for a logo. No file name and no pixel size on
  the picture; the names are under the storyboard cards, on the After Effects layers and in the asset request.
  After the build, run `assets` and give the user the table, and say which pictures are temporary. Never draw a
  made-up logo for a real brand (the mark says "YOUR LOGO", it does not imitate one), and never invent an interface
  for a real brand.
- **After Effects.** The scripts start After Effects if it is closed, build into the project's own .aep, back it up
  first, and stop if the open project has unsaved changes. After Effects refuses a script while another one runs
  (a panel that runs scripts, the user working in it) and shows "Attempt was made to run a second script": the
  request is sent again by itself up to 3 times; if the message stays open, ask the user to click OK and run again. Tell the user before a full rebuild: hand edits are lost
  (the backup keeps them); `--shots` rebuilds only the shots named.
- **Verify, then say what was measured.** Report the numbers from `verify/report_*.md` and look at the
  `compare_<shot>.jpg` sheets. Fix the largest difference first; stop after 5 rounds and say what is left.
- **Voice and picture match word by word, not only scene by scene.** The second finished video (card-film v2) had
  every line start with its scene and still looked out of step. Measured: 23 of 29 elements that show a spoken
  word were off by 0.4 to 2.6 s, and 11 of 13 scene changes began while the last word was still being spoken.
  The parts of a scene had been timed as a stagger from its first frame, so on a long sentence the picture ran
  ahead ("Verify, Set up, Spend" all on screen 1.7 s before each was said). So:
  - **The voice comes before the timing.** Generate (or receive) the voice clips as soon as the script is approved,
    then run `build.py words <project>`: it writes when every word is spoken (`audio/vo/words.json`). Time the
    scenes and their parts from that file, never from a words-per-second guess.
  - **A part that shows a spoken word arrives with that word:** from 0.4 s before the word starts to 0.24 s after.
    Three verbs spoken one after another arrive one after another, each on its own word.
  - **A counter lands on its number as the number is spoken.** It starts close to its final value: a counter from
    0 shows wrong claims on the way ("1 million", "18 %") and cannot land in time.
  - **Nothing gives the answer early.** What the voice has not reached yet is not on screen yet (the second
    half of a sentence, the next row of a table, the result).
  - **A scene change begins after the scene's sentence has ended.** The scene lasts as long as its speech plus the
    lead of its change (`grow` and `whip` disturb the picture for 0.3 to 0.6 s before the cut). Next sentence
    starts 2 to 4 frames after the cut.
  - **Run `build.py sync <project>`** after `words`, again before the storyboard is shown, and before `ae`. It
    lists every part against its word and every change against the end of its sentence
    (`verify/voice_sync.md`). `--apply` moves the parts onto their words and lengthens the scenes that cut the
    voice (when the spec is written by a script of the project, change that script instead). A layer says which
    word it belongs to with `"say": "<word>"`, or `"say": false` when it is not tied to the voice. What `--apply`
    cannot fix is design: a counter with no room to land, a part that has to exist before its word.
  - Give the user the table from `voice_sync.md` with the storyboard.
- **No sound effects unless the user asks for them in this video**. Do not choose, make, generate or place any. Deliver voice and music; the user adds effects in After Effects. Say in the delivery message that there are none.
- **Voice and sound effects come from ElevenLabs or from the user. Never from the bundled effect kit** (the user
  finds it poor; `--bundled` exists only for when they ask for it). Ask once, at the brief: generate with
  ElevenLabs, or will they send files?
  - **Use the user's connected ElevenLabs account first** (the user, 2026-12-24): its tools `creative_list_voices`, `creative_generate_speech`, `creative_generate_in_flow`
    (music, effects) and `creative_get_flow_run_status`, loaded with ToolSearch when needed. No key. The steps are in `easy-saas-film/references/sound.md`; for a film project:
    `node ../easy-saas-film/kit/take.mjs --mgd <project> --text` prints the text for one take, and `take.mjs --mgd <project> --audio @url.txt --words words.json` writes
    `audio/vo/L1.mp3 ...` and `audio/vo/words.json` (so `build.py words` is not needed). Price with `estimate_only`, a yes, one take.
  - Only without a connection: the scripts below with the environment variable `ELEVENLABS_API_KEY`, set by the user themselves (`setup.py` says
    whether it is there). Never ask for the key in chat, never print it. Every call uses the user's credits: say
    what will be generated (how many lines, how many effects) before running, and do not regenerate without a reason.
  - Voice: `build.py voices`, then one script line in two voices (`voice <project> --voice <id> --lines L1 --take a`)
    for the user to choose, then the full run. One clip per script line; a line longer than its slot means the
    shot is re-timed, never the voice stretched.
  - Effects: `build.py sfx <project>` makes one file per kind the cues need (`audio/sfx/<kind>.wav`). A kind that
    comes back silent is reported: change its prompt in `audio/sfx/prompts.json` (concrete, literal wording) and
    run again.
  - Files from the user: voice as `audio/vo.wav` or `audio/vo/<line id>.wav`, effects as `audio/sfx/<kind>.wav`,
    music as `audio/music.*`. `build.py sound` lists which kinds are still missing.
  - Music: ask the user for a track (or, if they want it generated, the `ae-code-motion-ad` skill has an ElevenLabs
    music script). Confirm the licence before delivery.
- **Every effect is a separate part.** `sound` writes each placed effect as its own file (`audio/parts/NN fFFFF
  <kind>.wav`) and `deliver` puts each on its own layer in After Effects (`AUDIO sfx ...`), next to `AUDIO voice`,
  `AUDIO music` and the muted finished mix. When the user does not want a sound, switch it off by its frame:
  `build.py sound <project> --off 290` (it stays off on later runs; `--on 290` or `--on all` brings it back),
  then `deliver` again. Give the user the cue table from `SOUND.md` so they can name what to remove.
- **No automatic riser.** A rising "shhh" into the logo is not added (the user disliked it). Only with `--risers`,
  and only when the user asks for one.
- **Sound check.** You cannot hear. Give the user the loudness numbers and the five moments from `SOUND.md` to
  check by ear.
- Tested end to end on `Projects/pipeline-test` (a made-up sample product, test images in the slots) and on
  `Projects/pipeline-test-linked`: the same four scenes with every scene change linked (a carried dot, a whip,
  a grow, a match cut). Compare the two to see what the links do.
  Neither is the model for a video, and nor are the one-shot projects (`fydblock-flow`, `card-film`): those are
  the "desk" the user rejected. The model is the reference described in `references/flow.md`.

## Training mode

Only when the user asks to be taught ("teach me", "next lesson", "start practice", "check my rebuild", "quiz me").
The user's goal is finished videos made by you, so do not suggest training on your own. It needs the reference
video library on this PC (the lessons cut their clips from it): `setup.py` says whether it is there.

Read `references/training.md` first. The course is `<work folder>/Training/index.html` (23 lessons in
5 levels, from one eased move to linked scenes); each lesson is also `Training/lessons/<id> .../lesson.md`.

```bash
T="$S/train.py"
"$PY" "$T" lessons                  # build or refresh every lesson and the course page (after kb, or after new videos)
"$PY" "$T" candidates L06 --n 8     # the most typical examples of a lesson on one sheet; then: pin L06 3
"$PY" "$T" list                     # lessons, practice tries, quiz results          (next: the next lesson to do)
"$PY" "$T" show L03                 # print one lesson
"$PY" "$T" start L03                # After Effects practice project: placeholders at rest, plus the reference clip
"$PY" "$T" check L03 [render.mp4]   # measure the rebuild against the reference -> practice/L03/attempts/NN/report.md
"$PY" "$T" answer L03 [--ae]        # the worked answer (prototype and video; --ae builds it in After Effects)
"$PY" "$T" quiz L03 [--answers 2,1,4,3,1]
"$PY" "$T" calibrate                # how exact the check is -> Knowledge/_calibration/training/report.md
```

- **One lesson at a time.** Give the idea, the reference (video, time, frames), the measured numbers and the steps.
  You cannot watch the clip: quote numbers and look at `reference.jpg`.
- **Check, then say what was measured.** `check` renders the *saved* practice project (ask the user to save first)
  or takes a file. Report the rows marked OFF first with both numbers, then the fixes in the report's order. Look at
  `compare.jpg` and `curves.png` before answering.
- **Say how far the check can be trusted.** Each lesson states whether its check is by measurement, partly, or by
  eye (from `calibrate`). Moves of one element are measured to about a frame; text reveals and counters are read
  from letters and are rough; links are inferred. A pass means "no difference the measurement can see".
- **Quiz in chat:** `quiz <id>` prints questions and answers. Ask one at a time, give the reason after each answer,
  then record the result with `--answers`.
- **References are chosen by eye.** The most typical example by numbers is often a poor one to look at. Use
  `candidates`, look at the sheet, `pin`, then read the lesson's numbers again.
- Practice rebuilds are one short move or scene change with placeholder shapes, for learning only.

## What one analysis writes

| File | What it is |
|---|---|
| `digest.md` | Every number on one page of tables. **Read this first.** It is written so a cheaper model can write the breakdown from it. |
| `analysis.json` | The same numbers in full (every move, every text line, every sound hit). |
| `timeline.png` | Motion, brightness, camera and sound on one time axis, with cuts and beats marked. |
| `sheets/overview.jpg` | A few frames from every shot. |
| `sheets/shot_NN.jpg` | Every Nth frame of one shot, each labelled with frame number and time. |
| `sheets/trans_NN.jpg` | Every frame across one transition. |
| `links.md` | One row per scene change: what carries across it (an element that stays, a shape that grows, a match, motion, colour). Labels are `(inferred)`. |
| `sheets/move_mNNN.jpg` | One element's move, cropped to it. |
| `_work/` | Stage caches (delete to free space; `gray.raw` is the largest). |

## Writing a breakdown (one video at a time)

1. Read `digest.md`. Look at `timeline.png` and `sheets/overview.jpg`.
2. Look at the transition sheets and the move sheets the digest lists. Confirm or correct each `type guess`.
   Read `links.md` and confirm on the sheets what carries across each scene change; add what the measurement cannot
   see (the same character or device in a new framing, a link in meaning between two lines).
3. Write `breakdown.md` in the video's folder. Quote numbers with their frame (`#482`). Mark anything you judge
   from looking as `(inferred)`. Never state a number the analyzer did not produce.
4. A cheaper model can do steps 1-3 for many videos in parallel; give it this section and the video's folder.

## How far to trust each number

Read `references/measuring.md` before quoting accuracy. Short version, from the calibration clip:

- **Exact (to the frame):** hard cuts, flash cuts, shot lengths, pacing, animation on 2s, theme flips, specs.
- **Good:** move start (about 1 frame), easing family, travel distance, scale and rotation amounts, stagger gap and order,
  camera zoom and its easing, tempo and beat grid (about 20 ms), sound-effect start times (about 20 ms), voiceover words.
- **Rough:** length of an eased move (a slow tail hides in the noise, so the fitted length can be off by a few frames
  while the motion still matches), ducking depth and its attack/release, text reveal easing, counters.
- **Weak:** the *kind* of a sound effect (named right for about half). Give the time and let the user listen.
- **Scene links (inferred):** found from small frames. On a test video with known links the main link of each scene
  change was found for 3 of 3 (whip, grow, match cut); a carried dot 26 px wide that moves was not seen at all, and a
  big zoom with a content swap hides an element that stays. By eye on samples of 7 per link from the library: "element stays" 7 of 7 right,
  "shape grows" 5 of 7 (the others were panels or unclear), "no link" 6 of 7, "match" 3 of 7. The direction in
  "motion carries" cannot be judged from stills. So quote "match" as a maybe, and treat the content share as rough.
- **Inferred, always say so:** transition names beyond cut/dissolve/flash, typeface, rig type, plugins, music genre, script structure.

Each move carries a confidence (`high` / `medium` / `low`) and notes such as "start hidden" or "camera moving".
Moves measured while the camera moves, with heavy motion blur, or with overlapping elements are the least reliable.

## Rules

- Easing comes as a cubic-bezier plus After Effects values: `out` = ease leaving the first key, `in` = ease arriving at
  the second key, influence in %, speed as a multiple of the average speed of the move. See `references/ae-ease.md`.
- Several (start, length, curve) triples describe the same eased motion. The fit prefers the simplest one (speed 0 at
  both keys, whole frames). Do not present the bezier as "the" original keyframes; present it as a recipe that
  reproduces the motion.
- Sound-effect kinds are guesses from the signal. You cannot hear. Say so.
- Photo slots are faces only. Add product shots, screenshots and logos yourself from the sheets.
- Reference videos are for learning. Rebuild at most one short move with placeholder assets for practice; real
  projects use the user's own brand assets and original designs. Never invent a logo or UI for a real brand: a product screen is rebuilt from the real screen, with the user's files.

## After changing any script

Run `calibrate.py --blur` and compare with the previous `Knowledge/_calibration/report.md`. A change that makes a
row worse is not finished.

## Moving the skill to another PC

```bash
"$PY" "$S/pack.py"        # ROOT/Portable/mgd.zip and INSTALL.md
```

The zip holds the skill, a snapshot of the knowledge base (playbook, statistics, eases), the sound effects and the
face model. It does not hold reference videos, analyses, clips, projects or this PC's settings. On the other PC it
is unzipped into `<home>/.claude/skills/` and `setup.py` is run. Re-pack after `kb` so the snapshot is current.
Tested by unpacking into an empty folder with a fresh work folder and building the starter project there.

The skill is also on GitHub (public): `https://github.com/aashath0317/mgd`. To install or update on any PC:
`git clone https://github.com/aashath0317/mgd "$HOME/.claude/skills/mgd"` (later: `git pull` in that folder), then
`setup.py`. On the PC where the skill is developed, `pack.py --public --dir "<checkout>"` writes the public copy
(no reference scripts' wording, no videos, no projects, no keys); push only when the user asks.

## Scripts

| Script | Job |
|---|---|
| `setup.py`, `mva_config.py` | What this PC has and what works on it; the one-time install for build mode; where the work folder, the Python and After Effects are. Standard library only. |
| `pack.py` | One zip of the skill with the knowledge snapshot, for another PC. |
| `mva.py` | Entry point: setup, analyze, batch, index. Writes digest, analysis, sheets. |
| `shots.py` | Pass 1: one low-res decode; per-frame activity, camera estimate, brightness, content-replaced share. |
| `scenes.py` | Cuts, transitions, shots, bursts of motion, events, holds, camera moves, pacing. |
| `links.py` | What carries across each scene change (element stays, shape grows, match, motion, colour), from the pass-1 frames. Writes `links.md`. |
| `motion.py` | Pass 2: element moves per burst (change energy, footprint, corner tracks), stagger groups, sequences. |
| `easing.py` | Curve fitting: bezier, named easings, hidden-start fit, spring tail, After Effects ease conversion. |
| `color.py`, `text.py`, `assets.py` | Palette and gradients; OCR, text timing, reveals, counters; photo slots. |
| `audio.py`, `speech.py` | Demucs stems, beat grid, sound effects, loudness, ducking; Whisper transcript and picture/voice sync. |
| `sheets.py` | Contact sheets, timeline, clips. |
| `calib_render.py`, `calibrate.py` | The test clip with known answers and the accuracy report. |
| `kb.py` | Knowledge base: stats, playbook, technique index, clips, gallery, `eases.json`. |
| `scriptboard.py` | Script and storyboard of every video from its analysis (voice lines, scenes, on-screen text, moves, links, guessed beats); `SCRIPTS.md` per style. |
| `build.py` | Entry point for making videos. Film projects go to `film.py`; storyboard projects: check, proto, ae, render, verify, assets, replace, sound, deliver. |
| `film.py` | Film projects (HTML film first): new, ideas, voice, words, sync, film, check, ae, render, through the skill `html-to-ae-video`. |
| `filmcheck.py` | Movement, still, frozen and black frames, jumps and loudness of a film, and every After Effects frame against the film. |
| `spec.py` | Motion spec -> compiled spec (flat layers, whole-frame keys, one bezier per stretch); fonts; formats; carried elements, grow, whip, overlap, match cuts. |
| `scene_links.py` | The build's link check: what carries across each scene change of a spec, empty frames, and the gate that stops an unlinked build. |
| `board.py` | The visual storyboard: one still per scene from the spec, with words, moves and links, as a page and as one sheet. |
| `life.py` | Liveliness: the first-pass measures on a project's prototype, compared with `life.json` (library numbers per style); rigid scenes named. |
| `proto.py`, `proto/player.html` | The browser prototype (one canvas, same maths as After Effects) and its frame capture. |
| `ae/aectl.py` | Starts After Effects, runs a .jsx in it, waits for its log. |
| `ae/build_from_spec.jsx`, `ae/lib.jsx` | The After Effects builder: comps, layers, exact-ease keys, slots, markers. |
| `ae/dump_values.jsx`, `verify.py` | Reads back every animated value; compares values and picture with the spec. |
| `assets_req.py`, `ae/replace_assets.jsx` | Asset request table; image checks and crops; placeholder swap. |
| `pictures.py` | The sentence-to-picture lookup: every sentence spoken in the reference videos with the frame shown while it was said (`build`), search by meaning (`find`) or by what is in the frame (`show`), one sheet per script line (`script`, run by `build.py ideas`). |
| `sameness.py` | Do the storyboard's scenes share one layout: each still as an edge grid, neighbours compared, against pairs of scenes from the reference videos (`Knowledge/layout.json`); run by `board`. |
| `vosync.py` | Voice against picture: the time of every spoken word (faster-whisper, or an estimate), every part that shows a word against it, every scene change against the end of its sentence; `--apply` moves parts and lengthens scenes. |
| `gen_audio.py` | Voice (one clip per script line) and sound effects (one per kind) from ElevenLabs; standard library only; key from `ELEVENLABS_API_KEY`. |
| `sound.py`, `deliver.py`, `ae/add_audio.jsx` | Sound pass; masters, formats, captions, QA checklist. |
| `train.py` | Training mode entry point: lessons, candidates, pin, start, check, answer, quiz, calibrate. |
| `curriculum.py` | The lessons: what to pick from the library, the rebuild plan, the After Effects steps, the worked answer as a spec. |
| `practice.py` | What a clip shows as one record, and the row-by-row comparison of a rebuild with its reference. |
| `train/course.html`, `ae/practice_reference.jsx` | The course page; puts the reference clip into a practice project. |

What was taken from reanimate (github.com/niazmorshed2007/reanimate) and what was replaced: `references/reanimate-notes.md`.

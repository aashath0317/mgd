# Scenes: how the story flows and how one scene is built

Read this with `flow.md` (how scenes change) and `plan.md` (story options, direction, review). This file is the
anatomy: what goes into a scene, in what order it builds, and how the scenes add up to a story.

It comes from a full breakdown of the reference the user chose ("this is exactly what I am looking for"): a 58 s
launch video for a screen-capture app, 13 beats, about 18 places. The breakdown with every scene's elements is in
`Knowledge/videos/shotbase-launch-video-hyperframes/breakdown.md` on the PC that has the library. One reference
is one style: use the structure, never its design, wording or product. The scenes of a new video come from that
video's brand and idea.

## 1. Story flow

**The video is the product's own workflow, in the order a person uses it.** One user, one job, from opening the
product to the result being used by someone else. One verb per step. The thing being made travels through every
step and changes on the way.

| Beat | Share in the reference | What it is |
|---|---|---|
| Hook: the way in | 3 % (1.5 s) | the gesture that starts the product, close up: a shortcut, a tap, a card leaving a wallet |
| The ways to start | 9 % | the product's first screen; the pointer tries each way in turn |
| First payoff | 3 % | the first result, already useful, as an object |
| Contrast | 3 % | one short "no more ..." line with one small picture. This replaces the problem act |
| Features, 3 to 5 of them | 50 to 55 % | each one: a chapter scene that names it, then a working scene that does it |
| Hand-over | 9 % | the result goes to a real person or a real place: a chat, a checkout, a statement |
| Gather | 9 % | one place that holds the things made earlier in the video, side by side |
| Claim | 3 % | 2 or 3 words on a full frame of the brand colour |
| Brand | 10 % | the name, then the logo with the line, held 3 to 4 s |

- **No problem act and no "introducing".** The product is on screen from the first frame and for about 85 % of
  the video. If the brief needs a problem, give it one short contrast beat, not a third of the video.
- **Recap with a place, not a list.** The gather beat shows the real results from the feature scenes together
  (a library, a dashboard, a wallet, an order page). That pays off the "thing that travels".
- **Voice:** one sentence per step, about 7 words; 2.8 words a second while speaking and about 115 a minute
  overall, so the voice is silent for a good share of the time. Leave one pause of 3 to 4 s where the picture
  works alone. The picture performs the sentence at the moment it is spoken.
- **Captions** repeat the voice's key words: 1 to 4 words, arriving word by word as spoken, then replaced by the
  next group, never stacked. About half the sentences get no caption. Roughly 40 caption words a minute.
- The picture follows the voice, not the beat of the music (in the reference, cuts hit the beat no more often
  than chance).

## 2. Two kinds of scene, alternating

| | Working scene | Chapter scene |
|---|---|---|
| Job | shows the step being done | names the step |
| Length | 3 to 7 s | 1.3 to 2.5 s |
| What fills the frame | the real screen, 60 to 93 % of the frame width, or one corner of it pushed in | one icon or one control, 12 to 55 % wide, and 1 to 4 words |
| Ground | a blurred picture, a photograph, the brand colour, or the home stage | the home stage (near white, or the brand's own neutral) |
| Pointer | does the job: clicks, drags, types | presses the one control, or is absent |
| Camera | a push in on the part being used, once or twice | still |

Rich, plain, rich, plain: that rhythm is what stops the video from being one desk, and it is why about half of
the screen time can sit on one quiet home ground without looking empty. A feature is a pair: chapter, then work.

## 3. The five layers of a scene

Back to front. Five things, never more.

1. **Ground.** One of: the home stage; a photograph or wallpaper blurred until it is only colour; the brand
   colour as a full frame (with a faint texture, for example slightly lighter squares); a real photograph or
   screen full-bleed; near black for the end card only. Nothing floats on a dark empty ground.
2. **One container.** A toolbar pill, a window, a card, a phone, a button, the physical product. It is the hero.
3. **Its contents.** Real labels and icons at real density. Small text inside is texture and is not meant to
   be read; only what the pointer touches is shown large enough to read (at least 28 px at 1080).
4. **A caption**, when the voice's key words are worth showing: above the container, centred on it, 3 to 5 % of
   the frame height. When the words are the picture (a chapter scene, the name), 12 to 18 %. One word in the
   accent colour, or drawn as a text selection.
5. **The pointer.** Black with a white outline, about 9 % of the frame height (the default), larger while it
   travels fast. It turns towards where it is going and becomes a hand over a button.

Everything that is not being worked on is **out of focus**: blur the rest of the screen so that only the boxed
corner, the open menu or the active row is sharp (`blur` on the layers behind).

## 4. The order a scene builds in

1. The ground is there (it arrived with the scene change).
2. The container arrives small and grows, or arrives narrow and widens.
3. Its contents arrive in groups, not all at once and not one by one: a group of icons, then the next group.
4. The caption's words arrive with the voice.
5. The pointer comes in and acts.
6. The container changes state on the click: a tab lights up, half the bar is swapped for other controls, a
   menu opens, a slider's number counts and the picture changes with it.
7. The camera pushes in on the part that changed.
8. That part, or the result, leaves into the next scene (`flow.md`).

A working scene of 5 s has room for steps 2 to 7 once. A scene that repeats steps 5 and 6 three times (the
pointer picks three options) runs to 6 or 7 s and is the longest in the video.

## 5. What a scene is made of (parts to draw)

The reference's scenes use a small kit. Each is a few shapes and text layers in the spec:

| Part | Made of |
|---|---|
| Pill or toolbar | a rounded rect, groups of small icons with one-word labels, thin dividers, one highlighted tab |
| Window | a rounded rect with a soft shadow, three small dots, a sidebar of short lines, a content area |
| Card with details | a picture with rounded corners, a title, a time, a 2-line summary, 3 or 4 chips that pop in |
| Slider | a track, a thumb, a number that counts while the thumb moves |
| Timeline | a row of transport icons, 1 to 3 coloured bars that appear as layers are added, a playhead that runs |
| Picker grid | 6 to 9 rounded thumbnails that fill in row by row; one gets a ring |
| Menu | a small rounded rect, 3 or 4 rows, one row highlighted on hover |
| Chat | an avatar and a name, a grey bubble, a picture card, a coloured reply bubble |
| Hand-drawn mark | a thick path that draws itself (an arrow, a circle), a label that types |
| Giant control | one pill or toggle filling half the frame, one word that swaps on the press |

Real pictures (screenshots, a desktop photo, a person's face, logos) are the user's files in asset slots.

## 6. Colour and type

- **Home ground about half the time**, one accent. In the reference 51 % of the screen time is near white and the
  accent is used on four things only: the active tab, the action button, one caption word, the flood.
- A second strong colour only where it means something (red for "record", for a hand-drawn mark).
- All other colour comes from the real content shown in the scenes.
- One typeface, two weights, tight tracking.

## 7. Sound

Music that starts quiet and is full by the middle; the voice about 1 LU above it; about 50 short effects a minute
(clicks, pops, blips) on pointer clicks and on parts arriving, within 0.3 s of the move. See SKILL.md for where
sound comes from.

## 8. Choosing the scenes for a new product

List the product's real steps first, then give each step a place. Vary the kind from scene to scene:

| Kind of place | Example for an app | Example for a card or a physical product |
|---|---|---|
| Gesture close-up | keys pressed, a tap | the card leaving a wallet, a tap on a reader |
| Control on a soft ground | a toolbar on a blurred picture | the app's main button on the brand colour |
| Result as an object | a saved item with details | a receipt, a reward landing |
| Icon and a few words | a chapter name | a chapter name |
| Real screen, pushed in | one corner being worked on | one row of a statement, one field of a form |
| Picker | a grid of options | card designs, currencies |
| Giant single control | a toggle filling the frame | "freeze card" filling the frame |
| Workspace | an editor with a timeline | the app's home with a number counting |
| Real world, full-bleed | a desktop being recorded | a shop counter, a phone in a hand (the user's photo) |
| Thumbnail and very large type | "when you are done" | a number as the picture |
| Conversation | a chat where the link arrives | a payment notification arriving |
| Overview running off the frame | a library | a list of transactions |
| Colour flood with 2 words | the claim | the claim |
| Name, then logo | the end | the end |

Write the list of places into `storylines.md` for each story option and into the Place column of `storyboard.md`.
No two neighbours share a ground, a size or a layout.

## 9. Not built in After Effects yet

The reference uses these and the builder cannot make them yet; plan around them or say so in the storyboard:
frosted glass (blur of what is behind a panel), gradients, a 3D tilt, a pixel dissolve, a whole scene shrinking
into a card, video clips inside the frame. A blurred wallpaper ground works today as an image slot with `blur`.

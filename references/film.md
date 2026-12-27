# The way videos are made: HTML film, then After Effects, in one go

The user approved this way on 2026-12-22 (the Google Translate film: "Amazing, great, everything perfect"; then: "currently it works like I
need it to work"). It is the default for every new video. `mgd` is the front door and does the thinking, the voice and the checks; the skill
`html-to-ae-video` next to it builds the film and the After Effects project. The user only has to say what the video is about.

**No stop in the middle**. They get the video and the After Effects project together. Only two things are asked before that: "2D, 3D or Combined?" and the voice.

```bash
"$PY" "$B" new "Name" --look=3d            # or --look=2d; --format=9:16 | 1:1 | 4:5
"$PY" "$B" ideas <project>                 # picture ideas per script line, from the reference videos
"$PY" "$B" voice <project> --voice <id>    # only with a key; normally the connected ElevenLabs account and take.mjs (step 4)
"$PY" "$B" words <project>                 # when every word is spoken
"$PY" "$B" sync <project>                  # every word on the film's clock; overlaps
"$PY" "$B" film <project> --sheet=0.5,1,2  # look at moments; without --sheet: the whole film.mp4 and its check
"$PY" "$B" check <project>                 # the check again, and After Effects against the film when both exist
"$PY" "$B" ae <project>                    # straight after the film passes its check
"$PY" "$B" render <project> --sample=40    # After Effects beside the film; without --sample: the whole video and its check
"$PY" "$B" change <project> --list          # comps; --list="MAIN" the layers of one comp
"$PY" "$B" change <project> <change.jsx>    # one change inside the existing After Effects project
```

## Order of work

1. **Ask "2D, 3D or Combined?"** and wait. On 2D or Combined load the skill `easy-saas-film` and leave this file: the steps below are for 3D with the built-in objects. For 3D and Combined ask "Blender or built-in 3D?" with it; 3D with Blender: skill `easy-saas-film`, `references/blender-look.md`. In the same message ask for what is missing: the subject, 16:9 or 9:16. Nothing is written or built before
   the answer.
2. **Real material.** Get the public logo, look at the real product screens, install free fonts (SKILL.md, "Real first").
3. **Every film is new:** first read `references/unique.md` of the skill `easy-saas-film`. The idea grows out of this brand and repeats nothing from earlier films or samples. **Script** in `script.md`, one row per scene: the job of the scene, what the hero object is, how it becomes the next thing, the voice line.
   Take the structure and word budget for the style from `scripts.md`; run `ideas` and look at the sheets. Read `flow.md` and `scenes.md` for
   what goes wrong. Show the scenes as a short table and carry on.
4. **Voice** (when the video has one): through the user's connected ElevenLabs account, not with a key (SKILL.md, "Voice and sound effects"): price first, a yes, one take, then `take.mjs --mgd`.
   It also writes the word times, so `words` is only for clips made another way. Put the start time of each line in `brief.json` (`"voice": {"L1": 0.45, "L2": 3.1}`); the starter's `score.mjs` mixes the clips in
   and lowers the music under them. `sync` prints when every word is heard: parts of the picture arrive on those times.
   **No sound effects unless the user asks for them in this video**. Do not choose, make, generate or place any. Deliver voice and music; the user adds effects in After Effects. Say in the delivery message that there are none.
   (`"sfx": true` in `brief.json` switches the starter's effects on.)
   **When effects are asked for:** follow `references/effects.md` of the skill `easy-saas-film`: every visible action gets the sound it would really make, on its frame, evenly loud. `build.py sfx` makes simple ones. Measure that each is heard over voice and music.
5. **Film.** Start from the 3D film the user picked: copy `motion.js`, `models.mjs`, `score.mjs`, `light.json`, `outlines.json`, `font.woff2` and `ae/scenes.jsx` from the film
   skill's `examples/one-cell/` over the starter and take over the values you need from its `brief.json`. In it everything is a **rig** (a control with models and card faces), and `film.values` hands the same numbers to
   After Effects, so `ae/scenes.jsx` above `BUILD` works for every film without a change. Keep that machinery; replace story, rigs, models, grounds, words, colours and logo. Never hand over its story with new names.
   Then read the film skill's `SKILL.md` and `references/html-film.md`, and replace the scenes in `motion.js`, the models (3D)
   and the music. Look at sheets of moments, always including the frames around each change. Then make the whole film. Fix every LOOK in
   `verify/film_check.md`, or say why it is right.
6. **Be strict now.** Nobody else sees the film before After Effects, and a fault found later costs a second build. Every value within its limit,
   every change of the hero looked at, words against `voice_times.md`. Then go straight on.
7. **After Effects.** Read `references/after-effects.md` and `glb-and-light.md` (3D) or `flat-2d.md` (2D) of the film
   skill. Write `ae/scenes.jsx`, run `ae`, then `render --sample=40` and look at `build/compare.jpg`, then `render` and look at `build/weak.jpg`.
   Before the full `render` open the live progress page for the user ("Long renders: live progress" in the `SKILL.md` of `html-to-ae-video`).
8. **Deliver** the MP4 and the `.aep` with a table of what to edit where, what was measured, and what was not (nobody watched it play or heard
   it). The `.aep` belongs to the user from then on.
9. **Changes** are made in the After Effects project with `change`: a small script that does only what was asked. It never rebuilds, so the user's own
   edits stay; it keeps a copy in `ae/backups/`. When the user has the project open, ask them to save and close it first. Then `render` again.
   Only a different story or look goes back to the film; say first that this means a new build.
10. **Learn from it: craft, never ideas.** After the delivery write down what the film has used up; after the user's answer put repairs and clear wishes about craft into the skill: `references/learning.md` of `easy-saas-film`.

## Models: the built-in shapes are the default, Blender is optional

The user compared two films of the same brief (Google Sheets, 2026-12-23) and picked the one made only with `models.mjs`
(in the film skill as `examples/one-cell`, with an invented brand): one cell carries the whole story and 10.4 % of the picture moves, against 5.8 % in the film with richer
Blender objects. So spend the effort on the idea and the movement first, and build the objects in `models.mjs`.
This comparison was about idea and movement; for light and materials the user prefers Blender (2026-12-24) and chooses per video. In a built-in film use Blender models only when the user asks for it, gives a model file, or agrees to it for an object the built-in shapes cannot make (a character, a
real product): a script in `<project>/blender/`, see the film skill's `references/blender.md`.

## What made the approved film good

- **One hero object** that stays in the picture and turns into the next thing (sign, text box, answer card, microphone, bubble, phone, logo).
- **A lot of the picture moves:** 7.4 % in a typical frame. The rejected version moved 1 %, the reference videos 4 %. The limit is 3 %.
- **Nothing stops:** under 10 % still frames, while text that is being read stays clear.
- About 20 seconds, 7 scenes, one short voice line for each.
- 3D: GLB models with the film's own light. 2D: flat vector shapes. **Never PNG sequences.**

## The older builder (storyboard and motion_spec.json)

Use it only for projects that already have a `motion_spec.json`, when the user asks for a storyboard, or on a PC without the film skill (flat
2D only): `new "Name" --look=2d --storyboard`. Its rules are in `build.md` and `plan.md`.

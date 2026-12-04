# Breakdown: <brand> (<date>, <length> s, <category>)

Source numbers: `digest.md` and `analysis.json` in this folder (analyzer version <n>). Frame N = N / <fps> s.
Everything marked `(inferred)` is a judgement from the sheets, not a measurement.

## 1. In one paragraph
What the video is, who it is for, and the one idea it sells. Format archetype (explainer, promo, launch, demo, how-to,
teaser, logo sting, social ad) and likely platform `(inferred)`.

## 2. Script, rebuilt
| Beat | Time | Job (hook / problem / agitate / solution / feature / proof / CTA) | Voice or on-screen words | How the words became a picture |
|---|---|---|---|---|

- Hook (first 3 s): what is on screen and why it holds attention.
- CTA: exact wording, time, how long it stays.
- Words on screen per shot, reading time per word (from the digest).
- Rules this video follows for turning a line into a shot (2-4 bullets, each with a frame reference).

## 3. Storyboard
| # | Time (#frame) | Length | Words (voice / on screen) | Picture | Shot type | Moves and easing | Transition out | Sound | Music state | Colour / theme | Assets |
|---|---|---|---|---|---|---|---|---|---|---|---|

One row per beat, not per cut: split long continuous shots where the subject changes. Name the sheet that shows it.
Styleframes: 3-5 frames that define the look (`#frame`, why).

## 4. Motion
- **Easing library of this video**: the 3-6 curves that recur. For each: where it is used, length in frames, bezier,
  After Effects out/in influence and speed, how many moves use it, confidence.
- **Entrances / exits / moves in place**: the usual style for each (slide, pop, fade, reveal), travel distance, overshoot.
- **Stagger**: gap in frames and ms, order, how many elements.
- **Camera**: every real camera move (push, pull, pan), amount, length, easing; drift during holds in % per second.
- **Never a dead frame?** Longest still stretch, share of fully still frames, what keeps moving during holds.
- **Principles seen** `(inferred)`: anticipation, overshoot, follow-through, arcs, with a frame for each.

## 5. Transitions
| At | Type (confirmed on the sheet) | Length | What carries across (shape, position, colour, direction) | Where the eye is before -> after | Sound with it |
|---|---|---|---|---|---|

Start from `links.md` in this folder (the measured link per scene change) and confirm each on its sheet. Add what
the measurement cannot see: the same character, device or object shown again in a new framing, and links in meaning
between two lines. Name the thread of the video: the one element or idea that runs from the first scene to the last.

Then: the share of each type, and the one or two transitions worth copying, described step by step.

## 6. Design system
- **Colour**: background, primary, accents, text colours with hex and share; gradients; when the brand colour first
  appears; theme flips; contrast.
- **Type**: size levels as % of frame height, weights, case, words per line; typeface `(inferred)` with a free look-alike;
  how text comes in and out.
- **Layout**: margins, where the focal point sits, symmetry, depth (blur, parallax, shadows).
- **Shapes**: corner radius, strokes, card and shadow style, icon and illustration style `(inferred)`.
- **UI and cursor**: frameless or full screenshots, tilt, zooms, cursor behaviour.
- **Photos**: each kind of photo slot (shape, size, ring, glow, crop tightness), how many people, how they come in.
- **Brand motif, logo reveal, end card**: what recurs, how the logo is built, how long the end card holds, what is on it.

## 7. Sound
- Music: tempo, energy shape, drops and silences, genre and mood `(inferred)`.
- Cuts and moves against the beat (share on the beat next to the chance level).
- Sound effects: cue sheet (time, kind as guessed from the signal, the picture event it belongs to, lead or lag in ms).
  Kinds are guesses: say so. What share of picture events have a sound.
- Voiceover: language, pace, pauses, stressed words, how text and cuts line up with the voice; tone `(inferred)`.
- Mix: loudness, how far the music dips under the voice.

## 8. After Effects recipes
For the 2-4 signature moves or transitions: layers and precomps, effects, keyframes with frame numbers, values and
ease (influence / speed), expressions. Free or built-in alternative for any plugin you suspect `(inferred)`.

## 9. Scores and lessons
| Motion | Easing | Transitions | Design | Type | Colour | Sound | Script | Pacing | Polish |
|---|---|---|---|---|---|---|---|---|---|

Score 1-5 each with one reason. Then 3-5 lessons to reuse and 1-2 things that could be better.

## 10. What could not be measured
Anything the digest marks low-confidence, anything you could not confirm on a sheet, and what you did not look at.

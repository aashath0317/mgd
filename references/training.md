# Training mode: lessons, practice rebuilds, quizzes

Training mode teaches the techniques that were measured in the library. Everything lives in
`D:/Motion Graphic Training/Training/`. The entry point is `scripts/train.py`.

```
Training/
  index.html                 the course: open it in a browser (lessons, reference player, quiz, results)
  course.js  progress.js     the data the page loads (rebuilt by train.py)
  progress.json              tries and quiz results
  pins.json                  references chosen by hand, one per lesson
  calibration.json           how exact the check is for each lesson (train.py calibrate)
  lessons/L01 .../           lesson.md, reference.mp4, reference.jpg, target.json
  practice/L01/              the learner's practice project: motion_spec.json (starter), ae/*.aep, inbox/, attempts/NN/
  practice/L01/answer/       the worked answer (prototype, video, optional .aep)
  _candidates/L01.jpg        sheets for choosing a reference by eye
```

## What a lesson is

Each lesson in `scripts/curriculum.py` names a technique and how to find it in the library (`pick`). `train.py lessons`
then, for every lesson:

1. collects every example in the analysed videos that fits (the counts are printed in the lesson);
2. ranks them: closest to the median length and curve of all of them first, with penalties for a busy moment, a hidden
   start, a poor fit, and numbers that cannot be typed into After Effects (a speed of 20 times the average);
3. takes the pinned example (`pins.json`) or the first of the ranking;
4. cuts `reference.mp4` (0.8 s before to 1.2 s after) and the frame sheet `reference.jpg`;
5. writes the measured numbers, a rebuild plan with placeholder shapes, the After Effects steps and the quiz.

**A typical example by numbers is not always a clear example to look at.** Always choose by eye:

```bash
"$PY" "$S/train.py" candidates L06 --n 8     # Training/_candidates/L06.jpg, one row per example
"$PY" "$S/train.py" pin L06 3                # keep row 3 and rebuild the lesson
```

Look at the sheet before pinning, and read the lesson's numbers afterwards (`train.py show L06`): a lesson must not
teach a curve like "0 % influence at 38 times the average speed". Properties that were measured with low confidence
are left out of a lesson and named in its numbers table.

The steps and the worked answer are written from one plan (`curriculum.plan`), so they agree. The plan uses the
measured curve as a two-key recipe; the lesson says that the designer's own keys may have been different.

The lessons run from one eased move (level 1) through curve character, staggers, text and photos, camera and
transitions, to linked scenes (level 5). When new videos are added to the library, run `kb`, then `train.py lessons`:
pinned references stay, counts and medians update. `--repick` drops references that are not pinned.

## Running a lesson with the user

- **"Teach me" / "next lesson"**: `train.py next`, then `train.py show <id>`. Give the idea, the reference (video name,
  time, frames), the numbers and the steps. Point to `Training/index.html#<id>` for the clip (it loops, plays at
  0.25x and steps frame by frame). You cannot watch the clip: quote the numbers, and look at `reference.jpg`.
- **"Start practice L03"**: `train.py start L03`. After Effects opens a project with the placeholders at rest in
  `S01 Practice` (transition lessons: `S01 Old scene`, `S02 New scene` and the MAIN comp) and a `REFERENCE` comp with
  the clip. It refuses to overwrite an existing practice project without `--reset` (the old one is backed up).
- **"Check my rebuild"**: `train.py check L03`. With no file it renders the *saved* practice project with aerender
  (tell the user to save first), or takes the newest video in `practice/L03/inbox/` when that is newer. A file can be
  given: `train.py check L03 "C:/path/render.mp4"`. Read `attempts/NN/report.md`, look at `compare.jpg` (reference
  above, rebuild below, at the same times after each one's start) and `curves.png` (both curves on one clock).
  Report the rows marked OFF first, with both numbers, then the fixes in the order the report gives them.
- **"Show me the answer"**: `train.py answer L03` (a browser prototype and a video; `--ae` also builds it in After
  Effects). Offer it after two failed tries, not before the first.
- **Quiz**: `train.py quiz L03` prints the questions with the right answers. Ask them one at a time (AskUserQuestion
  with the options as given), do not show the answer before the user has chosen, then give the `why`.
  Record the result: `train.py quiz L03 --answers 2,1,4,3,1` (1 = first option). The course page also has the quiz;
  results from the page stay in the browser, results recorded here go to `progress.json`.
- A lesson counts as done when one practice try passed and the quiz is at least 80 % right (`train.py list`).

## How the check works

The render is analysed by the same analyzer as the reference videos (`mva.analyze`, no sound), so the habits of the
measurement cancel out. `practice.find` picks the record that answers the lesson (the largest move of the same kind,
the staggered group, the camera move, the scene change, the revealed line, the counter) and `practice.compare` makes
one row per number:

| Row | ok | close |
|---|---|---|
| length of a move, a fade, a reveal | within 1 frame or 8 % (20 % when the curve settles very slowly) | within 2 frames or 16 % (35 %) |
| time to 90 % of the change | within 1.5 frames or 15 % | within 2.5 frames or 30 % |
| curve: largest gap between the two progress curves | up to 6 % of the travel (10 % when the start is hidden by a fade, 12 % for an overshoot curve) | up to 12 % (20 %, 24 %) |
| overshoot, anticipation | within 2.5 points | within 5 points |
| stagger gap | within 0.6 frame | within 1.25 frames |
| camera zoom | within 2.5 points or 15 % | within 5 points or 30 % |
| scene change length | within 3 frames or 25 % | within 6 frames or 50 % |
| a link (element stays, shape grows, match, motion carries) | seen in the render | |

The curve gap is the smaller of two: the two shapes laid on one 0 to 1 clock, and the two moves on the real clock.
The first forgives a wrong length (that has its own row), the second forgives two fits that describe one motion with
different lengths. Rows that cannot be measured on a rebuild are shown and marked "not judged": the full length of a
very slow settle, an overshoot of a few pixels, the length of a change that is a plain cut, and a link the analyzer
does not see on the worked answer either.

For scene changes, text reveals and counters the lengths are compared with what the lesson's **worked answer**
measures (`target.rebuilt`, written by `calibrate`), not with the reference directly: a clean rebuild of a 33-frame
whip measures 15 frames, because the eased ends cannot be seen. The report says so in its first row. In practice an
"element that stays" is also accepted when the same outline with the same inside is found on both sides of the cut.

A try passes when no row is OFF and at least 60 % of the rows are ok. Rows marked `-` are information (After Effects
ease values, half-way time): several (start, length, curve) triples describe the same motion, so the influences
themselves are not judged, only the curve they make.

Rules for the render: keep about 10 still frames before the move and 20 after it; a still background; the element at
least 150 px wide; the same frame rate as the lesson. An entrance whose element is not on screen before the move
should become visible one frame after its first key: that is how the reference was measured too.

## How far to trust it

`train.py calibrate` renders every lesson's worked answer and versions with one planted mistake (half as long again,
linear instead of the curve, no overshoot, twice the stagger gap, half the zoom, a plain cut instead of the link) in
the browser prototype and runs the check on them. The result is `Knowledge/_calibration/training/report.md`, and
each lesson quotes its own line: **checked by measurement** (the answer passes and every planted mistake is found),
**partly**, or **by eye**. Read that report before telling the user a practice result is exact, and re-run it after
changing `practice.py`, `curriculum.py` or the analyzer.

- Moves of one element are measured well: start within a frame, length within a frame, curve gap of a few percent.
- Text reveals and counters are read from letters (OCR): their timing has a floor of about 2 frames.
- Scene links are found from small frames; the same limits as in `references/measuring.md` apply.
- The check cannot hear and does not look at design: colours, layout and taste are not judged.
- The planted mistakes are large. A difference of one frame, or a slightly different curve, passes: that is the limit
  of the measurement, not a judgement that the two are identical.

## Rules

- Practice rebuilds are for learning: one short move or scene change, placeholder shapes, never a copy of a whole
  reference video. Real projects use the user's own assets and original designs (build mode).
- Never put a real logo, product screen or photo into a practice project. A photo slot is a labelled placeholder.
- Do not start, reset or rebuild a practice project while the user has unsaved work in After Effects: the build
  script stops by itself, and you should say why.
- Found on 2026-12-04: no clear example of anticipation (a pull-back before the move) by eye among the best measured
  candidates; the pull-backs are a few pixels. There is no anticipation lesson for that reason.

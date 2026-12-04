# What came from reanimate, and what was replaced

Source: github.com/niazmorshed2007/reanimate (MIT), read at commit of 2026-10-31. It clones web animations and proves
the clone against the reference frame by frame.

## The finding that shaped this skill

For a video file reanimate has no element tracking. `easing.ts` needs `track.json`, which only exists when
`capture.ts` records a live page and reads element boxes from the DOM. For an mp4 it offers frames, contact sheets
and one whole-frame "activity curve". Measuring how each element in a video moves had to be built new (`motion.py`).

## Kept (ported to Python)

| reanimate | Here | Notes |
|---|---|---|
| `easing.ts`: fit a series to named easings with a free duration, report overshoot | `easing.py` | Same idea and the same named list, plus a free bezier fit, a speed-0 (influence-only) fit, whole-frame snapping, a hidden-start fit, a spring tail, and After Effects values |
| `compare.ts`: activity curve (change between consecutive frames), motion window, timing error | `shots.py`, `scenes.py` | The activity curve is kept per frame and per grid cell; it finds bursts of motion, holds and events. The clone-vs-reference compare itself is phase 3 (After Effects render against the spec) |
| `frames.ts`: ffmpeg frame extraction | `mva_common.frames`, `sheets.grab` | Frames are piped straight from ffmpeg, never written to disk |
| `sheet.ts`: labelled filmstrips and side-by-side compare sheets | `sheets.py` | Drawn with Pillow; the original starts Chromium to draw labels |
| Spec format: one row per element per property (from, to, start, duration, easing, stagger, source) | each move's `properties` in `analysis.json` | Phase 3 turns these rows into `motion_spec.json` for the After Effects builder |
| "Where the numbers come from" ladder and reading easing from where the midpoint lands | `easing.classify` | Classes are named from how long the first and last 10 % of the travel take |
| Verify loop: same capture settings both sides, pass limits (80 ms), fix the largest difference, stop after 5 rounds, never loosen a limit silently | `calibrate.py` now; the After Effects verify loop in phase 3 | The calibration clip plays the role of "reference with known answers" |

## Not used

- `capture.ts`, `gl.ts`, `inpage/`: browser recording, DOM tracks, WebGL tracing, virtual clock. They need a live page.
- Bun, Playwright and its Chromium download (about 250 MB): not installed, and reanimate lists Windows as untested.
  Everything here runs on the Python and ffmpeg already on this machine.

## Ideas worth borrowing later

- Its three fidelity levels (motion-faithful, pixel-faithful, mixed) for the After Effects verify step.
- Measuring the noise floor by comparing the reference with itself before judging a rebuild.

## Build mode (phase 3)

- **Kept from reanimate:** the spec as the contract between analysis and build; verify with the same capture on both
  sides; fixed pass limits that are never loosened; fix the largest difference first; stop after 5 rounds; side-by-side
  sheets with a difference image; timing from the two activity curves.
- **Replaced:** reanimate compares a rebuilt web page with a recording of the original page. Here the reference is the
  spec itself, so the first check reads the values straight out of After Effects (every animated property, every frame)
  and compares them with the spec's curves. That is exact and needs no tracking. The picture check then compares the
  After Effects render with the browser prototype made from the same spec.

## Scene links (added after the first build test)

Not from reanimate. The first test video had four scenes joined by a push, a zoom and a cut, and they read as
unrelated. `links.py` measures what carries across scene changes in the reference videos; `scene_links.py` holds a
spec to those numbers; `spec.py` gained carried elements, grow, whip, overlap and match cuts to make the links.

# How each number is measured, and how far to trust it

The latest accuracy figures are in `D:/Motion Graphic Training/Knowledge/_calibration/report.md` (made by
`calibrate.py`). That clip is clean synthetic graphics, so its figures are the best case. Real videos add motion
blur, gradients, overlapping elements and a moving camera; the per-move `confidence` and `notes` say when those bite.

Three levels are used everywhere:
- **Exact**: read directly, right to the frame or to the tool's own precision.
- **Measured**: computed from pixels or audio; the calibration report gives the error.
- **Inferred**: a judgement from looking at sheets and numbers. Always written with `(inferred)`.

## Picture

| What | How | Level |
|---|---|---|
| Hard cuts | One frame whose content does not match the previous frame even after moving it by the camera estimate (structure test), or whose content is almost entirely replaced (`rho`) while its neighbours are not | Exact |
| Flash / dip cuts | A run of 1-4 flat frames between two replacements, brighter or darker than both sides | Exact |
| Dissolve | Every in-between frame is a mix of the two end frames (small residual, mix grows steadily, pixels not just 0 or 1) | Measured; length within a few frames |
| Whip / blur wipe, zoom-through, push | Sharpness collapse, camera travel and activity across the window | Type is a guess: confirm on `trans_NN.jpg` |
| Other "morph / continuous change" | Picture differs before and after with no cut | Inferred from the sheet |
| Bursts of motion | Rise-and-fall stretches of the activity curve; a small element counts through its grid cell even when the whole-frame average barely moves | Measured |
| Camera move | Dominant similarity transform of tracked corners, accepted only when the corners cover 60 % of a 4x4 grid and explain the picture. On a sparse frame a camera move and a group of elements moving together look the same; those are reported as element moves | Measured; zoom within about 1 % |
| Drift during holds | Camera estimate summed over a calm stretch, as % per second | Measured |
| Element moves | Changing pixels grouped in space and time (parts that start and stop together are joined). Three measurements per element: change energy (overall timing), footprint against the frame before it appeared (size, opacity, reveal), corner tracks from its rest frame (position, scale, rotation) | Measured |
| Move start | First frame that differs, minus one | About 1 frame |
| Move length | From the fitted curve. A slow tail or slow start hides under the noise, so length and curve trade off: quote them together | Rough (often within 3 frames, but the recipe still reproduces the motion) |
| Easing family (out / in / in-out / linear / overshoot) | Fit of the normalised curve; named from how long the first and last 10 % of travel take | Measured; right on nearly every calibration move |
| Travel, scale, rotation amounts | From the corner tracks; an entrance's start value is extrapolated (the first frames are transparent, tiny or off-screen) | Measured; a few % |
| Stagger | Same-kind, same-size elements whose starts follow each other; gap = median difference of starts; order from position | Measured |
| Animation on 2s / 3s | Repeated frames inside a burst | Exact |
| Longest still, dead share | Frames that do not differ from the previous one beyond noise | Exact |
| Eye trace | Centre of the non-background content before and after a transition, and where the motion was | Measured, rough |

## Text, photos, colour

| What | How | Level |
|---|---|---|
| Text content | Tesseract on settled key frames at full resolution (English plus the voiceover's language when its model is installed) | Measured; small or overlapped text loses characters |
| Text size | Line box height as % of frame height (and px at 1080p) | Measured |
| Weight class, colour, contrast | Stroke width against height; ink and background colours; WCAG contrast | Measured; the weight *class* is a coarse bucket |
| Typeface | Not detected | Inferred by the reader |
| When text is readable | The line's box compared with its final look on every frame | Measured, about 1-2 frames |
| Reveal direction and easing | The time each vertical slice of the line reaches its final look | Direction measured; easing rough |
| Counters | The number is read on up to 32 frames while its box keeps changing | Rough |
| Photo slots | YuNet face detection, then the tightest circle or rectangle around the face; ring and glow from colour on circles of growing radius | Faces measured; shape and ring are estimates; photos without a face are not found |
| Palette | K-means in Lab on a few frames per shot; shares by area; overall palette weighted by screen time | Measured; hex values shift a few steps through video compression |
| Gradient | Plane fit of lightness on the frame's rim | Measured, rough |
| Theme flips, brand colour first seen | Background lightness per shot; first frame where the brand colour covers 0.5 % | Measured |

## Sound

| What | How | Level |
|---|---|---|
| Loudness | ffmpeg `ebur128`: integrated LUFS, range, true peak | Exact (for this file: a YouTube download is re-encoded and often loudness-normalised) |
| Voice / music split | Demucs `htdemucs`: the vocals stem is the voice, the other three stems together are music plus effects | Measured; a little voice leaks into the music |
| Tempo and beat grid | librosa beat tracker on the non-voice stem, then shifted onto the kick drum when it locked to the off-beat | Measured; grid within about 20 ms |
| Sound effects | The music is modelled as the median of each moment's most similar other moments; what is left and stands above its floor is a hit. Hits that recur with the beat are dropped | Start time measured (about 20 ms on the test clip). With music that never repeats, or under 12 s of audio, confidence drops and the result says so |
| Kind of each effect | Nearest neighbours among about 90 labelled real sounds, by shape (length, attack, brightness, how tonal, bass share, pitch movement) | Weak. Named right for about half. Give the time; the user listens |
| Sound against picture | Each hit paired with the nearest move start or cut within 300 ms; negative offset = sound first | Measured, about 1 frame |
| Cuts on the beat | Share of cuts within 60 ms of a beat or an 8th note, next to what chance alone would give | Measured |
| Ducking | Music level while the voice is active against the 1.5 s around it | Depth: measured, a lower bound. Attack and release: rough |
| Transcript and word times | faster-whisper `medium` on the voice stem | Words measured; times about 50-100 ms |
| Stressed words | Words at least 3 dB above the median word level | Measured, rough |
| Voice description, music genre, mood | Not measured | Inferred |

## Scene links (`links.py`)

For every transition the analyzer found, `links.py` measures what carries across it, from the small frames kept in
`_work/pass1.npz` (240 x 135 grey, 64 x 36 colour). Pieces of one scene change that touch are counted once.

| Link | How it is found | Trust |
|---|---|---|
| element stays on screen | grid cells that hold the same picture before and after (edges present, difference under 10 grey levels, correlation above 0.85), also after lining the two frames up for a camera reframe (zoom 0.45 to 2.2, shift up to 60 %) | good (7 of 7 right in a sample checked by eye) when the element is bigger than about 5 % of the frame; a soft background alone does not count; a watermark is left out |
| shape grows into the next background | the next background's colour takes over the frame step by step as a compact area | good for "a colour field takes over"; shape against panel is fuzzy |
| panel wipes in | the same, with the area lying along a full edge or a diagonal | as above |
| match on position and size | one shape before and one after with the same outline in the same place (overlap of the two outlines at least 60 %), different inside | weak: 3 of 7 right in a sample checked by eye; busy frames merge shapes |
| camera travels to the next scene | the transition is a tracked camera move to new content | follows the transition type guess |
| motion carries across the cut | whole-picture motion on both sides of a cut in the same direction (pan or zoom) | the cut on motion is reliable, the direction less so |
| cut hidden in motion | at least 3 moving frames on each side of the cut | good |
| old leaves while new arrives | a gradual change with no cut | follows the transition type guess |
| background carries, colour carries, focus point stays | border colour within dE 8; a strong colour present on both sides; content centre moves under 8 % of the frame | good, but weak links |

Calibration on a video with known links (`Knowledge/_calibration/links/`, built from `Projects/pipeline-test-linked`):
3 scene changes, 3 found; main link found for 3 of 3 (whip, grow, match cut). The carried dot (26 px of 1920) that
is on screen through all three changes and moves each time was found 0 of 3 times. On the same scenes without links
(`pipeline-test`): no content link reported, 1 hard break reported, 2 of 3 scene changes found.

Not measured at all: the same subject shown again in a new framing, a link in meaning between two lines, and
whether a link reads well. Those belong in the written breakdown.

## Known blind spots

- Elements that overlap, or sit on busy backgrounds, are split or merged wrongly.
- With the camera moving, element moves are measured on stabilised frames and are less exact; with a 3-D camera
  (parallax) stabilising only fits one depth.
- Heavy motion blur breaks corner tracks during the fastest frames; the fit then leans on the frames around them.
- A text line revealed word by word shows up in the moves list as several small entrances; the `sequences` list and
  the text table tie them together.
- Flat shapes without corners are measured by footprint only (no rotation, coarser position).
- Sung vocals are treated as voiceover.

# Easing: from a measured curve to After Effects

## What the analyzer gives per move

```json
"position": { "class": "expo-out", "bezier": [0.16, 1.0, 0.3, 1.0], "start_ms": 400, "duration_ms": 600, "frames": 15,
              "ae": { "out_influence": 16.0, "out_speed_x": 6.25, "in_influence": 70.0, "in_speed_x": 0.0 },
              "distance_pct_w": 80.2, "direction": "left", "confidence": "medium" }
```

- `bezier` is a CSS-style cubic-bezier(x1, y1, x2, y2): time on x, progress on y.
- `ae.out_*` is the ease on the **first** keyframe (leaving it). `ae.in_*` is the ease on the **second** keyframe (arriving).
- Influence is in percent. `*_speed_x` is the speed as a multiple of the move's average speed.

## The conversion

For a two-key move of `delta` units over `T` seconds, average speed `avg = delta / T`:

| After Effects value | From the bezier |
|---|---|
| out influence (first key) | `x1 * 100` |
| out speed (first key) | `(y1 / x1) * avg` |
| in influence (second key) | `(1 - x2) * 100` |
| in speed (second key) | `((1 - y2) / (1 - x2)) * avg` |

Real speed = `speed_x * avg`, in the property's own units per second (px/s for position, %/s for scale and opacity,
degrees/s for rotation). `easing.ae_ease(bezier, delta, seconds)` does this; `easing.ae_to_bezier(...)` goes back.

Common shapes:

| Shape | bezier | After Effects |
|---|---|---|
| Easy Ease (F9) | 0.33, 0, 0.67, 1 | out 33 % speed 0, in 33 % speed 0 |
| Strong ease in-out | 0.8, 0, 0.2, 1 | out 80 % speed 0, in 80 % speed 0 |
| Strong ease-out entrance | 0.16, 1, 0.3, 1 | out 16 % at 6.25x, in 70 % speed 0 |
| Overshoot (back) | 0.34, 1.56, 0.64, 1 | out 34 % at 4.6x, in 36 % speed 0; the value graph swings past the target |

## In ExtendScript

```javascript
// prop: a 1-D property (opacity, rotation, x or y of a separated position, one scale value repeated per dimension)
function ease2(prop, k1, k2, ae, delta, seconds) {
    var avg = delta / seconds;
    var out = new KeyframeEase(ae.out_speed_x * avg, Math.max(0.1, ae.out_influence));
    var inn = new KeyframeEase(ae.in_speed_x * avg, Math.max(0.1, ae.in_influence));
    var hold = new KeyframeEase(0, 0.1);
    var dims = (prop.propertyValueType === PropertyValueType.TwoD || prop.propertyValueType === PropertyValueType.ThreeD) ? prop.value.length : 1;
    function rep(e) { var a = []; for (var i = 0; i < dims; i++) a.push(e); return a; }
    prop.setTemporalEaseAtKey(k1, rep(hold), rep(out));
    prop.setTemporalEaseAtKey(k2, rep(inn), rep(hold));
}
```

## Three things that differ from the simple case

1. **Position is spatial.** An unseparated Position takes **one** `KeyframeEase` (speed along the path, in px/s), not one
   per dimension, and it cannot overshoot between two keys. For an overshoot on position either separate dimensions
   (then each axis is a 1-D property and the value graph can overshoot), add a third key, or use the expression below.
2. **Scale** has one ease per dimension: pass the same ease for x and y (and z).
3. **Springs and bounces** (`class: spring/bounce`) do not fit one bezier. The analyzer adds a `spring` block with
   `amp`, `freq_hz`, `decay` and a ready `ae_expression` (inertial bounce after the last key).

## Why the fitted length can differ from the designer's keyframes

The first and last few percent of an eased move change less than a pixel per frame, so they hide under compression
noise. A 15-frame expo-out and a 10-frame move with a slightly softer curve can look identical in the pixels.
The analyzer therefore reports the simplest recipe that reproduces the motion (speed 0 at both keys where that fits,
whole frames). Use `frames` and `bezier` together, never one without the other. `visible_ms` is the part of the move
that can actually be seen.

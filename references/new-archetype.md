# Adding an archetype

Only when `psci.py catalog` has nothing that can show the mechanism. Read one existing archetype as the
pattern; `archetypes/data_world.py` is the shortest complete one.

## Contract

A module `archetypes/bk_<name>.py` with:

```python
NAME = "bk_tide_pool"
DOC = "One or two sentences: what it shows, which subjects it has."
PARAMS = {"tod": ("day", "sky: day or dusk"), "level": (0.5, "water level 0..1 (animatable)")}
CAMERAS = {"wide_push": [{"f0": 0, "f1": 1, "from": {...}, "to": {...}, "ease": "inout"}], ...}   # 3 or more
ANCHORS = ["subject", ...]
VALUES = ["level_m", ...]

def build(sc): ...
```

`build(sc)` receives a `psl.scene.Scene` and adds to it:

| Call | Purpose |
|---|---|
| `sc.P(name, t)` | read a param; with `t` it follows a motion track |
| `sc.layer(name, draw, depth, static, twos, drift)` | a depth layer. `draw(cv, t)` draws on a `Canvas` in home-view pixels (0..270, 0..480; a 48 px margin exists on every side). `static=True` is drawn once. `twos=True` redraws on every second frame (sprite animation at 12 fps). Neither: every frame (camera-rate motion, the mechanism). |
| `sc.light(at, radius, color, intensity, flicker, gate)`, `sc.shaft(...)`, `sc.vignette(...)` | light; add them at the depth position where they belong, later layers cover them |
| `sc.reflect(horizon, ...)` | water reflection of everything drawn so far |
| `sc.particles(name, region, count, vel, life, colors, ...)` | ambient particles as a pure function of time |
| `sc.anchor(name, fn_or_point, depth)` | named point for labels and camera targets |
| `sc.value(name, fn)` | a number from the simulation, for counters |
| `sc.event(t, label)` | a visual beat (a tick, an impact) |
| `sc.subject(bbox_fn, depth)` | the subject's box, for the visibility gate |
| `sc.inside(name, bbox_fn, region)` | load assertion: the object stays inside its ground and walls |
| `sc.kind(*names)`, `sc.secondary(*names)` | declare sprite types and secondary motion (detail floor) |

Depth is horizontal parallax: 0 pinned sky, 1 the main plane, above 1 foreground.

## Rules

- Draw with palette names (`"gold"`, `"slate2"`); the names are in `formats/preset.json`. Flat palette
  colours stay exact. Gradients and blends are dithered by the engine.
- Everything is a pure function of time. No state between frames, no unseeded randomness: use
  `sc.rng("tag")`. The `static_layers` gate renders frames out of order to verify this.
- Drive the mechanism from `psl.sims` (pendulum, ballistic, piston_crank, kepler_orbit, growth, Flow) or
  add a simulation there. Expose its numbers with `sc.value`, so the screen equals the simulation.
- Shared sprites live in `psl/props.py` (sky, clouds, mountains, trees, houses, towers, boats, humans,
  spheres, gears). Humans come from `props.human` only.
- Keep the subject below y = 100 and bright: the scene must pass `luma` (mean 70, centre 85).
- Detail floor: 3 depth values or a perspective floor, a light, a particle system, 8 kinds, secondary motion.

## Test

`tests/test_bk_<name>.py`, following `tests/test_archetypes.py`: build the scene with defaults, render
three frames, assert determinism, the detail floor, every camera setup, and that the luma floors hold.
Run `python -m pytest tests -q`. Then `python scripts/gen_docs.py` to refresh `references/archetypes.md`.

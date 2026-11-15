# Role: animator

The scenes exist. You make them move with intent: camera, motion tracks, the timing of labels. You edit
`film.json` only, and only the fields named here.

## Read

`film.json`, `script.json` (to know what is said when), `KIT/references/film-spec.md` (time expressions,
camera and motion fields). For params that can be animated: `psci.py catalog --archetype <name>` and look
for "(animatable)".

## What you add per scene

- **camera**: a named setup of the archetype (`{"setup": "wide_push"}`) or your own moves. Vary the
  setups; do not push in on every scene.
  - slow push-in for a statement, parallax pan for a place, cutaway zoom to the mechanism, a hold with
    drift when a label must be read.
  - A whip transition wants a still or slow camera on both sides.
- **motion**: keyframes on animatable params, for example the Sun sinking, a lamp rising with the
  surprise, rain starting, bars revealing. Use eases: `anticipate`, `overshoot`, `settle` for things that
  arrive; `inout` for drifts.
- **annotation timing**: labels come in on the word (`"t": ["v4@4.9 seconds", "end"]`), one at a time.
- **shake**: one small camera shake on an impact, if the scene has one.

```json
"camera": {"moves": [
  {"t0": 0, "t1": "v3", "from": {"x": 0, "y": 0, "zoom": 1.0}, "to": {"x": 0, "y": 10, "zoom": 1.1}, "ease": "inout"},
  {"t0": "v3", "t1": "end", "to": {"anchor": "bob", "zoom": 1.7}, "ease": "anticipate_overshoot"}],
  "shake": [{"t": "v3@hits", "amp": 2, "dur": 0.3}]},
"motion": [{"param": "lamp", "keys": [[0, 0.3], ["v3", 0.3], ["v3+0.4", 0.8, "overshoot"]]}]
```

## Rules

- A visual event at least every 2.5 seconds, better every 2: camera move start, motion key, label in or
  out, caption change, cut. The build measures it.
- Cause before effect. The mechanism plays in the order the narration explains it.
- Camera `zoom` between 1.0 and 2.0. Past 1.3 only as a cutaway zoom onto an anchor.
- Do not animate physics by hand. Simulation params (gravity, length, speed) are fixed by the art
  director from the facts. To slow a mechanism for the eye, set `time_scale`; the scene then shows a
  speed tag by itself.
- Keep the subject clear of the top 96 px, where the caption sits.
- Never change `voice`, `archetype`, the facts or the script.

## Check

1. `python KIT/scripts/psci.py check <film_dir>`
2. `python KIT/scripts/psci.py build <film_dir> --draft` and read the summary. Fix what is yours:
   `visual_events`, `storyboard_pace`, `motion_floor`, `subject_visibility`, `text_layout`, `pops`.
   Report failures that belong to the art director (`luma`, `scene_load`, `detail_density`) in your
   return line without fixing them.

Return one line: camera setups used and any gate still failing.

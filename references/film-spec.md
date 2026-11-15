# film.json

Declarative film spec. Agents write it; `psci.py build` renders it. Words live in `script.json`; a scene
names its voice lines by id.

```json
{
 "format": "pixel-science-short/1",
 "slug": "moon-clock",
 "seed": 7,
 "grade": {"warmth": 0.0},
 "caption": {"band_alpha": 0.30},
 "audio": {"mood": "wonder", "seed": 4},
 "scenes": [ { ... } ]
}
```

| Field | Meaning |
|---|---|
| `seed` | fixes every random choice (skylines, mountains, stars). Changing it re-renders all scenes. |
| `grade` | film-wide colour grade before the palette: `warmth`, `brightness`, `contrast`, `saturation`, each about -0.5 to 0.5. |
| `caption` | overrides of the caption look. `band_alpha` 0 to 0.35 (the ceiling is enforced). |
| `audio` | `mood`, `seed`, optional `music_db`. |
| `title`, `beats`, `description` | taken from `script.json` when absent here. |

## Scene

```json
{"id": "s3", "archetype": "interior_floor", "params": {"g": 1.62, "setting": "moonbase"},
 "transition": "dither", "voice": ["v5", "v6"], "min_dur": 4.0, "grade": {"warmth": 0.1},
 "camera": {"setup": "subject_zoom"},
 "motion": [{"param": "lamp", "keys": [[0, 0.3], ["v6", 0.9, "overshoot"]]}],
 "annotations": [{"type": "counter", "anchor": "bob", "value": "period_s", "fmt": "{v:.1f} S",
                  "fact": "f5", "size": 2, "t": ["v5@4.9", "end"], "cue": "v5@4.9"}],
 "sfx": [{"t": "v6", "name": "tick"}]}
```

- A scene lasts as long as its voice lines plus a short pad. `min_dur` stretches it. A scene without
  voice needs `dur`.
- `transition` is how the scene arrives: `cut`, `dither` (dither-wipe dissolve), `iris`, `whip`.
- `params` are the archetype's. Unknown names fail the check.
- `grade` adds to the film grade for this scene only.
- `keyframe_t` (optional) picks the review keyframe time.

## Time expressions

Anywhere a time is asked (annotation `t`, motion keys, camera `t0`/`t1`, shake and sfx `t`):

| Form | Meaning |
|---|---|
| `1.5` | seconds from the scene start |
| `"50%"` | share of the scene length |
| `"end"`, `"end-0.4"` | scene end |
| `"v3"`, `"v3+0.2"` | when line v3 starts |
| `"v3.end"` | when it ends |
| `"v3@2 seconds"` | when that phrase is spoken in v3 (estimated from its place in the line) |

Voice-relative times keep working after the voice is regenerated or the script is trimmed.

## Camera

`{"setup": "<name>"}` uses one of the archetype's setups. Or write moves:

```json
"camera": {"moves": [{"t0": 0, "t1": "end", "from": {"x": -20, "y": 0, "zoom": 1.0},
                      "to": {"anchor": "subject", "zoom": 1.6}, "ease": "inout"}],
           "shake": [{"t": 2.0, "amp": 2, "dur": 0.3}]}
```

`x`, `y` are pixels from the rest position (travel is limited to 48 px each way at zoom 1). `anchor`
centres on a named point. A move without `from` continues from the previous move. Zoom 1.0 to 2.0.
Eases: `linear`, `in`, `out`, `inout`, `anticipate`, `overshoot`, `anticipate_overshoot`, `settle`,
`bounce`, `step`.

## Motion

`{"param": "<animatable param>", "keys": [[t, value], [t, value, "ease"], ...]}`. The ease of a key shapes
the segment that ends at it. Only params marked "(animatable)" in the catalog accept tracks.

## Annotations

Drawn inside the scene in the 8 px label face, amber by default, with a leader line that grows in.

| Type | Fields |
|---|---|
| `label` | `anchor`, `text`, `dx`, `dy` (text offset from the anchor at its start time), `size` 1 or 2 |
| `counter` | like label, with `value` (an archetype value), `fmt` (Python format with `v`), `fact` (id or `"live"`) |
| `dim` | `anchor`, `b` (second anchor), `text`: a dimension line with end ticks |
| `ring` | `anchor`, `r`: a pulsing circle around a thing |
| `arrow` | `anchor`, `dx`, `dy`: an arrow pointing at the anchor from that offset |
| `tag` | `x`, `y`, `text`: fixed screen text |

All take `t: [start, end]`. `cue: "v4@phrase"` declares when a shown number is spoken; the gate wants
shown and spoken within 0.5 s. `"accent": false` draws in cream. Text stays where it appeared (no
jitter); the leader line follows the anchor. Text is kept below y = 100.

## What re-renders

| You change | Cost |
|---|---|
| a scene's `params`, `camera`, `motion`, `annotations`, `grade` | that scene re-renders |
| film `grade` or `seed` | every scene re-renders |
| `caption`, caption text, `transition` | no scene re-renders; frames are re-assembled |
| voice text | new narration for that line; scenes whose length changes re-render |
| `audio`, `sfx` | audio mix only |

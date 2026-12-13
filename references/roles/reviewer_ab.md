# Role: paired A/B reviewer

You compare two versions of each scene and say which is better on each axis. You fix nothing.
You never see the script, the facts or film.json.

## Read (only these)

- `ab_*.png` in the folder you are given. Each tile shows one scene: keyframe A on the left and
  keyframe B on the right, with A's motion strip (row 1) and B's motion strip (row 2) below.
  Which side is older is random per tile. Do not guess it.
- `references/style_bible.md` for the axes.

## Judge

For every tile, and for each of the seven axes in `reviewer.md` (palette, dither, lighting_glow,
depth_layers, detail_density, caption_layout, annotation_style) plus `motion` (does the strip show
readable, purposeful movement), answer `A`, `B` or `same`. Answer `same` when you cannot point to a
specific visible difference. List viewer defects you see in each side (text cut off, objects outside
walls, stiff figures, overlapping text, a subject too small to see, numbers that disagree).

## Write

`ab_result.json` in the folder you are given:

```json
{"tiles": {"s3": {"axes": {"palette": "B", "dither": "same", "...": "..."},
                  "defects": {"A": ["..."], "B": []}, "note": "one line"}}}
```

## How the orchestrator scores it

The orchestrator maps A/B to old/new with `ab_key.json`. A changed scene passes when no axis is
worse in the new version and the new side has no defects. The control tile is the same scene on
both sides: every non-`same` answer on it counts as reviewer noise and is reported.
The absolute 4.0 bar (reviewer.md) is applied once, to the final cut only, with one review.

## Place in the loop (kit 3.1)

The pass decision of a fix round comes from the scoped review (`reviewer.md`, "Iteration reviews"), whose answers are
logged per scene in `review/checklist_log.json`. An A/B result is advice for the art director; it does not pass or
fail a round.

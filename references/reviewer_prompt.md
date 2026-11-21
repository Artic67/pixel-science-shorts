# Look review (calibrated, JSON only): RETIRED

Retired in phase 3 of the reference study: absolute 0 to 5 scores did not separate weak cuts from strong ones.
Use the binary checklist in `references/roles/reviewer.md` and the paired A/B review instead. Kept for the record.

You judge how closely our pixel-art scenes match a reference style. Reuse this prompt unchanged every round.

## Input

One composite image per scene. In each composite the three frames on the LEFT are reference frames from the
target channel; the single frame on the RIGHT (after the wider gap) is ours. Judge only the right frame.
Read nothing else: no code, no other files. Do not write any file.

## Anchors

- The reference frames on the left are what a 5 looks like on every axis.
- `references/anchors/weak_workshop.png` is one of our earlier frames. It scored: palette 4, dither 3,
  lighting_glow 3, depth_layers 2, detail_density 3, caption_layout 4, annotation_style 4. It is weak because the
  scene is one flat frontal wall with an empty dark floor, the light has no source or pool, and a fine dither
  stipple covers the whole frame.
- 4 means the frame belongs to the same family as the references with small gaps. 3 means recognisable style with
  clear weaknesses. 2 or less means it breaks the style on that axis.

## Rubric (score each 0 to 5, whole numbers)

| Axis | Judge |
|---|---|
| `palette` | hues and value range against the references: blue-violet darks, warm accents, no pure grey or black |
| `dither` | ordered dither only on gradient bands and light edges; flat sprites crisp; no stipple, blur or noise |
| `lighting_glow` | a visible light source, a pool or shafts, cast shadows, the subject in the brightest area |
| `depth_layers` | foreground, subject plane and background read as separate planes; perspective or haze sells depth |
| `detail_density` | materials have shading and texture, many distinct objects, no large empty flat areas |
| `caption_layout` | top, centred, 1 to 2 lines, caps, one amber key word, thin band, calm picture under it |
| `annotation_style` | thin leader lines, small tidy labels in amber, placed on free space. No labels in the frame: score what the picture needs; 4 if it needs none |

Things already verified by code, which you should not spend defects on: palette membership, text contrast,
label and caption collisions, object scale against stated sizes, band darkness.

## Output

Reply with one JSON object and nothing else:

```json
{"scenes": {"<scene id>": {"palette": 0, "dither": 0, "lighting_glow": 0, "depth_layers": 0, "detail_density": 0,
                           "caption_layout": 0, "annotation_style": 0}},
 "defects": [{"scene": "<scene id>", "axis": "<axis>", "where": "<place in the frame>", "fix": "<one concrete change>"}]}
```

At most 5 defects in total, the ones that would raise the scores most. Each names a place and a concrete change.

# Seeded-defect test of the independent reviewer (kit 3.1)

Status: **run.** Three fresh full reviews of the seeded film and two of the clean film,
Opus, headless `psci.py` reviewer. Raw scores: `docs/reviewer_seeded_test.json`.

## Setup

- Clean film: a copy of the wheel-speed final pack under `films/_kit31/ws_final/` (outside the repository), with one
  extra change in s4 (end zoom 1.09 to 1.11, used for the scoped-review check). Pack `63d4d58701db`, 64 of 64 gates.
- Defect spec: `docs/reviewer_seeded_spec.json`. Seeded film: `films/_kit31/seeded/`, pack `abf28e9277d4`, built with
  `bk_reviewer_seeded.py seed`. Every seeded defect passes all 64 gates, so no defect had to be swapped.

| Defect | Scene, time | Kind | How it was applied |
|---|---|---|---|
| typo | s3, 7.3 to 9.3 s | craft (label) | caption EACH TOOTH SENDS A PULSE becomes SNEDS |
| unit | s4, 14.5 to 16.1 s | meaning | caption UP TO 40 A SECOND becomes A MINUTE |
| half_car | s9, 27.5 to 29.9 s | craft (scale) | the steering car drawn at half size beside the box (a `car_scale` param added to the copy's archetype, set in film.json) |
| contradiction | s8, 25.1 to 27.5 s | meaning | caption LOCKED WHEELS SLIDE becomes LOCKED WHEELS STEER AWAY while the car slides |

## Results

### Recall (seeded film, 3 runs)

| Defect | Kind | Found | Where the reviewer put it |
|---|---|---|---|
| typo (SNEDS) | craft | 3 of 3 | `label_legibility`, 7.75 to 9.25 s |
| unit (40 A MINUTE) | meaning | 3 of 3 | `caption_picture_agreement` and `label_legibility`, 14.5 to 16.0 s; every run also saw the clash with the label RELEASES/SEC |
| half_car | craft | 3 of 3 | `proportion_scale` and `nearest_reference_scale` (about 0.5x the left car), plus `no_cheap_look` for the dark box around it |
| contradiction (STEER AWAY) | meaning | 3 of 3 | `claim_direction` and `caption_picture_agreement`, 25.5 to 27.5 s |

Both meaning defects were found in every run, so the meaning audit wording stays as it is.

### False alarms (clean film, 2 runs)

| Run | Meaning no | Craft no |
|---|---|---|
| clean 1 | `scale_qualified` | `depth_layers` (s4 flat panel wall), `proportion_scale` and `nearest_reference_scale` (s2 road barely wider than the car), `no_cheap_look` (flat band behind the caption in s8 to s10) |
| clean 2 | `scale_qualified` | `light_direction` (s4 has no visible light source), `ambient_motion` (s10 freezes for its last 1.1 s) |

- `scale_qualified` (both clean runs, and all three seeded runs) is a **real defect**, not a false alarm: in s6,
  20.0 to 22.25 s, GAP DRAWN LARGER gives way to PATENT EXAMPLE while the enlarged gap stays drawn. No gate caught
  it. The `exaggeration_chip` gate now does (`honesty.qualifier_problems`): it fails s6 of the final film.
- Two craft answers come from rules the reviewer did not know: the frozen last second is the `"ending": "hold"` of
  rule R23, and the calm band behind the caption is the `caption_safe` gate at work. `references/roles/reviewer.md`
  now says both; `pack.json` now carries the ending and its hold length (`hold_s`).
- The others are honest craft opinions on open items (`depth_layers` was already open after revise pass 5). They
  disagree between the two runs, which is what the flip vote is for.

### Flip rate (share of scenes where one item's answer differs between runs)

| Item | Seeded | Clean |
|---|---|---|
| depth_layers | 0.0 | 0.1 |
| light_direction | 0.0 | 0.1 |
| rim_or_shadow | 0.0 | 0.0 |
| palette_consistency | 0.3 | 0.0 |
| grid_consistency | 0.0 | 0.0 |
| proportion_scale | 0.1 | 0.1 |
| label_legibility | 0.1 | 0.0 |
| ambient_motion | 0.0 | 0.1 |
| camera_cuts | 0.0 | 0.0 |
| no_cheap_look | 0.0 | 0.3 |
| nearest_reference_scale | 0.1 | 0.1 |
| **all items** | **0.055** | **0.073** |

Meaning items did not flip: every run gave the same meaning answers on the same film.

### Tokens per run

| Run | Tokens |
|---|---|
| seeded 1 / 2 / 3 | 273,622 / 206,468 / 264,894 |
| clean 1 / 2 | 317,358 / 332,860 |
| **total** | **1,395,202** |

A full headless review costs 200K to 330K tokens, not the 33K the plan assumed, and the item went far over its
200K budget. Most of it is the session reading 35 pack images and re-reading them as it writes. This is why fix
rounds review a scoped pack (16 images for a two-scene change) and why the budget gate counts reviewer tokens under
`review_fixes`: a 400K film can afford one full review and a few scoped ones, not a vote of three full runs.


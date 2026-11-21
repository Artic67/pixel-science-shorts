# Reference study phase 3: kit upgrade and validation (aggregate)

Code, generic technique cards and aggregate numbers only. No frames, titles, creator data or scene descriptions.

## Evidence limits (read first)

- The reference set is one account: 54 vertical pixel-art science videos from TikTok. Our target is YouTube Shorts.
- 10 of the 14 packs reviewed in phase 2 were low resolution.
- No visual metric was linked to views (phase 1 and 2). Every option below is a style option, not a performance claim.
- The absolute 1 to 5 rubric did not separate our films from the references: scores clustered at 3 to 5, and
  noise reached 1.0 on some items (3 repeat pairs).
- Phase 1's glow metric and its logical pixel size estimate were unreliable. The glow number is replaced below.
  No grid size change was adopted. The default palette preset is unchanged. Both wait for A/B tests on our own films.

## Kit options added (all opt-in through film.json, see references/film-spec.md "Kit options")

| # | Option | What it does | Card |
|---|---|---|---|
| A1 | `caption.from_zero`, `caption.arrival: "in_place"`, `accent` | fixed top slot, text from frame 0, one accent word in the film's accent colour, replaced in place | guidance 2.0 to 3.5 changes per 10 s, each on a visual beat |
| A2 | scene `glow` | 2 to 5 flat concentric rings with hard steps, radius in logical px, optional 1 px checker edge | smooth glow is not offered |
| A3 | `cuts.flash`, scene `match` | pale flash of 1 to 3 frames in a palette colour on hard cuts (on unless `false`); match cut puts a named anchor where it was at the end of the previous shot, then settles | no shake |
| A4 | scene `ambient` | particles, drift, gauge (bar that steps every 0.17 to 0.5 s, no digits), idle bob | 2 or more continuous layers per shot |
| A5 | scene `zoom_macro` | continuous eased push or pull (1.5 s or more) with a screen-fixed scale bar stepping 1, 2, 5 x 10^k | punch-ins only for magnifier insets |
| A6 | `refkit.tile_group`, `refkit.rim_edge` | 6+ copies need 3 variants or palette shifts, plus jitter and phase offsets; rim edge replaces a black outline with a lit edge | |
| A7 | `palette_preset: "dark-key"` | darker cooler grade, neutral darks remapped to navy, indigo and violet, flash in a pale cool colour | default preset unchanged |

When to use each preset: `default` (warm dusk, current) for daylight and outdoor subjects and every film until an A/B
says otherwise; `dark-key` for night, space, interior and glow-led subjects where one light source carries the frame.
It currently conflicts with the `luma` gate floors (70/85 of 255), so a dark-key film fails `luma` until those
floors get a per-preset value (open).

The cloud film's powers-of-ten code did not exist (revision RD was never done), so A5 is new code.

## Gates added (after the existing 36)

| Gate | Severity | Measures | Threshold | Basis |
|---|---|---|---|---|
| G37 caption_start | hard | caption ink in the caption rows of frame 0 | 12 px or more | references: text from frame 0 in 54 of 54 |
| G38 aliveness | hard | 2 declared continuous layers per shot (kit ambient plus the archetype's particles, drifting layers, secondary motions); changed-pixel share per 0.1 s, mean over every 1 s window | 0.2%; one declared freeze of 0.5 s or less | proposal (see calibration) |
| G39 label_legibility | hard | glyph height and contrast of every label against a ring 2 to 4 px around it | 32 px at 1080x1920; 4.5:1 | task spec; WCAG contrast |
| G40 tiled_sprites | hard | declared sprite groups against the A6 rule; undeclared exact 8 px patch repeats reported as evidence | rule as A6 | phase 2 cheap lists |
| G41 scale consistency | hard | kept as the existing `scale_measure` gate (cloud revision), not duplicated | 10% | existing |
| W1 grid_fidelity | warn | share of output pixels equal to the 4x4 block upsample; scenes declaring `grid_px` checked at their grid | 0.98 | proposal |
| W2 cut_flash | warn | flash (peak luma 0.10 over the incoming shot) on hard cuts | 60% of hard cuts | phase 2: flash in 10 of 14 |
| W3 glow_style | info | ring-step detector around bright points: smooth falloff or more than 6 steps | flag | detector below |
| W4 caption_cadence | warn | caption changes per 10 s | 2.0 to 3.5 | references IQR 2.3 to 2.9 |

Unit tests: `tests/test_refgates.py` (17, synthetic pass and fail frames for every gate and the detector) and
`tests/test_refkit.py` (9). Full suite: 144 pass.

## Glow re-measured (ring-step detector, `scripts/refstudy/glow_rings.py`)

Frames every 2 s at 270x480, brightest local maxima below the caption band, radial profile, hard steps counted,
a halo must be round (quadrant spread) and stops where the profile rises again. Validated on synthetic stepped and
smooth halos and against phase 2 reviewer radius estimates. It was not checked frame by frame by eye.

| | references (54) | ours (2) |
|---|---|---|
| sampled frames with a stepped halo | median 3% (IQR 0 to 7%) | 17%, 15% |
| halos per video: stepped / smooth | median 1.5 / 7 | 4 / 5, 5 / 4 |
| halo radius at 1080 wide | median 79 px (IQR 67 to 103) | 140, 128 px |
| phase 1 glow metric (retired) | 0.09 | -0.02, 0.01 |

Correction (phase 4): the ring-step detector (phase 3) finds the reference halos mostly smooth after platform compression, median radius 79 px at 1080 wide against 128 to 140 px in our films. The phase 2 reviewer tally (stepped in 6 of 14) disagrees with the corrected metric. Stepped glow and "smooth glow looks cheap" are style options, not findings.

Correction to phase 2: at the file level the references' halos read mostly as smooth falloff (93% of videos have
more smooth than stepped halos), including the 12 full-resolution sources. Phase 2 reviewers called 6 of 14 stepped.
Compression and upscaling soften hard rings, so the detector cannot tell a soft-rendered ring from a smooth glow.
Our halos are larger and more often stepped than the references'. Stepped glow (A2) is a style option; W3 is informational. Neither halo kind nor radius correlates with views per day (rho -0.04 and -0.26, n = 54).

## Calibration notes

- G38: ours have a lowest 1 s window of 1.6% and 2.3% (cloud weight, Taipei 101) and 2.6% on the pre-revision draft,
  far above 0.2%. The references (`scripts/refstudy/alive_windows.py`, a pixel counts when a channel moves more than 24 of 255) have a median lowest window of 0.08% (IQR 0.01 to 0.44%), and 32 of 54 have a 1 s window under 0.2%. The two measures differ (compressed video against exact palette indices), but the references clearly hold almost still at times.
  The 0.2% line is a proposal; it catches a still shot (the smoke test's sparse herd shot) but would also fail
  references that hold still.
- G39: the finished cloud film fails on 5 labels (3 at 20 px, 2 at 40 px with contrast 1.6 to 2.6); Taipei passes.
  Existing archetype labels at size 1 (20 px), such as the time-scale tag, fail by design.
- W4: ours run 3.8 and 4.0 changes per 10 s, above the guidance.

## C1: every gate on three cuts (no fixes made)

Old gates: 36 automatic plus the per-film ones. Finished films measured from their cached scenes and delivered mp4.
The pre-revision draft exists only as a silent `--draft` mp4; its old gates come from the QC report of its own
full build (same storyboard), the new ones from the decoded file (labels by OCR, less reliable than the text log).

| Gate | cloud final | Taipei 101 final | cloud pre-revision draft |
|---|---|---|---|
| old gates | 40 of 40 pass | 38 of 38 pass | 38 of 38 pass (own build) |
| G37 caption_start | FAIL (first caption 1.3 s) | FAIL (0.2 s) | FAIL (1.4 s) |
| G38 aliveness | pass (1.6%) | pass (2.3%) | pass (2.6%; layers not declared) |
| G39 label_legibility | FAIL (5 labels) | pass | FAIL (OCR: tiny labels such as a 20 px CUBIC METRE) |
| G40 tiled_sprites | pass (undeclared repeats 13 in the elephant grid) | pass (textures repeat) | pass (14) |
| W1 grid | pass (1.00) | pass (1.00) | pass (1.00) |
| W2 flash | flag (0 of 3) | flag (0 of 7) | flag (0 of 5) |
| W3 glow | flag (smooth in 5 shots) | flag (2 shots) | pass (no halo detected mid-shot) |
| W4 cadence | flag (3.83) | flag (4.00) | flag (3.64) |

The new gates catch two of the user's twelve draft defects directly (caption gaps through G37 and W4, tiny labels
through G39). They do not separate the draft from the final: the final fails the same hard gates.

## C2: reviewer protocol

The 0 to 5 style scores and the 1 to 5 clarity-on-mute score are retired. The reviewer answers a binary checklist
(10 items, yes or no plus one line of evidence) after four audits (scale, text, holds, repeats), lists defects, and
keeps the mute viewer test. `psci.py scores` passes when every item is yes or n/a. Fix rounds use the paired A/B
review.

## C3: ground-truth test (blind, randomized order, Sonnet reviewers, packs as phase 2 but 1 frame per second)

| | round 1 (checklist as written) | round 2 (after one revision: four audits) |
|---|---|---|
| recall of the 12 known draft defects, per run | 58%, 50%, 58% (mean 56%) | 92%, 67%, 83% (mean 81%) |
| missed by every run | marble-sized droplet at house scale, wrong unit symbol, droplet vs scale bar | marble-sized droplet at house scale |
| final preferred in A/B | 3 of 3 | 3 of 3 |
| false flags on the final (a fixed defect reported again) | 1 (a magnifier inset read as a scale error) | 1 (a droplet-size claim); corrected in phase 4: the three hold reports were right, the structured-motion G38 finds still stretches of 8 s in the final |
| items answered the same in all 3 runs | draft 9 of 10, final 6 of 10 | draft 7 of 10, final 7 of 10 |

Result: pass after the one allowed revision (recall 81%, final wins 3 of 3). One run of three stayed under 70%.
The revision was written knowing which defects round 1 missed, so round 2 recall is optimistic. The checklist still
answers no on 4 to 6 items for the final, so it ranks cuts (A/B) better than it certifies one.

## Smoke test (D1)

12 s, three shots: dark-key preset, stepped glows, flash on both hard cuts, a match cut (anchor offset 69.7 px before,
0.8 px after), 2 or more ambient layers per shot, caption from frame 0, a push zoom and a pull zoom with the scale bar
stepping 1 M to 2 M, and an 8-sprite group with 3 variants, palette shifts, jitter, phase offsets and rim edges.
New gates: G37, G40, W1 to W4 pass; G38 fails on the sparse herd shot (0.09%); G39 fails on an archetype's built-in
size-1 tag. Old gates that fail are expected for a 12 s silent test (file, loop seam) or come from the demo shot and
the dark preset (luma, detail density, depth planes, dither placement, focal light, subject visibility, motion floor).

## Open risks

- The dark-key preset fails the existing luma floors; a day-sky archetype ignores much of the preset.
- G38's 0.2% line and W1's 0.98 have no reference evidence; the references themselves hold still at times.
- The new gates fail both finished films (G37; G39 for cloud weight), so a rebuild of either fails until fixed.
- Reviewer recall depends on a checklist revised after seeing the misses; it needs a test on a different film.
- Undeclared tiled sprites are only reported, not failed (textures repeat the same way).
- Match cuts can open on an extreme close-up when the outgoing zoom is high; the helper does not limit it.

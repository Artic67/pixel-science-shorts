# Review log

Reviewer rounds, newest last. Bar: every scene averages 4.0 or more, no score under 3.

| Round | Date | Kind | Pack | Scenes | Scene averages | Lowest score | Verdict | Subagent tokens |
|---|---|---|---|---|---|---|---|---|
| 1 | 2026-11-15 | look, full pack | 63eb18580347 | harbor, hall, workshop, harbor | 3.86, 3.43, 3.71, 3.71 | 3 | fail | 59,148 |
| 2 | 2026-11-15 | look, full pack | 4153bf848b8f | same | 3.86, 3.00, 3.14, 3.43 | 2 | fail | 59,802 |
| 3 | 2026-11-15 | look, full pack | 9e3ea8173282 | same | 3.71, 3.14, 3.29, 3.43 | 2 | fail | 60,232 |
| 4 | 2026-11-16 | look, calibrated, 3 composites | 6855e2881f95 | harbor, workshop, hall | 4.29, 3.71, 4.00 | 3 | fail (workshop average) | 43,996 |

## Recurring complaints, rounds 1 to 3

| Complaint | Rounds | Now caught by |
|---|---|---|
| Dither stipple over the whole frame | 2, 3 | gate `dither_placement` (references 7 to 9% isolated pixels; ours was 41 to 49%, now 2 to 12%) |
| Caption lands on a subject, cloud or wire | 2, 3 | gate `caption_safe` plus the camera calm-zone rule |
| Label collides with a subject or building | 1, 2, 3 | gate `label_layout` plus the label placer |
| "1 metre" caption over a hall-height pendulum | 1, 3 | gate `scale_honesty` (sizes declared in metres per scene) |
| Workshop is one flat plane, no real light | 2, 3 | gate `light_plan`; workshop rebuilt in three planes with a baked light pool |

## Round 4 defect table (calibrated look round 1 of 3)

| Defect | Root cause | Fix applied | Gate |
|---|---|---|---|
| Workshop reads as a frontal wall with a thin floor | side wall narrow and dark, foreground outside the frame | wider lit side wall with wainscot, larger foreground bench, pipe and door post | `depth_planes` (new) |
| "2.0 S" label on the pendulum rod | placer did not know the rod's sweep | pendulum sweep added to the subject parts | `label_layout` |
| Lit bricks brighter than the pendulum | wall gain too high, case interior too dark | lower wall gain, lit back board, lamp pool on the clock | `focal_light` (new) |
| Flat hall wall band, plain dial | no panelling, two rings only | wainscot panels, pilaster bases, bench shadows, inlaid dial wedges and rings | `detail_density` |
| Clock tower darker than the Sun | no rim or local glow on the subject | Sun-side rim, glowing dial | `focal_light` (new) |

Also found by the new gates while fixing: foreground layers were off screen in two scenes; `craft.py` and
`render.py` were missing from the cache hash.

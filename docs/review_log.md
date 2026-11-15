# Review log

Reviewer rounds, newest last. Bar: every scene averages 4.0 or more, no score under 3.

| Round | Date | Kind | Pack | Scenes | Scene averages | Lowest score | Verdict | Subagent tokens |
|---|---|---|---|---|---|---|---|---|
| 1 | 2026-11-15 | look, full pack | 63eb18580347 | harbor, hall, workshop, harbor | 3.86, 3.43, 3.71, 3.71 | 3 | fail | 59,148 |
| 2 | 2026-11-15 | look, full pack | 4153bf848b8f | same | 3.86, 3.00, 3.14, 3.43 | 2 | fail | 59,802 |
| 3 | 2026-11-15 | look, full pack | 9e3ea8173282 | same | 3.71, 3.14, 3.29, 3.43 | 2 | fail | 60,232 |

## Recurring complaints, rounds 1 to 3

| Complaint | Rounds | Now caught by |
|---|---|---|
| Dither stipple over the whole frame | 2, 3 | gate `dither_placement` (references 7 to 9% isolated pixels; ours was 41 to 49%, now 2 to 12%) |
| Caption lands on a subject, cloud or wire | 2, 3 | gate `caption_safe` plus the camera calm-zone rule |
| Label collides with a subject or building | 1, 2, 3 | gate `label_layout` plus the label placer |
| "1 metre" caption over a hall-height pendulum | 1, 3 | gate `scale_honesty` (sizes declared in metres per scene) |
| Workshop is one flat plane, no real light | 2, 3 | gate `light_plan`; workshop rebuilt in three planes with a baked light pool |

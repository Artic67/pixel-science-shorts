# Reference study phase 4: fixes and an independent checklist test (aggregate)

Code, generic technique cards and aggregate numbers only. The evidence limits of phases 1 to 3 hold: one reference
account, no link between any visual metric and views, style options are not performance claims.

## G42 scale gate (new, hard)

Checks: (a) drawn size of each declared object, including parts and axes, within 10% of real size times the scene's
px per metre; symbols outside an inset fail. (b) Two objects more than 20x apart in real size never share a shot without a zoom
macro or an inset with its own scale bar (archetype callouts count). (c) A scale bar spans its named object in
proportion. (d) Default-table sprites without a size record are flagged. Default sizes: person 1.7 m (head 0.23 m),
house 8 m, tree 10 m, elephant shoulder 3.0 m (verified: African bush elephant cows about 2.5 to 2.7 m, bulls about
3.0 to 3.4 m), marble 16 mm, raindrop 2 mm, cloud droplet 20 um, car 4.5 m, door 2 m.

The pre-revision cloud draft's film.json is gone. Its evidence was rebuilt from the surviving draft-era cache
entries (size records) and from drawn sizes measured on the draft frames (`scripts/refstudy/g42_validate.py`).

| Known defect | Cut | G42 result |
|---|---|---|
| giant person against the 1 m cube | draft | FAIL: head 44 px against 34.5 px (+28%); the "cube" is 1 m tall but 0.5 m wide (-50%). Height alone passes (1.59 m, -6%) |
| marble-sized droplet drawn at house scale | draft | FAIL: the 5 mm drop is a symbol outside an inset, 2000x apart from the trees in the same shot; the marble shares the person shot at 172x |
| droplets at half the scale-bar size | draft | FAIL: the 20 um bar spans 47.5 px, the droplets 19 px (-60%) |
| final cut | final | FAIL on rule (a) and (b): the 5 mm drop in the fall shot is still a symbol beside trees; the person marker beside the 1 km cloud is a symbol at 23x; the elephant rows and cloud in the comparison shot are symbols. The marble now sits in a callout with its own bar and passes. 14 undeclared-size flags (cottage, person, trees, elephants, droplets) |

## G38 aliveness (rebuilt)

The raw changed-pixel share was replaced by structured motion: the share of the frame (4x4 cells, blurred) in changed
regions of at least 2x2 cells whose change persists over the next 0.25 s. A shot fails when every 1 s window stays
under 0.3% for 5 s or more. The 2-layer rule stays, and each declared kit layer must move when drawn alone (a dead
layer fails). The old measure stays as warning W5. Synthetic test: rain streaks on a still scene pass W5 but fail
G38 at up to 80 streaks per frame; from 120 streaks the rain itself counts as motion.

| Cut | old raw measure (0.2% in any 1 s window) | new: longest still stretch at 0.3% | new verdict |
|---|---|---|---|
| references (54) | 22 pass (32 fail) | median 4 s at 0.1%; 31 of 54 have 5 s or more at 0.3% | 23 pass (43%) |
| cloud weight, final | pass (1.8%) | 8.0 s (4 to 11 s, person and cube; 37 to 41 s) | FAIL |
| Taipei 101, final | pass (1.8%) | 2.0 s | pass |
| cloud draft, whole | pass (2.5%) | 5.5 s (28 to 33 s) | FAIL |
| cloud draft, 24 to 35 s hold | pass | 5.5 s | FAIL |

No threshold fails the draft hold and passes most references: the references hold almost still more often than our
films. G38 is therefore a house rule, stricter than the reference set, not a reference-derived norm. At 0.2% the draft
hold lasts only 2.5 s and would pass.

## Kit fixes

- Cut flash: on by default only for films whose film.json carries `kit_version` 2 (the template sets it); older films
  keep plain cuts unless they opt in with `cuts.flash`.
- Match cut: warning W6 when the subject is under 5% or over 60% of frame height on either side; when the incoming
  subject is too large the helper backs the opening zoom off (framing before scale continuity). In the smoke test the
  incoming share went from 87% to 62% (still flagged) and the anchor offset rose from 0 to 70 px: these two archetypes
  cannot match on both.
- The built-in speed tag is drawn at size 2 on a plate (40 px glyphs) and passes G39.
- Dark-key: the brightness gate reads floors from the preset (35/43, the 10th percentile of the references in the
  gate's own metric; the default 70/85 fail 78% of the references). Archetypes with a time-of-day parameter switch to
  their dusk sky under dark-key; the preset grade was eased to brightness -0.18. Preset check (two shots, about 9 s):
  default luma 131/142 and 116/85, dark-key 73/99 and 55/50; both pass.
- Smoke sequence: the herd shot now passes G38 (longest still 3.5 s); G42 flags only undeclared sizes.

## Glow (correction)

Reference halos read smooth after platform compression: median radius 79 px at 1080 wide against 128 to 140 px in our
films. The phase 2 reviewer tally (stepped in 6 of 14) disagrees with the corrected metric. Stepped glow and "smooth
glow looks cheap" are style options, not findings. W3 is informational.

## Independent checklist test (Taipei 101)

First cut before the targeted fix pass (F1 to F12) against the final. Round 2 checklist plus a new item 11 (drawn size
against the nearest reference object), fresh blind Sonnet reviewers, 3 runs, order randomized. Not revised after.

| Measure | Result |
|---|---|
| recall of T1 to T7 on the first cut, per run | 29%, 43%, 29% (mean 33%); bar 60%: FAIL |
| found | blank caption placeholders (3 of 3), long held scenes (3 of 3), malformed 1.7% glyphs (1 of 3) |
| missed by every run | weak opposite-swing climax, ball shown outdoors, 100 cm with nothing showing it, the oval across the sun |
| final preferred in A/B | 3 of 3 |
| false flags on the final | 3 (each run reports a hold of 4 to 5 s; G38 measures 2.0 s at most) |
| items answered the same in all 3 runs | first cut 7 of 11, final 7 of 11 |

The checklist ranks cuts reliably (A/B 3 of 3 here and 6 of 6 on cloud weight) but finds under half of a second film's
known defects. Its round 2 recall on cloud weight (81%) came from a revision written after seeing that film's misses.
Story-level defects (a weak climax, an object in the wrong place) are outside what a frame checklist catches.

Scale item on the cloud draft (3 runs, new item only): the marble-sized droplet drawn at house scale was flagged in
2 of 3 runs (missed by all 6 runs in phase 3). The third run flagged only the marble beside the cube.

## Subagent tokens and wall time

Taipei checklist 234,888 tokens (3 runs, about 2.3 min each); scale item 149,826 (3 runs, under 1 min each). Total
384,714 of the 0.5M cap. Everything else ran as scripts: G42 validation under 1 min, structured-motion calibration
about 25 min over 57 videos, preset and smoke renders about 2 min each.

## Open risks

- G38 and G42 both fail the finished cloud-weight film; a rebuild fails until its holds and symbols are fixed or
  declared as insets.
- G38's line is stricter than the references and was set to catch one known hold.
- G42 depends on drawn-size records; archetypes that do not measure their sprites are checked only by rules (b) and (d).
- The checklist missed four of seven known Taipei defects; it should not be the only judge of a first cut.
- The match helper cannot keep both framing and anchor position when two shots differ widely in scale.

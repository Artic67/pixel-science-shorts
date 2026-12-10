# Seeded-defect test of the independent reviewer (kit 3.1)

Status: **set up, not run.** The headless reviewer stopped on the account's weekly limit ("You've hit your weekly
limit") during the first full review, after 50,286 tokens. Recall and false alarms are therefore not
measured yet, nor is the flip rate. Everything needed to run the test is in place.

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

| Measure | Value |
|---|---|
| Recall per defect (of 3 runs) | not measured |
| False alarms on the clean pack | not measured |
| Flip rate per item | not measured |
| Meaning audit wording changed | no |

## To finish (after the limit resets)

```
python scripts/psci.py reviewer-check
python scripts/bk_reviewer_seeded.py run films/_kit31/ws_final --tag clean --n 3
python scripts/bk_reviewer_seeded.py run films/_kit31/seeded --tag seeded --n 3
python scripts/bk_reviewer_seeded.py score films/_kit31/ws_final films/_kit31/seeded docs/reviewer_seeded_spec.json --out docs/reviewer_seeded_test.json
```

The cost of one full review is above 50K tokens (the aborted run). Six runs fit the item's 200K budget only if a
finished review stays near 33K; plan for 2 clean and 3 seeded runs when it does not. If recall on the two meaning
defects is under 2 of 3, rewrite the meaning audit wording in `references/roles/reviewer.md` once and rerun the
seeded pack only.

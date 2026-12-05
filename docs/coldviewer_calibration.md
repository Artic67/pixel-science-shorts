# Cold viewer calibration

Run 2026-12-04 and 2026-12-05 against the YouTube Studio export of 2026-12-04. The cold viewer
(`references/roles/cold_viewer.md`) was asked to predict, for each film, the stay rate (viewed vs swiped away) and the
retention curve. The tool is `scripts/bk_calibrate_cold.py`; the channel rows and every working file stay outside the
repository (`films/_calibration/`). This page holds aggregates only.

## Data

- 13 films made with this kit have Studio data. 12 count for the stay rate; sun-explosions was hours old and is kept
  as a forecast. 11 have a retention curve read from the Studio graph at every 10% of runtime (about ±3 points);
  game-water has none yet.
- The stay rate tracks reach: Spearman 0.85 against engaged views, 0.74 against views. Body retention (10 s, 50%,
  average percent viewed) tracks reach at 0.20 to 0.37, none significant.
- Hook and body differ: stay rate against retention at 10 s is 0.39. Every curve falls fastest in the first 10 s.

So the cold viewer has two jobs, scored apart. Job H predicts the stay rate from the opening. Job B predicts the curve
and the second of the biggest drop.

## Method

- **Packets.** One blind folder per film under an anonymous seeded id: the title as uploaded, the first line with its
  captions, a neutral two sentence description of frame 0 written by a separate describer session that saw only the
  frame, and the timed script (times from `build/timeline.json`). Mode B adds frame 0, a 4 fps strip of the first 3 s
  and a 1 fps contact sheet. No views, rates, dates or slugs. The slug map sits in `key.json`, which no session reads.
- **Sessions.** Each prediction is a fresh headless session (`claude -p --model opus`) in an empty temp folder.
  Mode A has no tools and gets the text in its prompt; mode B can read its three images and nothing else.
- **Runs.** Every version ran 3 times per mode. A listwise ranking session got the hook material of all films at once
  in a shuffled order, 3 shuffles per mode.
- **Rule.** A version counts as better than another only when its mean beats the other's mean by more than the
  larger run range.

## Split (locked 2026-12-04 23:03, seed 20261204, before any prediction)

The 12 usable films were sorted by stay rate and cut into four groups of three. One film from each group went to the test set.

| set | films |
|---|---|
| tune (8) | all-metals-magnetic, taipei101-damper, night6-battery, pendulum-clock, friction-off, moon-jump, snowflake-growth, cloud-weight |
| test (4) | game-water, sunlight-age, rope-cut, raindrop-fall |

game-water has no retention curve yet, so Job B on the test set has n = 3. The gaming films stay in; the tables also
give science-only numbers.

## Versions (hypothesis logged before each run, tune set only)

| version | change and hypothesis |
|---|---|
| v0 | the scenario-v2 role: a science-minded cold reader with three passes |
| v1 | a feed scroller who weighs frame-0 subject size and readability, discounts questions the feed has answered many times, and spreads its scores, will order hooks closer to the real stay order |
| v2 | v1 plus a separate body test (does line 2 pay the hook at once, does the hook over-promise) will make Job B track retention without losing Job H |
| v3 | v2 with the worn question rule narrowed to evergreen questions asked the classic way, striking claim titles kept apart from lecture titles, and an order of weight for the signals, will steady mode A |
| v4 | v3 plus a fixed additive rubric for the hook will cut the run range of mode A Job H without lowering its mean |

Tune set, means over 3 runs with the run range:

| version | H Spearman A | H rank A | H Spearman B | H rank B | B 10 s Spearman A | B 10 s Spearman B |
|---|---|---|---|---|---|---|
| v0 | -0.13 (-0.26 to 0.11) | -0.30 (-0.33 to -0.26) | 0.24 (0.11 to 0.34) | -0.26 (-0.36 to -0.21) | -0.18 (-0.46 to 0.10) | 0.03 (-0.20 to 0.41) |
| v1 | 0.60 (0.37 to 0.78) | 0.89 (0.86 to 0.93) | 0.82 (0.72 to 0.90) | 0.74 (0.62 to 0.81) | -0.16 (-0.30 to 0.04) | 0.08 (-0.17 to 0.44) |
| v2 | 0.39 (0.38 to 0.40) | 0.91 (0.88 to 0.95) | 0.69 (0.55 to 0.83) | 0.81 (0.59 to 0.93) | -0.01 (-0.11 to 0.14) | 0.49 (0.25 to 0.75) |
| v3 | 0.59 (0.44 to 0.87) | 0.68 (0.52 to 0.81) | 0.71 (0.56 to 0.85) | 0.33 (0.19 to 0.43) | 0.17 (-0.07 to 0.31) | 0.59 (0.55 to 0.66) |
| v4 | 0.73 (0.64 to 0.82) | 0.71 (0.62 to 0.81) | 0.23 (-0.12 to 0.43) | 0.40 (0.33 to 0.43) | 0.27 (-0.15 to 0.60) | 0.20 (0.08 to 0.40) |

Every rewrite beat v0 on mode A Job H by more than the run range. Among v1 to v4 no version beat another by that rule.
v4 went to the test set: it has the highest mode A mean and the narrowest mode A range, and mode A is what the
pipeline uses.

## Tune and test tables, v0 against v4

Tune set (n = 8; top and bottom k = 3, so the hit count runs 0 to 6):

| metric | v0 A | v0 B | v4 A | v4 B |
|---|---|---|---|---|
| H Spearman, stay | -0.13 (-0.26 to 0.11) | 0.24 (0.11 to 0.34) | 0.73 (0.64 to 0.82) | 0.23 (-0.12 to 0.43) |
| H Spearman, listwise rank | -0.30 (-0.33 to -0.26) | -0.26 (-0.36 to -0.21) | 0.71 (0.62 to 0.81) | 0.40 (0.33 to 0.43) |
| H pairwise accuracy (gap 3 points or more) | 0.40 (0.33 to 0.52) | 0.56 (0.50 to 0.65) | 0.75 (0.71 to 0.79) | 0.55 (0.42 to 0.62) |
| H top and bottom hits | 1.33 (1 to 2) | 2.33 (2 to 3) | 4.33 (4 to 5) | 2.67 (2 to 3) |
| H Spearman, science only | -0.06 (-0.24 to 0.27) | 0.36 (0.14 to 0.53) | 0.84 (0.79 to 0.90) | 0.42 (0.11 to 0.61) |
| B Spearman, 10 s | -0.18 (-0.46 to 0.10) | 0.03 (-0.20 to 0.41) | 0.27 (-0.15 to 0.60) | 0.20 (0.08 to 0.40) |
| B mean abs error, 10 s (points) | 16.5 (14.8 to 17.8) | 15.3 (14.9 to 16.0) | 18.8 (17.5 to 20.0) | 18.9 (18.3 to 19.8) |
| B Spearman, 50% | 0.28 (-0.07 to 0.69) | 0.24 (0.20 to 0.29) | 0.26 (-0.06 to 0.45) | 0.11 (-0.16 to 0.57) |
| B mean abs error, 50% (points) | 13.0 (12.5 to 13.9) | 12.1 (11.8 to 12.8) | 12.9 (12.0 to 14.4) | 12.1 (11.3 to 12.8) |
| B drop hit rate | 0.75 (0.62 to 0.88) | 0.88 (0.88 to 0.88) | 0.83 (0.75 to 0.88) | 0.88 (0.75 to 1.00) |
| B Spearman, predicted 50% vs average % viewed | 0.20 (-0.15 to 0.59) | 0.14 (0.06 to 0.25) | 0.25 (-0.10 to 0.50) | 0.14 (-0.13 to 0.60) |

Test set, run once and not revised after (n = 4 for Job H, n = 3 for Job B; top and bottom k = 1):

| metric | v0 A | v0 B | v4 A | v4 B |
|---|---|---|---|---|
| H Spearman, stay | -0.57 (-0.78 to -0.32) | 0.42 (0.32 to 0.63) | 0.92 (0.80 to 1.00) | 0.53 (0.40 to 0.80) |
| H Spearman, listwise rank | 0.40 (0.40 to 0.40) | 0.40 (0.40 to 0.40) | 0.93 (0.80 to 1.00) | 0.40 (0.40 to 0.40) |
| H pairwise accuracy | 0.30 (0.30 to 0.30) | 0.60 (0.50 to 0.70) | 0.90 (0.80 to 1.00) | 0.67 (0.60 to 0.80) |
| H top and bottom hits | 0 (0 to 0) | 1.33 (1 to 2) | 2 (2 to 2) | 1.33 (1 to 2) |
| H Spearman, science only | -0.17 (-0.50 to 0.00) | 0.04 (-0.87 to 0.50) | 0.79 (0.50 to 1.00) | 0.50 (0.50 to 0.50) |
| B Spearman, 10 s | -0.62 (-1.00 to 0.00) | -0.29 (-0.87 to 0.00) | -0.33 (-0.50 to 0.00) | -0.17 (-0.50 to 0.50) |
| B mean abs error, 10 s (points) | 10.2 (8.3 to 11.3) | 9.9 (9.0 to 11.0) | 13.3 (12.3 to 14.0) | 11.6 (9.0 to 13.0) |
| B Spearman, 50% | -0.67 (-1.00 to 0.00) | 0.00 (-0.50 to 0.50) | -0.83 (-1.00 to -0.50) | -0.67 (-1.00 to -0.50) |
| B mean abs error, 50% (points) | 11.8 (9.0 to 13.7) | 9.9 (8.7 to 11.0) | 12.6 (11.7 to 13.7) | 12.7 (11.3 to 13.3) |
| B drop hit rate | 0.33 (0.33 to 0.33) | 0.33 (0.33 to 0.33) | 0.44 (0.33 to 0.67) | 0.33 (0.33 to 0.33) |
| B Spearman, predicted 50% vs average % viewed | -0.67 (-1.00 to 0.00) | 0.00 (-0.50 to 0.50) | -0.83 (-1.00 to -0.50) | -0.67 (-1.00 to -0.50) |

## Baselines (no model)

Random ranking, 90% band of the Spearman over 1,000 shuffles: -0.60 to 0.62 for n = 8, -0.80 to 0.80 for n = 4.

Simple features, one at a time. On the tune set, leave-one-out: the sign is fitted on the other films. On the test set
the sign comes from the tune set.

| feature | stay, tune LOO | stay, tune pairwise | stay, test | ret 10 s, tune LOO | ret 10 s, test |
|---|---|---|---|---|---|
| frame-0 subject size (subject_visibility, scene 1) | 0.79 | 0.83 | 0.80 | -0.19 | 0.50 |
| title length | 0.85 | 0.88 | -0.20 | 0.48 | 0.50 |
| mean YDIF | 0.79 | 0.83 | 0.20 | -0.29 | -0.50 |
| shot changes per minute | 0.48 | 0.75 | -0.80 | -0.43 | -0.50 |
| number count | 0.44 | 0.69 | 0.63 | -0.35 | 0.87 |
| hook word count | 0.25 | 0.52 | -0.89 | 0.59 | -0.87 |
| total words | -0.30 | 0.44 | 0.80 | -0.52 | 0.50 |
| concrete noun or second person in the first 35 characters | -0.94 | 0.12 | 0.00 | 0.28 | 0.00 |

Drop location baseline: a constant guess at 15% of runtime lands in the steepest segment or its neighbour on every
curve, tune and test (hit rate 1.00).

Frame-0 subject size is the only feature that held on both sets.

## Decision

| job | test result, mode A | table row | what the kit does |
|---|---|---|---|
| H (hook) | 0.92 (0.80 to 1.00); best baseline 0.80; tune 0.73 against 0.79 for subject size | 0.6 or more, but a simple baseline does as well | hook verdicts are warnings; frame-0 subject size is a warning too |
| B (body) | drop hit 0.44 against 1.00 for the constant guess; 50% Spearman -0.83 | under 0.3 | body verdicts are advisory notes, no flags |

The v4 mean on the test set beats the best baseline by 0.12, less than its own run range of 0.20, and on the tune set
the subject size baseline matched it. That is the 0.3 to 0.6 row in practice.

What changed in the kit:
- `references/roles/cold_viewer.md` is v4 (persona, rubric, body test) with the three pipeline passes and a new
  pass 4, the feed forecast, which writes `feed` into `story_review.json`.
- `scripts/psl/story.py`: a title that answers the hook, `feed.hook_ok` false and a feed stay forecast under 40 are
  warnings. The swipe second and the predicted drop are advisory notes in their own section of the script report. A
  predicted wow fact, a stale package test and missing passes stay hard flags; those are process checks the
  calibration did not measure.
- `psci.py script-report` warns when the frame-0 subject is under 80 px tall, once a `build --draft` has written
  `review/qc_report.json`.
- Mode B (pictures) did not beat mode A clearly: v1 scored higher with pictures on the tune set, within the run
  range, and v4 scored lower with pictures on both sets. No post-draft cold read was added.

## Cost

Mode A calls carry about 3.5K tokens of packet text, mode B calls about 8.6K with the images, and a listwise ranking
about 4.6K (A) or 26K at its peak (B, nine turns). The CLI added about 11K to 14K of its own context to some sessions,
which pushed a few mode B predictions to 23K at their peak, over the 15K budget.

## Limits

- n = 12 films from one channel, 8 to tune and 4 to test. With 4 films a Spearman of 0.8 sits on the edge of the
  random band; the test result is weak evidence.
- Ages differ from hours to two weeks, though every film got its views in the first day.
- Two gaming films with a different audience sit in the data; science-only numbers are in the tables.
- Retention values were read from graph pixels (about ±3 points) at 10% steps, so the drop hit rate has coarse bins.
- The frame-0 descriptions were written by a model and stand in for `story.json` `package.frame0`.
- Rules in v1 to v4 came from the research file and from patterns in the tune set, written for any topic, but at
  n = 8 some fitting to the tune films is likely.
- The baseline columns for the test set were computed with every score run; they did not shape any revision.

## Rerun when more films exist

From the kit folder, with the new Studio export in `video-analytics/` beside the kit:

```
python scripts/bk_calibrate_cold.py packets --forecast <new slugs, comma separated>
python scripts/bk_calibrate_cold.py features
python scripts/bk_calibrate_cold.py predict --mode A --version v4 --run 1 --set all
python scripts/bk_calibrate_cold.py forecast --version v4
```

For a new calibration, start a new work folder (or rename the old `_calibration`), lock a new split with
`split --seed <n>` before any prediction, then `predict`, `rank` and `score` per version as above.
Pre-registered forecasts from 2026-12-05 are in `films/_calibration/forecasts.json`.

# Cold viewer calibration

Work in progress. This file records the split before any cold-viewer prediction was made.

## Split (locked 2026-12-04 23:03, seed 20261204)

The 12 usable films were sorted by stay rate and cut into four groups of three. One film from each group went to the test set.

| set | films |
|---|---|
| tune (8) | all-metals-magnetic, taipei101-damper, night6-battery, pendulum-clock, friction-off, moon-jump, snowflake-growth, cloud-weight |
| test (4) | game-water, sunlight-age, rope-cut, raindrop-fall |

game-water has no retention curve yet, so Job B on the test set has n = 3.

## Tune set results so far (n = 8, means over 3 runs, run range in brackets)

Versions are kept outside the repository in the calibration work folder with a hypothesis logged before each run.
v0 is the scenario-v2 role. v1 swaps in a feed scroller who weighs frame 0 subject size and worn questions. v2 adds a
separate body test. v3 narrows the worn question rule and orders the signals. v4 adds an additive hook rubric.

| version | H Spearman, mode A | H rank Spearman, mode A | H Spearman, mode B | B 10 s Spearman, mode B |
|---|---|---|---|---|
| v0 | -0.13 (-0.26 to 0.11) | -0.30 (-0.33 to -0.26) | 0.24 (0.11 to 0.34) | 0.03 (-0.20 to 0.41) |
| v1 | 0.60 (0.37 to 0.78) | 0.89 (0.86 to 0.93) | 0.82 (0.72 to 0.90) | 0.08 (-0.17 to 0.44) |
| v2 | 0.39 (0.38 to 0.40) | 0.91 (0.88 to 0.95) | 0.69 (0.55 to 0.83) | 0.49 (0.25 to 0.75) |
| v3 | 0.59 (0.44 to 0.87) | 0.68 (0.52 to 0.81) | 0.71 (0.56 to 0.85) | 0.59 (0.55 to 0.66) |
| v4 | 0.73 (0.64 to 0.82) | 0.71 (0.62 to 0.81) | 0.23 (-0.12 to 0.43) | 0.20 (0.08 to 0.40) |

Baselines on the tune set: random ranking 90% band -0.60 to 0.62; frame 0 subject size alone reaches a leave-one-out
Spearman of 0.79 for the stay rate; a constant guess of the biggest drop at 15% of runtime hits every curve.

Candidate for the test run: v4 for mode A Job H (highest mean, smallest spread), though by the spread rule it does not
clearly beat v1. The test run, the pipeline decision and the forecasts are still to do.

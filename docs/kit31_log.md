# Kit 3.1 log

Kit session on branch `kit-3.1` (baseline tag `pre-kit-3.1`). Work copies live under `films/_kit31/` outside the
repository; no film folder was edited.

## Tokens per work item (this session)

Estimates from the growth of the session context; the tool reports no per-item count. Headless reviewer calls are
listed apart, from what `claude -p` reported.

| Item | Session tokens (estimate) | Headless calls |
|---|---|---|
| Reading (docs, roles, psci, proposals, run notes) | 60K | |
| A: launcher, diagnoses, reviewer-check | 70K | 2 checks: 80,560 (before the slim flags), 8,236 (after) |
| B: scoped review, log, votes, loop cap, accept-open | 90K | 1 full review: 50,286 spent before the weekly limit stopped it |
| C: budgets, usage records, the 2.5M breakdown, cache scoping | 70K | |
| D: exaggeration gate, US spelling, revise-3 acceptance builds | 60K | |
| E: seeded harness, spec, seeded build, results | 55K | 5 full reviews: 1,395,202 (run after the limit reset) |
| F: triage, merges, regression frames | 50K | |
| Docs and this log | 35K | |
| Finish: qualifier gap, reviewer notes, merge | 40K | |
| **Total** | **about 530K of 600K** | 1,534K |

## Where the wheel-speed 2.5M went

Sources: `films/wheel-speed/run_notes.md`, `build/usage.json` (51 builds) and the session that ran the film.

| Spend | Tokens | Share |
|---|---|---|
| Art and animation subagent, resumed across fix rounds 1 to 3 and revise passes 1 to 4 (about 330K / 350K / 220K / 360K / 160K / 230K per pass) | about 1,650K | 66% |
| Art and animation, one fresh pass (revise 5) | 111K | 4% |
| Researcher (stage 1) | 139K | 6% |
| Everything else: story editor / writer / cold viewers / first storyboard and motion / nine reviewer runs / orchestrator | about 600K | 24% |

Renders: 51 builds, 227 scene renders, 11 builds that re-rendered all 10 scenes. The cause of the full re-renders was
the film-local wrapper: it hashed the whole topic-art module `local_ws_art.py` into every scene's cache key, so any
edit to one drawing function re-rendered every scene, and the subagent then re-read the whole pack.

The biggest item is the resumed fix subagent: each resume reloaded its whole earlier context. Rules that now target it:

- SKILL.md stage 7 and `references/pipeline.md`: every fix round goes to a fresh subagent with a short brief and the
  scene ids; a subagent is never resumed across passes.
- At most 2 fix rounds, with an early stop when a round does not lower the no count on its changed scenes; after that
  only the owner can accept open craft items.
- `psci.py budget` before each fix round: from 80% only meaning fixes, at 100% a stop with the open items written to
  `run_notes.md`. `review` refuses to start at 100%. On the recorded wheel-speed numbers it stops at 1.9M of 400K.
- In code: a film-local archetype's cache key hashes only the helper functions it reaches. Of the 37 functions in
  `local_ws_art.py`, 13 reach at most one archetype and 5 reach all six. A fix round's reviewer reads a scoped pack.
- Headless sessions load only their tools: 80K tokens per call down to 8K.

## Acceptance (section 9)

| Point | Result |
|---|---|
| Tests and generators | pass (see the commit) |
| reviewer-check on this machine | ok: native `claude.exe`, model opus, 8,236 tokens, the file came back. With an empty PATH it fails with "the claude CLI is not on PATH" (`tests/test_kit31.py`) |
| Scene-scoped re-review | on a copy of the final pack, s4's end zoom changed: only s4 re-rendered; the scope is s4 and s5 (s5 opens on a transition from s4, so its pixels changed) plus s3 and s6, six scenes carried over. Scoped pack 16 images (about 19.9K image tokens) against 35 (about 26.8K) for a full review. A live scoped review could not run: the account hit its weekly limit, after a full review had used 50,286 tokens without finishing |
| `psci.py budget` on wheel-speed | works on the film itself (no token records, 11 full re-renders) and on a copy with the recorded spend (1.9M, stop) |
| Exaggeration gate | revise-3 copy: `check` fails s6 and s7 (gap drawn 38.5x the real gap); with the declaration and the old drawing `exaggeration_chip` fails (chip off screen 4.12 s of 4.38 s in s6, 2.17 s of 2.42 s in s7); with the chip drawn it passes. The build then fails `text_budget` (three chips in s6 and s7), the conflict revise pass 5 solved by merging the tire tags. The gate also fails the final film's s6, which declares nothing: its qualifier GAP DRAWN LARGER gives way to PATENT EXAMPLE at 1.42 s (film 20.0 s) while the enlarged gap stays drawn (`honesty.qualifier_problems`; every seeded-test run had flagged it) |
| `docs/reviewer_seeded_test.md` | recall 3 of 3 on all four defects (two meaning, two craft); meaning answers stable; craft flip rate 0.055 seeded and 0.073 clean; the one meaning no on the clean film is the real s6 qualifier gap |
| Triage table | below |
| Regression frames | wheel-speed 10 scenes and icefire 13 scenes identical; library-smoke s3 mean 0.24, worst block 22.7 (limits 2 and 30) |
| Merge, tag, push | done after the seeded results; merged proposal files moved with the merge hash |

## Proposal triage

| File | Film | Summary | Decision | Reason |
|---|---|---|---|---|
| reviewer_windows_cmd_newline.md | wheel-speed | cmd.exe cuts the reviewer prompt at the first newline | merged with changes | prompt on stdin and the native exe (`psl/headless.py`), for the reviewer and the cold viewer |
| reviewer_report_session_output.md | wheel-speed | say why a session wrote nothing | merged with changes | exit code and last lines plus a diagnosis; model from env or preset |
| reviewer_variance_gate.md | wheel-speed | 2 of 3 voting, scoped re-review, meaning hard fail, loop cap | merged with changes | votes only where an answer flips; meaning items fail on one run; cap 2 rounds |
| psci_local_archetypes.md | wheel-speed | psci loads film-local archetypes | merged with changes | `archetypes.load_local`; the cache key hashes only the helper functions each archetype reaches |
| label_reveal_whitespace.md | wheel-speed | label_reveal crashes on padded counters | merged | guard for whitespace-only partial text |
| split_ab_labels_and_leaders.md | wheel-speed | split_ab without labels; leaders that cross their text | merged | `labels=None`; `scene.leader_end` |
| worker_kneel_pose.md | icefire | kneeling pose for sprites.worker | merged | `pose="kneel"`, `worker_props(pose=...)` |
| ui_after_occluder.md | icefire | chip planes drawn under the occluder | merged | `depth.ui_last` in `depth.finish` |
| canvas_alpha_blend.md | wheel-speed | alpha draws replace pixels instead of blending | deferred (M, 1 session part) | touches every draw call with alpha; needs a regression sweep over all films |
| cut_flash_low_opacity_hue.md | wheel-speed | a faint cut flash shifts the hue of the whole frame | deferred (M) | needs a palette-aware blend design and a look test |
| occluder_truncation.md | wheel-speed | occluder sizing stalls under 8% | deferred (S code, M regression) | changes every occluder by a pixel row; full regression sweep |
| finish_default_light.md | icefire | default light pool reads as a second sun | deferred (S code, M regression) | changes every archetype without its own light |
| caption_keyword_timing.md | ice-boil | time a caption from its measured keyword | deferred (M) | changes caption timing for every rebuilt film; merge together with the next one |
| caption_keyword_anchor.md | icefire-v2 | same as caption_keyword_timing | deferred (M) | duplicate; one change in `spec.resolve` |
| (no file) unit_mix "1 IN 10" | earlier runs | a ratio read as inches | merged | `lookgates.unit_mix` skips a unit followed by a number |
| (no file) generic cutaway panel | earlier runs | a panel beside the aircraft-specific one | deferred (M) | new library archetype with tests and cameras |
| (no file) split A/B with two live sims | earlier runs | two simulations in one split scene | deferred (L) | new archetype contract for two sims |

Counts: 9 merged (4 with changes), 8 deferred, 0 rejected. The merged proposal files stay where they are until the
branch is merged into main; then each moves to `films/<slug>/proposals/merged/` with the commit hash.

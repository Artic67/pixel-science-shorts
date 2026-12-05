# Changelog

## cold-viewer-v2 (2026-12-05)

The cold viewer was measured against YouTube Studio data for 12 films (`docs/coldviewer_calibration.md`).

- New `scripts/bk_calibrate_cold.py`: blind packets, a locked tune and test split, headless cold-viewer runs in two
  modes, listwise ranking, simple-feature baselines and scores. Channel rows stay outside the repository.
- `references/roles/cold_viewer.md` is now a feed scroller with a hook rubric and a body test (v4), plus pass 4, the
  feed forecast. On the 4 held-out films its stay-rate ranking reached Spearman 0.92; the old role reached -0.57.
- `script-report`: cold-viewer hook verdicts are warnings, body verdicts are advisory notes, and a small frame-0
  subject is a warning, because a frame-0 subject size baseline predicted the stay rate as well as the cold viewer.
- `SKILL.md` gains stage 9 (analytics) and `SHORTS_VIRALITY_RECOMMENDATIONS.md` gains the 2026-12-04 channel readings.

## scenario-v2 (2026-12-04)

The kit now plans a film as a story before it writes a script. New films get `kit_version` 3; older films keep their
rules.

- `facts.json` gains an `angle` block with the topic gate as a check. New `story.json` (structure, package, questions,
  beat sheet) written by a new story editor role, read cold by a new cold viewer role.
- `formats/structures.json`: five structures (inversion, myth_bust, scale_shock, mystery, what_if) with beat jobs,
  windows, picture types and number budgets.
- `script.json` v3: every line carries `beat` and `show`, numbers carry `fact` and `means`, optional `turn` and
  `delivery`. The question-mark rule on line 1 is gone for v3 films.
- `psl.story`: angle, story, script v3 and timing checks; `psci.py story-check` and `psci.py script-report`.
- Gates for v3 films: `payoff_peak`, `composition_run`, `text_budget`, `unit_mix`, `named_labels`.
- Named formats `standard` and `tight`; `psci.py new --format` and `--experiment`; `out/meta.json` for analytics.
- Speech: a line's delivery hint goes to the speech model with that line; `pause_before` adds a gap. Music: optional
  `audio.energy` cues follow the story beats.

Decisions made without the owner (open to change):

1. **Window tolerance.** A planned beat may stick out of its structure window by 5% of runtime; a voiced beat may
   start 10% outside (lines are whole breaths, so voiced timing is coarser than the plan).
2. **Composition key.** Archetype plus params plus named camera setup. Camera moves alone do not make a new
   composition. A single scene longer than 6 s therefore fails `composition_run`, so the art director's scene length
   is now 3 to 6 s (was 3 to 7).
3. **Procedure heuristic.** A line is a procedure step when it starts with a sequence word (then, next, finally) or an
   imperative verb from a fixed list, unless the next word is a verb in -s ("Light slows down" is a noun use).
4. **Headline numbers** are distinct digit strings in spoken text and captions. "6 INCH" and "6" count once.
5. **Payoff peak tolerance.** The payoff subject must reach 95% of the film's brightest and most moving subject
   (strict "the most" would fail on noise between near-equal scenes).
6. **Question counts per format** (3 to 4 standard, 2 to 3 tight) are a hard check in `story-check`.
7. **Cold-viewer results** are hard flags in `script-report` (a predicted wow fact, a title that answers the hook, a
   swipe before half the runtime) and not in `check`, so the writer can run `check` before the cold reads.
8. **Unit families** checked by `unit_mix`: length, mass, temperature, speed. "IN" counts as inches, which can
   misfire on text like "1 IN 10"; reword such a chip.
9. **Music energy** is a gain curve on the bed in the existing mixer (a few lines, no rewrite).
10. **Wow judgment on a partial guess.** The orchestrator decides `wow_predicted`. In the ice-boil trial the guess
    before the wow beat named the boil (which the hook promises) and no temperature, so it was recorded as not
    predicted, with the reason kept in `story_review.json`.
11. **Cold-read rounds.** A swipe after half the runtime is reported and not revised when the round budget is short;
    the ice-boil trial ran one round for that reason.

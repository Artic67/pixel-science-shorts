# Changelog

## kit 3.1 (library 1.1.0): reliable reviewer, bounded fix loops, merged proposals

- Headless sessions (`psl/headless.py`): the prompt goes on stdin, the native `claude.exe` replaces the npm `claude.cmd`
  shim (cmd.exe cut the prompt at its first newline and dropped the flags), JSON output with usage, only the named
  tools (no MCP servers or skills: 80K tokens per call down to 8K). A session that writes nothing is reported with its
  exit code and last output lines, with a diagnosis. Reviewer model: `PSCI_REVIEWER_MODEL` or the preset (`opus`).
- `psci.py reviewer-check`: a tiny headless round trip. A full build runs it (cached 6 h after a success); `deliver`
  refuses with its message when it fails. The cold viewer launcher uses the same exe finder and flags.
- Stable review (`psl/reviewlog.py`): a whole-film meaning audit (`claim_direction`, `caption_picture_agreement`,
  `scale_qualified`) where one no fails; craft items answered per scene; `pack.json` lists a render hash per scene;
  `psci.py review` re-reviews only changed scenes and their neighbours from a scoped pack (`pack.scoped`) and carries
  the other answers over; an answer that flips on unchanged pixels gets a third run on that scene, majority wins.
  `checklist_log.json` version 2 keeps every answer per item and scene; `scores` prints flips per item and the loop status.
- Fix loop: at most 2 fix rounds, early stop when a round does not lower the no count on its changed scenes;
  `deliver --accept-open "item, item" --accepted-by NAME` for open craft items once every meaning item is yes.
- Budgets (`psl/budget.py`): `brief.json` `budget_tokens` and per-stage shares (preset `budget`); headless calls record
  their tokens in `build/usage.json`, `psci.py usage` records a subagent; `psci.py budget` (exit 2 at 80%, 3 at 100%,
  where it writes the open items to `run_notes.md`); `build` prints the budget line; `review` stops at 100%.
- Film-local archetypes: `psci.py` loads `<film>/local_archetypes/` itself (`archetypes.load_local`), and the cache key
  of a local archetype hashes only the helper functions it reaches (`archetypes.local_key`), so editing one topic-art
  function no longer re-renders every scene. Preset keys `review` and `budget` stay out of the cache key.
- Honest exaggeration (`psl/honesty.py`): scene `compare` pairs against the facts' ratio (more than 2 times off needs an
  `exaggeration` declaration, a reversed order always fails) in `check` and `scale_honesty`; new gate
  `exaggeration_chip` (the chip text on screen whenever the exaggerated object is visible).
  Once a scene shows a not-to-scale qualifier, one stays on screen to the scene end (`honesty.qualifier_problems`;
  wheel-speed s6 swapped GAP DRAWN LARGER for PATENT EXAMPLE while the gap stayed drawn).
- Reviewer role: the hold ending's last second and the calm strip behind captions are rules, not defects;
  `pack.json` gains `ending` and `hold_s`.
- US spelling in on-screen text and line text (`checks.spelling_problems`, `checks.UK_US`).
- Merged proposals: `sprites.worker(pose="kneel")` and `worker_props(pose=...)`; `depth.ui_last` (chips after the
  occluder); `dataviz.split_ab(labels=None)`; `scene.leader_end` (a leader never crosses its text); `label_reveal`
  guard for whitespace-only partial text; `unit_mix` reads "1 IN 10" as a ratio.
- `scripts/bk_reviewer_seeded.py`: seeded-defect test of the reviewer (`docs/reviewer_seeded_test.md`).

## sunlight-age phase 6

- Captions run on to the next caption (and the last to the end) when captions show from frame 0; gate caption_gap
  fails an empty band over 0.25 s.
- bk_sun_interior: the walk lens bar sits where the walk never goes, in the upper part of the lens (a match cut
  opening shifted down kept it in frame); the zoom granulation stays at core-scale cell size at every scale.

## kit hardening (after sunlight-age phase 5)

- deliver --manual-review "note" [--reviewer NAME]: a person's review replaces the fresh reviewer pass (gates must
  pass); note, date and reviewer go to run_notes.md, with a one-line warning. Default unchanged.
- G39 over the whole time on screen: safe area on every logged frame, size and contrast at start, middle and end,
  either text polarity; hidden layer text (later layer, or an effect declared with covers=True) is not logged.
- Built-in labels at 32 px or more (docs/label_sweep_before.md, docs/label_sweep_after.md): annotation default size 2,
  bk_tmd_tower label_scale 2 with plaques, camera-aware tag clamp; data_world, harbor_skyline, human_scale and
  microscope_cell labels at scale 2 (harbor "0" merged into the ruler, human_scale ruler numbers thinned to fit).
- tempo_lock is the default (template and build): no automatic voice speed-up; "tempo_lock": false allows it.
- Pre-render caption/scale-bar lint (checks.caption_scale_prerender) in check and build; archetypes may declare
  prerender_mpp; G45 stays for bars known only after rendering.

## sunlight-age phase 5

- G39 covers every text the kit draws: Canvas.text logs its ink box, the scene projects it through the camera into
  `layer_text_log`; screen-fixed effects log with `Scene.log_text`. Scale bar lengths go to `scale_bar_log`.
- New hard gates: G43 opening motion, G44 coherent-motion floor (2 s windows), G45 caption length against the scale bar.
- Scale bar labels: thousands separators, KM / M / CM / MM only (below 1 mm in CM, "0.05 CM"); no micro sign.
- Labels: `"leader": false`. Film audio: `"tempo_lock": true` keeps the voice speed (the build stops when over length).
- bk_sun_interior: scale-2 in-scene text with plates, bold zigzag with a fading trail, hook beats (`hook`), granulation
  zoom (`zoom_look`), full-width range chart with light fronts at c, a stream of light fronts in travel.
- Helpers: bk_g39_old.py (G39 on a finished film, fresh render), bk_look_compare.py, bk_before_after.py.

## refstudy-fixes (reference study phase 4)

- G42 scale gate (hard): drawn size against real size (parts and axes), no objects 20x apart in one shot without a
  zoom or an inset scale bar, scale bars against named objects, undeclared default-size sprites flagged.
- G38 rebuilt on structured motion (coherent regions, still stretches of 5 s at 0.3%), plus a dead-layer check;
  the phase 3 raw measure is warning W5. The line is a house rule, stricter than the references.
- Cut flash on by default only for films made from the new template (`kit_version` 2).
- Match-cut framing warning W6 and an opening-zoom back-off.
- Speed tag at size 2 on a plate (passes G39).
- Dark-key: preset brightness floors from the references (35/43), dusk sky for archetypes with a time of day, grade eased.
- Glow claims corrected: stepped glow is a style option; W3 informational.
- Checklist item 11 (drawn size against the nearest reference object). Independent test on a second film: recall 33%,
  final preferred 3 of 3 (`docs/refstudy_phase4.md`).
- The earlier uncommitted kit work (engine, archetypes, gates, A/B review tooling) is committed on this branch.

## refstudy-upgrade (reference study phase 3)

- Kit options (opt-in, `scripts/psl/refkit.py`, documented in `references/film-spec.md`): caption from frame 0 and
  in-place replacement with one accent colour; stepped-ring glow; pale flash on hard cuts (on by default, `cuts.flash:
  false` turns it off) and a match-cut helper; ambient layers (particles, drift, gauge, idle); push and pull zoom
  macro with a stepping scale bar; tiled-sprite variation helper and rim edges; `dark-key` palette preset.
- Gates G37 to G40 (hard), G41 kept as `scale_measure`, warnings W1 to W4 (`scripts/psl/refgates.py`), with
  synthetic unit tests.
- Reviewer: binary 10-item craft checklist with four audits replaces the 0 to 5 style scores and the 1 to 5
  clarity-on-mute score; the mute viewer test and paired A/B for fix rounds stay. `psci.py scores` reads
  `review/checklist.json`.
- A caption that starts at 0 s is shown settled from the first frame.
- Unchanged on purpose: default palette preset, 270x480 grid, the 4 s visual-event gate.
- Evidence and limits: `docs/refstudy_phase3.md` (one account, no link to views, glow re-measured).

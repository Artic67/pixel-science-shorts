# Changelog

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

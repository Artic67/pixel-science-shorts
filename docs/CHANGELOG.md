# Changelog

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

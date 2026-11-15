# Progress

| Phase | Status | Evidence | Next action |
|---|---|---|---|
| 0 audit, style bible | done | `docs/audit.md`, `references/style_bible.json`, `style_bible.md` (65 lines) | none |
| 1 schema, orchestrator, roles, cache | done | `scripts/psl/spec.py`, `scripts/psci.py`, `references/roles/`, `SKILL.md` (145 lines), cache tests pass | none |
| 2 engine, captions, motion, 3 archetypes | bars NOT met, stopped for decision | 7 new gates, 36 gates total, 35 pass on the review cut (the 36th is its length), 81 tests; look round 6: 4.14, 3.57, 4.00; motion round M2: 3.33, 4.00, 3.17 | user decides (see docs/review_log.md) |
| 3 audio chain, detectors | done | 14 audio tests pass; debug film -14.2 LUFS, detectors green | none |
| 4 gates, reviewer loop | partial | 29 gates run; `psci.py scores` and `deliver` written | exercise the loop with a real reviewer |
| 5 remaining archetypes | done | 8 archetypes, 26 archetype tests pass | reviewer scores (with phase 2) |
| 6 two unattended films, /revise | partial | `psl-films/films/moon-clock` and `raindrops`: facts done (14 each); moon script written, 1 line over length; raindrops script missing | writer, art director, animator, sound, build, review, revise test |
| 7 tests, CI, README, clean clone | partial | 69 tests pass; `ci.yml`, `README.md` | clean-clone check, `examples/` film |

## Open issues

- Look and motion bars not met after the allowed calibrated rounds; reviewer scores move by up to 0.7 between
  rounds on near-identical frames. Open defects are listed in docs/review_log.md.

- Subagents hit the account usage limit twice (5-hour, then weekly, reset Nov 19). Reviewer and writer
  runs depend on it.
- No OpenRouter key in `~/.pixelsci/keys.env`; builds so far use the local Kokoro voice.
- `examples/` is empty until a film passes.

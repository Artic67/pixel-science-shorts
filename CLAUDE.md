# pixel-science-shorts (kit)

This folder is the pixel-science-shorts skill. To make or revise a film, follow `SKILL.md`. To edit the kit, follow
`AGENTS.md`. The three files imported below are part of every session in this folder.

- House style, depth rules and library rules (R1 to R25): @GRAPHICS_QA_RULES.md
- What makes a short work on the feed: @SHORTS_VIRALITY_RECOMMENDATIONS.md
- The shared library, one row per public function, plus the library archetypes: @ASSETS.md

Working rules for every session here:

1. **Library first (R18).** Scenes are built from `scripts/psl` (`style`, `depth`, `sprites`, `dataviz`, `fields`) and
   the library archetypes. Look in ASSETS.md and `docs/ASSET_GALLERY.png` before writing drawing code. New code is
   only for topic assets, and it is built from library primitives.
2. **Film sessions never edit the library.** A fix or a new primitive goes into `films/<slug>/proposals/<name>.md`
   with the patch. A consolidation session merges proposals (see "Consolidation" in SKILL.md).
3. **Gates decide.** `psci.py check` runs script, plan (R21) and numbers (R19) checks. `psci.py build` runs every
   picture and sound gate, including hold_ending (R23) and caption_word_timing (R20).
4. **Prompts stay out of the repository.** Session prompts and briefs from the owner are not copied into the kit and
   are not committed. No keys, tokens, personal paths, renders or audio in git.
5. **No attribution lines** in commits, tags or PR text (no Co-Authored-By trailer, no generated-with line, no
   session link). Check with `git log -1 --format=%B` after each commit.
6. Before a commit: `.venv/Scripts/python.exe -m pytest tests -q`, `python scripts/gen_docs.py` and
   `python scripts/gen_assets.py`.

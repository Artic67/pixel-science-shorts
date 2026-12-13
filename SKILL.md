---
name: pixel-science-shorts
description: Turns one line (a topic or a question) into a finished one-minute vertical pixel-art science short, end to end, with no questions during the run. Research with sources, script, storyboard, code-drawn pixel animation, narration, original music, QC gates and a review pack. Use for "/new <topic>", "/revise <notes>", "make a pixel science short", "one minute science video about ...", "pixel art explainer short", or when a folder holds a film.json made by this kit.
---

# pixel-science-shorts

One line in, one film out: `film.mp4` (1080x1920, 24 fps, 50 to 60 s) with `sources.md`, `description.txt`
and a review pack. The user is the manager. They give the topic, watch the draft, send plain notes.
You do everything in between and you ask nothing during a run.

`KIT` below is the folder this file is in. Films are made in the user's working folder under `films/<slug>/`,
never inside the kit.

## Rules that hold for every run

1. **No questions during a run.** When something is open, choose, and write the choice under
   "Assumptions" in `run_notes.md`.
2. **No number without a source.** `facts.json` comes first. The build refuses numbers that no fact backs.
3. **The film is data.** Agents write JSON (`facts.json`, `script.json`, `film.json`). Rendering code is
   written only when the archetype library lacks what a scene needs (see "Missing archetype").
4. **Gates decide.** A build that fails a gate is not shown as finished. Fix the cause and build again.
5. **The reviewer is independent.** It never sees the script or the facts, and it never reviews work it made.
6. **Small artifacts, narrow reads.** Each stage reads only the files listed for it. Never paste a whole
   film.json into a subagent prompt; give the path.
7. **Images cost context.** Look at review images only where a step says so. Subagents look, you read
   their JSON.
8. **English only.** Prose rules for the script and every doc: no dashes as punctuation, no lists of
   three, no "not X but Y", no filler vocabulary. `psci.py check` enforces them on the script.
9. Helpers you create are named with the `bk_` prefix.

## Setup (once per machine)

```
python KIT/scripts/bootstrap.py          # makes KIT/.venv with numpy and Pillow, checks ffmpeg
python KIT/scripts/keys.py list          # is OPENROUTER_API_KEY set?
```

- Narration uses OpenRouter speech (`google/gemini-3.8-flash-tts`, voice Charon). The key comes from the
  environment or from `~/.pixelsci/keys.env`. The user sets it with `python KIT/scripts/keys.py set
  OPENROUTER_API_KEY`. Never print a key, never write one into a project.
- No key: `python KIT/scripts/psci.py tts-install` installs the free local voice (Kokoro). The build then
  uses it on its own. Say in the final report which voice was used.
- All commands below are `python KIT/scripts/psci.py <command>`; it re-runs itself inside the venv.

## Library first (GRAPHICS_QA_RULES R18 to R25)

Before stage 3, spend at most 20K tokens on the library: read `ASSETS.md` and look at `docs/ASSET_GALLERY.png`, then
list in `run_notes.md` which library archetypes and primitives the film uses and which topic assets it needs.

- **R18.** Scenes use `scripts/psl` (`style`, `depth`, `sprites`, `dataviz`, `fields`) and the library archetypes
  (`bk_space`, `bk_storm`, `bk_split_ab`, `bk_field_ab`, `bk_industry`, `bk_hangar`, `bk_cutaway_panel`). Topic assets are
  built from library primitives. A film session never edits the library: a fix goes into
  `films/<slug>/proposals/<name>.md` with the patch.
- **R19.** Every number on screen is declared in its scene: `"numbers": [{"text": "20X", "fact": "d2"}]`. The value must
  equal the fact or one of its `display` forms. `psci.py numbers <film>` runs the gate (strict when `numbers_gate` is
  true, which `psci.py new` sets); `check` and `build` run it too.
- **R20.** Captions land within -0.15 to +0.25 s of the spoken word (gate `caption_word_timing`, needs
  `scripts/bk_align.py`).
- **R21.** Neighbouring scenes differ on at least two of location, scale, hue and camera move: `psci.py plan-check`.
  Give scenes a `"plan": {"scale": "wide|medium|close|macro", "hue": "..."}` so the check can see them.
- **R22.** Every library archetype carries an ambient motion layer (`depth.ambient`).
- **R23.** A film that ends on an A/B sets `"ending": "hold"` in film.json: the last 1.0 s holds still and
  `hold_ending` replaces `loop_seam`. Never write a film-local waiver.
- **R24.** Foreground occluders come from `depth.occluder` (8 to 12 % of the frame, off the hero, caption and chips).
- **R25.** `deliver` runs the independent reviewer (a headless session) when the review is stale and writes whether it
  ran to `out/delivery_log.md` with the library version. `--manual-review` means a person reviewed the pack.
  `psci.py reviewer-check` proves a headless session can start (PATH, sign-in, credits, a file round trip); a full
  `build` runs it, and `deliver` refuses with its message when it fails.

## /new "<topic or question>" [length] [mood]

Run the stages in order. Each stage ends with its check; a failed check goes back to the stage that owns
the file. Log one line per stage in `run_notes.md` (stage, wall time, subagent tokens when the tool
reports them).

| # | Stage | Who | Reads | Writes | Check |
|---|---|---|---|---|---|
| 0 | Open the film | you | the user's line | `films/<slug>/` | `psci.py new <slug> --topic "..." [--format standard|tight] [--ending loop|hold] [--palette water|windows|sun|storm]` |
| 1 | Research | researcher subagent | `brief.json`, `roles/researcher.md` | `facts.json` with `angle` | `psci.py story-check` (angle part) |
| 1.5 | Angle and package | story editor subagent | `facts.json`, `brief.json`, `formats/structures.json`, `roles/story_editor.md` | `story.json` | `psci.py story-check` |
| 1.6 | Package cold read | cold viewer subagent, fresh | title, frame 0 text, hooks (in its prompt), `roles/cold_viewer.md` | `story_review.json` (package) | ranking in `run_notes.md` |
| 2 | Script | writer subagent | `story.json`, `facts.json`, `roles/writer.md` | `script.json` | `psci.py check` (script parts, after stage 3) |
| 2.5 | Tighten | writer, second pass | `script.json` | `script.json` | 10 to 15% fewer words, claims unchanged |
| 2.6 | Script cold reads | cold viewer subagents, fresh each | lines with captions and `show` (in the prompt) | `story_review.json` (prediction, loop, feed) | wow fact not predicted |
| 2.7 | Retention report | you | nothing | `review/script_report.md` | `psci.py script-report` exits 0 |
| 3 | Storyboard | art director subagent | `script.json`, `facts.json`, `psci.py catalog`, `roles/art_director.md` | `film.json` scenes | `psci.py check` |
| 4 | Motion | animator subagent | `film.json`, `roles/animator.md` | `film.json` camera, motion, annotation timing | `psci.py check`, then `psci.py build --draft` |
| 5 | Sound | sound subagent (or you, it is small) | `film.json`, `roles/sound.md` | `film.json` audio and sfx | `psci.py check` |
| 6 | Build | you | nothing | `build/film.mp4`, `review/` | `psci.py build` exits 0 |
| 7 | Review | headless reviewer, fresh each time (`psci.py review`) | `review/` only, `roles/reviewer.md`, `references/style_bible.md` | `review/checklist.json`, `review/viewer.json` | `psci.py scores` |
| 8 | Deliver | you | `review/qc_report.md` | `out/` | `psci.py deliver` exits 0 |
| 9 | Analytics (kit session) | Oleg, then you | YouTube Studio export after each upload | `video-analytics/` (outside the kit) | `scripts/bk_calibrate_cold.py score` reruns the calibration |

Stage notes:

- **Stage 0.** Pick a short slug. Default mood `wonder`, default format `standard` (50 to 60 s); `--format tight`
  makes a 30 to 40 s film for a length test, `--experiment "<label>"` names the test. The command records them in
  `brief.json` and sets `kit_version` 3; the templates it copies include `story.json`.
  A film may override the word and length windows in `brief.json`:
  `"format_overrides": {"script": {"words": [lo, hi]}, "duration_s": {"min": a, "max": b}}`. Nothing else can be overridden.
- **Stages 1.5 to 2.7 (kit_version 3).** The story is planned before a word of script exists
  (`references/writing.md`). The cold viewer never sees `facts.json` or the story notes: put into
  its prompt only what a viewer would see (the title, a text description of frame 0, the lines with captions and
  `show`, revealed in order); `psci.py cold-read <film>` writes exactly that into `coldread/`, one file per beat for
  the prediction test. Spawn a new one for each pass. A failed pass goes back to the story editor (package) or
  the writer (script) with the evidence; at most 2 rounds. `script-report` lists the hard flags (every story check, a
  predicted wow fact, missing passes); it must exit 0 before stage 3. Pass 4 (feed forecast) reads `pass3_loop.txt`.
  The calibration against channel data (`docs/coldviewer_calibration.md`) set the cold viewer's weight: its hook
  verdicts (title answers the hook, a weak feed forecast) are warnings, its body verdicts (swipe second, drop second)
  are advisory notes. After `build --draft`, run `script-report` again: it warns when the frame-0 subject is small.
- **Subagent prompts** are short: the film folder path, the role file path, the files to read, the file to
  write, and the check command to run before returning. Role files live in `KIT/references/roles/`.
- **Stage 4 draft.** `build --draft` is silent and uses estimated timing. It catches picture gates early
  (luma, subject visibility, load assertions, motion floor) for a fraction of the cost. Hand its failures
  back to the art director or animator with the gate text.
- **Stage 6.** The full build makes the voice, fits the length window, renders changed scenes, mixes
  audio, encodes, runs every gate and writes the review pack. Read only its stdout summary. On a failed
  gate, read that gate's line, fix the owner file, build again. Gate owners are listed in
  `references/qc.md`.
- **Stage 7.** `psci.py review <film>` starts a fresh headless reviewer (prompt on stdin; on Windows the native
  `claude.exe`; the model comes from `PSCI_REVIEWER_MODEL` or the preset). The first review covers every scene. It runs a
  whole-film meaning audit (`claim_direction`, `caption_picture_agreement`, `scale_qualified`) and the 11 craft items,
  answered per scene. One meaning "no" fails the review. Then compare `viewer.json.understood_claim` with
  `facts.json.claim` yourself and set `"claim_match"` in `viewer.json`; then run `psci.py scores`. Send each "no" with its
  evidence to the art director (look) or animator (motion) as a fresh subagent with a short brief and the scene ids;
  never resume the subagent of an earlier pass. After the rebuild, `psci.py review` again: it re-reviews only the scenes
  whose render changed and their neighbours from a scoped pack, carries the other answers over, and settles an answer
  that flipped on unchanged pixels with a third run on that scene. At most 2 fix rounds; a round that does not lower
  the "no" count on the changed scenes ends the loop (`scores` prints the loop status and the flips per item). After
  the loop the film is reported with its open items. It is delivered only when every meaning item is yes and the owner
  accepts the open craft items: `deliver --accept-open "item, item" --accepted-by NAME`. Details:
  `references/roles/reviewer.md`, `references/qc.md` (review section).
- **Budget.** `brief.json` holds `budget_tokens` (500K standard, 400K tight) and a share per stage. Record each Task
  subagent's tokens with `psci.py usage <film> --stage S --tokens N` (`--estimate` when the tool reported none);
  headless calls record themselves. Run `psci.py budget <film>` before every fix round. From 80% of the total, fix only
  meaning items. At 100% stop: `budget` writes the open items to `run_notes.md`, and you report to the owner. `build`
  prints the budget line; `review` refuses to start at 100%.
- **Stage 8.** `deliver` writes `out/film.mp4`, `out/sources.md`, `out/description.txt` and `out/meta.json` (the
  analytics fields). Then give the user
  the paths, the gate count, the style average, the voice engine and your assumptions, in a few lines.
  Only when the user rules out reviewer subagents: `deliver --manual-review "what they checked" --reviewer NAME`
  replaces the fresh reviewer pass (gates must still pass), logs note, date and reviewer in `run_notes.md` and
  prints a warning. Without the flag nothing changes.
- **Stage 9 (kit session).** After each upload Oleg exports the same Studio data (channel stats and retention
  curves) into `video-analytics/` beside the kit. Rerun `bk_calibrate_cold.py packets`, `features`, the predictions for
  the new films and `score` (commands in `docs/coldviewer_calibration.md`), and compare `forecasts.json` with Studio.

## /revise "<plain-language notes>"

1. Read `references/revise.md` (the note-to-edit table). Map each note to the smallest edit in
   `film.json` (or `script.json` when words change). One note, one edit, in the scene it names.
2. `psci.py diff films/<slug>` and show the user that diff as part of your reply.
3. `psci.py build films/<slug>`. The summary names the scenes that were re-rendered. Only scenes whose
   pixels changed are rendered again; the audio is mixed again; every gate runs again; the review pack
   is rebuilt.
4. `psci.py review <film> --new-loop` (an owner-approved revise opens a new fix loop; only changed scenes and
   their neighbours are re-reviewed), then `psci.py deliver`.
5. Report per note: the edit made, the scenes re-rendered, the gate result.

## Missing archetype

Use the library first: `ASSETS.md` and `psci.py catalog` list the archetypes with their subjects, params, cameras, anchors
and simulation values. Only when no archetype and no subject can show the mechanism:

1. Read `references/new-archetype.md` and `KIT/archetypes/__init__.py` (the contract, 30 lines).
   A film session writes the archetype into `films/<slug>/local_archetypes/bk_<name>.py` (topic helpers in
   `films/<slug>/local_*.py`); `psci.py` registers them itself and hashes only the helper code each one uses, so no
   wrapper script is needed. A kit session writes it into the kit:
2. Write `KIT/archetypes/bk_<name>.py` with `NAME`, `DOC`, `PARAMS`, `CAMERAS` (3 or more) and `build(sc)`.
   Meet the detail floor: 3 depth layers or a perspective floor, a light, an ambient particle system,
   8 sprite or tile types, secondary motion, a subject box, load assertions.
3. Add `KIT/tests/test_bk_<name>.py` (copy `tests/test_archetypes.py` as the pattern) and run
   `python -m pytest KIT/tests -q`.
4. Note the new archetype in `run_notes.md`.

## Consolidation (kit sessions only)

Film sessions leave proposals; a consolidation session merges them into the library. The owner's prompt for that
session lives outside the repository and is never copied in or committed.

1. Commit a baseline and tag it; back up the films folder; work on a branch.
2. For each proposal or film-local helper that is generic, move it into `scripts/psl` verbatim, import it from the
   film, and move the film's original file to `films/<slug>/_pre_consolidation/`. Never delete a film file and never
   overwrite a delivered `out/film.mp4`.
3. Regression: `python scripts/regress_frames.py render <film> before` before the change, `... after` after it, then
   `... compare <film> before after` (mean diff at most 2, worst 16x16 block at most 30). Frames go to
   `films/<slug>/out_regress/`.
4. Every new function gets a docstring and a test; run `pytest tests -q`, `scripts/gen_docs.py` and
   `scripts/gen_assets.py`; bump `style.LIB_VERSION`.
5. Merge into `main` and tag only when the tests, the regression frames and a smoke film pass every gate.

## Files of a film

```
films/<slug>/
  brief.json        topic, mood, length (stage 0)
  run_notes.md      assumptions and the stage log
  facts.json        claim, angle and sourced facts (stage 1)
  story.json        structure, package, questions, beat sheet (stage 1.5)
  story_review.json cold-viewer passes (stages 1.6 and 2.6)
  script.json       title, voice lines with beats, captions, picture jobs, number meanings (stage 2)
  film.json         palette grade, scenes, camera, motion, annotations, audio (stages 3 to 5)
  audio/            voice files, stems, mix, reports
  build/            cache, timeline.json, cues.json, gates.json, film.mp4, usage.json
  review/           contact sheets, keyframes, style sheets, crops, reports, scores
  out/              film.mp4, sources.md, description.txt, meta.json (structure, hook type, format, experiment)
```

## Kit options from the reference study

Opt-in film.json fields (caption from frame 0, stepped glow, cut flash and match cut, ambient layers, zoom macro with
a stepping scale bar, tiled-sprite variation, rim edges, the `dark-key` preset) are listed in
`references/film-spec.md` under "Kit options"; their gates (G37 to G42 hard, W1 to W6 warnings, W3 informational) are in
`references/qc.md`. They are style options, not performance claims: the study found no link between any visual
metric and views. The default preset and the 270x480 grid were left unchanged pending A/B tests on our own films.
The checklist ranks two cuts reliably but found only a third of a second film's known defects
(`docs/refstudy_phase4.md`): treat it as one input, not the only judge of a first cut.

## References (load on demand, one at a time)

| File | Read it when |
|---|---|
| `references/pipeline.md` | you need the stage contracts in full, or a stage failed twice |
| `references/film-spec.md` | writing or editing `film.json`, time expressions, annotations |
| `references/archetypes.md` | choosing scenes (same content as `psci.py catalog`, with notes) |
| `references/style_bible.md` | judging look; always given to the reviewer |
| `references/qc.md` | a gate failed: what it measures, who owns the fix, past defects |
| `references/audio.md` | voice engines, music moods, effects, detectors |
| `references/revise.md` | every /revise |
| `references/writing.md` | story structures, the rules behind the story checks, the prose rules |
| `references/new-archetype.md` | only for a missing archetype |
| `references/roles/*.md` | given to the matching subagent, never loaded by you in full |

## Final report to the user (short)

Film path, runtime, gate count, style average per film, voice engine, scenes re-rendered (for a revise),
assumptions made, and anything that needs their hand. No stage-by-stage story.

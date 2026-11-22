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

## /new "<topic or question>" [length] [mood]

Run the stages in order. Each stage ends with its check; a failed check goes back to the stage that owns
the file. Log one line per stage in `run_notes.md` (stage, wall time, subagent tokens when the tool
reports them).

| # | Stage | Who | Reads | Writes | Check |
|---|---|---|---|---|---|
| 0 | Open the film | you | the user's line | `films/<slug>/` | `psci.py new <slug> --topic "..."` |
| 1 | Research | researcher subagent | `brief.json`, `roles/researcher.md` | `facts.json` | `psci.py check` (facts part) |
| 2 | Script | writer subagent | `facts.json`, `roles/writer.md` | `script.json` | `psci.py check` (script part, after stage 3) |
| 3 | Storyboard | art director subagent | `script.json`, `facts.json`, `psci.py catalog`, `roles/art_director.md` | `film.json` scenes | `psci.py check` |
| 4 | Motion | animator subagent | `film.json`, `roles/animator.md` | `film.json` camera, motion, annotation timing | `psci.py check`, then `psci.py build --draft` |
| 5 | Sound | sound subagent (or you, it is small) | `film.json`, `roles/sound.md` | `film.json` audio and sfx | `psci.py check` |
| 6 | Build | you | nothing | `build/film.mp4`, `review/` | `psci.py build` exits 0 |
| 7 | Review | reviewer subagent, fresh each time | `review/` only, `roles/reviewer.md`, `references/style_bible.md` | `review/checklist.json`, `review/viewer.json` | `psci.py scores` |
| 8 | Deliver | you | `review/qc_report.md` | `out/` | `psci.py deliver` exits 0 |

Stage notes:

- **Stage 0.** Pick a short slug. Default mood `wonder`, default length 55 s. Record both in `brief.json`
  (the command does it).
  A film may override the word and length windows in `brief.json`:
  `"format_overrides": {"script": {"words": [lo, hi]}, "duration_s": {"min": a, "max": b}}`. Nothing else can be overridden.
- **Subagent prompts** are short: the film folder path, the role file path, the files to read, the file to
  write, and the check command to run before returning. Role files live in `KIT/references/roles/`.
- **Stage 4 draft.** `build --draft` is silent and uses estimated timing. It catches picture gates early
  (luma, subject visibility, load assertions, motion floor) for a fraction of the cost. Hand its failures
  back to the art director or animator with the gate text.
- **Stage 6.** The full build makes the voice, fits the length window, renders changed scenes, mixes
  audio, encodes, runs every gate and writes the review pack. Read only its stdout summary. On a failed
  gate, read that gate's line, fix the owner file, build again. Gate owners are listed in
  `references/qc.md`.
- **Stage 7.** Spawn a new reviewer for every pack. Give it only the `review/` folder, the role file and
  the style bible. It runs four audits (scale, text, holds, repeats), answers an 11-item craft checklist with yes or
  no and one line of evidence each, lists defects, and reports what it understood on mute. Then compare
  `viewer.json.understood_claim` with `facts.json.claim` yourself and set `"claim_match": true` or `false` in
  `viewer.json` with one line of reason. The film passes when every item is yes or n/a. Send each "no" with its
  evidence to the art director (look) or animator (motion), rebuild, and review again with a paired A/B reviewer
  (`roles/reviewer_ab.md`). At most 3 fix rounds; `psci.py scores` logs each round in `review/checklist_log.json`.
  If items still fail after round 3, deliver nothing, and report them. The 0 to 5 style scores are retired: they
  clustered at 3 to 5 and did not separate a weak cut from a strong one (`docs/refstudy_phase3.md`).
- **Stage 8.** `deliver` writes `out/film.mp4`, `out/sources.md`, `out/description.txt`. Then give the user
  the paths, the gate count, the style average, the voice engine and your assumptions, in a few lines.
  Only when the user rules out reviewer subagents: `deliver --manual-review "what they checked" --reviewer NAME`
  replaces the fresh reviewer pass (gates must still pass), logs note, date and reviewer in `run_notes.md` and
  prints a warning. Without the flag nothing changes.

## /revise "<plain-language notes>"

1. Read `references/revise.md` (the note-to-edit table). Map each note to the smallest edit in
   `film.json` (or `script.json` when words change). One note, one edit, in the scene it names.
2. `psci.py diff films/<slug>` and show the user that diff as part of your reply.
3. `psci.py build films/<slug>`. The summary names the scenes that were re-rendered. Only scenes whose
   pixels changed are rendered again; the audio is mixed again; every gate runs again; the review pack
   is rebuilt.
4. New reviewer on the new pack (stage 7), then `psci.py deliver`.
5. Report per note: the edit made, the scenes re-rendered, the gate result.

## Missing archetype

Use the library first: `psci.py catalog` lists 8 archetypes with their subjects, params, cameras, anchors
and simulation values. Only when no archetype and no subject can show the mechanism:

1. Read `references/new-archetype.md` and `KIT/archetypes/__init__.py` (the contract, 30 lines).
2. Write `KIT/archetypes/bk_<name>.py` with `NAME`, `DOC`, `PARAMS`, `CAMERAS` (3 or more) and `build(sc)`.
   Meet the detail floor: 3 depth layers or a perspective floor, a light, an ambient particle system,
   8 sprite or tile types, secondary motion, a subject box, load assertions.
3. Add `KIT/tests/test_bk_<name>.py` (copy `tests/test_archetypes.py` as the pattern) and run
   `python -m pytest KIT/tests -q`.
4. Note the new archetype in `run_notes.md`.

## Files of a film

```
films/<slug>/
  brief.json        topic, mood, length (stage 0)
  run_notes.md      assumptions and the stage log
  facts.json        claim plus sourced facts (stage 1)
  script.json       title, voice lines with captions, beats, description (stage 2)
  film.json         palette grade, scenes, camera, motion, annotations, audio (stages 3 to 5)
  audio/            voice files, stems, mix, reports
  build/            cache, timeline.json, cues.json, gates.json, film.mp4, usage.json
  review/           contact sheets, keyframes, style sheets, crops, reports, scores
  out/              film.mp4, sources.md, description.txt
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
| `references/writing.md` | script structure and the prose rules |
| `references/new-archetype.md` | only for a missing archetype |
| `references/roles/*.md` | given to the matching subagent, never loaded by you in full |

## Final report to the user (short)

Film path, runtime, gate count, style average per film, voice engine, scenes re-rendered (for a revise),
assumptions made, and anything that needs their hand. No stage-by-stage story.

# Pipeline

```
topic -> facts.json (with angle) -> story.json -> cold read (package) -> script.json -> tighten -> cold reads
      -> script report -> film.json (scenes) -> film.json (motion) -> film.json (sound)
      -> voice -> timeline -> render (cached) -> audio mix -> encode -> gates -> review pack -> review -> deliver
```

## Stage contracts

| Stage | Input | Output | Done when |
|---|---|---|---|
| research | `brief.json` | `facts.json` with `angle` | `story-check` shows angle ok |
| angle and package | `facts.json`, `structures.json` | `story.json` | `story-check` exits 0 |
| package cold read | `coldread/pass1_package.txt` from `cold-read` | `story_review.json` package part | ranking recorded in `run_notes.md` |
| script | `story.json`, `facts.json` | `script.json` | `check` shows script and script v3 ok once scenes exist |
| tighten | `script.json` | `script.json` | 10 to 15% fewer words, claims unchanged |
| script cold reads | `coldread/pass2/*.txt`, `coldread/pass3_loop.txt` | `story_review.json` prediction and loop parts | wow fact not predicted |
| script report | all of the above | `review/script_report.md` | `script-report` exits 0 |
| storyboard | `script.json`, `facts.json`, catalog | `film.json` scenes | `check` passes |
| motion | `film.json`, `script.json` | camera, motion, timing | `build --draft` picture gates pass |
| sound | `film.json` | `audio`, `sfx` | `check` passes |
| build | all of the above | `build/`, `audio/`, `review/` | `build` exits 0 |
| review | `review/` only (or `review/scoped/` for a fix round) | `checklist.json`, `viewer.json`, `checklist_log.json` | `scores` exits 0 |
| deliver | gates and reviews | `out/` | `deliver` exits 0 |

Later stages never rewrite earlier files. A problem goes back to the stage that owns the file, with the
exact gate text.

## What the build does

1. **check**: facts, structure, script. Stops here on any problem, before any cost.
2. **voice**: one file per line into `audio/voice/`. A line is synthesized again only when its words or
   the voice settings change.
3. **timeline**: scene lengths follow the voice. Time expressions become numbers. If the film is over
   60 s the voice is sped up (at most x1.15); under 50 s the gaps between lines open (at most 0.6 s
   each). Outside that reach the build fails and the writer trims or adds. Writes
   `build/timeline.json` and `build/cues.json`.
4. **render**: each scene is rendered at 270x480 to palette indices and cached under a hash of its
   resolved spec, the film seed and grade, the palette and the engine source. Unchanged scenes are read
   from the cache. Scenes render in parallel.
5. **audio**: voice, seeded music, noise effects, ducking, 80 Hz high-pass, limiter, -14 LUFS.
   Detectors run on the stems and the mix.
6. **encode**: transitions and captions are composited over cached frames, upscaled x4 with nearest
   neighbour, H.264 plus AAC.
7. **gates**: every automatic gate in `references/qc.md`.
8. **review pack**: contact sheets, keyframes, style sheets, crops, reports.

`build/usage.json` keeps wall time per step for every build. `build/gates.json` holds the last result.

## Token discipline

- Subagents get paths, not contents. Role files are read by the subagent that plays the role.
- The orchestrator reads command summaries (a few lines each), never frames, caches or logs.
- The catalog is read by the art director; the orchestrator does not need it.
- One reviewer per pack, fresh, with only `review/` in view; a fix round reads only the scoped pack of the changed
  scenes and their neighbours. Headless sessions load only the tools they use (no MCP servers, no skills): the first
  reviewer-check without that used 80K tokens, with it 8K.
- Fix passes go to a fresh subagent with a short brief and the scene ids, never a resumed one: each resume reloads
  the whole earlier context (wheel-speed: 160K to 360K tokens per resumed pass).
- `psci.py budget <film>` before every fix round; record subagent tokens with `psci.py usage`.
- One cold viewer per pass, fresh, text only, under 15K tokens: the prompt carries the text it may see and nothing else.
- A stage that fails twice: read its section here and the gate's row in `qc.md`, then retry once with
  the gate text in the prompt. A third failure is reported to the user with the evidence.

## Unattended run checklist

- `run_notes.md` has an Assumptions section with every choice made without asking.
- Voice engine used is recorded (the build prints it; `build/gates.json` field `engine`).
- Review answers per round are in `review/checklist_log.json`; tokens per stage in `build/usage.json`.
- The final message lists what the user must do by hand, or says there is nothing.

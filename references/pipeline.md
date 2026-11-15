# Pipeline

```
topic -> facts.json -> script.json -> film.json (scenes) -> film.json (motion) -> film.json (sound)
      -> voice -> timeline -> render (cached) -> audio mix -> encode -> gates -> review pack -> review -> deliver
```

## Stage contracts

| Stage | Input | Output | Done when |
|---|---|---|---|
| research | `brief.json` | `facts.json` | `check` shows facts ok |
| script | `facts.json` | `script.json` | `check` shows script ok once scenes exist |
| storyboard | `script.json`, `facts.json`, catalog | `film.json` scenes | `check` passes |
| motion | `film.json`, `script.json` | camera, motion, timing | `build --draft` picture gates pass |
| sound | `film.json` | `audio`, `sfx` | `check` passes |
| build | all of the above | `build/`, `audio/`, `review/` | `build` exits 0 |
| review | `review/` only | `style_scores.json`, `viewer.json` | `scores` exits 0 |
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
- One reviewer per pack, fresh, with only `review/` in view.
- A stage that fails twice: read its section here and the gate's row in `qc.md`, then retry once with
  the gate text in the prompt. A third failure is reported to the user with the evidence.

## Unattended run checklist

- `run_notes.md` has an Assumptions section with every choice made without asking.
- Voice engine used is recorded (the build prints it; `build/gates.json` field `engine`).
- Style scores per round are in `review/style_log.json`.
- The final message lists what the user must do by hand, or says there is nothing.

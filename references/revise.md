# /revise: from a plain note to the smallest edit

The manager writes notes like a viewer. Map each note to one edit, in the scene it is about. Find the
scene by what the note names (sunset: the dusk scene; pendulum: the scene whose subject is the pendulum).
If a note fits two scenes, change both and say so.

## Steps

1. Read `film.json` scene ids, archetypes and params (not the whole file if it is long: `psci.py status`
   then the scenes you need).
2. Apply the edits below.
3. `psci.py diff <film_dir>` and include its output in your reply.
4. `psci.py build <film_dir>`. Its summary line "re-rendered [...]" is the proof of what was touched.
5. Fresh reviewer, `psci.py scores`, `psci.py deliver`.

## Note to edit

| The note says | Edit | Re-renders |
|---|---|---|
| warmer, colder (a scene) | scene `grade.warmth` +0.15 or -0.15 per step | that scene |
| warmer, colder (whole film) | film `grade.warmth` | all scenes |
| brighter, darker (a scene) | scene `grade.brightness` +0.12 or -0.12; or the scene's light param (`lamp`, `glow`, `sun`, `shafts`) | that scene |
| more contrast, washed out | `grade.contrast` +0.1; `grade.saturation` +0.15 | that scene |
| slow the pendulum, the drop, the orbit | `time_scale` x0.6 on that scene (pendulum, drop, clock); `period_s` x1.5 (orbit); `rpm` x0.6 (engine). The physics and its numbers stay; a speed tag appears by itself | that scene |
| faster | the inverse of the row above | that scene |
| caption is too dark | film `caption.band_alpha` 0.30 to 0.18 | none (overlay only) |
| caption hard to read | film `caption.band_alpha` up, never above 0.35 | none |
| caption too long, wrong word highlighted | caption text in `script.json` | none |
| I can't see the X | camera move onto its anchor (`"to": {"anchor": "...", "zoom": 1.6}`), or `"size": 2` on its label, or a `ring` annotation | that scene |
| too busy, too many labels | remove or shorten annotations in that scene | that scene |
| hold longer on X | scene `min_dur` +1.5 | that scene |
| too slow here, boring stretch | add a camera move or a motion key in the gap; or split the scene | that scene |
| change the music, calmer, more energy | `audio.mood` (`calm`, `bright`, `tense`, `night`, `wonder`) or `audio.seed` | none (audio only) |
| music too loud | `audio.music_db` -3 | none |
| the voice says X wrong, reword | line `text` (or `say`) in `script.json`; numbers must still match facts | scenes whose length changes |
| wrong fact | back to the researcher: fix `facts.json`, then the lines that use it | as needed |
| different place, time of day | scene param (`tod`, `setting`) | that scene |
| cut scene X | remove it and move its voice ids to a neighbour, or drop the lines in `script.json` | neighbours whose length changes |
| the hook is weak, I'd swipe | rerun the package test (fresh cold viewer) on the existing candidates plus 3 new ones; swap line 1, its caption and frame 0 | first scene |
| the answer comes too early | move the line that shows the result into the payoff beat; leave only a tease (smoke, a counter starting) in the first 5 s | the scenes whose lines move |
| it gets boring in the middle | add a turn: rewrite one "and then" line as a "but" or a "so", or open a new question in that beat; check curiosity debt in `script-report` | scenes whose length changes |
| the surprise isn't surprising | move the wow fact into the turn beat and cut the line that hints at it earlier; rerun the prediction test | scenes whose lines change |
| too many numbers | cut numbers down to the format's budget, keep the ones with the strongest `means` | scenes whose lines change |
| the end is flat | enlarge the payoff (subject to 35% of the frame or more, the brightest and most moving event), cut lines after it to one of 8 words | payoff scene and after |
| doesn't loop | rewrite the last line from `package.last_lines` so it leads into line 1, or set `"ending": "hold"` | last scene |

## Guardrails

- One step per note. If the manager says "much warmer", take two steps.
- Never fix a look note by touching the facts or the physics params.
- If a note would break a gate (band alpha above 0.35, scene under the luma floor), go as far as the gate
  allows and say so.
- Keep a line per note in `run_notes.md`: note, edit, scenes re-rendered.

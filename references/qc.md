# QC gates

Every gate is a function in `scripts/psl/gates.py`, `scripts/psl/checks.py` or `scripts/psl/audio/detect.py`.
A failing gate makes `psci.py build` exit 1. Numbers for each run are in `review/qc_report.md`.

## Before rendering (`psci.py check`)

| Gate | Fails when | Owner |
|---|---|---|
| facts | a number lacks a unit, type or source; a computed number's arithmetic does not re-run to its value | researcher |
| film.json | unknown archetype, param, camera setup, ease, transition; voice id missing or used twice | art director |
| script | outside the format's word window; no question hook (films below kit_version 3); a line over 16 words; a prose rule broken; a caption without a highlight; a number that no fact displays; a counter without a fact | writer |
| angle (v3) | no `angle` block; `wow_fact` not a fact id; topic gate under 3 of 4, or no A/B and no payoff picture | researcher |
| story (v3) | no `story.json`; package short of 5 hooks of 3 types or 3 last lines; title over 40 characters or without the object in its first 35; beats out of the structure's order or outside its windows (tolerance 5% of runtime); a question closed before it opens, a side question never closed, the main question not closed by the payoff beat; wow beat not at 35 to 65% or without `angle.wow_fact`; payoff beat planned before 60%; question count outside the format | story editor |
| script v3 | a line without `beat` or `show`; lines out of beat order; a number without `fact` and `means` or outside its fact's display; more headline numbers than the format allows (6 standard, 4 tight); two procedure lines in a row in one beat; hook over 12 words or without the object in its first 8 words; more than one line after the payoff, or one over 8 words; a voiced beat without a line | writer |
| story timing (v3) | on the voice timing (estimated in `check`, measured in `build` as `script_beats`): hook starts after 1 s; a beat starts outside its window by more than 10% of runtime; payoff beat outside 60 to 85%; wow beat outside 35 to 65%; fewer turn lines than one per 12 s; one composition over 6 s in a row | writer, story editor, art director |
| spelling | a caption, label, chip or line text uses a UK form (METRE / KILOMETRE / LITRE / COLOUR / GREY / ALUMINIUM / CENTRE / TYRE, plurals too; `checks.UK_US`); the spoken `say` text is left alone | writer, art director |
| exaggeration | a scene's `compare` pair is drawn with a size gap more than 2 times the facts' gap (either way) without an `exaggeration` declaration, or in the reverse order | art director |
| story warnings (v3) | curiosity debt (no open question for more than 8 s, the last 3 s excluded); a `show` that repeats the previous line; a ratio over 50 on a log axis; line 1 or the last line differs from the package | story editor, writer, art director |

## Picture

| Gate | Measures | Limit | Owner |
|---|---|---|---|
| palette | every pixel is one of the 40 palette colours; caption inks only in the caption rows | exact | engine |
| integer_scale | output is the 270x480 frame times an integer; decoded 4x4 blocks are flat | deviation under 4 of 255 | engine |
| static_layers | frames with time frozen are identical; a frame rendered out of order equals the same frame in order | 0 px | archetype code |
| dither_shimmer | share of pixels flipping A-B-A with a still camera | 1.2% | archetype code |
| motion_floor | mean absolute frame difference, captions excluded, in every 1 s window | 0.35 of 255 | animator |
| visual_events | every gap between visual events from timeline data: a cut, a new element appearing (annotation, label, prop or scene element, a rising reveal/show/count motion track) or a caption text change. A camera zoom or pan alone does not count; the gaps over the limit are listed with times | 4.0 s | animator, art director |
| storyboard_pace | longest stretch between the same declared visual events (camera moves not counted) | 4 s | animator |
| pops | a frame unlike both neighbours while they agree | none | archetype code |
| loop_seam | first and last frame: palette overlap and layout correlation | 0.55 | art director |
| luma | mean luma and centre-40% luma per scene, captions on | 70 and 85 of 255 | art director |
| band_alpha | caption band darkness from the render: with caption against without, text excluded | 0.35 | format |
| text_contrast | WCAG contrast of caption ink against the two pixels around each letter | 4.5:1 | format |
| scene_load | every load assertion (object inside its ground and walls); detail floor: 3 depth layers or a perspective floor, a light, a particle system, 8 sprite types, secondary motion; zoom at most 2.5 | all | art director, archetype code |
| subject_visibility | subject box on screen and below the caption 60% of the time, at least 10 px, separable from its surround | all | art director, animator |
| detail_density | keyframe edge share and flat 16 px cells against the style bible | bible floors | art director |
| file | 1080x1920, 24 fps, 50 to 60 s, audio present | exact | build |
| dither_placement | share of isolated dither pixels and of dense 30 px cells against limits taken from the reference measurements; checker pixels must sit between two flat colours | bible limits; orphan 0.25 | engine, archetype code |
| caption_safe | under every caption: edge share and luma spread of the clean picture; subject box out of the caption rows. The camera enforces both | 0.16, 26, none | archetype code, animator |
| label_layout | label boxes against subject parts, other labels, caption zone, frame edge. Labels are placed by the label placer | none | engine |
| label_reveal | every frame of a label's word-by-word reveal shows whole words (no '0.09 C'); labels enter the text log only once fully drawn | none | engine |
| scale_honesty | declared object sizes share one px-per-metre in their plane; every length in a caption or label equals a declared size; a `compare` pair is drawn within 2 times the facts' gap or declared as exaggerated (`psl/honesty.py`) | 5%, 2x | art director |
| exaggeration_chip | a scene that declares `exaggeration` shows its chip text (drawn or in a caption) on every frame of its window after a 0.25 s reveal. Any scene, declared or not, that has shown a not-to-scale qualifier (DRAWN 35X LARGER, NOT TO SCALE) keeps one on screen to its end or the end of its window | whole window; gaps up to 0.25 s | art director |
| scale_measure | every size an archetype measures from its painted pixels (`sc.size(..., drawn=)`) is within 10% (or 1 px) of its labelled size, and main-plane sizes follow the scene ruler | 10% | archetype / art director |
| parallax | every exterior scene (terrain_diorama, human_scale) has 5 or more moving layers at distinct depths and a camera drift of 4 px or more | 5 layers, 4 px | animator (camera) / archetype |
| light_plan | each scene states a key light, a rim or backlight and a practical light | all | archetype code |
| payoff_peak (v3) | the scene with the payoff beat's first line: subject height, mean subject luma and subject motion against every scene | 35% of frame height; at least 95% of the film's brightest and most moving subject | art director, animator |
| composition_run (v3) | consecutive scenes with the same archetype, params and camera setup, final 1 s hold excluded | 6 s | art director |

## Text

| Gate | Measures | Owner |
|---|---|---|
| text_layout | annotation text keeps its top-left while shown (jitter), sits on whole pixels, below the caption rows, at most 2 blocks, no overlap; captions one at a time and up at least 0.7 s | animator |
| tabular_numerals | digits share one advance in both faces; a counter keeps its width | engine |
| caption_coverage | captions cover 85% of narration time; a caption shows no number its line does not say | writer |
| number_sync | every cue, caption and annotation: shown within 0.5 s of spoken (`build/cues.json`); a caption number's shown time is read from the caption track (start, or its reveal if later). Spoken times come from forced alignment when `build/aligned_words.json` (`scripts/bk_align.py`, faster-whisper word timestamps) matches the voice timeline, else from the word-position estimate | animator, writer |
| caption_placeholders | a caption whose text holds a blank (`_`, `____`, `??`, `XX`, `[ ]`) or that is drawn with a hidden-number placeholder (reveal after start; checked on the rendered amber layer too). Also checked before render in `script` | writer, engine |
| text_margin | caption boxes (outline included) keep 24 px each side at 1080 wide and stay inside the frame; annotation label boxes plus outline never touch or cross the frame edge. Captions wrap to two lines on their own when one line would break the margin | engine, animator |
| counter_facts | a counter that names a fact shows that value within 2% | art director |
| script_beats | before kit_version 3: hook starts in the first second and lands by about 3 s, open loops near 10, 25 and 40 s, surprise mid-film. kit_version 3: the story timing row above | writer |
| text_budget (v3) | chips on one frame (annotations and archetype text), the source chip and speed tag excluded | 2 | art director |
| unit_mix (v3) | one kind of quantity (length, mass, temperature, speed) in metric and imperial units on one frame, caption and chips together | none | art director, writer |
| named_labels (v3) | while a line is spoken, every label of the scene whose words or numbers the line says is on screen and inside the frame | none | art director, animator |

## Audio

| Gate | Measures | Owner |
|---|---|---|
| audio_loudness | -14 LUFS within 1 LU, true peak at most -1 dB, 80 Hz high-pass | build |
| audio_beep | a pure tone 300 Hz to 8 kHz, 20 dB over its third-octave, level flat within 1.5 dB for 0.5 s | sound, engine |
| audio_voice_doubling | autocorrelation peak of the voice stem at lags 5 to 300 ms | build |
| audio_hum | a line at 50, 55 or 60 Hz, 12 dB over its neighbours, 60% of the time | build |
| audio_voice_schedule | each voice file in the mix plan exactly once, none overlapping, none missing | build |

## Review (checked by `psci.py scores` and `psci.py deliver`)

`psci.py deliver` refuses unless every gate passes and the merged review is green. `psci.py deliver --best-effort` writes the same files anyway, adds `out/DEFECTS.md`, prints BEST-EFFORT and exits 0. `deliver --accept-open "item, item" --accepted-by NAME` delivers after the fix loop when every meaning item is yes and the viewer passes; the owner accepts every open craft item by name (logged in `run_notes.md` and `out/delivery_log.md`).

| Check | Passes when | Owner of a fail |
|---|---|---|
| reviewer-check | `psci.py reviewer-check` (run by a full `build`, cached 6 h after a success): claude found (native exe before the npm shim), signed in, credits for the model, a file written by the session comes back | the owner (sign in, or set `PSCI_REVIEWER_MODEL`) |
| meaning audit | `claim_direction` / `caption_picture_agreement` / `scale_qualified` are yes in the latest review of the current pack; one no fails | art director, animator, writer |
| craft checklist | every craft item is yes or n/a on every scene at its current render hash (carried over or re-reviewed; a flip vote settles a flip); no scene pending | art director (look), animator (motion) |
| fix loop | at most 2 fix rounds after the first review; a round that does not lower the no count on the changed scenes ends the loop | orchestrator |
| independent viewer | verdict pass for the current pack, and the orchestrator set `claim_match` true | orchestrator |
| annotation crops | `review/crops/` holds a 100% crop of every annotation for the reviewer | kit |

A review file quotes the pack id; `pack.json` also lists a render hash per scene. `review/checklist_log.json`
(version 2) keeps every answer per item and per scene with its pack and round, and its kind (full / scoped / vote); `scores`
prints the flips per item. A headless session that writes nothing is reported with its exit code, its last output
lines and a diagnosis (auth / credits / timeout / malformed / crash / permissions).

## Past defects and the gate that catches each

| Defect seen in earlier films | Caught by |
|---|---|
| Overlay darkness hid the scene | `band_alpha` (render difference, ceiling 0.35), `luma`, `text_contrast` |
| Objects below ground or outside walls | `scene_load` load assertions (`sc.inside(...)` in every archetype) |
| Stiff humans | rigged figure with idle and walk cycles in `props.human`; `motion_floor`; reviewer defect list |
| Spoken number differs from displayed number | `script` (numbers need facts), `caption_coverage`, `counter_facts`, `number_sync` |
| Invisible small object | `subject_visibility` (size, contrast, time on screen); tiny figures get a marker |
| Mixed art models | `palette`, `integer_scale`, zoom ceiling in `scene_load`, one shared sprite toolkit |
| AI look | everything drawn by code on a pixel grid with exact palette colours; reviewer `dither` and defect list |
| Dither crawl | `dither_shimmer`, `static_layers` (dither is fixed to the screen) |
| Dither stipple over the whole frame | `dither_placement` |
| Caption on a subject, cloud or busy wall | `caption_safe`, camera calm-zone rule |
| Label on a building or on the subject | `label_layout`, label placer |
| "1 METER" caption over a hall-height pendulum | `scale_honesty` |
| Flat scene without a convincing light | `light_plan`, baked light pools in `psl/craft.py` |
| Text jitter | `text_layout`, `tabular_numerals` |
| Doubled voice, beeps, hum | the four audio detectors |

## Reference-study gates (phase 3, `scripts/psl/refgates.py`)

Hard gates fail the build; warnings (W) are written to `build/gates.json` with `"flag": true` and never fail it.
Thresholds and their evidence are in `docs/refstudy_phase3.md`; those marked proposal there have none behind the exact number.

| Gate | Measures | Limit | Owner |
|---|---|---|---|
| G37 caption_start | caption ink in the caption rows of frame 0 (`caption.from_zero`) | 12 px | writer, format |
| G38 aliveness | structured motion: share of the frame (4x4 cells, blurred) in changed regions of 2x2 cells or more that keep changing over the next 0.25 s; fails a stretch of 5 s or more where every 1 s window is under 0.3%. Rain streaks, noise and flicker do not count (heavy rain of 120+ streaks per frame does). Also 2 declared continuous layers per shot, and every declared kit layer must move when drawn alone (`layer_motion` in the scene meta). One declared freeze of 0.5 s or less is exempt | 0.3%, 5 s (house rule: stricter than the references) | animator, archetype code |
| G39 label_legibility | glyph height of every text the kit draws (annotations, archetype layer text via Canvas.text, screen-fixed scale bar labels via Scene.log_text) and its contrast against a ring 2 to 4 px around it, measured at the start, middle and end of its time on screen (light or dark text, the better polarity); its box stays inside the safe area (2 px from the edges, below the caption rows) on every logged frame; text a later layer or a covering effect hides is not logged | 32 px at 1080x1920, 4.5:1 | animator, art director, archetype code |
| caption_gap | a film that shows captions from frame 0 never leaves its caption band empty for more than 0.25 s (start and end included); captions run on to the next one by default (caption.fill_gaps) | 0.25 s | writer, animator |
| G43 opening_motion | a coherent event (cells changing over 0.08 luma in 0.1 s, in regions of 2x2 cells or more, 0.3% of the picture below the captions) by 0.5 s and in every 1.5 s window of the first 3 s; calibrated on the reference first-event times (median 2.25 s, IQR 0.1 to 4.52 s) | 0.5 s, 1.5 s windows | animator |
| G44 coherent_floor | no 2 s window anywhere whose mean coherent-motion share sits under one 2x2-cell region (cut frames left out) | 0.0006 | animator, archetype code |
| G45 caption_scale | a caption naming a length (KM, M, CM, MM) may not be on screen while a scale bar more than 10x larger or smaller is (bars logged per frame by the archetype) | 10x | writer, animator |
| G40 tiled_sprites | declared sprite groups (`refkit.tile_group`): 6+ copies need 3 variants or palette shifts, jitter and phase offsets; undeclared exact repeats are listed as evidence | rule | archetype code |
| G41 scale consistency | the existing `scale_measure` gate | 10% | art director |
| G42 scale | (a) drawn size of every declared object (parts such as a head, axes such as a width) within 10% of real size x scene px per metre, symbols outside an inset fail; (b) no two objects 20x apart in real size share a shot without a zoom macro or an inset with its own scale bar (archetype callouts count); (c) a scale bar spans its named object in proportion; (d) sprites from the default size table without a size record are flagged | 10%, 20x | art director, archetype code |
| W1 grid_fidelity | output pixels equal to the 4x4 block upsample; scenes with `grid_px` at their grid | 0.98 | engine |
| W2 cut_flash | flash on hard cuts (`cuts.flash`) | 60% | engine |
| W3 glow_style (informational) | ring-step detector: smooth falloff or more than 6 steps around bright points; a style option, not a finding (reference halos read smooth after compression) | info | none |
| W4 caption_cadence | caption changes per 10 s | 2.0 to 3.5 | writer |
| W5 pixel_change | the phase 3 raw changed-pixel windows (rain can satisfy it) | 0.2% | animator |
| W6 match_framing | subject height share on both sides of a match cut; the helper backs the opening zoom off when the incoming subject is too large | 5 to 60% | animator |

The 4 s information-event gate (`visual_events`) is unchanged. Gates for a cut whose film.json is gone:
`scripts/refstudy/gates_on_cuts.py --file NAME=cut.mp4`.

Default real sizes for G42 (`scripts/psl/scalegate.py`): person 1.7 m (head 0.23 m), house width 8 m, tree 10 m,
elephant shoulder 3.0 m (African bush elephant: cows about 2.5 to 2.7 m, bulls about 3.0 to 3.4 m; Britannica and
Wikipedia species pages), marble 16 mm, raindrop 2 mm, cloud droplet 20 um, car 4.5 m, door 2 m.
Brightness floors: a `dark-key` film uses 35/43 (the 10th percentile of the references in this gate's metric); the
default floors 70/85 would fail 78% of the references.

Look gates skip declared transition frames (the cut flash frames, and up to 3 frames into other transitions): luma,
caption_safe and G39 never judge a shot on a frame that belongs to the cut. The static-layer probe renders no longer
overwrite the label log (it held mid-scene labels on frames 0, 1 and 7, so G39 measured labels that were not drawn).

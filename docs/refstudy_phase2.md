# Reference study phase 2: blind vision review (aggregate)

Aggregate numbers and generic technique cards only. No frames, titles, creator data or scene descriptions.
Reference set: 14 vertical pixel-art science shorts from one source (TikTok); our target is YouTube Shorts. Controls: 2 of our finished films, reviewed blind among them.
Scripts: `scripts/refstudy/vision_pack.py`, `vision_compose.py`, `review_schema.json`, `vision_validate.py`, `vision_split.py`, `vision_analyse.py`, `vision_synonyms.json`.

## Protocol
- 16 videos under random ids. Each pack holds a contact sheet, 3 native frames, 2 crops at 1:1, 3 motion strips (1/6 s step) and a loop strip, sent as 5 composites.
- Fixed rubric of 8 items scored 1 to 5 or n/a, plus fixed observation fields and steal, avoid and cheap lists, validated against a JSON schema.
- Sonnet reviewers. To stay under the token cap, v04 to v16 were reviewed 2 (once 3) per agent, so scores may anchor on each other. 3 videos were reviewed again by fresh agents to measure noise.
- Confound check: phase 1's animation-fps signal (rho 0.39 with views/day) equals the export frame rate in 54 of 54 files, and the frame rate maps 1:1 onto delivery resolution. It is explained by export or delivery settings, not craft.

## Results
- **Score compression:** every numeric score was 3, 4 or 5 (66% were 4). No reviewer used 1 or 2.
- **Noise** (mean absolute difference, 3 pairs; these are lower bounds): depth 0.00, light 0.33, palette 0.00, pixel_craft 0.00, animation 0.67, camera 0.33, typography 0.00, clarity_on_mute 1.00 (unreliable, above 0.8).
- **Discrimination (references minus ours):** depth 0.00, light -0.54, palette -0.36, pixel_craft -0.62, animation +0.07, camera +0.46, typography -0.07, clarity +0.04. Only camera shows ours as lower. On depth, light, palette, pixel craft and animation the rubric does not rate our films below the references. 10 of 14 reference packs were low resolution, which depresses light and pixel_craft. Against the 4 full-resolution references, all gaps are 0.75 points or less. **The rubric is not sensitive enough without anchors.**
- **Top 4 vs bottom 3 by views/day:** anecdotal (n = 4 and 3); top scored higher on depth (+0.58) and camera (+0.5).

### Observation tallies (references, n = 14)
| field | counts |
|---|---|
| continuous motion | particles 13, parallax or camera drift 12, counter or gauge 12, idle sprite motion 11, ambient loop 10, rotation 8, flicker 7, slow zoom 6 |
| at cuts | hard cut 13, match cut 13, flash 10, wipe 7, hit frame 4, scale pulse 2, shake 0 |
| zoom | continuous push-in 13, pull-out 13, punch-in 6, pulse 1 |
| text | accent word 14, replaced in place 14, label on object 12, number highlight 11; entry fade 10, hard cut 8, typewriter 2 |
| glow (reviewers; superseded, see correction) | stepped rings 6, smooth additive 5 (4 on low-res sources), solid disc 2, none 1; radius median 42 px native (10 to 150) |
| steal (merged) | loop bookend 11, accent word in fixed caption 10, counter or gauge 9, scale reference 7, continuous scale zoom 7, constructed halo 4, warm-on-cool accent 4, A/B split 4, cutaway or magnifier 3, ambient layers 3, depth layering 3, flash hit frame 3 |
| avoid (merged) | small or unbanded text 12, mixed or off-grid pixels 8, static holds 3, flat filler textures 2, too many scene changes 2 |

Our 2 films: stepped or dithered halos of 110 to 120 px, no flash at cuts, no continuous push-in (punch-ins only).

## Answers (generic)
Correction (phase 4): the ring-step detector (phase 3) finds the reference halos mostly smooth after platform compression, median radius 79 px at 1080 wide against 128 to 140 px in our films. The phase 2 reviewer tally (stepped in 6 of 14) disagrees with the corrected metric. Stepped glow and "smooth glow looks cheap" are style options, not findings.

1. **Low key and glow.** Near-black navy or indigo base with tinted shadows, never black. The lights are kept to one focal emitter and a horizon band, and one accent hue is shared by the light and the caption. Reviewers described glow as 2 to 5 flat rings with hard steps; the corrected detector reads most reference halos as smooth after compression (see correction above).
2. **Long takes.** At least 2 continuous layers at once (particles, drift, idle motion, loops), plus a live counter or gauge that moves and carries information. Proposed rule: keep the 4 s information-event gap (caption change, new element, labelled counter milestone; camera moves excluded). Add an aliveness check: at least 2 continuous layers per shot and no 1 s window below 0.2% changed pixels per 0.1 s.
3. **Text without voice.** A fixed top slot with one accent word or number, replaced in place on the visual beat, about 2.6 changes per 10 s, present from 0 s. Labels on objects carry the diagram.
4. **Grid.** The "chunkier grid" finding from phase 1 is not confirmed. Reviewer pixel estimates vary by up to 2x, and the phase 1 estimator may track tile periodicity. Backgrounds are richer and dithered, sprites flatter (3 to 8 colours), with rim or light edges rather than black outlines. Mixed grids are common, and reviewers call them cheap.
5. **At cuts.** A match on the hero or the scale axis, often a pale flash of 1 to 3 frames; wipes (dither dissolve, line, circular mask) in half. No shake.
6. **Zoom.** Mainly continuous push-ins and pull-out reveals across scale levels; punch-ins mainly as magnifier insets; pulses rare.
7. **Cheap.** Tiny or low-contrast labels over busy art, off-grid rendering (quantised 3D, smooth inserts, halftone, translucent overlays), large flat surfaces, static diagram holds, tiled identical sprites.

## Top 10 technique cards
| # | technique | parameters seen | observable test | derivative risk |
|---|---|---|---|---|
| 1 | Fixed caption slot, one accent word | top 10 to 15%, 1 to 3 lines, replaced in place, 2.3 to 2.9 changes per 10 s | text_pos_top ≥ 0.85; first text ≤ 0.25 s | medium: use own font and hue |
| 2 | Loop bookend | last shot repeats the first composition | loop_ssim ≥ 0.71 | low |
| 3 | Live counter or gauge | steps every 0.17 to 0.5 s; glint when the target lands | a numeric OCR token changes every ≤ 1 s in shots > 4 s | low to medium |
| 4 | Continuous push or pull across scale levels | 2 to 8 s per move | zoom_share ≥ 0.11; ≥ 1 zoom of 1.5 s or more crossing a scale label | low |
| 5 | Scale reference device | a known object beside the subject, or a labelled ladder | declared in the storyboard; reads on mute | low |
| 6 | Flash at the key cut | 1 to 3 pale frames, onset-synced | luminance spike ≥ 0.25 at ≥ 1 cut; ≥ 60% of cuts within 80 ms of an onset | low |
| 7 | Stepped-ring glow (style option, not a finding) | 2 to 5 flat rings, hard steps, radius in logical px | ring-step detector (informational W3) | low |
| 8 | Layered ambient motion | ≥ 2 layers per shot | hold share ≤ 0.04; every 1 s window ≥ 0.2% change | low |
| 9 | Low key with tinted shadows and one accent | mid luminance about 0.28, shadow p2 about 0.02 | lum_mid ≤ 0.34; shadow chroma ≥ 5 | high if copied whole: keep our own hues |
| 10 | A/B split or cutaway with magnifier inset | inset 25 to 30% of width, labels ≥ 12 px | declared device; OCR label height ≥ 12 px at 540 | low |

## Candidate gates and anchors (proposal, to be tested in phase 3)
Gates: caption_at_start ≤ 0.25 s; caption_slot ≥ 0.85 top share; caption_cadence 2.3 to 3.0 per 10 s; label_size ≥ 12 px at 540 wide; aliveness (hold share ≤ 0.04, per-shot windows ≥ 0.2%); zoom_presence (share ≥ 0.11, ≥ 1 continuous zoom); cut_accent (≥ 1 flash cut, ≥ 60% onset-synced cuts); loop_ssim ≥ 0.71; optional low_key preset (lum_mid ≤ 0.34, shadow p2 ≤ 0.038); glow_construction once the detector exists.
Anchors: replace the 1 to 5 adjectives with observable descriptors per item (for example, camera 4 = at least 1 continuous push or pull of 1.5 s or more crossing a level plus motivated transitions; typography 3 = any label under 12 px). Score pixel craft only on full-resolution material. Replace clarity_on_mute with a binary captions-masked test.

## Limitations
One source creator, a non-random pick of 14, stills only, 10 of 14 low resolution, paired reviews, noise from 3 pairs, compressed scores, controls distinguishable by resolution and frame rate.
Subagent tokens: 706k (cap 1.0M).

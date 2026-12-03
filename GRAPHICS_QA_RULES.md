# GRAPHICS_QA_RULES (v3): read in every film session

Written 2026-12-01 after reviewing the friction film and the rope-cut film frame by frame. Version 2 (2026-12-03) adds the depth rules R10 to R17 in section 5, because every shipped film looks flat. Version 3 (2026-12-03, evening) adds the house style in section 0 and the library and pipeline rules R18 to R25 in section 6, after the owner approved the look of the game-water, sun-bombs, airplane-windows and acid-rain films. These rules apply to every scene, every archetype and every film. They sit above the beat sheet: a scene that breaks them is rebuilt, not shipped.

## 0. House style (approved look, from the four films)

The owner approved the look of the game-water, sun-bombs, airplane-windows and acid-rain films. New films match it. The exact values (scale factor, hex codes, font, sizes) live in the kit library as tokens; read them from there, never re-pick them.

- Pixel art: scenes are drawn at a low logical resolution and upscaled with nearest neighbor. Gradients use ordered dither, never smooth ramps. Outlines are at most 1 logical px, darker on near planes and lighter on far ones.
- Palette: one desaturated base family per film (slate and grey-blue for water and windows, navy and violet for the Sun, storm grey and pine green for acid rain). One warm accent (amber to orange) is reserved for the hero, the caption keyword and key numbers. Nothing else in the frame uses the accent at full saturation.
- Caption band: top of frame, at most two lines, all caps pixel font, white text with exactly one keyword in the accent color. The band tint follows the scene (light grey in daylight, navy in space).
- Chips: dark fill, 1 px accent border, short text. Value chips sit beside the object they label, with a leader line when they are not touching it.
- Qualifier chips: any number from a model, an assumption or a log axis carries one ("ILLUSTRATIVE MODEL", "ASSUMES ...", "IDEAL ROCKET", "2:1 BIAXIAL (MODEL)", "LOG SCALE"). This is part of the style, not an afterthought.
- Source chip: "SRC: NAME" in the bottom safe zone, every scene that shows a sourced fact.
- Scale figure: the human sprite in an orange suit stands beside large objects (bomb, water tank).
- Light: a warm key with a soft dithered bloom (sun disc, lamp, explosion) against a cool ambient.
- Depth kit: dark rock, branch, pipe or hull edge as the foreground occluder in a lower corner; cloud bands at two depths; distant silhouettes in haze.
- Split-screen A/B: a thin light divider, mirrored layouts, labels at the top of each half, one shared scale or axis below.
- Data scenes: extruded bars, labeled log axes, legend bars with ticks (for example 1X, 3X, 6X+), counters in chips. Data scenes still have a textured backdrop and a foreground edge.

## 1. Defect log from the two shipped films

| # | Film, scene | What is wrong | Likely root cause | Rule that prevents it |
|---|---|---|---|---|
| 1 | Friction, scene 1 | The house is a flat pale slab with a dotted halftone fill and a roof triangle wider than the wall. No door, no window frames, no side wall. It reads as a cage. | Window and wall are one dithered fill; roof is not tied to wall width; no depth cue. | R3 (buildings) |
| 2 | Friction, scene 3 | The person has thin stick legs and a tiny torso next to a huge red board. Background is a grid of horizontal bars that also reads as a cage. | Limbs drawn as 1 to 2 px lines, not as a sprite with volume; facade is bars with no window or door structure. | R2 (figures), R3 |
| 3 | Friction, hill scene | Houses are drawn over the road layer, yet the car is drawn on top of a house facade. The road line runs behind the houses. | Layers composed by a fixed list, not by ground contact. The car has no lane to stay in. | R1 (depth order) |
| 4 | Friction, steepest-street scene | Same overlap. The "35% GRADE" label and the grade line cut across a house. | Same cause, plus an overlay placed without a collision check. | R1, R6 |
| 5 | Friction, knots scene | The knot looks like a pretzel: a loose orange loop with arbitrary crossings. | The path was drawn by hand as curves, so over and under crossings are inconsistent. | R4 (knots) |
| 6 | Rope, capstan cutaway | The knot or wrap is a circle with a string leaving it. | Same as 5; a wrap around a bar needs a front pass and a back pass. | R4 |
| 7 | Rope, scenes 2 and 5 to 6 | Climbers are 10 to 20 px specks on a large face; the shadows are diamond patches that read as random tiles. | Hero actor not scaled to the frame; shadow pattern not tied to a light direction. | R5 (scale), R7 (light) |

Items 1 to 6 are yours; item 7 is mine from the frames. I could only see rendered frames, not the kit code, so the root causes are inferences. The agent audits the drawing code first (section 3, step 1) and replaces my guesses with facts.

## 2. Rules

R1. Depth order by ground contact.
- Every drawn object has a `ground_y` (the screen y of its base). Compose objects back to front by ground_y, within one layer group (background, midground, foreground).
- Houses beside a road are farther from the camera than the road: ground_y of a house base is above the road's y at that x. Draw house, then road, then vehicle.
- Every vehicle and person sits inside a named surface (lane, floor, snow slope). Add an assertion: the base point of the actor lies inside that surface polygon in every frame. A frame that fails is a build error.
- On slopes, base lines follow the slope polyline: houses step down the slope, the vehicle rotates to the slope angle, and wheels touch the road line.

R2. Human figures are sprites, never line limbs.
- Hand-author a figure sprite on a grid (for example 24 x 48 cells, scaled by an integer). Proportions in head units: total height 6.5 to 7.5 heads, legs at least 45% of total height, torso width about 2 head widths, upper arm and forearm of equal length, limb thickness at least half a head width.
- Walking or pushing uses 4 hand-authored key poses, not rotated lines.
- Hero figure minimum height: 150 px on the 1080 x 1920 frame. Background figures at least 60 px.
- Faces: none for real people; for generic figures use a visor or a plain dark profile, not a 2-pixel dot face.

R3. Buildings and scenery have structure.
- A house has: a wall with a visible side wall for depth, a roof whose overhang is 2 to 6 px beyond the wall, a door with a step, windows with a 2 px frame and a sill, and a base line. Windows are flat colored rectangles. Halftone dither is for sky and soil only, never for windows or walls.
- Repeat at most 3 window patterns per block; vary heights and roof types so a street does not look cloned.
- Floors and walls inside rooms: do not use a grid of bars. If you need a facade, draw windows and a door.

R4. Knots and ropes are built from a 3D curve, not drawn by hand.
- Build the knot as a 3D parametric curve, project it, sample it into a polyline and draw segments sorted by depth (z). Over and under then come out right at every crossing.
- Overhand knot (trefoil): x = sin t + 2 sin 2t, y = cos t - 2 cos 2t, z = -sin 3t, t from 0 to 2 pi. It has 3 crossings.
- Figure-eight knot: x = (2 + cos 2t) cos 3t, y = (2 + cos 2t) sin 3t, z = sin 4t, t from 0 to 2 pi. It has 4 crossings.
- Leave the two tails of a working knot as straight rope lines entering and leaving the tangle. A closed loop with a string attached is a failed render.
- A rope wrapped around a bar or plate: draw the back pass first, then the bar, then the front pass. Rope thickness at least 6 px at hero scale, with a darker 1 px edge on the underpass at each crossing.
- After rendering, count crossings on the test render and assert them (3 or 4). View the knot at 4x before using it.

R5. Scale and composition.
- The hero object or figure takes at least 25% of the frame height. If the physics needs a tiny actor (a face of 3,000 ft), show it as a small inset next to a large close-up, not as a speck in a wide shot.
- Text labels never overlap the hero object or other labels. Add a bounding-box overlap test between labels and hero objects; move the label if it fails.

R6. Overlays stay clear.
- Labels live in safe zones: top 22% for the caption, bottom 12% for the source chip, and the left or right margin for value chips. Chips use a solid box, not text over detail.

R7. One light direction.
- Pick the light direction per scene (for example upper left). Shadows, highlights and crater or roof edges all follow it. Shadow shapes come from the objects that cast them, not from a repeating tile.

R8. If a drawing routine fails twice, simplify.
- Replace with a flat silhouette in 3 tones plus one highlight, or remove the object from the scene. Draw fewer objects at better quality. Do not keep patching a broken one.

R9. Spec before pixels.
- For every new hero asset, write 5 lines first: silhouette, key proportions, 3 main colors, 2 recognizable landmarks, light direction. Render it alone on a neutral background at 4x and compare it with those lines before it goes into a scene.

## 3. Procedure for the agent

1. Library check (Phase 0, at most 20K tokens). Read the library index and asset gallery in the kit (see R18). List which library archetypes and primitives this film uses and which topic assets you must build. Do not rebuild depth, style or figure helpers. If a library function is broken, work around it in the film folder and write the fix as a proposal (R18).
2. Asset sheet. Render every hero asset of this film once on a neutral background at 4x, side by side in one image, and view that one image. Fix each asset against its R9 spec before building scenes.
3. Hero frames. After Phase 2 and again after Phase 3, extract one frame at about 60% of each scene's duration, 540 px wide, and view them in pairs (two frames side by side per image). Write a one-line verdict per frame against the checklist in section 4. The 270 px contact sheet remains for pacing only; it is too small to judge proportions or knots.
4. Fix budget. At most two fix passes per defect. After two, apply R8.
5. Report. Include the checklist table with pass or fail per scene.

## 4. Per-frame checklist

- Depth: does anything overlap in the wrong order? Does every actor stand on its surface?
- Figures: legs at least 45% of height, limbs with volume?
- Buildings: door, windows with frames, side wall, roof proportion?
- Ropes and knots: crossing count correct, tails present?
- Scale: hero at least 25% of frame height?
- Overlays: any label on top of the hero or another label?
- Light: do shadows agree with one direction?
- Readability without sound: can the idea be read from the frame and its caption?
- Depth (section 5): at least 5 planes, a foreground occluder, haze on far planes, contact shadows, a camera move with parallax?
- Style (section 0): one accent color, caption band, chips, qualifier chips on model numbers, source chip?
- Numbers (R19): does every shown number match facts.json?

## 5. Depth rules (R10 to R17)

Why: in every frame of both films I reviewed, the subject sits on one flat plane in front of one flat backdrop. There is no foreground, no haze, no contact shadow and no camera parallax, so a scene reads as a sticker on a wall. Items 1 to 3 of the audit below are the cause and the fix.

R10. Plane budget.
- Every scene has at least 5 named planes with a depth value z from 0 (far) to 1 (near): backdrop, far, mid, subject, foreground occluder. Data scenes follow the same rule with a textured backdrop, a shadowed chart panel and a foreground edge element.
- The subject plane carries the hero. Nothing but the hero is both large and sharp on the same plane.

R11. Camera moves are 2.5D parallax, in every scene.
- Every scene has a slow camera move (dolly, truck or push-in) of at least 8% of the frame width or a 6% scale change over the scene. A static shot is allowed only for the last 1.5 s of the film.
- Each plane shifts by camera_move x k(z). Use k = 0.1 for the backdrop, 0.3 for far, 0.6 for mid, 1.0 for the subject and 1.6 or more for the foreground. Foreground moves fastest, backdrop slowest.
- Test: for each scene, log the per-plane shift between the first and last frame and assert that at least 4 distinct values appear in increasing order of z.

R12. Atmospheric perspective.
- Each plane blends toward the scene's haze color in proportion to distance: far planes lose saturation (at most 60% of the subject plane's saturation), lose contrast, lose outline and detail. Near planes keep darker outlines and more texture.
- Test: report mean saturation and luminance spread per plane and assert the monotonic order from backdrop to subject.

R13. Foreground framing.
- Each scene has a foreground element along one or two edges (a rock, a plant, a rail, a blurred silhouette) covering 6 to 15% of the frame, darker than the subject and soft: a 2 to 3 px box blur or a coarse dither fade. It never covers the hero, the caption or a chip.

R14. Perspective and scale ramp.
- Ground scenes have a horizon between 38% and 45% of the frame height. Identical objects shrink with distance in proportion to 1/depth. Ground texture and wave rows get finer toward the horizon and coarser near the camera; row spacing shrinks toward the horizon.
- A true perspective is better than a stack of strips: where the scene is a surface (ocean, road, floor), build it by projecting a grid or heightfield in code, then pixelate the result.

R15. Light, rim and contact shadow.
- One key light, one ambient tone and one rim light on the hero edge opposite the shadow side. Every grounded object has a contact shadow under it on the ground plane, and cast shadows fall on the ground, not on the backdrop. Add a darker band where objects meet the ground or each other.

R16. Overlap.
- Each scene shows at least 3 occlusions: a near object partly covers a farther one. Side by side with no overlap is a flat composition and fails.

R17. Volume shading.
- Forms use three tones by facing: top-facing planes light, front-facing mid, undersides dark, with the highlight toward the key light. No flat fill covers more than 12% of the frame without a gradient, dither or texture. Bars and boxes in data scenes are extruded: draw a top face and a side face.

Depth audit (add to Phase 0, at most 15K tokens): list which planes each archetype you will use already has, add a plane list and a camera-move parameter where missing, and write the R11 and R12 tests.

Depth defect log (my reading of the frames; the audit confirms or corrects it):
1. Friction and rope films, all scenes: one subject plane against one backdrop, no foreground occluder, no haze ramp, no contact shadows.
2. Friction hill and street scenes: houses, road and car are three vertical strips with no overlap hierarchy; no horizon or ground perspective.
3. Rope film: the mountain face is one flat tiled surface with diamond patches; the actors are specks on it with no scale ramp.

## 6. Library and pipeline rules (R18 to R25)

Why: in the four approved films, each session rebuilt the depth and style helpers (one Phase 0 used about 370K tokens including subagents), the code ended up in four places, and the same gates failed film after film. These rules turn the fixes into defaults.

R18. Library first.
- Build every scene from the kit library (depth planes, parallax, haze, occluders, contact shadows, style tokens, chips, captions, split screen, data widgets, sprites). New drawing code is only for topic assets, and topic assets are built from library primitives.
- Film sessions never edit the library. A bug or improvement goes into films/<slug>/proposals/<name>.md with the patch, and a consolidation session merges it.

R19. Every number is checked against facts.json.
- Each number in a caption, chip, axis or counter is declared in the scene spec with its fact ID. A gate compares the shown value and unit with facts.json and fails on any mismatch. Rounding is allowed only when the facts entry lists the rounded form.
- Found in the acid-rain film: the screen says "VINEGAR 3" and "VINEGAR: 20X STRONGER", while the facts file says pH 2.8 and about 32 times. Nobody reported the change.

R20. Caption timing.
- A number or keyword appears between 0.15 s before and 0.25 s after the onset of its spoken word (forced alignment). Earlier is a fail even if the kit's looser sync gate passes. Three films had captions 0.7 to 0.9 s early.

R21. Consecutive scenes must contrast.
- Two neighboring scenes differ in at least two of: location or backdrop, shot scale (wide, medium, close, macro), dominant hue, camera move. Check this on the plan before any rendering. The Sun film reached only 7 of 15 shot changes because hangar, orbit and stopwatch scenes repeated back to back.

R22. Something always moves.
- No window longer than 1.5 s without coherent motion, except the final hold. Every scene gets an ambient motion layer by default (drifting haze, particles, rain, slow parallax). This targets the G44 and motion_floor failures.

R23. Split-screen endings use the kit's hold ending.
- A film that ends on an A/B declares the hold ending in film.json, so loop_seam is replaced by a hold check (last 1.0 s stable, no loop). Never write a film-local waiver.

R24. Foreground and occlusion helpers.
- Use the library occluder helper, which sizes the foreground element to 8 to 12% of the frame and keeps it off the hero, caption and chips. Five of eight water scenes and six Sun scenes failed R13 when the occluder was placed by hand.

R25. Review before delivery.
- Run the kit's independent reviewer before deliver. --manual-review means a person will review. It does not replace the reviewer, and an agent's own check is not a manual review. If the reviewer cannot run, say why in the report and deliver with --best-effort.

Defect log, the four approved films (from frames and agent reports):
1. Acid rain: vinegar shown as pH 3 and 20X, against 2.8 and 32X in the facts file (R19).
2. Sun, Windows, Acid rain: captions up to 0.9 s ahead of the voice (R20).
3. Sun: shot changes 7 of 15; consecutive scenes in the same place (R21).
4. Sun cube scene: nothing moves for 2 s (R22). Sun stopwatch scenes: flat wall backdrop, detail_density fail.
5. Windows, Acid rain: loop_seam failed because of the A/B ending; a local waiver was written (R23).
6. Water, Sun: foreground share 2 to 5% in most scenes; haze order flagged in every Sun scene because the check measured after haze was applied (R24, and the depth_check fix in the kit).
7. Acid rain: Earth from orbit reads as cloud texture; lightning flashes too small at that scale.
8. All four: no independent reviewer ran (R25).

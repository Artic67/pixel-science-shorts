# Inventory: graphics code of the four approved films (Phase B of the library consolidation)

Written 2026-12-03 from the code at tag `pre-consolidation`. Films live outside the repository in
`E:\ClaudeVideo\films\` (sun-bombs is the folder `sun-explosions`). `E:\ClaudeVideo\psl-films\` holds only two
older scratch films (moon-clock, raindrops) with no film-local code; nothing there is inventoried.

## Where the code was

| Place | Film | Lines | Notes |
|---|---|---|---|
| `scripts/psl/depth.py`, `scripts/depth_check.py` | game-water (Phase 0) | 113 + 198 | Shared, untracked until the baseline commit. These are the two files "changed at 04:13 without a lock" in the sun-bombs report: 04:13:06 and 04:13:35, written by the game-water session (bk_water.py, which imports them, followed at 04:40). Only one copy of each exists, so no other session's version differs. |
| `archetypes/bk_water.py`, `bk_water_art.py`, `tests/test_bk_water.py` | game-water | 930 + 647 | Shared archetype; the film folder only has model, facts and build scripts. |
| `scripts/psl/sprites.py` | friction/moon sessions | 246 | Astronaut grid sprite, cast shadow, knot curve (R4 knot builder already exists: `knot_curve`, `knot_segments`, `knot_crossings`). |
| `films/sun-explosions/local_sb_art.py`, `local_archetypes/bk_sb_*.py` (5) | sun-bombs | 460 + 1079 | All film-local. |
| `films/airplane-windows/local_aw_art.py`, `local_archetypes/bk_aw_*.py` (7), `bk_fe_raster.py`, `window_model.py` | airplane-windows | 476 + 1056 | All film-local; `local_psci.py` carries the loop-ending waiver. |
| `films/acid-rain/local_ar_art.py`, `local_archetypes/bk_ar_*.py` (7), `acid_model.py` | acid-rain | 784 + 1521 | All film-local; `local_psci.py` carries the same waiver. |
| `local_psci.py` (3 films) | sun-bombs, windows, acid-rain | 65-78 | Identical apart from the archetype prefix; registers local archetypes and extends the render cache hash. Two of them also drop the "loop-friendly ending" check. |

The brief named `_film_part.py` for acid-rain: no such file exists in the film folder or its backups.

## Duplicated jobs and the version that wins

| Job | Versions | Winner | Why |
|---|---|---|---|
| Palette helpers (`rgb`, `blit_arr`, `snap`, `blotch`, `soft_dither_fade`, `bar3d`) | byte-identical in sun-bombs, windows, acid-rain; water has `rgb(pal, name)` and a 1-line `blit_arr` | film version | Same code three times; water's variants are kept as thin aliases. |
| Flat-haze plane (`plane_flat`) | sun-bombs (no texture) and windows/acid-rain (adds `texture()` pass) | windows/acid-rain, with `texture=` flag | Superset; sun-bombs passes `texture=False` and renders the same. |
| Material texture (`texture`) | identical in windows and acid-rain | either | R17 texture; sun-bombs had detail_density failures without it. |
| Human for scale | kit `sprites.astronaut` (grid sprite, white suit); `person` (quad limbs, orange coverall, identical in 3 films); acid-rain `pedestrian` (coat) | `person` as `sprites.worker` | House style asks for the orange suit; used in 3 films; R2 proportions measured by `person_props`. Astronaut and pedestrian stay as variants. |
| Earth from space | sun-bombs `earth_limb` (lit crescent, day) and acid-rain `earth_limb` (night disc with lightning flashes) | both, as `earth_limb_day` and `earth_limb_night` | Different jobs. Defect log item 7 says the acid-rain disc reads as cloud texture, so the day version is the default for "Earth from orbit". |
| Stars | `bk_sb_space._stars` (star points in a box, calm band at the top) and `bk_sb_meter._stars` (a whole backdrop: navy fill, nebula blotch, Milky Way band, stars) | both: `sprites.stars` (points) and `sprites.star_backdrop` (built on `stars`-style points, `blotch`, `milky_band`) | Different jobs; the backdrop version is what a data scene in space needs. |
| Sky | water `sky` (4 dithered bands + sun), inline skies in storm/barrel/cube | water `sky` as `sprites.sky_bands` | Ordered dither is the house rule; others are flat fills. |
| Clouds | water `cloud`/`cloud_layer` (puffs), windows `_cloud_row` (cumulus bank), acid-rain `_storm_cloud` | all three, named `cloud`, `cloud_bank`, `storm_cloud` | Three different cloud types; the rules want two depths, which the bank and puff versions give together. |
| Foreground occluder | water `rock_spray`, acid-rain `_branch`, inline `_fg` in sun-bombs | `rock_spray` as `sprites.rock`, `_branch` as `sprites.branch`, placed by the new `depth.occluder` helper | Hand-placed occluders failed R13 in 11 scenes; size and placement move to the helper. |
| Chips | water `chip` (size 2, solid box), engine label annotations elsewhere | water `chip` as `style.chip` | G39-compliant size, used for screen-fixed chip planes. |
| Hall / interior | sun-bombs hangar (`_wall`, `_trusses`, `_racks`, `_forklift`, `_floor`), windows `bk_aw_tank._hall` | sun-bombs hangar as `bk_hangar` | Has scale figure and coherent background motion (forklift). |
| Log bar / log axis | sun-bombs meter `_bar`, acid-rain split `ax()` axis, kit `bk_magnet_lab` log bars | new `dataviz.log_bar` built from the sun-bombs bar and the acid-rain axis | One API with markers and a LOG SCALE qualifier chip. |
| Legend bar | windows `legend` (vertical) and `hlegend` (horizontal) | both, in `dataviz` | Same style, two orientations. |
| Heat map | windows `heat` (precomputed FE raster + dashed stress lines) | `fields.heat_map`, which takes any 2D array | The FE loader stays in the film. |
| Ocean | water `ocean_rgba`, `wire_rgba`, `height` | `fields.ocean_*` (re-exported from bk_water_art) | Only version. |
| Facts builder | `bk_make_facts.py` (sun-bombs, acid-rain), `bk_write_facts.py` (water) | none moved | Each is the film's fact data plus `json.dump`; the generic part is `psci.py check`. |

## Every function

Class: generic moves to the library, topic stays in the film. Duplicates compares the AST of functions with the same name.
"Film state" lists module-level names of the film file that the function reads (constants such as `HORIZON` or `PPM`);
a generic function that reads film state takes it as a parameter in the library.

| File | Film | Function | Lines | What it draws or does | Class | Duplicates | Film state it reads | Destination |
|---|---|---|---|---|---|---|---|---|
| bk_water_art.py | game-water | `wave_table` | 28-34 |  | generic |  | G, WAVES | fields (ocean) |
| bk_water_art.py | game-water | `height` | 40-50 | Height and slopes (h, dh/dx, dh/dz) of the four-sine sea at world x (right) and z (forward). | generic |  | WT | fields.ocean_height |
| bk_water_art.py | game-water | `height_cam` | 53-61 | Height at camera-frame (x, z) when the camera has orbited by yaw radians around the point (0, pz). | generic |  |  | fields.ocean_height_cam |
| bk_water_art.py | game-water | `bayer` | 64-67 |  | generic |  | B4 | style.bayer |
| bk_water_art.py | game-water | `rgb` | 70-71 |  | generic | differs in acid-rain, airplane-windows, sun-bombs |  | style.rgb |
| bk_water_art.py | game-water | `ocean_rgba` | 75-150 | RGBA uint8 (H, W, 4) canvas-sized ocean below the horizon. hy: horizon in home-view rows. wipe: None, or | generic |  |  | fields.ocean_rgba |
| bk_water_art.py | game-water | `project_pt` | 153-156 |  | generic |  |  | fields.ocean_project |
| bk_water_art.py | game-water | `wire_rgba` | 159-213 | Wireframe of the same sea (or a flat sheet with amp=0) on a dark ground, fading with depth. | generic |  |  | fields.ocean_wire_rgba |
| bk_water_art.py | game-water | `sky` | 217-235 | 4 dithered bands from the top to the horizon, plus a sun disc and glow. | generic |  |  | sprites.sky_bands |
| bk_water_art.py | game-water | `cloud` | 238-251 | Flat-bottomed puff cloud in 3 tones: lit top, body, shaded underside. | generic |  |  | sprites.cloud |
| bk_water_art.py | game-water | `cloud_layer` | 254-264 |  | generic |  |  | sprites.cloud_layer |
| bk_water_art.py | game-water | `island` | 267-283 | Hill silhouette sitting on the horizon with a sunlit rim on its left-facing slopes. | generic |  |  | sprites.island |
| bk_water_art.py | game-water | `rock_spray` | 286-325 | Dark foreground rock with a lit upper-left edge, a coarse dither fade at its top, and spray drops. | generic |  |  | sprites.rock (foreground occluder) |
| bk_water_art.py | game-water | `_hull_faces` | 334-371 | Faces in boat coords (x fwd, y left, z up), material name per face. | topic |  |  | stays in bk_water |
| bk_water_art.py | game-water | `_rot` | 383-390 |  | topic |  |  | stays in bk_water |
| bk_water_art.py | game-water | `_clip_z` | 393-404 |  | topic |  |  | stays in bk_water |
| bk_water_art.py | game-water | `skiff_sprite` | 408-462 | -> (RGBA array, (ax, ay) pixel of the boat origin at the waterline, waterline pixel list). pi, ri: 0..6. | topic |  | MATS, PITCH, PX_PER_M, ROLL | stays in bk_water |
| bk_water_art.py | game-water | `skiff_pose` | 465-479 | Four probes (front, back, left, right) read the sea height; pitch and roll follow, snapped to the | topic |  | PITCH, ROLL | stays in bk_water |
| bk_water_art.py | game-water | `blit_arr` | 482-483 |  | generic | differs in acid-rain, airplane-windows, sun-bombs |  | style.blit_arr |
| bk_water_art.py | game-water | `draw_skiff` | 486-509 | Skiff whose waterline origin lands at home (sx, sy): contact shadow on the water, hull, foam ring. | topic |  |  | stays in bk_water |
| bk_water_art.py | game-water | `box3` | 513-519 | Extruded box in oblique projection: front face (x, y, w, h), top and right faces of depth d. | generic |  |  | dataviz.box3 |
| bk_water_art.py | game-water | `swirl_tile` | 523-536 | 32 x 32 normal-map style tile: swirling bands in the blue and violet tones a normal map shows. | topic |  |  | stays in bk_water |
| bk_water_art.py | game-water | `strip` | 539-550 | A horizontal strip filled with the tile, scrolled by offset px. | topic |  |  | stays in bk_water |
| bk_water_art.py | game-water | `ribbon` | 553-559 | Thick sine ribbon: a darker underside band below a lit top band, 1 px edge. | topic |  |  | stays in bk_water |
| bk_water_art.py | game-water | `sphere` | 562-592 | 3-tone pixel sphere. mode mirror: upper half sky, lower half sea, a horizon band and a highlight. | generic |  |  | sprites.sphere |
| bk_water_art.py | game-water | `face_art` | 595-610 | One cubemap face: sky (sun), ground, or a horizon strip (sky over sea with an island). | topic |  |  | stays in bk_water |
| bk_water_art.py | game-water | `cube_net` | 613-647 | Cross-shaped net of 6 faces around a centre face at (cx, cy). fold 0 flat, 1 folded (the four arms | topic |  |  | stays in bk_water |
| bk_water.py | game-water | `_c` | 52-53 |  | topic |  |  | stays |
| bk_water.py | game-water | `_sky_planes` | 57-87 | sky 0.0, far clouds 0.08, near clouds 0.18, far island 0.27, near island 0.34. split: draw only x < split. | topic |  | HY | stays |
| bk_water.py | game-water | `_boat_screen` | 90-93 |  | topic |  | BOAT_Z, F, HC, HY | stays |
| bk_water.py | game-water | `_ocean_plane` | 96-117 | Perspective sea (or its wireframe) as one plane that hazes itself per pixel. | topic |  | F, HC, HY | stays |
| bk_water.py | game-water | `_boat_plane` | 120-146 |  | topic |  |  | stays |
| bk_water.py | game-water | `_probe_world` | 152-159 | Probe point in the camera frame (x right, z forward) and the sea height there. | topic |  | BOAT_Z, PROBE_PTS | stays |
| bk_water.py | game-water | `_draw_probes` | 162-181 |  | topic |  | F, HC, HY | stays |
| bk_water.py | game-water | `_rock_plane` | 184-189 |  | topic |  |  | stays |
| bk_water.py | game-water | `chip` | 192-200 | Solid label box at size 2 (G39: 32 px glyphs at 1080 x 1920), drawn in a layer. | generic |  |  | style.chip |
| bk_water.py | game-water | `_chips` | 203-208 | Screen-fixed chip plane (k = 0, no parallax): fn(t) -> [(x, y, text, accent)]. | generic |  |  | style.chip_plane |
| bk_water.py | game-water | `_events_on` | 211-222 | Archetype beats where an animated parameter crosses thresholds (what appears on screen at that time). | topic |  |  | stays |
| bk_water.py | game-water | `_finish` | 225-230 |  | topic |  |  | stays |
| bk_water.py | game-water | `build_ocean` | 234-240 |  | topic |  |  | stays |
| bk_water.py | game-water | `build_probes` | 243-250 |  | topic |  | PROBE_PTS | stays |
| bk_water.py | game-water | `_probe_anchor` | 253-258 |  | topic |  | F, HC, HY | stays |
| bk_water.py | game-water | `build_split` | 261-357 |  | topic |  | F, HC, HY | stays |
| bk_water.py | game-water | `_clip_right` | 360-363 |  | topic |  |  | stays |
| bk_water.py | game-water | `_backdrop_grad` | 366-377 |  | topic |  |  | stays |
| bk_water.py | game-water | `_far_grid` | 380-386 |  | topic |  |  | stays |
| bk_water.py | game-water | `build_slab` | 389-465 |  | topic |  |  | stays |
| bk_water.py | game-water | `build_ribbons` | 471-536 |  | topic |  | RIB | stays |
| bk_water.py | game-water | `_patch_h` | 539-549 | Periodic (tileable) height field on a unit patch: many sinusoids with integer wave numbers, a stand-in | topic |  |  | stays |
| bk_water.py | game-water | `_patch_draw` | 552-644 |  | topic |  |  | stays |
| bk_water.py | game-water | `build_fft` | 647-687 |  | topic |  |  | stays |
| bk_water.py | game-water | `_scene_object` | 690-698 | Small lighthouse on a rock: the object the right lane draws twice. | topic |  |  | stays |
| bk_water.py | game-water | `build_reflect` | 701-785 |  | topic |  |  | stays |
| bk_water.py | game-water | `_ground_y` | 793-795 | Sloping beach line: deep on the left, meeting the surface at x = 214, then dry sand. | topic |  | SURF_Y | stays |
| bk_water.py | game-water | `_ray` | 798-812 | Ray from the eye to the surface at x(u); -> (surface hit, ground hit, gap in metres along the ray). | topic |  | PXM, SHORE_EYE, SURF_Y | stays |
| bk_water.py | game-water | `build_shore` | 815-905 |  | topic |  | PXM, SHORE_EYE, SURF_Y | stays |
| bk_water.py | game-water | `build` | 912-930 |  | topic |  | MODES | stays: film archetype, rewritten on library calls |
| depth.py | game-water | `k_of_z` | 21-25 | Parallax factor for a plane at depth z (piecewise linear through K_TABLE). | generic |  | K_TABLE | depth (kept) |
| depth.py | game-water | `setup` | 28-35 |  | generic |  |  | depth (kept) |
| depth.py | game-water | `haze_amount` | 38-43 |  | generic |  |  | depth (kept) |
| depth.py | game-water | `apply_haze` | 46-58 | RGBA uint8 array -> same, RGB pulled toward the haze colour by amt and its contrast cut by amt*contrast. | generic |  |  | depth (kept) |
| depth.py | game-water | `fog_rows` | 61-64 | Per-pixel haze for a surface that spans depth (an ocean, a floor): fog is an (H, W) 0..1 map. | generic |  |  | depth (kept) |
| depth.py | game-water | `plane` | 67-89 | Register a layer as a depth plane. haze: None follows z; a number fixes it (0 for a plane that hazes | generic |  |  | depth (kept) |
| depth.py | game-water | `contact_shadow` | 92-94 | Declare that an object casts a contact shadow on its ground plane (R15); depth_check reports it. | generic |  |  | depth (kept) |
| depth.py | game-water | `sort_by_ground` | 97-113 | R1: inside each run of consecutive items that share a group, draw back to front by ground_y (smaller y is | generic |  |  | depth (kept) |
| sprites.py | game-water | `draw_by_ground` | 14-20 | items: [(ground_y, draw_fn), ...]. Calls draw_fn() for each, farthest (smallest ground_y) first. | generic |  |  | sprites (kept) |
| sprites.py | game-water | `grid_sprite` | 23-38 | rows: list of equal-length strings; cmap: {char: palette name}; '.' or ' ' is transparent. | generic |  |  | sprites (kept) |
| sprites.py | game-water | `SUIT` | 61-61 | constant | generic | differs in acid-rain, airplane-windows, sun-bombs |  | sprites (kept) |
| sprites.py | game-water | `_cap` | 67-83 | Limb with volume: shade body offset to the right (light from the upper left), mid body, lit edge. | generic |  |  | sprites (kept) |
| sprites.py | game-water | `_quad` | 86-95 | Quad around the axis p0 -> p1 with widths w0 at p0 and w1 at p1, shifted 'back' along the normal. | generic |  |  | sprites (kept) |
| sprites.py | game-water | `astronaut` | 98-175 | Suited astronaut, original design: white suit in 3 tones, gold visor with one highlight, backpack with depth, | generic |  | EDGE, PAD, POSES, SUIT, SUIT_FAR | sprites (kept) |
| sprites.py | game-water | `proportions` | 178-185 | Measured proportions of the authored joint table (head units), for tests and the R9 spec. | generic |  | POSES | sprites (kept) |
| sprites.py | game-water | `cast_shadow` | 188-206 | Project the sprite's silhouette onto a flat ground seen from a low camera. The sprite is drawn with its image | generic |  |  | sprites (kept) |
| sprites.py | game-water | `knot_curve` | 210-218 |  | generic |  |  | sprites (kept) |
| sprites.py | game-water | `knot_segments` | 221-227 | Closed polyline segments ((x0, y0), (x1, y1), z) sorted back to front: draw in order and every crossing | generic |  |  | sprites (kept) |
| sprites.py | game-water | `knot_crossings` | 230-246 | Count projected self-crossings of the knot curve (3 for the trefoil, 4 for the figure-eight). | generic |  |  | sprites (kept) |
| depth_check.py | game-water | `_sat_lum` | 31-45 | Mean saturation and local contrast (mean absolute luminance step to the right and down neighbour, inside | generic |  |  | depth_check (fixed: per-plane buffer) |
| depth_check.py | game-water | `_plane_screen` | 48-59 | The plane alone under the camera at time t: (rgb float, alpha bool) in screen pixels. | generic |  |  | depth_check (fixed: per-plane buffer) |
| depth_check.py | game-water | `check_scene` | 62-142 |  | generic |  |  | depth_check (fixed: per-plane buffer) |
| depth_check.py | game-water | `run` | 145-162 |  | generic |  |  | depth_check (fixed: per-plane buffer) |
| depth_check.py | game-water | `table` | 165-177 |  | generic |  |  | depth_check (fixed: per-plane buffer) |
| depth_check.py | game-water | `main` | 180-194 |  | generic | differs in airplane-windows |  | depth_check (fixed: per-plane buffer) |
| local_psci.py | sun-bombs | `_engine_hash` | 42-50 |  | topic | differs in acid-rain, airplane-windows | HERE, LOCAL, _orig_hash | stays |
| local_sb_art.py | sun-bombs | `rgb` | 29-30 |  | generic | identical in acid-rain, airplane-windows |  | style.rgb |
| local_sb_art.py | sun-bombs | `blit_arr` | 33-36 | Paste an RGBA float/uint8 array with its top-left at home-view (x, y). | generic | identical in acid-rain, airplane-windows |  | style.blit_arr |
| local_sb_art.py | sun-bombs | `_sun_tex` | 41-46 |  | generic |  |  | sprites (private) |
| local_sb_art.py | sun-bombs | `sun_disc` | 49-101 | RGBA array (side 2*R_out+1) of the Sun: limb-darkened disc, two-scale granulation, prominence arcs on the limb | generic |  |  | sprites.sun_disc |
| local_sb_art.py | sun-bombs | `sun_cutaway` | 104-128 | RGBA array: the Sun cut open on its right half. Core, radiative zone, convective zone, photosphere. | generic |  |  | sprites.sun_cutaway |
| local_sb_art.py | sun-bombs | `tsar_bomb` | 136-210 | RGBA uint8 array of the bomb drawn to scale at ppm px per metre. upright: nose up (tail and fins at the bottom | topic |  |  | stays: sun-bombs |
| local_sb_art.py | sun-bombs | `bomb_icon` | 213-229 | Small bomb for streams: a capsule along `angle` (radians, nose direction) with fins. length in px. | topic |  |  | stays: sun-bombs |
| local_sb_art.py | sun-bombs | `SUIT` | 233-233 | constant | generic | identical in acid-rain, airplane-windows |  | sprites.WORKER_SUIT |
| local_sb_art.py | sun-bombs | `person` | 236-278 | Worker in a coverall: 7 heads tall, legs 47% of height, limbs as quads at least half a head wide, three tones. | generic | identical in acid-rain, airplane-windows | SUIT | sprites.worker (R2 orange suit) |
| local_sb_art.py | sun-bombs | `person_props` | 281-283 | Measured proportions (head units) for the R2 check. | generic | identical in acid-rain, airplane-windows |  | sprites.worker_props |
| local_sb_art.py | sun-bombs | `earth_limb` | 287-313 | A large Earth disc edge seen from space: night side navy with cloud texture, a lit crescent toward lit_dir, | generic | differs in acid-rain |  | sprites.earth_limb_day |
| local_sb_art.py | sun-bombs | `bomb_cube` | 317-345 | Cube seen slightly from above: front face side x side px with a bomb grid, a dark right face, a lit top sliver | topic |  |  | stays: sun-bombs |
| local_sb_art.py | sun-bombs | `massif` | 348-371 | A mountain massif with one named summit at (peak_x, base - peak_h): lit left slopes, shaded right, snow cap. | generic |  |  | sprites.massif |
| local_sb_art.py | sun-bombs | `bar3d` | 375-382 | Extruded bar: front face, a lit top face and a dark side face. | generic | identical in acid-rain, airplane-windows |  | dataviz.bar3d |
| local_sb_art.py | sun-bombs | `soft_dither_fade` | 385-400 | Coarse dither fade on an RGBA array's alpha along one edge (R13 softness without blur). | generic | identical in acid-rain, airplane-windows |  | depth.soft_dither_fade |
| local_sb_art.py | sun-bombs | `snap` | 404-409 | Snap a canvas to the nearest palette colours without dither: a plane stays flat bands instead of checker pixel | generic | identical in acid-rain, airplane-windows |  | style.snap |
| local_sb_art.py | sun-bombs | `plane_flat` | 412-426 | depth.plane with the haze applied here and the result snapped to flat palette colours. | generic | differs in acid-rain, airplane-windows |  | depth.plane_flat (texture flag) |
| local_sb_art.py | sun-bombs | `milky_band` | 429-444 | A diagonal Milky Way band of brighter star clouds (palette tones, no isolated pixels) for dark backdrops. | generic |  |  | sprites.milky_band |
| local_sb_art.py | sun-bombs | `blotch` | 447-460 | Blotchy texture in exact palette colours (no isolated pixels): nebulae, brushed metal, panel grain. | generic | identical in acid-rain, airplane-windows |  | style.blotch |
| bk_sb_cube.py | sun-bombs | `_sky` | 36-46 |  | topic |  | HOR | stays: film archetype, rewritten on library calls |
| bk_sb_cube.py | sun-bombs | `_far` | 49-53 |  | topic |  | HOR | stays: film archetype, rewritten on library calls |
| bk_sb_cube.py | sun-bombs | `_clouds` | 56-63 |  | topic |  | HOR | stays: film archetype, rewritten on library calls |
| bk_sb_cube.py | sun-bombs | `_ground` | 66-93 |  | topic |  | HOR | stays: film archetype, rewritten on library calls |
| bk_sb_cube.py | sun-bombs | `_subject` | 96-112 |  | topic |  | CX0, EV_H, EV_X, GROUND, SIDE | stays: film archetype, rewritten on library calls |
| bk_sb_cube.py | sun-bombs | `_ghosts` | 115-129 | Everest heights stacked into a column beside the cube: each outline slides up into place (same px per km). | topic |  | CX0, EV_H, EV_X, GROUND, SIDE | stays: film archetype, rewritten on library calls |
| bk_sb_cube.py | sun-bombs | `_jet` | 132-140 | An airliner at about 10 km (a third of the cube's height) crossing in front of it, with a growing contrail. | topic |  | GROUND, PPKM | stays: film archetype, rewritten on library calls |
| bk_sb_cube.py | sun-bombs | `_fg` | 143-153 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_sb_cube.py | sun-bombs | `build` | 156-186 |  | topic |  | CX0, EV_H, EV_X, GROUND, HOR, SIDE | stays: film archetype, rewritten on library calls |
| bk_sb_hangar.py | sun-bombs | `_wall` | 33-50 |  | generic |  |  | bk_hangar |
| bk_sb_hangar.py | sun-bombs | `_door` | 53-60 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_sb_hangar.py | sun-bombs | `_trusses` | 63-73 |  | generic |  |  | bk_hangar |
| bk_sb_hangar.py | sun-bombs | `_racks` | 76-90 |  | generic |  |  | bk_hangar |
| bk_sb_hangar.py | sun-bombs | `_forklift` | 93-111 | A forklift crossing behind the cradle with a crate (coherent motion in the back of the shot). | generic |  |  | sprites.forklift (vehicle) |
| bk_sb_hangar.py | sun-bombs | `_floor` | 114-135 |  | generic |  |  | bk_hangar |
| bk_sb_hangar.py | sun-bombs | `_subject` | 138-152 |  | topic |  | PPM | stays: film archetype, rewritten on library calls |
| bk_sb_hangar.py | sun-bombs | `_fg` | 155-180 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_sb_hangar.py | sun-bombs | `build` | 183-219 |  | topic |  | PPM | stays: film archetype, rewritten on library calls |
| bk_sb_meter.py | sun-bombs | `_stars` | 34-43 |  | generic |  |  | sprites.stars (dup of bk_sb_space._stars) |
| bk_sb_meter.py | sun-bombs | `_panel` | 46-56 |  | generic |  |  | dataviz.backdrop_panel |
| bk_sb_meter.py | sun-bombs | `_clock` | 59-80 |  | generic |  | CLK | dataviz.stopwatch |
| bk_sb_meter.py | sun-bombs | `_bar` | 83-108 |  | generic |  |  | dataviz.log_bar |
| bk_sb_meter.py | sun-bombs | `_rate` | 111-142 |  | topic |  | CLK | stays: film archetype, rewritten on library calls |
| bk_sb_meter.py | sun-bombs | `_binding` | 145-183 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_sb_meter.py | sun-bombs | `build` | 186-203 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_sb_space.py | sun-bombs | `_stars` | 37-47 |  | generic |  |  | bk_space / sprites.stars |
| bk_sb_space.py | sun-bombs | `_nebula` | 50-51 |  | generic |  |  | sprites.nebula |
| bk_sb_space.py | sun-bombs | `_glow` | 54-56 |  | generic |  |  | style.glow |
| bk_sb_space.py | sun-bombs | `_stream` | 59-88 | n bombs flowing from the near box toward target; screen scale 1/(1 + 9u); far first, soft trails. | generic |  |  | bk_space stream |
| bk_sb_space.py | sun-bombs | `_fg_bombs` | 91-95 |  | topic |  |  | stays |
| bk_sb_space.py | sun-bombs | `build` | 98-115 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_sb_space.py | sun-bombs | `_hook` | 118-145 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_sb_space.py | sun-bombs | `_transfer` | 148-221 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_sb_space.py | sun-bombs | `_split` | 228-304 |  | topic |  | LOG_DECADES | stays: film archetype, rewritten on library calls |
| bk_sb_surface.py | sun-bombs | `_limb_y` | 31-32 |  | topic |  | YH | stays: film archetype, rewritten on library calls |
| bk_sb_surface.py | sun-bombs | `_cells` | 36-51 | Tileable cell texture: 1 at cell centres, 0 in the dark intergranular lanes (Worley F2 - F1). | generic |  |  | fields.cells (Worley) |
| bk_sb_surface.py | sun-bombs | `_space` | 54-59 |  | topic |  | YH | stays: film archetype, rewritten on library calls |
| bk_sb_surface.py | sun-bombs | `_far_prom` | 62-66 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_sb_surface.py | sun-bombs | `_near_prom` | 69-73 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_sb_surface.py | sun-bombs | `_surface` | 76-125 |  | topic |  | YH | stays: film archetype, rewritten on library calls |
| bk_sb_surface.py | sun-bombs | `_fg` | 128-137 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_sb_surface.py | sun-bombs | `build` | 140-167 |  | topic |  | YH | stays: film archetype, rewritten on library calls |
| sun_model.py | sun-bombs | `row` | 39-41 |  | topic |  | rows | stays: film (model / facts / build script) |
| bk_make_facts.py | sun-bombs | `src` | 19-21 |  | topic |  |  | stays: film (model / facts / build script) |
| local_aw_art.py | airplane-windows | `rgb` | 32-33 |  | generic | identical in acid-rain, sun-bombs |  | style.rgb |
| local_aw_art.py | airplane-windows | `blit_arr` | 36-39 | Paste an RGBA float/uint8 array with its top-left at home-view (x, y). | generic | identical in acid-rain, sun-bombs |  | style.blit_arr |
| local_aw_art.py | airplane-windows | `SUIT` | 42-42 | constant | generic | identical in acid-rain, sun-bombs |  | sprites.WORKER_SUIT |
| local_aw_art.py | airplane-windows | `person` | 45-87 | Worker in a coverall: 7 heads tall, legs 47% of height, limbs as quads at least half a head wide, three tones. | generic | identical in acid-rain, sun-bombs | SUIT | sprites.worker (R2 orange suit) |
| local_aw_art.py | airplane-windows | `person_props` | 90-92 | Measured proportions (head units) for the R2 check. | generic | identical in acid-rain, sun-bombs |  | sprites.worker_props |
| local_aw_art.py | airplane-windows | `bar3d` | 96-103 | Extruded bar: front face, a lit top face and a dark side face. | generic | identical in acid-rain, sun-bombs |  | dataviz.bar3d |
| local_aw_art.py | airplane-windows | `soft_dither_fade` | 106-121 | Coarse dither fade on an RGBA array's alpha along one edge (R13 softness without blur). | generic | identical in acid-rain, sun-bombs |  | depth.soft_dither_fade |
| local_aw_art.py | airplane-windows | `snap` | 125-130 | Snap a canvas to the nearest palette colours without dither: a plane stays flat bands instead of checker pixel | generic | identical in acid-rain, sun-bombs |  | style.snap |
| local_aw_art.py | airplane-windows | `texture` | 133-147 | R17 material texture: short dashes, about 12% darker, laid in a brick pattern only where the plane is flat | generic | identical in acid-rain |  | style.texture |
| local_aw_art.py | airplane-windows | `plane_flat` | 150-168 | depth.plane with the haze applied here and the result snapped to flat palette colours. | generic | identical in acid-rain |  | depth.plane_flat (texture flag) |
| local_aw_art.py | airplane-windows | `blotch` | 171-184 | Blotchy texture in exact palette colours (no isolated pixels): nebulae, brushed metal, panel grain. | generic | identical in acid-rain, sun-bombs |  | style.blotch |
| local_aw_art.py | airplane-windows | `rrect_pts` | 188-197 | Rounded rectangle polygon, w x h, corner radius r (clamped), clockwise from the top-left arc. | generic |  |  | style.rrect_pts |
| local_aw_art.py | airplane-windows | `rivet` | 200-203 |  | generic |  |  | sprites.rivet |
| local_aw_art.py | airplane-windows | `skin` | 206-215 | Aluminium skin: base tone, blotchy grain, panel seams with rivet rows (vertical lines = frames). | generic |  |  | sprites.skin_panel |
| local_aw_art.py | airplane-windows | `window` | 218-256 | Cabin window 10 x 14 in at ppi canvas px per inch, corner radius rw x width. Light from the upper left. | topic |  |  | stays: airplane-windows (cabin window) |
| local_aw_art.py | airplane-windows | `barrel` | 260-329 | Fuselage cylinder, axis horizontal, cut end at x0 seen in 3/4 (ellipse rx = 0.34 R). Three-plus tones by | topic |  |  | stays: airplane-windows (fuselage) |
| local_aw_art.py | airplane-windows | `comet` | 333-375 | Generic 1950s jet airliner in side view: nose at x (facing +1 = nose right), fuselage centre line y, length L. | generic |  |  | sprites.airliner (generic jet silhouette; film keeps the name comet) |
| local_aw_art.py | airplane-windows | `rasters` | 384-385 |  | topic |  | HERE | stays: airplane-windows (FE raster loader) |
| local_aw_art.py | airplane-windows | `field` | 388-391 |  | topic |  |  | stays: airplane-windows (FE field loader) |
| local_aw_art.py | airplane-windows | `HEAT_RGB` | 394-394 | constant | generic |  | HEAT | fields.HEAT_RGB |
| local_aw_art.py | airplane-windows | `heat` | 397-419 | Blit FE field `name` with its top-left at (x, y); stress lines with dashes moving at the flow rate. | generic |  | HEAT, HEAT_RGB | fields.heat_map (array in, legend ramp, streamlines) |
| local_aw_art.py | airplane-windows | `legend` | 422-436 | Vertical legend, one extruded swatch per band, labels at 1X, 3X, 6X+ (multiples of the plate stress). | generic |  | HEAT, LEGEND_TXT | dataviz.legend_bar |
| local_aw_art.py | airplane-windows | `panes` | 440-476 | Edge-on cutaway of the window stack, outside on the left. Outer pane 0.4 in, middle 0.2 in with a bleed | topic |  |  | stays: airplane-windows |
| local_psci.py | airplane-windows | `_engine_hash` | 42-50 |  | topic | differs in acid-rain, sun-bombs | HERE, LOCAL, _orig_hash | stays |
| local_psci.py | airplane-windows | `_check_script` | 61-63 |  | topic | identical in acid-rain | _orig_cs | stays |
| bk_aw_barrel.py | airplane-windows | `_sky` | 27-31 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_aw_barrel.py | airplane-windows | `_clouds_far` | 34-37 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_aw_barrel.py | airplane-windows | `_wing` | 40-43 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_aw_barrel.py | airplane-windows | `_clouds_mid` | 46-49 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_aw_barrel.py | airplane-windows | `build` | 52-90 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_aw_cabin.py | airplane-windows | `P` | 31-32 |  | topic |  | F, VP | stays: film archetype, rewritten on library calls |
| bk_aw_cabin.py | airplane-windows | `_backdrop` | 35-50 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_aw_cabin.py | airplane-windows | `_wall` | 53-60 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_aw_cabin.py | airplane-windows | `_seats` | 63-75 |  | topic |  | F | stays: film archetype, rewritten on library calls |
| bk_aw_cabin.py | airplane-windows | `_near` | 78-101 |  | topic |  | WIN | stays: film archetype, rewritten on library calls |
| bk_aw_cabin.py | airplane-windows | `build` | 104-143 |  | topic |  | VP, WIN | stays: film archetype, rewritten on library calls |
| bk_aw_heat.py | airplane-windows | `_kt` | 36-37 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_aw_heat.py | airplane-windows | `_backdrop` | 40-48 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_aw_heat.py | airplane-windows | `_far` | 51-54 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_aw_heat.py | airplane-windows | `_panel` | 57-62 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_aw_heat.py | airplane-windows | `hlegend` | 65-75 |  | generic |  |  | dataviz.legend_bar_h |
| bk_aw_heat.py | airplane-windows | `_arrows` | 78-92 | Load arrows: vertical hoop pull top and bottom; side > 0 adds horizontal axial arrows at half length. | generic |  |  | dataviz.load_arrows |
| bk_aw_heat.py | airplane-windows | `build` | 95-156 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_aw_panel.py | airplane-windows | `pressure` | 34-36 | Cabin differential over one flight (u 0..1): climb, cruise plateau, descent. | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_aw_panel.py | airplane-windows | `_window` | 40-118 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_aw_panel.py | airplane-windows | `_roof` | 122-200 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_aw_panel.py | airplane-windows | `build` | 203-209 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_aw_panes.py | airplane-windows | `_outside` | 31-37 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_aw_panes.py | airplane-windows | `_far` | 40-44 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_aw_panes.py | airplane-windows | `_wall` | 47-56 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_aw_panes.py | airplane-windows | `build` | 59-112 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_aw_sky.py | airplane-windows | `_sky` | 33-43 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_aw_sky.py | airplane-windows | `_cloud_row` | 46-57 | A cumulus bank: overlapping puffs on a flat base, lit tops (light from the upper left), shaded undersides. | generic |  |  | sprites.cloud_bank |
| bk_aw_sky.py | airplane-windows | `_tx` | 60-61 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_aw_sky.py | airplane-windows | `build` | 64-130 |  | topic |  | LOSSES | stays: film archetype, rewritten on library calls |
| bk_aw_tank.py | airplane-windows | `P` | 32-33 |  | topic |  | CAM_H, F, VP | stays: film archetype, rewritten on library calls |
| bk_aw_tank.py | airplane-windows | `_hall` | 41-61 |  | generic |  |  | bk_hangar (dup job: hall) |
| bk_aw_tank.py | airplane-windows | `_floor` | 64-69 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_aw_tank.py | airplane-windows | `_tank` | 72-143 |  | topic |  | F, WATER | stays: film archetype, rewritten on library calls |
| bk_aw_tank.py | airplane-windows | `_pump` | 146-162 |  | topic |  | F | stays: film archetype, rewritten on library calls |
| bk_aw_tank.py | airplane-windows | `build` | 165-216 |  | topic |  | F | stays: film archetype, rewritten on library calls |
| window_model.py | airplane-windows | `part_a` | 20-34 |  | topic |  |  | stays: film (model / facts / build script) |
| window_model.py | airplane-windows | `graded` | 37-47 | n segment lengths summing to L, growing geometrically from h_end at the far end (index n-1 is smallest). | topic |  |  | stays: film (model / facts / build script) |
| window_model.py | airplane-windows | `boundary` | 50-70 | Opening edge from (a,0) to (0,b), counterclockwise. shape: 'rrect' (corner radius r, r=0 is sharp) or 'ellipse | topic |  |  | stays: film (model / facts / build script) |
| window_model.py | airplane-windows | `mesh` | 73-87 |  | topic |  |  | stays: film (model / facts / build script) |
| window_model.py | airplane-windows | `bmat` | 95-102 |  | topic |  |  | stays: film (model / facts / build script) |
| window_model.py | airplane-windows | `solve` | 105-148 |  | topic |  | DM, GP | stays: film (model / facts / build script) |
| window_model.py | airplane-windows | `part_b` | 156-199 |  | topic |  | CASES, OUT | stays: film (model / facts / build script) |
| bk_fe_raster.py | airplane-windows | `mirror` | 20-25 |  | topic |  |  | stays |
| bk_fe_raster.py | airplane-windows | `raster` | 28-67 |  | topic |  | BANDS, FE, PPI, SS | stays |
| bk_fe_raster.py | airplane-windows | `main` | 70-82 |  | topic | differs in game-water | BANDS, FE, PPI | stays |
| local_ar_art.py | acid-rain | `rgb` | 37-38 |  | generic | identical in airplane-windows, sun-bombs |  | style.rgb |
| local_ar_art.py | acid-rain | `blit_arr` | 41-44 | Paste an RGBA float/uint8 array with its top-left at home-view (x, y). | generic | identical in airplane-windows, sun-bombs |  | style.blit_arr |
| local_ar_art.py | acid-rain | `SUIT` | 47-47 | constant | generic | identical in airplane-windows, sun-bombs |  | sprites.WORKER_SUIT |
| local_ar_art.py | acid-rain | `person` | 50-92 | Worker in a coverall: 7 heads tall, legs 47% of height, limbs as quads at least half a head wide, three tones. | generic | identical in airplane-windows, sun-bombs | SUIT | sprites.worker (R2 orange suit) |
| local_ar_art.py | acid-rain | `person_props` | 95-97 | Measured proportions (head units) for the R2 check. | generic | identical in airplane-windows, sun-bombs |  | sprites.worker_props |
| local_ar_art.py | acid-rain | `bar3d` | 101-108 | Extruded bar: front face, a lit top face and a dark side face. | generic | identical in airplane-windows, sun-bombs |  | dataviz.bar3d |
| local_ar_art.py | acid-rain | `soft_dither_fade` | 111-126 | Coarse dither fade on an RGBA array's alpha along one edge (R13 softness without blur). | generic | identical in airplane-windows, sun-bombs |  | depth.soft_dither_fade |
| local_ar_art.py | acid-rain | `snap` | 130-135 | Snap a canvas to the nearest palette colours without dither: a plane stays flat bands instead of checker pixel | generic | identical in airplane-windows, sun-bombs |  | style.snap |
| local_ar_art.py | acid-rain | `texture` | 138-152 | R17 material texture: short dashes, about 12% darker, laid in a brick pattern only where the plane is flat | generic | identical in airplane-windows |  | style.texture |
| local_ar_art.py | acid-rain | `plane_flat` | 155-173 | depth.plane with the haze applied here and the result snapped to flat palette colours. | generic | identical in airplane-windows |  | depth.plane_flat (texture flag) |
| local_ar_art.py | acid-rain | `blotch` | 176-189 | Blotchy texture in exact palette colours (no isolated pixels): nebulae, brushed metal, panel grain. | generic | identical in airplane-windows, sun-bombs |  | style.blotch |
| local_ar_art.py | acid-rain | `bolt_path` | 196-211 | Midpoint-displacement lightning path from (x0, y0) to (x1, y1). | generic |  |  | sprites.bolt_path |
| local_ar_art.py | acid-rain | `bolt` | 214-238 | Branching bolt with a two-step glow. reach 0..1 grows the leader downward. Returns the drawn main path. | generic |  |  | sprites.bolt |
| local_ar_art.py | acid-rain | `shock_ring` | 241-247 | Expanding ring on the ground plane (a flat ellipse), two pixels thick, with a fainter echo inside. | generic |  |  | sprites.shock_ring |
| local_ar_art.py | acid-rain | `rain` | 250-264 | Falling streaks inside box, all with one slant (wind from the right, R7). skip(x, y) -> True hides a streak | generic |  |  | sprites.rain |
| local_ar_art.py | acid-rain | `splashes` | 267-276 | Tiny crown splashes on a wet surface, each on its own clock. | generic |  |  | sprites.splashes |
| local_ar_art.py | acid-rain | `beaker` | 279-301 | Lab beaker: back glass, liquid with a meniscus line, lit left wall, dark right wall, rim lip and spout, | generic |  |  | sprites.beaker |
| local_ar_art.py | acid-rain | `COAT` | 304-304 | constant | generic |  |  | sprites.COAT |
| local_ar_art.py | acid-rain | `pedestrian` | 307-355 | Generic walker in a long coat: 7 heads, legs 47% of height, limbs as quads with volume, plain profile head, | generic |  | COAT | sprites.pedestrian |
| local_ar_art.py | acid-rain | `pedestrian_props` | 358-359 |  | generic |  |  | sprites.pedestrian_props |
| local_ar_art.py | acid-rain | `umbrella` | 362-389 | Umbrella held at (hx, hy): shaft, eight-panel canopy as a half dome with scalloped rim, three tones by facing | generic |  |  | sprites.umbrella |
| local_ar_art.py | acid-rain | `PH_RAMP` | 393-393 | constant | topic |  |  | stays: acid-rain |
| local_ar_art.py | acid-rain | `streaks` | 396-404 | Rows of short dashes: cloud streets, current lines, map grids. Adds fine edges without isolated pixels. | generic |  |  | style.streaks |
| local_ar_art.py | acid-rain | `ph_bar` | 407-424 | Extruded vertical pH bar, neutral 7 at the top, acid downward. Each unit is an equal step (log scale). | topic |  | PH_RAMP | stays: acid-rain (pH axis) |
| local_ar_art.py | acid-rain | `mult_arrow` | 427-438 | Curved arrow from y0 down to y1 on the right of the bar (a multiplier hop). | generic |  |  | dataviz.hop_arrow |
| local_ar_art.py | acid-rain | `building` | 442-477 | Box building (R3): lit front wall, darker side wall receding up-right, roof slab with 3 px overhang and a | generic |  |  | sprites.building (R3) |
| local_ar_art.py | acid-rain | `cooling_tower` | 480-497 | Hyperboloid tower, three tones by facing (lit left, mid, shaded right), dark rim inside the top, vertical | generic |  |  | sprites.cooling_tower |
| local_ar_art.py | acid-rain | `stack` | 500-510 | Tapered chimney, lit left half, two dark bands near the top, cap. | generic |  |  | sprites.stack |
| local_ar_art.py | acid-rain | `plume` | 513-531 | Layered smoke volumes drifting downwind (to the right): puffs grow with distance, each puff drawn as shadow, | generic |  |  | sprites.plume |
| local_ar_art.py | acid-rain | `pine` | 534-543 | Three-tier pine, lit left side. | generic |  |  | sprites.pine |
| local_ar_art.py | acid-rain | `map_inset` | 547-600 | Simple map panel: sea, land with a noise coastline, a dashed border, plant icon, a plume path that grows | topic |  |  | stays: acid-rain |
| local_ar_art.py | acid-rain | `earth_limb` | 604-645 | Night Earth seen from orbit: disc far below the frame top, cloud blotches, atmosphere rim in three thin rings, | generic | differs in sun-bombs |  | sprites.earth_limb_night |
| local_ar_art.py | acid-rain | `_flashes` | 648-667 | Lightning flashes at storm cells on the night disc; persist > 0 leaves a faint mark where a flash has been. | generic |  |  | sprites (private, earth_limb_night) |
| local_ar_art.py | acid-rain | `nox_molecule` | 670-676 | N (blue) bonded to O (red): a two-sphere NO icon with highlights. | topic |  |  | stays: acid-rain |
| local_ar_art.py | acid-rain | `ion` | 680-685 | Cartoon ion sprite: calcium gold, aluminum violet-grey, each with a lit spot and a dark lower edge. | topic |  |  | stays: acid-rain |
| local_ar_art.py | acid-rain | `root` | 688-706 | Taproot with side roots, lit left edge. | generic |  |  | sprites.root |
| local_ar_art.py | acid-rain | `baluster` | 709-748 | Turned marble baluster: vase profile drawn row by row, three tones by facing (lit left, mid, shaded right), | topic |  |  | stays: acid-rain (marble) |
| local_ar_art.py | acid-rain | `rosette` | 751-763 | Carved rosette on the rail face: petals in relief that soften away as erode grows. | topic |  |  | stays: acid-rain (marble) |
| local_ar_art.py | acid-rain | `fish_egg` | 766-773 | Orange egg with a dark eye spot when alive; grey and cloudy when it fails (ok -> 0). | topic |  |  | stays: acid-rain |
| local_ar_art.py | acid-rain | `fish` | 776-784 | Small trout-like fish, lit back, darker belly line, tail fin. | generic |  |  | sprites.fish |
| local_psci.py | acid-rain | `_engine_hash` | 42-50 |  | topic | differs in airplane-windows, sun-bombs | HERE, LOCAL, _orig_hash | stays |
| local_psci.py | acid-rain | `_check_script` | 61-63 |  | topic | identical in airplane-windows | _orig_cs | stays |
| bk_ar_damage.py | acid-rain | `build` | 33-35 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_ar_damage.py | acid-rain | `_soil` | 39-120 |  | topic |  | ROOT_X, SURF | stays: film archetype, rewritten on library calls |
| bk_ar_damage.py | acid-rain | `_lake` | 124-219 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_ar_damage.py | acid-rain | `_marble` | 223-306 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_ar_earth.py | acid-rain | `build` | 30-116 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_ar_ph.py | acid-rain | `y_of` | 31-32 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_ar_ph.py | acid-rain | `_wall` | 35-37 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_ar_ph.py | acid-rain | `_shelves` | 40-60 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_ar_ph.py | acid-rain | `build` | 63-136 |  | topic |  | PHS | stays: film archetype, rewritten on library calls |
| bk_ar_plant.py | acid-rain | `_car` | 32-43 | Small hatchback, side view: lit roof line, framed windows, wheels with hubs, contact shadow. | generic |  |  | sprites.car (vehicle) |
| bk_ar_plant.py | acid-rain | `build` | 46-130 |  | topic |  | HORIZON, STACK | stays: film archetype, rewritten on library calls |
| bk_ar_plant.py | acid-rain | `_build_map` | 133-191 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_ar_rain.py | acid-rain | `_soften` | 34-51 | Out-of-focus look in pixel art: pull colours toward the layer's mean (less contrast, no hard highlights) and | generic |  |  | depth.soften |
| bk_ar_rain.py | acid-rain | `_facades` | 54-66 | A row of building fronts (R3): side walls, roof overhangs, framed windows with sills, doors with steps. | generic |  |  | sprites.facade_row |
| bk_ar_rain.py | acid-rain | `build` | 69-75 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_ar_rain.py | acid-rain | `_build_beakers` | 78-158 |  | topic |  | BX, TABLE_Y | stays: film archetype, rewritten on library calls |
| bk_ar_rain.py | acid-rain | `_build_street` | 161-265 |  | topic |  | HORIZON, VX | stays: film archetype, rewritten on library calls |
| bk_ar_split.py | acid-rain | `ax` | 37-38 |  | topic |  | LOG_MAX | stays: film archetype, rewritten on library calls |
| bk_ar_split.py | acid-rain | `build` | 41-185 |  | topic |  | LOG_MAX, LOG_THUNDER, TICKS | stays: film archetype, rewritten on library calls |
| bk_ar_storm.py | acid-rain | `_sky` | 33-36 |  | topic |  |  | stays: film archetype, rewritten on library calls |
| bk_ar_storm.py | acid-rain | `_storm_cloud` | 39-55 | Cumulonimbus base: two rows of lobes of mixed size, lit from the upper left, a dark flat underside with a | generic |  |  | sprites.storm_cloud |
| bk_ar_storm.py | acid-rain | `_branch` | 58-77 | Foreground branch with leaves entering from the top-right corner: dark, dither-softened (R13). | generic |  |  | sprites.branch (foreground) |
| bk_ar_storm.py | acid-rain | `_house` | 80-83 |  | generic |  |  | sprites.building preset |
| bk_ar_storm.py | acid-rain | `build` | 86-267 |  | topic |  | MI_PX, STRIKE | stays: film archetype, rewritten on library calls |
| bk_ar_storm.py | acid-rain | `_build_close` | 270-322 | Inside the storm: dark cloud field, the bolt channel down the middle, N2 (blue pairs) and O2 (red pairs) | topic |  |  | stays: film archetype, rewritten on library calls |
| acid_model.py | acid-rain | `ratio` | 31-33 | Hydrogen-ion ratio between two pH values (log scale, f5c: each unit is a factor of ten). | topic |  |  | stays: film (model / facts / build script) |
| acid_model.py | acid-rain | `compute` | 36-53 |  | topic |  | CHANNEL_C, FLASH_RATE, FLASH_RATE_ERR, HEARD_MILES, LNOX_TG_ | stays: film (model / facts / build script) |
| acid_model.py | acid-rain | `report` | 59-80 |  | topic |  | CHANNEL_C, FLASH_RATE, HEARD_MILES, LNOX_TG_N_YR, N_PER_FLAS | stays: film (model / facts / build script) |
| bk_write_facts.py | game-water | `add` | 23-28 |  | topic |  | F, S | stays: film (model / facts / build script) |
| bk_make_film.py | game-water | `tag` | 22-23 |  | topic |  |  | stays: film (model / facts / build script) |
| bk_make_film.py | game-water | `lab` | 26-27 |  | topic |  |  | stays: film (model / facts / build script) |

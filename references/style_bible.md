# Style bible

Measured by `scripts/style_extract.py`; the numbers live in `style_bible.json`. The reference
screenshots are style inspiration only and are never copied or shipped.

## Palette

32 colours, k-means on art pixels, sorted dark to light:

```
#11121a #0e1335 #16202c #291c20 #1b1d45 #242b38 #2a294f #462c21
#402e58 #383545 #55393d #424457 #6c451e #5f485a #5a586a #c24414
#8a4e61 #716a74 #bd615f #9f6f39 #6f7896 #93746f #8e8790 #e5834f
#a39393 #c3966f #9ca4b9 #b4a9a8 #f3bd74 #cec6ca #dbcdbd #ede4dd
```

- Dark end is blue-violet, never neutral black. Light end is warm cream.
- Warm accents (orange, amber, salmon) sit on cool violet and slate grounds.
- Film palettes in `formats/preset.json` are built from this set; a film may shift warmth, not invent hues.

## Pixel grid and dither

- Internal frame 270x480, nearest-neighbour x4 to 1080x1920. Estimated native width of
  the references: about 207 px (low confidence, screenshots are resampled).
- Gradients (sky, light shafts, shadows) are ordered checker dither between neighbouring palette colours,
  one art pixel per cell, fixed to the screen grid so it never crawls.
- Flat sprite colours are exact palette entries without dither.
- Measured: [0.0904, 0.0697, 0.0702] of reference pixels are isolated dither pixels,
  dense in [0.148, 0.145, 0.152] of 30 px cells. Dither sits on gradient bands and light
  edges, never over flat fills or the whole frame. Gate: coverage and density under the stored limits.

## Caption

- Top anchored, centred, 1 to 2 lines, ALL CAPS, white with the key word or number in amber.
- Cap height 0.0373 of frame width: 10.1 px at 270 wide, so the 8 px
  face (5 px caps) at scale 2.
- Line pitch 0.0742 of width (20 px). First line starts near 0.12 of the height.
- White (246, 245, 248), amber (237, 177, 89).
- Band: thin dark translucent strip behind the text only. Measured alpha per reference: [0.305, 0.117, 0.537]
  (the highest value sits on a scene edge and is unreliable). Ours: 0.30, hard ceiling 0.35.
- The scene stays readable through the band. No full-frame dimming, ever.

## Depth and detail

- Stacked depth bands per reference (estimate): [10, 8, 8]. Floor for our scenes: 3 parallax
  layers or a perspective floor.
- Edge share per reference: [0.412, 0.269, 0.433]; flat 16 px cells: [0.034, 0.208, 0.01].
- Gate floor: edge share >= 0.161, flat cells <= 0.5.
- Large surfaces carry texture: bricks, tiles, window grids, wave lines, strata.

## Light

- Mean luma per reference: [104.9, 57.9, 53.2]; centre 40%: [160.0, 68.3, 76.5].
  Our gates are stricter (mean >= 70, centre >= 85) because a dark film already failed review.
- One visible source per scene (sun, lamp, window, fire). Glow ring ratio measured: [1.51, 1.8, 1.39].
- The subject sits in the brightest part of the frame; shadows fall to violet.
- Light shafts and halos are dithered, with dust or sparks drifting inside them.

## Annotation

- Drawn inside the scene: 1 px leader lines, tick marks, arcs, small ALL CAPS labels (8 px face).
- Accent is the caption amber. Numbers use fixed-width digit cells so they never jitter.
- One annotation block on screen at a time, anchored to whole pixels.

## Motion feel

- Sprites step on twos (12 fps); camera and particles run at 24 fps.
- Every scene has ambient life: dust, embers, shimmer, flicker or sway.

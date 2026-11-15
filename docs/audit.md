# cinecode audit

Source: https://github.com/sarpstar/cinecode at commit `c8a3e75` (2026-11-13), MIT, Copyright (c) 2026 Sarp Yıldız.
168 files, about 10.8k lines in the scripts read for this audit. Docs and trigger phrases are mostly Turkish.

## What it is

An agent skill that makes short films as web pages (HTML, three.js, Web Audio), captured frame by frame with
headless Chrome and finished with ffmpeg. The user steers through gated steps and chooses among 60 style recipes.

## Reused as ideas, rewritten in English

| cinecode | Idea kept | Here |
|---|---|---|
| `make.py` | One command per step, a short summary on stdout, details in logs, a failed render never replaces the delivered file | `scripts/psci.py build` |
| `capture.mjs` | Deterministic frames, a determinism check (same frame twice, out of order), frames piped straight into ffmpeg | `psl/render.py`, gate `determinism` |
| `mix.py` | A JSON mix plan with layers, buses, gains and fades; every layer's randomness in its own file | `psl/audio/mix.py` (numpy) |
| `master_audio.py` | Two-pass linear loudnorm to -14 LUFS, re-measure the encoded file, lower the limiter when the encoder lifts peaks | `psl/audio/master.py` |
| `qc.py` | Motion energy of the opening, freeze, pops, brightness, loop seam, contact sheets | `psl/gates/*` |
| `words_check.py` | Hard fail on em dashes, a list of generated-text tells | `psl/words.py` (English only) |
| `guard.py`, `hook.cjs` | A hook that blocks large images in context and never blocks on its own error; exec-form launch that works without bash | `scripts/guard.py` (optional, off by default) |
| `keys.py`, `tts.py` | Key store outside the repo with owner-only permissions, never printed; no redirects on requests that carry a key | `scripts/keys.py`, `psl/audio/tts.py` |
| `tests.yml` | Windows and Ubuntu matrix, `PYTHONUTF8=1` | `.github/workflows/ci.yml` |

## Dropped

- Turkish text, trigger phrases and the four READMEs.
- All 60 bundled style recipes in `styles/`, `starter/` (three.js pages), the type library and stock-asset search.
- Quick and Film modes with their user gates. This skill asks nothing during a run.
- Chrome capture. Frames are drawn by numpy at 270x480, so there is no browser and the pixel grid is exact.
- Music video, footage edit, reference-video and ad modes; ElevenLabs and the Turkish local voice.
- The 1,800-line context guard. A small optional hook remains.

## Changed on purpose

- Films are data (`film.json`) rendered by a library of scene archetypes. cinecode writes new page code per film.
- Gates are scripts that fail the build. Several cinecode checks are warnings for a human to weigh.
- Audio is synthesized and mixed in numpy. ffmpeg only measures loudness, applies the final gain and encodes.
- Dependencies: numpy and Pillow in a local venv, plus ffmpeg. cinecode is standard library plus Node and Chrome.

## Licence

No cinecode file is copied verbatim. Because the pipeline design derives from it, `NOTICE` carries its MIT
copyright line and permission notice.

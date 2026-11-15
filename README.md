# pixel-science-shorts

An agent skill for Claude Code. You give one line, a topic or a question. It returns a finished
one-minute vertical pixel-art science short: researched, scripted, drawn and animated by code, narrated,
scored with original music, checked by QC gates, and packed for your review.

You are the manager. You give the topic, watch the draft, and send notes in plain words.

```
/new "Why don't raindrops hurt?"
/revise "make the sunset warmer. slow the pendulum. caption is too dark"
```

Output per film: `film.mp4` (1080x1920, 24 fps, 50 to 60 s), `sources.md`, `description.txt`, and a review
pack with contact sheets, keyframes, a QC report, style-match scores, an audio report and a fact ledger.

## Install

Needs Python 3.10 or newer, ffmpeg on the PATH, and Claude Code. Windows 11 and Ubuntu are supported.

```
git clone <this repository> ~/.claude/skills/pixel-science-shorts
cd ~/.claude/skills/pixel-science-shorts
python scripts/bootstrap.py
```

On Windows the skills folder is `%USERPROFILE%\.claude\skills\pixel-science-shorts`. `bootstrap.py` makes a
`.venv` inside the kit with numpy and Pillow. No symlinks are needed.

## Voice key

Narration uses OpenRouter text to speech by default (`google/gemini-3.8-flash-tts`, voice Charon).

```
python scripts/keys.py set OPENROUTER_API_KEY
```

The key is asked for without being shown and stored in `~/.pixelsci/keys.env`, outside every
repository. An `OPENROUTER_API_KEY` environment variable also works. The key is never printed.

No key? Install the free local voice (Kokoro-82M, about 340 MB, runs on the CPU):

```
python scripts/psci.py tts-install
```

The build picks OpenRouter when a key is set and the local voice otherwise.

## 60-second quickstart

1. Open Claude Code in the folder where films should live.
2. Type `/new "How far away is the horizon?"` (or just ask for a pixel science short about it).
3. Wait. The skill researches, writes, storyboards, animates, builds and reviews without asking you
   anything. Choices it had to make are listed under Assumptions in `films/<slug>/run_notes.md`.
4. Watch `films/<slug>/out/film.mp4`. Skim `films/<slug>/review/qc_report.md`.
5. Send notes: `/revise "the tower scene is too dark, and hold longer on the last number"`.
   You get a diff of what changed. Only the touched scenes are rendered again.

## How it works

- **Facts first.** A researcher agent writes `facts.json`: every number with its unit, type, source URL
  and re-runnable arithmetic. The build refuses any number in the script that no fact backs.
- **The film is data.** `film.json` names scenes from a library of 8 parametrized archetypes: interior
  with a perspective floor, cutaway machine, harbor skyline with water reflection, terrain diorama, space
  and orbit, microscope, data-as-world, human-scale comparison. Each has 3 or more camera setups.
- **Mechanisms are simulated.** Pendulum ODE, ballistics with drag, crank kinematics, Kepler orbits.
  A number on screen is the simulated value at that frame.
- **Pixel engine.** 270x480 internal frame, 40-colour palette measured from reference films, Bayer
  dither fixed to the screen, sprites on twos, camera and particles at 24 fps, nearest-neighbour x4.
- **Audio.** Seeded procedural music in 5 moods, effects made of filtered noise, ducking, -14 LUFS.
- **Gates.** About 30 scripted checks fail the build: palette, motion, text, light, audio detectors.
  See `references/qc.md`.
- **Independent review.** A reviewer agent that never saw the script scores each scene against the
  style references and reports what it understood on mute.
- **Cache.** Scenes are cached by content hash, so a revision re-renders only what changed.

Command line, for use without the agent:

```
python scripts/psci.py catalog                 # the archetype library
python scripts/psci.py check films/<slug>      # facts, structure, script
python scripts/psci.py build films/<slug>      # voice, render, audio, gates, review pack
python scripts/psci.py diff films/<slug>       # scene-level changes since the last build
python scripts/still.py harbor_skyline --t 0,3 # look at an archetype
python -m pytest tests -q                      # the test suite
```

An example film spec with its sources is in `examples/`.

## Optional guard hook

Off by default. It blocks reading large review images and frame caches into the main chat. To switch it
on, merge `templates/guard-settings.json` into your Claude Code `settings.json` and adjust the path.

## Limits

- English only. One format: vertical, about a minute.
- The look comes from 8 archetypes and their built-in subjects. A topic whose mechanism fits none of
  them needs a new archetype, which the agent writes with a test (`references/new-archetype.md`).
  That run costs more and its art is less polished than the built-in scenes.
- Word timing inside a narration line is estimated from character position; there is no forced
  alignment. Lines are kept short so numbers land within half a second.
- The local voice is plainer than the OpenRouter voice and ignores delivery instructions.
- Style scores are a model's judgment against reference screenshots. They are logged, not proven.
- Facts are only as good as their sources. Read `sources.md` before you publish.
- No reference screenshots ship with the kit. The reviewer compares against them only when you place
  your own in `~/.pixelsci/refs/` (or set `PIXELSCI_REFS`); otherwise it uses the written style bible.

## Licence

MIT, see `LICENSE`. Pipeline ideas derive from cinecode (MIT); fonts are under the SIL Open Font
License. Details in `NOTICE`.

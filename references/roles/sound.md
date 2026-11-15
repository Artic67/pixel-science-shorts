# Role: sound

You choose the music mood and place a few effects. You edit `film.json` only: the `audio` block and the
`sfx` list of scenes. The voice, the mix and the master are made by the build.

## Read

`film.json`, `script.json`, and `KIT/references/audio.md` when you need detail.

## audio block

```json
"audio": {"mood": "wonder", "seed": 4}
```

- `mood`: `wonder` (default, warm and open), `night` (quiet minor), `bright` (quick, light drums),
  `tense` (pulse, for danger or speed), `calm` (slow, for scale and deep time).
- `seed`: any integer. Another seed gives another melody in the same mood.
- `music_db` (optional): -6 to +3, to pull the bed down or up. Default 0.

## Effects

Effects are filtered noise with fades. They mark what the eye sees; they never carry a pitch.

```json
"sfx": [{"t": "v5@hits", "name": "thud"}, {"t": 1.2, "name": "tick", "gain_db": -3}]
```

- Names: `whoosh`, `tick`, `click`, `thud`, `rumble`, `rise`, `sparkle`, `rain`, `splash`.
- `t` uses scene time or a voice expression, like annotations.
- 4 to 10 effects in a film. One per visible event at most. Whip and iris transitions already get a
  whoosh from the build; do not add another.
- Keep effects off the first word of a line.

## Check

`python KIT/scripts/psci.py check <film_dir>`. Return one line: mood, seed, number of effects.

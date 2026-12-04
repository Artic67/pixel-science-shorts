# Role: sound

You choose the music mood and place a few effects. You edit `film.json` only: the `audio` block and the
`sfx` list of scenes. The voice, the mix and the master are made by the build.

## Read

`film.json` and `script.json`, plus `story.json` for the beats (which is the turn, which the payoff). `KIT/references/audio.md`
when you need detail.

## audio block

```json
"audio": {"mood": "wonder", "seed": 4}
```

- `mood`: `wonder` (default, warm and open), `night` (quiet minor), `bright` (quick, light drums),
  `tense` (pulse, for danger or speed), `calm` (slow, for scale and deep time).
- `seed`: any integer. Another seed gives another melody in the same mood.
- `music_db` (optional): -6 to +3, to pull the bed down or up. Default 0.

## Energy follows the story (kit_version 3)

```json
"audio": {"mood": "wonder", "seed": 4,
          "energy": [{"at": 0, "db": 0}, {"at": "b4", "db": -5}, {"at": "b5", "db": -2}, {"at": "b7", "db": 2}]}
```

- `at`: seconds, a voice id (`"v9"`) or a story beat id (`"b7"`, the start of its first line). The bed gain moves
  linearly between cues, in dB.
- Lower the bed under the setup of the turn, lift it into the payoff, and drop it for a moment before the reveal
  (two cues 0.3 s apart). A `rise` effect into the payoff and a `sparkle` or `thud` on the reveal work as a stinger.
- The writer's `delivery` hints (stress, energy) go to the speech model with each line. Kokoro ignores them and the
  build logs that. `pause_before` adds a gap before its line.
- Avoid `calm` with a cold palette unless the film is about deep time: audio energy change is the strongest single
  engagement feature in one large study of edutainment Shorts ([arXiv 2512.21402](https://arxiv.org/html/2512.21402v1)).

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

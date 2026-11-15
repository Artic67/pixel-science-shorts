# Audio

## Narration

| Engine | What | Needs |
|---|---|---|
| `openrouter` (default) | `POST https://openrouter.ai/api/v1/audio/speech`, model `google/gemini-3.8-flash-tts`, voice `Charon`, `response_format: pcm` (24 kHz mono 16-bit), delivery in `instructions` | `OPENROUTER_API_KEY` |
| `kokoro` (fallback) | Kokoro-82M through kokoro-onnx, on the CPU, voice `am_michael` | `psci.py tts-install` (about 340 MB in `~/.pixelsci/models`) |

`--engine auto` (the default of `build`) uses OpenRouter when a key is set, else Kokoro. Model, voice and
instructions are in `formats/preset.json` under `audio.tts`.

Licences of the fallback: kokoro-onnx is MIT, the Kokoro-82M weights are Apache-2.0. The wrapper loads
espeak-ng (GPL-3.0) as a separate library for phonemes. Nothing of it ships in this repository; it is
installed on the user's machine on request.

The key is read from the environment, then from `~/.pixelsci/keys.env`. `scripts/keys.py` sets it
without showing it. It is never printed and never written into a film folder or this repository.
Requests that carry the key do not follow redirects.

Each line becomes `audio/voice/<id>.wav` (48 kHz mono), silence trimmed to a 40 ms pad. `voice.json`
records duration and a hash of the words and settings; unchanged lines are never synthesized twice.
Word timing inside a line is estimated from character position (there is no forced alignment), which is
why lines stay short and numbers get their own caption part.

## Music

`psl/audio/music.py` writes the score from sines and filtered noise: pad, plucked arp, bell melody,
bass, light drums in two moods. It is seeded, so the same film always gets the same music, and a new
`audio.seed` gives a new melody. The arc follows the film: sparse opening, arp and bass from about 10%,
a lift from 42% to 82%, and a last bar on the first chord so the short loops. No note is written under
84 Hz.

Moods: `wonder` 84 bpm major, `night` 72 bpm minor, `bright` 104 bpm with drums, `tense` 96 bpm pulse,
`calm` 66 bpm sevenths.

## Effects

Filtered noise with fades, nothing else: `whoosh`, `tick`, `click`, `thud`, `rumble`, `rise`, `sparkle`,
`rain`, `splash`. No oscillator is involved, so an effect cannot be a beep.

## Mix and master

- Voice in the centre at 0 dB, music bed at -15 dB, effects at -13 dB.
- The bed ducks 9 dB under the voice, opening slightly before each line and closing over 0.35 s.
- 80 Hz high-pass on the master, lookahead limiter, gain to -14 LUFS (EBU R128 measured by ffmpeg),
  true peak at most -1 dB.
- Outputs: `audio/mix.wav`, `audio/stems/voice.wav`, `audio/stems/bed.wav`, `audio/mix_plan.json`,
  `audio/audio_report.json`.

## Detectors (fail the build)

| Detector | Finds | How |
|---|---|---|
| tonal beep | a test tone, stuck oscillator or codec whine | a spectral line 300 Hz to 8 kHz, 20 dB over its third-octave surroundings, flat within 1.5 dB for 0.5 s. Music notes here decay or shimmer, so they pass. |
| voice doubling | the same speech mixed twice | normalized autocorrelation of the voice stem at lags 5 to 300 ms; above 15 ms a peak over 0.3 fails, below that the peak must also be narrow (pitch gives a broad bump) |
| hum | mains hum | a line at 50, 55 or 60 Hz, 12 dB over its neighbours in 60% of 2 s windows |
| schedule | a line mixed twice, missing or overlapping | the mix plan against the timeline |

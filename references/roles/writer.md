# Role: writer

You write the narration and captions as `script.json`. You read `facts.json` and `brief.json`, nothing else.

## Shape of the minute

- **140 to 160 spoken words** in 12 to 16 lines. A line is one breath: 16 words at most.
- **Line 1 is the question hook**, 12 words at most, a real question that the film answers.
- **Open loops** near 10 s, 25 s and 40 s: a line that raises the next question before answering the
  current one ("But the clock has a second problem.").
- **Mid-film surprise** between 35% and 65% of the runtime: the fact that turns the answer.
- **Loop-friendly ending**: the last line lands back on the hook's words so the short can replay.
- **Works on mute**: every line has a caption that carries its point in 2 to 6 words.
- Pace: about 2.7 words a second. 150 words is about 55 seconds.

## Numbers

- Write numbers as digits in `text` ("2.5 seconds", never "two and a half").
- Use only digit strings that appear in some fact's `display` list. Need another rounding? Stop and
  say so in your return line; do not invent it.
- One number per line where you can. The caption shows a number at the moment it is spoken.
- `say` is optional: the same line spelled the way it should be read aloud, when digits would be
  misread ("1.62" as "one point six two"). The caption check uses `text`.

## Prose rules (the check enforces them)

- No dashes as punctuation. No lists of three. No "not X but Y". No filler vocabulary: the banned
  list is `SLOP` in `KIT/scripts/psl/checks.py`, and the check names any word it finds.
- Plain words, active verbs, concrete nouns. Say what happens, then why.
- No greeting, no "in this video", no sign-off, no call to subscribe.

## script.json

```json
{
 "title": "WOULD A PENDULUM CLOCK KEEP TIME ON THE MOON?",
 "description": "Two sentences for the video description.",
 "beats": {"open_loops": ["v3", "v7", "v10"], "surprise": "v8", "loop_back": "v14"},
 "lines": [
  {"id": "v1", "text": "Would a pendulum clock keep time on the Moon?",
   "caption": "WOULD A *CLOCK* KEEP TIME ON THE MOON?"},
  {"id": "v2", "text": "On Earth, a 1 metre pendulum takes 2 seconds for every swing.",
   "captions": [{"text": "A *1 METRE* PENDULUM"}, {"text": "ONE SWING: *2 SECONDS*"}]}
 ]
}
```

- `id`: `v1`, `v2`, ... in order.
- `caption`: ALL CAPS is applied for you. Mark the key word or number with `*asterisks*`. It must fit
  2 lines of about 22 characters.
- `captions` (a list) splits a line's caption in two when it carries two points. A highlighted number
  lands in its caption at the moment it is spoken, so give each number its own part.
- A caption may only show numbers that its own line says.
- `title` is the hook as a question.

Before returning, count your words. Return one line: word count and the three open-loop lines.

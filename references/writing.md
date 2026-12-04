# Writing

Films with `kit_version` 3 (every film `psci.py new` makes) are planned as a story before a word of script exists.
Older films keep the fixed minute described at the end of this file.

## Order of work

1. **Angle** (researcher, in `facts.json`): the object on frame 0, the belief and its inversion, the single most
   counterintuitive true fact (`wow_fact`), the stake, the payoff picture. The topic gate must pass.
2. **Package** (story editor, in `story.json`): title, frame 0, at least 5 hooks of 3 types or more, at least 3 last
   lines. The package is written before the body.
3. **Beat sheet** (story editor): a structure from `formats/structures.json`, the questions in the viewer's head and
   the beat that opens and closes each one.
4. **Script** (writer): every line bound to a beat, with the picture that proves it.
5. **Tighten** (writer, second pass): 10 to 15% fewer words, the same claims.
6. **Cold reads** (cold viewer, fresh each time): one test of the package before the script, two tests of the script
   after it.

## Structures

| Structure | Use it when | Beats in order |
|---|---|---|
| `inversion` | the topic flips a belief about the object | shown inversion (optional), hook and tease, gap and stake, mechanism, turn, complication (optional), payoff, button (optional) |
| `myth_bust` | a common belief is wrong and a test shows it | belief, quick test, but, real test, mechanism, payoff, button |
| `scale_shock` | one number breaks intuition against a familiar reference | object, reference, escalation, breaker, payoff, button |
| `mystery` | a failure whose cause is not the obvious one | event, clues, wrong suspect, real cause, payoff (the fix), button |
| `what_if` | a hypothetical that gets stranger in steps | setup, step 1, step 2, reversal, payoff, button |

Each beat in `formats/structures.json` carries its job, its window (fractions of runtime), the questions it opens or
closes, the picture types that suit it and its number budget. The wow beat sits at 35 to 65% of runtime. The payoff
beat starts at 60 to 85%.

## Rules (each one is checked, or tested by the cold viewer)

1. **Package first.** Line 1 is written with the title, over the picture on frame 0. Frame 0 shows the object large. Line 1 names it
   within 8 words, is 12 words at most and opens one small, specific gap. A question mark is optional; a rhetorical
   question that the title already answers opens nothing. Curiosity needs some prior knowledge and small gaps pull
   harder than huge ones ([Loewenstein via PBS NOVA](https://www.pbs.org/wgbh/nova/article/how-to-stimulate-curiosity/),
   [review](https://pmc.ncbi.nlm.nih.gov/articles/PMC10243256)).
2. **Promise, tease, withhold.** A partial result in the first 5 s (a thread of smoke, a counter starting). The full proof
   no earlier than 60% of runtime. Curious viewers hold attention while the answer is pending
   ([Gruber, Gelman, Ranganath 2014](https://pmc.ncbi.nlm.nih.gov/articles/PMC4252494)).
3. **One live question at all times.** Every beat closes a question or opens the next. No stretch over 8 s with
   nothing open (warning: curiosity debt), except the last 3 s.
4. **Turn, don't add.** At least one line per 12 s carries `"turn": "but"` or `"so"`. Never two procedure lines in a
   row in one beat ("Freeze it...", "Then shave it..."). The "and, but, therefore" rule comes from
   [Randy Olson](https://www.aaas.org/events/aristotle-south-park-abt-framework-new-tool-science-communication).
5. **Misconception first.** Where the topic has a common wrong belief, state it before you correct it. Physics videos
   that raised the misconception first roughly doubled learning ([Muller and Sharma](https://openjournals.library.sydney.edu.au/IISME/article/view/6345)).
6. **The wow fact owns the turn.** The cold viewer must fail to predict it.
7. **Number budget.** At most 6 headline numbers (standard) or 4 (tight): distinct numbers spoken or captioned. Every
   number carries `means`, the comparison or consequence that makes it matter. Prefer one ratio on a linear scale.
8. **Every line has a picture job.** `show` says what the viewer sees that proves the line. A beat change is a shot
   change. Short headline captions are the allowed redundancy ([Mayer and Moreno](https://www.sfu.ca/~jcnesbit/EDUC220/ThinkPaper/MayerMoreno2002.pdf)).
9. **Peak at the end.** The payoff picture is the brightest frame of the film and the one that moves most. At most one line
   of 8 words or fewer after it. People judge an experience by its peak and its end
   ([peak-end rule](https://en.wikipedia.org/wiki/Peak%E2%80%93end_rule)); end right after you deliver
   ([Jenny Hoyos](https://podcast.creatorscience.com/jenny-hoyos/)).
10. **Energy arc.** Delivery and music drop before each reveal and rise into the payoff.
11. **Stake.** Prefer second person or a situation the viewer knows.
12. **Measure.** Structure, hook type, format and experiment go into `out/meta.json` and the analytics sheet.

The evidence behind these rules is graded and mixed; YouTube publishes no ranking weights
([recommendations help](https://support.google.com/youtube/answer/16559651)). Treat them as hypotheses that this
channel tests film by film.

## Formats

| Format | Runtime | Words | Questions | Headline numbers |
|---|---|---|---|---|
| `standard` (default) | 50 to 60 s | 140 to 160 | 3 to 4 | 6 |
| `tight` | 30 to 40 s | 80 to 110 | 2 to 3 | 4 |

`psci.py new <slug> --format tight` writes the format into `brief.json`. Windows scale with runtime. Use
`--experiment "<label>"` for a paired test.

## Titles

At most 40 characters, the object inside the first 35. No colon titles, no "the truth about". A title must not answer
the hook's question.

## Prose rules

These hold for the script and for every doc in this repository. `psci.py check` enforces them on the script;
`tests/test_docs.py` enforces the first, third and fourth on the docs.

1. No dash as punctuation: no em dash, no en dash, no double hyphen. Use a full stop or a comma.
2. No lists of three. Two items or four read as counted; three reads as rhythm.
3. No "not X but Y". Say what it is.
4. No filler vocabulary. The banned list is `SLOP` in `scripts/psl/checks.py`.

Also: active verbs, concrete nouns, one idea per line, numbers as digits.

## Captions

- 2 to 6 words, ALL CAPS by the renderer, one key word or number in `*asterisks*`.
- The caption carries the point of its line for a viewer on mute. It is a headline for the line.
- A number appears in the caption at the moment it is spoken. Split a two-number line with `captions`.
- Aim for 2.0 to 3.5 caption changes per 10 s (warning W4).

## Numbers

- Every number comes from `facts.json` and uses one of that fact's `display` strings.
- Round honestly and say "about" when rounded.
- One unit system per frame. Units in the caption use plain forms: `M/S`, `KM/H`, `SECONDS`, `%`.

## Films before kit_version 3: the minute

A question hook in the first 3 s, open loops near 10, 25 and 40 s, a surprise at 35 to 65%, a last line that lands
on the hook's words. 140 to 160 words. `check_script` and `check_beats` keep enforcing this shape for those films.

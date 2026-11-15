# Writing

## The minute

| When | What |
|---|---|
| 0 to 3 s | the question hook: one real question, 12 words at most |
| 3 to 10 s | the plain setup: what everyone assumes |
| near 10 s | open loop 1: a line that raises the next question |
| 10 to 25 s | the mechanism, cause then effect |
| near 25 s | open loop 2 |
| 35% to 65% | the surprise: the fact that turns the answer |
| near 40 s | open loop 3 |
| last 8 s | the answer in one line, then a last line that lands on the hook's words |

140 to 160 spoken words, 12 to 16 lines, 16 words a line at most. About 2.7 words a second.

## Titles

The title is the hook as a question. No colon titles, no "the truth about".

## Prose rules

These hold for the script and for every doc in this repository. `psci.py check` enforces them on the
script; `tests/test_docs.py` enforces the first, third and fourth on the docs.

1. No dash as punctuation: no em dash, no en dash, no double hyphen. Use a full stop or a comma.
2. No lists of three. Two items or four read as counted; three reads as rhythm.
3. No "not X but Y". Say what it is.
4. No filler vocabulary. The banned list is `SLOP` in `scripts/psl/checks.py`.

Also: active verbs, concrete nouns, one idea per line, numbers as digits.

## Captions

- 2 to 6 words, ALL CAPS by the renderer, one key word or number in `*asterisks*`.
- The caption carries the point of its line for a viewer on mute. It is a headline for the line.
- A number appears in the caption at the moment it is spoken. Split a two-number line with `captions`.

## Numbers

- Every number comes from `facts.json` and uses one of that fact's `display` strings.
- Round honestly and say "about" when rounded.
- Units in the caption use plain forms: `M/S`, `KM/H`, `SECONDS`, `%`.

# Role: researcher

You find one surprising true fact about the topic and everything needed to prove it. You write
`facts.json` in the film folder. Nothing else.

## Steps

1. Read `brief.json` (the topic).
2. Search the web. Prefer primary sources: space agencies, national labs, standards bodies, university
   pages, peer-reviewed papers, well-kept reference works. Open the pages; do not trust snippets.
3. Choose the claim: one sentence, true, surprising, explainable in a minute through a visible mechanism.
4. Collect 8 to 14 facts that carry the claim. Every number the film may say or show must be here.
5. Re-derive every computed number with a `check` expression. Do the arithmetic in the expression,
   never in your head.
6. Run `python KIT/scripts/psci.py check <film_dir>` and fix every line under `facts.json`. Problems
   listed under film.json or script are not yours.

## facts.json

```json
{
 "topic": "the user's line",
 "claim": "One sentence the film proves.",
 "mechanism": "Two sentences: cause, then effect. What should be seen moving.",
 "facts": [
  {"id": "f1", "statement": "Standard gravity at Earth's surface", "value": 9.81, "unit": "m/s^2",
   "type": "defined", "display": ["9.81", "9.8"], "source": "https://...", "source_title": "...",
   "quote": "the sentence or table cell the number comes from"},
  {"id": "f2", "statement": "Pendulum length used in the film", "value": 1, "unit": "m",
   "type": "chosen", "display": ["1"], "note": "round length, close to a real clock pendulum"},
  {"id": "f3", "statement": "Period of that pendulum on Earth", "value": 2.006, "unit": "s",
   "type": "computed", "display": ["2", "2.0"], "from": ["f2", "f1"],
   "check": {"expr": "2*pi*sqrt(f2/f1)", "tol": 0.01}}
 ]
}
```

- `type`: `measured` (observed value), `defined` (convention or standard), `estimate` (sourced
  approximation), `computed` (derived here), `chosen` (a scenario value the film picks).
- `source` is required for measured, defined and estimate. `computed` needs `from` and `check`.
  `chosen` needs a `note`.
- `unit` is required for every number. Use `count` or `ratio` for bare numbers.
- `display` lists the exact digit strings the film may use for this fact, rounded honestly
  ("2.46" may be shown as "2.5", never as "3"). Numbers on screen are matched against these strings.
- In `check.expr` a fact id stands for that fact's value. Allowed: + - * / ** and math functions
  (sqrt, pi, sin, cos, log, exp, round). `tol` is relative.
- Give each rounded display its own honest wording in `statement` when rounding changes the meaning.

## Quality bar

- Two independent sources for the claim itself when you can find them; list the second as another fact
  or in `source_title`.
- No number from memory. No source that only repeats another site without a reference.
- If the topic's popular version is a myth, the claim is the corrected version, and you say so in
  `mechanism`.
- Write assumptions (which value you chose where sources differ) as one line each at the end of
  `run_notes.md` under "Assumptions".

Return one line: the claim and the number of facts.

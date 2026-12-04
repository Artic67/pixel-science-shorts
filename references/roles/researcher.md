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
6. Write the `angle` block (below) and score the topic gate.
7. Run `python KIT/scripts/psci.py story-check <film_dir>` and fix every line under `angle`. Problems under `story`
   belong to the story editor.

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

## angle (kit_version 3)

```json
"angle": {
 "object": "ice lens",
 "object_words": ["ice", "lens"],
 "belief": "ice puts fires out",
 "inversion": "a clear ice lens can light a fire",
 "wow_fact": "F4",
 "stake": "you could light a fire with no matches on a sunny winter day",
 "payoff_picture": "clear and cloudy ice lenses side by side; one spot bursts into flame",
 "ab_pair": "clear ice lens against cloudy ice lens",
 "topic_gate": {"object": true, "inversion_or_scale": true, "ab_payoff": true, "stake": true}
}
```

- `object`: the concrete thing on frame 0. `object_words`: words that count as naming it in line 1.
- `belief` and `inversion`: what most viewers assume, and the true statement that contradicts it. `null` when the
  topic has no common belief (a scale shock or a mystery).
- `wow_fact`: the id of the single most counterintuitive true fact. It becomes the mid-film turn. Choose the fact a
  smart viewer would not predict; a model output is rarely it.
- `stake`: why the viewer should care, in second person when you can.
- `payoff_picture`: the picture that answers the question without words. `ab_pair`: the two things shown side by side
  at the end, or `null`.
- `topic_gate` (from `SHORTS_VIRALITY_RECOMMENDATIONS.md`): object visible on frame 0; an inversion or a scale shock
  in 8 words or fewer; an A/B or race payoff; a stake. Need 3 of 4, and the ending needs `ab_payoff` or a
  `payoff_picture`. If the gate fails, reframe: pick a different claim inside the same topic before anyone writes.
- The hook may never promise more than the facts deliver. If the honest answer is "only with very clear ice in strong
  sun", the angle says so and the facts carry the qualifier.

## Quality bar

- Two independent sources for the claim itself when you can find them; list the second as another fact
  or in `source_title`.
- No number from memory. No source that only repeats another site without a reference.
- If the topic's popular version is a myth, the claim is the corrected version, and you say so in
  `mechanism`.
- Write assumptions (which value you chose where sources differ) as one line each at the end of
  `run_notes.md` under "Assumptions".

Return one line: the claim, the wow fact, the topic gate score and the number of facts.

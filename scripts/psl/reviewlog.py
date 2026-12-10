"""Review history, scene-scoped re-review, flip votes and the fix-loop cap (kit 3.1, references/roles/reviewer.md).

Why (wheel-speed, 2026-12): six fresh reviews on largely unchanged scenes gave 3, 5, 6, 7, 9 and 5 craft items yes.
The reviewer was reliable on meaning errors (a payoff reading backwards, a caption contradicting the picture) and
unreliable on craft items, whose answers flipped on unchanged pixels.

- Meaning items (MEANING) are judged on the whole film every review; one "no" fails.
- Craft items (CRAFT) are answered per scene. A fix round re-reviews only the scenes whose render hash changed and
  their neighbours; answers for unchanged scenes carry over.
- When a craft answer flips on a scene whose hash did not change, a third fresh run on that scene settles it by
  majority. Items that did not flip are not re-run.
- At most MAX_FIX_ROUNDS fix rounds after the first review; a round that does not lower the "no" count on the changed
  scenes ends the loop early.

The log is review/checklist_log.json, version 2: {"version": 2, "reviews": [entry, ...], "legacy": [...]}. An entry:
{"round", "kind" (full, scoped, vote), "pack", "hashes" {scene: hash}, "scope" [scenes looked at], "changed",
"answers" {item: {scene: answer}}, "meaning" {item: answer}, "evidence" {item: text}, "tokens"}."""
import re

CRAFT = ("depth_layers", "light_direction", "rim_or_shadow", "palette_consistency", "grid_consistency",
         "proportion_scale", "label_legibility", "ambient_motion", "camera_cuts", "no_cheap_look", "nearest_reference_scale")
MEANING = ("claim_direction", "caption_picture_agreement", "scale_qualified")
MAX_FIX_ROUNDS = 2
PASS = ("yes", "n/a")


def new_log(old=None):
    """Empty version-2 log; an old {"iterations": [...]} log is kept under "legacy"."""
    if old and old.get("version") == 2:
        return old
    return {"version": 2, "reviews": [], "legacy": (old or {}).get("iterations", [])}


def scene_at(t, scenes):
    """Scene id at time t (s) from pack scenes [{id, t, dur}]."""
    for s in scenes:
        if s["t"] - 1e-6 <= t < s["t"] + s["dur"]:
            return s["id"]
    return scenes[-1]["id"] if scenes and t >= scenes[-1]["t"] else None


def _times(text):
    """Time stamps in an evidence string: '12.5 s', '4-6 s' and '3.0-5.5 s' give their numbers."""
    out = []
    for a, b in re.findall(r"(\d+(?:\.\d+)?)\s*(?:-|to)?\s*(\d+(?:\.\d+)?)?\s*s\b", text or ""):
        out.append(float(a))
        if b:
            out.append(float(b))
    return out


def per_scene(checklist, scenes, scope):
    """-> {item: {scene: answer}} for the scenes in scope. Uses the item's "scenes" map when the reviewer gave one;
    otherwise a yes or n/a covers every scene in scope, and a no is placed on the scenes its evidence and defects
    name by time stamp (every scene in scope when none can be placed)."""
    items = checklist.get("items", {})
    out = {}
    for it in CRAFT:
        row = items.get(it) or {}
        ans = row.get("answer")
        m = {k: v for k, v in (row.get("scenes") or {}).items() if k in scope and v in ("yes", "no", "n/a")}
        if len(m) < len(scope):
            if ans in PASS:
                for s in scope:
                    m.setdefault(s, ans)
            elif ans == "no":
                ts = _times(row.get("evidence", "")) + [float(x["t"]) for x in checklist.get("defects", [])
                                                         if x.get("item") == it and re.match(r"^\d+(\.\d+)?$", str(x.get("t", "")))]
                hit = {scene_at(t, scenes) for t in ts} & set(scope)
                for s in scope:
                    m.setdefault(s, "no" if (s in hit or not hit) else "yes")
        if m:
            out[it] = m
    return out


def meaning(checklist):
    """{item: answer} of the meaning audit; a missing item counts as missing (not a pass)."""
    mm = checklist.get("meaning") or {}
    return {it: (mm.get(it) or {}).get("answer") for it in MEANING}


def scope(prev_hashes, cur, order):
    """Scenes to re-review. prev_hashes: {scene: hash} of everything reviewed so far (latest per scene), cur: the
    current pack's hashes, order: scene ids in film order. -> {"changed", "review", "carry"}. With nothing reviewed yet
    every scene is in review."""
    if not prev_hashes:
        return {"changed": list(order), "review": list(order), "carry": []}
    changed = [s for s in order if prev_hashes.get(s) != cur.get(s)]
    idx = {s: i for i, s in enumerate(order)}
    want = set(changed)
    for s in changed:
        for j in (idx[s] - 1, idx[s] + 1):
            if 0 <= j < len(order):
                want.add(order[j])
    review = [s for s in order if s in want]
    return {"changed": changed, "review": review, "carry": [s for s in order if s not in want]}


def reviewed_hashes(log):
    """{scene: hash at its latest review} over every full or scoped entry."""
    out = {}
    for e in log["reviews"]:
        if e["kind"] in ("full", "scoped"):
            for s in e["scope"]:
                out[s] = e["hashes"].get(s)
    return out


def add(log, checklist, pack, kind, sc=None, tokens=0, new_loop=False):
    """Record one review in the log. pack: the pack.json dict (needs "pack" and "scenes"). kind: full, scoped or vote.
    sc: the scope dict for a scoped review (None: every scene). Returns the entry. A vote entry keeps its round."""
    scenes = pack["scenes"]
    hashes = {s["id"]: s["hash"] for s in scenes}
    order = [s["id"] for s in scenes]
    look = list(checklist.get("scope") or (sc or {}).get("review") or order)
    prev = [e for e in log["reviews"] if e["kind"] != "vote"]
    if kind == "vote":
        rnd = prev[-1]["round"] if prev else 0
    elif new_loop or not prev:
        rnd = 0
    else:
        rnd = prev[-1]["round"] + (1 if prev[-1]["pack"] != pack["pack"] else 0)
    changed = (sc or {}).get("changed") or scope(reviewed_hashes(log), hashes, order)["changed"]
    entry = {"round": rnd, "kind": kind, "pack": pack["pack"], "hashes": hashes, "scope": look, "changed": changed,
             "answers": per_scene(checklist, scenes, look), "meaning": meaning(checklist) if kind != "vote" else {},
             "evidence": {k: (v or {}).get("evidence", "")[:300] for k, v in checklist.get("items", {}).items()},
             "tokens": int(tokens), "loop_start": bool(new_loop)}
    if kind == "vote":
        entry["items"] = sorted(entry["answers"])
    log["reviews"].append(entry)
    return entry


def _loop(log):
    """Entries of the current loop (since the last new_loop mark)."""
    start = 0
    for i, e in enumerate(log["reviews"]):
        if e.get("loop_start"):
            start = i
    return log["reviews"][start:]


def votes_on(log, cur):
    """{(item, scene): [answers on the current hash, oldest first]} over every entry that looked at the scene."""
    got = {}
    for e in log["reviews"]:
        for it, m in e["answers"].items():
            for s, a in m.items():
                if e["hashes"].get(s) == cur.get(s):
                    got.setdefault((it, s), []).append(a)
    return got


def resolve(answers):
    """Answer from the runs on one unchanged scene: one run gives it; two that agree give it; two that disagree give
    'flip' (a vote is due); three or more give the majority of pass against no."""
    if not answers:
        return None
    if len(answers) == 1 or len(set(a in PASS for a in answers)) == 1:
        return answers[-1]
    if len(answers) == 2:
        return "flip"
    n_pass = sum(a in PASS for a in answers)
    return "yes" if n_pass * 2 > len(answers) else "no"


def state(log, pack):
    """Combined review state for the current pack. -> dict: items {item: answer} (yes, no, n/a, pending, flip),
    scenes {item: {scene: answer}}, meaning {item: answer}, votes_due [(item, [scenes])], pending [scenes not reviewed
    at their current hash], flips {item: count of flips over the log}."""
    cur = {s["id"]: s["hash"] for s in pack["scenes"]}
    got = votes_on(log, cur)
    per, due = {}, {}
    for it in CRAFT:
        per[it] = {}
        for s in cur:
            r = resolve(got.get((it, s), []))
            per[it][s] = r or "pending"
            if r == "flip":
                due.setdefault(it, []).append(s)
    items = {}
    for it, m in per.items():
        vals = set(m.values())
        items[it] = ("no" if "no" in vals else "flip" if "flip" in vals else "pending" if "pending" in vals
                     else "yes" if "yes" in vals else "n/a")
    full = [e for e in log["reviews"] if e["kind"] != "vote" and e["pack"] == pack["pack"]]
    mean = full[-1]["meaning"] if full else {it: None for it in MEANING}
    pending = sorted({s for m in per.values() for s, a in m.items() if a == "pending"})
    return {"items": items, "scenes": per, "meaning": mean, "votes_due": sorted(due.items()), "pending": pending,
            "flips": flip_counts(log)}


def flip_counts(log):
    """{item: number of times its answer changed between two runs on the same scene hash}, over the whole log."""
    seen, flips = {}, {it: 0 for it in CRAFT}
    for e in log["reviews"]:
        for it, m in e["answers"].items():
            for s, a in m.items():
                key = (it, s, e["hashes"].get(s))
                if key in seen and (seen[key] in PASS) != (a in PASS):
                    flips[it] = flips.get(it, 0) + 1
                seen[key] = a
    return flips


def green(st):
    """True when every meaning item is yes and every craft item is yes or n/a (nothing pending, no flip open)."""
    return all(st["meaning"].get(it) == "yes" for it in MEANING) and all(a in PASS for a in st["items"].values())


def loop_status(log):
    """-> (action, reason). action: "fix" (another fix round is allowed), "stop" (cap reached or no progress) or
    "done" (green is decided by state(); this only judges the loop). Counts "no" answers on the changed scenes of the
    latest round against the same scenes in the round before."""
    rounds = {}
    for e in _loop(log):
        if e["kind"] != "vote":
            rounds.setdefault(e["round"], []).append(e)
    if not rounds:
        return "fix", "no review yet"
    last = max(rounds)
    if last >= MAX_FIX_ROUNDS:
        return "stop", f"cap reached: {last} fix rounds after the first review (at most {MAX_FIX_ROUNDS})"
    if last == 0:
        return "fix", "first review done; fix round 1 of 2 may run"
    e_now, e_before = rounds[last][-1], rounds[last - 1][-1]
    ch = e_now["changed"]
    n_now = sum(1 for m in e_now["answers"].values() for s, a in m.items() if s in ch and a == "no")
    n_before = sum(1 for m in e_before["answers"].values() for s, a in m.items() if s in ch and a == "no")
    if n_now >= n_before:
        return "stop", f"no progress: round {last} left {n_now} no answers on the changed scenes {ch} (before: {n_before})"
    return "fix", f"round {last}: no answers on changed scenes {n_before} -> {n_now}; fix round {last + 1} of {MAX_FIX_ROUNDS} may run"

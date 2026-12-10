"""Independent reviewer run headless (GRAPHICS_QA_RULES R25; kit 3.1: scoped reviews, flip votes, diagnoses).

run() starts a fresh headless Claude Code session (`claude -p`, prompt on stdin, see headless.py) in the film folder
with only Read, Glob and Write, gives it references/roles/reviewer.md, and lets it write its files. It never sees the
session that built the film. Three modes:

- full: every scene, review/ pack, writes review/checklist.json and review/viewer.json;
- scoped: the scenes in review/scoped/ (changed scenes and their neighbours) for the craft items, the whole-film
  sheets for the meaning audit, writes the same two files with "scope";
- vote: named craft items on named scenes only (review/vote/), writes review/votes/<n>.json.

When the session ends without its files, the note gives the exit code, the last output lines and a diagnosis (auth,
credits, timeout, malformed, crash, permissions). Tokens go to build/usage.json under stage review_fixes.
viewer.claim_match stays the orchestrator's call (it compares understood_claim with facts.claim)."""
import json
from pathlib import Path

from . import headless

KIT = Path(__file__).resolve().parents[2]
TIMEOUT_S = 1200

PROMPT = """You are the independent reviewer of a pixel-art science short. Follow {role} exactly.
Read only: {read} and {bible}. Do not open facts.json, script.json, film.json, run_notes.md or anything under build/.
{scope}
Write review/checklist.json (pack id {pack}) and review/viewer.json (pack id {pack}) as the role file describes,
then stop. Fix nothing."""

READ_FULL = "review/pack.json, review/sheets/, review/keyframes/, review/crops/, review/motion/ (when present)"
READ_SCOPED = ("review/scoped/pack.json, review/scoped/sheets/, review/scoped/keyframes/, review/scoped/crops/, "
               "review/scoped/motion/, and the whole-film sheets review/sheets/ for the meaning audit only")
SCOPE_FULL = "Review every scene listed in review/pack.json. Give each craft item a \"scenes\" map with every scene id."
SCOPE_SCOPED = ("This is a scoped re-review. Answer the 11 craft items for these scenes only: {scenes}, and give each item a "
                "\"scenes\" map with exactly these ids; put \"scope\": {scenes_json} in checklist.json. Run the meaning audit "
                "on the whole film from review/sheets/.")

VOTE_PROMPT = """You are an independent reviewer of a pixel-art science short. Follow the craft checklist in {role}.
Read only: review/vote/pack.json, review/vote/sheets/, review/vote/keyframes/, review/vote/crops/, review/vote/motion/
and {bible}. Do not open facts.json, script.json, film.json, run_notes.md or anything under build/.
Answer only these items: {items}, for only these scenes: {scenes}. Skip the audits, the meaning audit and the viewer
pass. Write review/votes/{name}.json:
{{"pack": "{pack}", "reviewer": "vote", "scope": {scenes_json},
 "items": {{"<item>": {{"answer": "yes|no|n/a", "evidence": "one line with a time stamp", "scenes": {{"<scene>": "yes|no|n/a"}}}}}}}}
then stop. Fix nothing."""


def available():
    """True when a claude CLI can be found (the native exe is preferred over the npm shim)."""
    return headless.find_claude() is not None


def _pack(d):
    p = Path(d) / "review" / "pack.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def stale(film_dir):
    """True when review/checklist.json or review/viewer.json is missing or written for another pack."""
    d = Path(film_dir) / "review"
    pk = _pack(film_dir)
    pack = pk.get("pack") if pk else None
    for name in ("checklist.json", "viewer.json"):
        p = d / name
        if not p.exists() or json.loads(p.read_text(encoding="utf-8")).get("pack") != pack:
            return True
    return False


def prompt(film_dir, scope=None):
    """The reviewer prompt for a full review (scope None) or a scoped one (a list of scene ids)."""
    pk = _pack(film_dir)
    fmt = dict(role=KIT / "references" / "roles" / "reviewer.md", bible=KIT / "references" / "style_bible.md", pack=pk["pack"])
    if scope:
        sc = SCOPE_SCOPED.format(scenes=", ".join(scope), scenes_json=json.dumps(list(scope)))
        return PROMPT.format(read=READ_SCOPED, scope=sc, **fmt)
    return PROMPT.format(read=READ_FULL, scope=SCOPE_FULL, **fmt)


def _record(d, res, who):
    if res.get("tokens"):
        from . import budget
        try:
            budget.record(d, "review_fixes", res["tokens"], who=who)
        except OSError:
            pass


def run(film_dir, log=print, timeout=TIMEOUT_S, scope=None, runner=None):
    """-> (ran, note, tokens). ran is True when the reviewer wrote both files for the current pack. scope: scene ids for
    a scoped review (review/scoped/ must exist, see pack.scoped), None for a full review."""
    d = Path(film_dir).resolve()
    pk = _pack(d)
    if pk is None:
        return False, "no review pack (run build first)", 0
    kw = {"runner": runner} if runner else {}
    log(f"reviewer: starting a fresh headless session on pack {pk['pack']}"
        + (f", scoped to {', '.join(scope)}" if scope else ", full") + f" (timeout {timeout} s)")
    res = headless.run(prompt(d, scope), d, tools="Read,Glob,Write", add_dirs=(KIT / "references",), timeout=timeout, **kw)
    _record(d, res, "reviewer" + (" scoped" if scope else " full"))
    if res["diagnosis"] == "missing":
        return False, "reviewer unavailable: " + res["hint"], 0
    if stale(d):
        return False, "reviewer unavailable: " + headless.explain(res, False, "the reviewer session"), res["tokens"]
    if not res["ok"]:
        return False, "reviewer unavailable: " + headless.explain(res, True, "the reviewer session"), res["tokens"]
    return True, f"independent reviewer ran (headless claude, {res['tokens']} tokens) on pack {pk['pack']}", res["tokens"]


def vote(film_dir, items, scenes, name, log=print, timeout=TIMEOUT_S, runner=None):
    """Third fresh run on flipped items: only `items` on `scenes`, from review/vote/ (built here). -> (checklist dict or
    None, note, tokens)."""
    from . import pack as P
    d = Path(film_dir).resolve()
    pk = _pack(d)
    P.scoped(d, scenes, name="vote")
    (d / "review" / "votes").mkdir(exist_ok=True)
    out = d / "review" / "votes" / f"{name}.json"
    if out.exists():
        out.unlink()
    text = VOTE_PROMPT.format(role=KIT / "references" / "roles" / "reviewer.md", bible=KIT / "references" / "style_bible.md",
                              items=", ".join(items), scenes=", ".join(scenes), scenes_json=json.dumps(list(scenes)),
                              name=name, pack=pk["pack"])
    log(f"reviewer vote: {', '.join(items)} on {', '.join(scenes)}")
    kw = {"runner": runner} if runner else {}
    res = headless.run(text, d, tools="Read,Glob,Write", add_dirs=(KIT / "references",), timeout=timeout, **kw)
    _record(d, res, "reviewer vote")
    if out.exists():
        try:
            doc = json.loads(out.read_text(encoding="utf-8"))
            if doc.get("pack") == pk["pack"]:
                return doc, f"vote ran ({res['tokens']} tokens)", res["tokens"]
        except json.JSONDecodeError:
            pass
    return None, headless.explain(res, False, "the vote session"), res["tokens"]

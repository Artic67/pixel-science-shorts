"""Token budget of a film (kit 3.1): what each stage spent against its share, and the level that limits fix rounds.

Records live in `build/usage.json` under "tokens": one row per subagent or headless call, {"stage", "who", "tokens",
"estimate", "t"}. Headless calls (reviewer, cold viewer) record what `claude -p --output-format json` reports. Task
subagents are recorded by the orchestrator with `psci.py usage <film> --stage S --tokens N` (with --estimate when the
tool reported nothing). The budget is brief.json "budget_tokens" with "budget_shares", defaults in formats/preset.json
("budget").

Levels: ok below 80% of the total; "meaning_only" from 80% (fix rounds may only fix meaning items); "stop" at 100% (no
more fix rounds: the open items go to run_notes.md and the owner decides). Why (wheel-speed, 2026-12): about 2.5M tokens
against 500K, 70% of it in art and animation fix passes resumed with their whole context, and nothing stopped the run."""
import json
import time
from pathlib import Path

STAGES = ("research", "story", "script", "storyboard", "motion", "sound", "review_fixes")
WARN, STOP = 0.8, 1.0


def defaults(fmt="standard"):
    """(total, shares) from formats/preset.json "budget" for the named format."""
    from . import preset
    b = preset().get("budget") or {}
    total = int((b.get("tokens") or {}).get(fmt) or (b.get("tokens") or {}).get("standard") or 500000)
    return total, dict(b.get("shares") or {})


def _read(p, default):
    p = Path(p)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def plan(film_dir):
    """-> (total, shares) for the film: brief.json values, else the preset defaults for its format."""
    brief = _read(Path(film_dir) / "brief.json", {})
    total, shares = defaults(brief.get("format") or "standard")
    total = int(brief.get("budget_tokens") or total)
    shares = {**shares, **(brief.get("budget_shares") or {})}
    return total, shares


def record(film_dir, stage, tokens, who="", estimate=False, note=""):
    """Append one usage row to build/usage.json. stage must be one of STAGES. Returns the row."""
    if stage not in STAGES:
        raise ValueError(f"stage must be one of {STAGES}, got {stage!r}")
    p = Path(film_dir) / "build" / "usage.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    doc = _read(p, {"builds": []})
    row = {"stage": stage, "who": who, "tokens": int(tokens), "estimate": bool(estimate),
           "t": time.strftime("%Y-%m-%d %H:%M"), **({"note": note} if note else {})}
    doc.setdefault("tokens", []).append(row)
    p.write_text(json.dumps(doc, indent=1), encoding="utf-8")
    return row


def report(film_dir):
    """-> dict: total budget, spent, share of the total, level (ok, meaning_only, stop), per stage rows
    (stage, spent, share tokens, estimated tokens, calls) and render statistics from the builds."""
    total, shares = plan(film_dir)
    doc = _read(Path(film_dir) / "build" / "usage.json", {"builds": []})
    rows = []
    for st in STAGES:
        recs = [r for r in doc.get("tokens", []) if r["stage"] == st]
        spent = sum(r["tokens"] for r in recs)
        rows.append({"stage": st, "spent": spent, "share": int(total * float(shares.get(st, 0))),
                     "estimated": sum(r["tokens"] for r in recs if r.get("estimate")), "calls": len(recs)})
    spent = sum(r["spent"] for r in rows)
    frac = spent / total if total else 0.0
    level = "stop" if frac >= STOP else "meaning_only" if frac >= WARN else "ok"
    builds = doc.get("builds", [])
    n_sc = max([len(b.get("rendered", [])) + len(b.get("reused", [])) for b in builds] or [0])
    renders = {"builds": len(builds), "scene_renders": sum(len(b.get("rendered", [])) for b in builds),
               "full_rerenders": sum(1 for b in builds if n_sc and len(b.get("rendered", [])) == n_sc), "scenes": n_sc}
    return {"total": total, "spent": spent, "frac": frac, "level": level, "rows": rows, "renders": renders}


def line(rep):
    """One summary line for build and budget output."""
    msg = {"ok": "ok", "meaning_only": "80% reached: fix rounds may only fix meaning items",
           "stop": "100% reached: stop fixing, write the open items to run_notes.md and report"}[rep["level"]]
    return f"budget: {rep['spent']:,} of {rep['total']:,} tokens ({rep['frac']:.0%}); {msg}"

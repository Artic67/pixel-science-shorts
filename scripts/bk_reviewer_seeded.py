#!/usr/bin/env python3
"""Seeded-defect test of the independent reviewer (kit 3.1), in the style of bk_calibrate_cold.py.

  python scripts/bk_reviewer_seeded.py seed  <clean_film> <spec.json> <seeded_film>   copy the film and apply the edits
  python scripts/bk_reviewer_seeded.py run   <film> --tag clean|seeded [--n 3]        n fresh full reviews, kept per run
  python scripts/bk_reviewer_seeded.py score <clean_film> <seeded_film> <spec.json> [--out docs/reviewer_seeded_test.md]

The spec lists defects that no gate catches, each applied through JSON edits (film.json, script.json):
  {"defects": [{"id": "typo", "what": "...", "scene": "s3", "t": [7.3, 9.3], "meaning": false,
                "items": ["label_legibility"], "match": ["SNEDS"],
                "edits": [{"file": "script.json", "find": "TOOTH SENDS", "replace": "TOOTH SNEDS"}]}]}
An edit is a literal find and replace in the named file (it must occur exactly once). After seeding, build the seeded
film with psci.py build; a gate that fails names a defect a gate catches, which is then swapped for another one.

Scoring. A run finds a defect when its checklist, audits, defects or viewer confusions quote one of the defect's
"match" words, or when one of the defect's items is answered no for the defect's scene with a time stamp inside the
defect's window (0.5 s slack). Recall is runs that found it out of runs. False alarms are the no answers (craft items
and meaning items) on the clean pack, per run. The flip rate is the share of (item, scene) answers that are not the same
in every run on one pack. Runs are kept in <film>/review/seeded_runs/<tag>_<k>/."""
import argparse
import json
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from psl import reviewer, reviewlog  # noqa: E402


def seed(clean, spec, out):
    """Copy the clean film (without build caches of other packs) and apply every defect's edits. -> edits applied."""
    clean, out = Path(clean), Path(out)
    if out.exists():
        raise SystemExit(f"{out} exists; remove it first")
    shutil.copytree(clean, out, ignore=shutil.ignore_patterns("out", "seeded_runs", "rounds"))
    n = 0
    for d in json.loads(Path(spec).read_text(encoding="utf-8"))["defects"]:
        for e in d["edits"]:
            p = out / e["file"]
            s = p.read_text(encoding="utf-8")
            if s.count(e["find"]) != 1:
                raise SystemExit(f"{d['id']}: '{e['find']}' occurs {s.count(e['find'])} times in {e['file']}, not once")
            p.write_text(s.replace(e["find"], e["replace"]), encoding="utf-8")
            n += 1
    return n


def run(film, tag, n=3, log=print):
    """n fresh full reviews of the film's current pack; each run's files go to review/seeded_runs/<tag>_<k>/."""
    film = Path(film)
    base = film / "review" / "seeded_runs"
    base.mkdir(parents=True, exist_ok=True)
    done = []
    for k in range(1, n + 1):
        dest = base / f"{tag}_{k}"
        if (dest / "checklist.json").exists():
            done.append(dest)
            continue
        for name in ("checklist.json", "viewer.json"):
            (film / "review" / name).unlink(missing_ok=True)
        ran, note, tok = reviewer.run(film, log=log)
        log(f"{tag} run {k}: {note}")
        if not ran:
            break
        dest.mkdir(exist_ok=True)
        for name in ("checklist.json", "viewer.json"):
            shutil.copy(film / "review" / name, dest / name)
        (dest / "tokens.json").write_text(json.dumps({"tokens": tok}), encoding="utf-8")
        done.append(dest)
    return done


def _runs(film, tag):
    base = Path(film) / "review" / "seeded_runs"
    out = []
    for d in sorted(base.glob(f"{tag}_*")):
        if (d / "checklist.json").exists():
            cl = json.loads((d / "checklist.json").read_text(encoding="utf-8"))
            v = json.loads((d / "viewer.json").read_text(encoding="utf-8")) if (d / "viewer.json").exists() else {}
            tok = json.loads((d / "tokens.json").read_text(encoding="utf-8")).get("tokens", 0) if (d / "tokens.json").exists() else 0
            out.append((cl, v, tok))
    return out


def _text(cl, v):
    return json.dumps([cl.get("items"), cl.get("meaning"), cl.get("audits"), cl.get("defects"), v.get("confusions")]).upper()


def found(defect, cl, v, scenes):
    """Did one run find this defect? (match word quoted, or an expected item answered no in its scene and window)."""
    txt = _text(cl, v)
    if any(m.upper() in txt for m in defect.get("match", [])):
        return True
    a, b = defect["t"]
    for it in defect.get("items", []):
        row = (cl.get("items") or {}).get(it) or (cl.get("meaning") or {}).get(it) or {}
        if row.get("answer") != "no":
            continue
        per = row.get("scenes") or {}
        if per and per.get(defect["scene"]) not in (None, "no"):
            continue
        texts = [row.get("evidence", "")] + [x.get("what", "") + f" {x.get('t', '')} s" for x in cl.get("defects", []) if x.get("item") == it]
        for t in reviewlog._times(" ".join(texts)):
            if a - 0.5 <= t <= b + 0.5:
                return True
    return False


def flip_rate(runs, scenes):
    """Share of (item, scene) answers that differ between runs on one pack; per item and overall."""
    ids = [s["id"] for s in scenes]
    per = [reviewlog.per_scene(cl, scenes, ids) for cl, _, _ in runs]
    out, tot, flips = {}, 0, 0
    for it in reviewlog.CRAFT:
        f = n = 0
        for s in ids:
            vals = {m.get(it, {}).get(s) in reviewlog.PASS for m in per}
            n += 1
            f += len(vals) > 1
        out[it] = f / n if n else 0.0
        tot, flips = tot + n, flips + f
    return out, (flips / tot if tot else 0.0)


def false_alarms(runs):
    """No answers per clean run: craft items and meaning items."""
    rows = []
    for cl, v, _ in runs:
        craft = [it for it in reviewlog.CRAFT if (cl.get("items", {}).get(it) or {}).get("answer") == "no"]
        mean = [it for it in reviewlog.MEANING if (cl.get("meaning", {}).get(it) or {}).get("answer") == "no"]
        rows.append({"craft_no": craft, "meaning_no": mean, "verdict": v.get("verdict")})
    return rows


def score(clean, seeded, spec, out=None):
    spec_d = json.loads(Path(spec).read_text(encoding="utf-8"))
    pk = json.loads((Path(seeded) / "review" / "pack.json").read_text(encoding="utf-8"))
    scenes = pk["scenes"]
    sr, cr = _runs(seeded, "seeded"), _runs(clean, "clean")
    rec = [{"id": d["id"], "what": d["what"], "meaning": d.get("meaning", False),
            "hits": sum(found(d, cl, v, scenes) for cl, v, _ in sr), "runs": len(sr)} for d in spec_d["defects"]]
    fa = false_alarms(cr)
    fr_s, fr_s_all = flip_rate(sr, scenes) if len(sr) > 1 else ({}, None)
    fr_c, fr_c_all = flip_rate(cr, scenes) if len(cr) > 1 else ({}, None)
    res = {"recall": rec, "false_alarms": fa, "flip_seeded": fr_s, "flip_seeded_all": fr_s_all,
           "flip_clean": fr_c, "flip_clean_all": fr_c_all,
           "tokens": {"seeded": [t for _, _, t in sr], "clean": [t for _, _, t in cr]}}
    if out:
        Path(out).with_suffix(".json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("seed")
    p.add_argument("clean")
    p.add_argument("spec")
    p.add_argument("out")
    p = sub.add_parser("run")
    p.add_argument("film")
    p.add_argument("--tag", required=True)
    p.add_argument("--n", type=int, default=3)
    p = sub.add_parser("score")
    p.add_argument("clean")
    p.add_argument("seeded")
    p.add_argument("spec")
    p.add_argument("--out", default=None)
    a = ap.parse_args()
    if a.cmd == "seed":
        print(f"{seed(a.clean, a.spec, a.out)} edits applied in {a.out}; next: psci.py build {a.out}")
    elif a.cmd == "run":
        print(f"{len(run(a.film, a.tag, a.n))} runs kept")
    else:
        print(json.dumps(score(a.clean, a.seeded, a.spec, a.out), indent=1))


if __name__ == "__main__":
    main()

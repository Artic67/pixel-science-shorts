"""Validate review JSON files against review_schema.json.

Usage: python -P vision_validate.py REVIEWS_DIR
"""
import json, sys
from pathlib import Path

import jsonschema

schema = json.loads((Path(__file__).parent / "review_schema.json").read_text())
v = jsonschema.Draft202012Validator(schema)
bad = 0
for p in sorted(Path(sys.argv[1]).glob("v*.json")):
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except Exception as e:
        print(p.name, "PARSE", e); bad += 1; continue
    errs = sorted(v.iter_errors(d), key=lambda e: list(e.path))
    exp = p.stem.split("_")[0]
    if d.get("id") != exp:
        errs.append(f"id {d.get('id')} != {exp}")
    print(p.name, "ok" if not errs else "INVALID: " + "; ".join(
        (f"{'/'.join(map(str, e.path))}: {e.message[:120]}" if hasattr(e, "path") else str(e)) for e in errs[:5]))
    bad += bool(errs)
sys.exit(1 if bad else 0)

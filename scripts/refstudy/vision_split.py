"""Split a paired review file (JSON array) into one file per id. Usage: python -P vision_split.py PAIR.json [--suffix _r2]"""
import json, sys
from pathlib import Path

p = Path(sys.argv[1]); suffix = sys.argv[3] if len(sys.argv) > 3 and sys.argv[2] == "--suffix" else ""
for obj in json.loads(p.read_text(encoding="utf-8")):
    out = p.parent / f"{obj['id']}{suffix}.json"
    out.write_text(json.dumps(obj, indent=1, ensure_ascii=False), encoding="utf-8")
    print(out.name)

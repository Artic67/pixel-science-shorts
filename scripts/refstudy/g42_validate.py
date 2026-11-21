"""Validate G42 on the cloud-weight pre-revision draft and the final cut (phase 4).

Usage: python g42_validate.py --film E:/ClaudeVideo/films/cloud-weight --out g42_validation.json

The draft's film.json is gone (film folders are not in git). Its evidence is rebuilt from what survives:
- s5 (person and cube): size records from the draft-era cache entry s5-9f241e07528125 (rendered before the draft at
  13:24); drawn sizes measured by hand on its frame 30 at the logical 270x480 size: person 239 px tall, head 44 px
  (crown to chin), cube 151 px tall and 75 px wide, ground at y 455, ruler 150 px per metre.
- s7 (falling drop): the draft's own cache entry s7-165ed8bfa2a52b (13:24), unchanged.
- microscope shot: no cache entry survives; measured on the draft mp4 at 36.0 s: the "20 uM" bar spans 47.5 px, the
  droplets 16 to 23 px (median 19 px). Rebuilt as one synthetic record and one bar.
The final cut: build/film.resolved.json and the cache entries named in build/render_log.json, as delivered.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from psl.scalegate import g42  # noqa: E402


def load_meta(path):
    return json.loads(bytes(np.load(path)["meta"]).decode())


def draft(film_dir):
    c = Path(film_dir) / "build" / "cache"
    s5 = load_meta(c / "s5-9f241e07528125.npz")
    s5["sizes"] = [dict(r) for r in s5["sizes"]]
    for r in s5["sizes"]:
        if r["name"] == "person":
            r["drawn"] = 239.0
        if r["name"] == "CUBIC METRE":
            r["drawn"] = 151.0
    s5["sizes"] += [{"name": "person", "part": "head", "meters": 0.23, "px": None, "plane": "main", "symbol": False, "drawn": 44.0},
                    {"name": "CUBIC METRE", "axis": "w", "meters": 1.0, "px": None, "plane": "main", "symbol": False, "drawn": 75.0}]
    s5["ruler_ppm"] = 150.0
    s7 = load_meta(c / "s7-165ed8bfa2a52b.npz")
    micro = {"sizes": [{"name": "droplet", "meters": 2e-5, "px": None, "plane": "micro", "symbol": False, "drawn": 19.0}],
             "kinds": ["droplet"], "scale_bars": [{"label_m": 2e-5, "px": 47.5, "names": "droplet"}]}
    return {"s5": s5, "s7": s7, "micro": micro}, {"scenes": []}


def final(film_dir):
    b = Path(film_dir) / "build"
    film = json.loads((b / "film.resolved.json").read_text(encoding="utf-8"))
    keys = json.loads((b / "render_log.json").read_text(encoding="utf-8"))["keys"]
    return {sid: load_meta(b / "cache" / name) for sid, name in keys.items()}, film


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--film", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = {}
    for name, fn in (("draft", draft), ("final", final)):
        metas, film = fn(a.film)
        r = g42(metas, film)
        out[name] = r
        print(f"== {name}: {'pass' if r['ok'] else 'FAIL'}")
        for p in r["problems"]:
            print("  problem:", p)
        for f in r["flags"]:
            print("  flag:", f)
        for row in r["rows"]:
            print("  row:", row)
    Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()

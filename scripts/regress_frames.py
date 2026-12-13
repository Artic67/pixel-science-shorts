"""Regression hero frames: render every scene of a built film at 60% of its duration and compare two sets.

  python scripts/regress_frames.py render <film_dir> <tag>          -> <film_dir>/out_regress/<tag>/<scene>.png
  python scripts/regress_frames.py compare <film_dir> <tag_a> <tag_b>  -> table, exit 1 on any failing pair

Frames come from build/film.resolved.json (the spec of the last build), drawn by the archetypes alone at the film's
logical resolution and scaled to 540 px wide with nearest neighbour. A film folder's local_archetypes/ are registered first
(archetypes.load_local; an old local_psci.py wrapper is imported when there is no such folder).

Pass rule (consolidation brief, section 6): mean absolute difference at most 2 levels of 255, and no 16 x 16 px
block (on the 540 px frame) whose mean difference exceeds 30 levels. Never writes to out/."""
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for p in (str(HERE), str(ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

MEAN_MAX = 2.0
BLOCK = 16
BLOCK_MAX = 30.0
WIDTH = 540
AT = 0.60


def _load_local(film_dir):
    if (Path(film_dir) / "local_archetypes").is_dir():          # kit 3.1: the kit registers film-local archetypes itself
        import archetypes
        archetypes.load_local(film_dir)
        return
    lp = Path(film_dir) / "local_psci.py"
    if lp.exists():
        sys.path.insert(0, str(Path(film_dir).resolve()))
        spec = importlib.util.spec_from_file_location("local_psci", lp)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["local_psci"] = mod
        spec.loader.exec_module(mod)


def render(film_dir, tag, scenes=None):
    film_dir = Path(film_dir)
    _load_local(film_dir)
    import archetypes
    from archetypes import build_scene
    from psl import refkit
    from psl.palette import Palette, grade
    pal = Palette()
    res = json.loads((film_dir / "build" / "film.resolved.json").read_text(encoding="utf-8"))
    out = film_dir / "out_regress" / tag
    out.mkdir(parents=True, exist_ok=True)
    reg = archetypes.load()
    done = []
    for s in res["scenes"]:
        if scenes and s["id"] not in scenes:
            continue
        s = refkit.preset_scene(res, s, reg.get(s["archetype"]))
        sc = build_scene(s, pal, 1, 24)
        f = min(sc.frames - 1, int(round(AT * s["dur"] * 24)))
        img = pal.rgb[pal.quantize(grade(sc.render(f), {}))].astype(np.uint8)
        h, w = img.shape[:2]
        im = Image.fromarray(img).resize((WIDTH, round(h * WIDTH / w)), Image.NEAREST)
        im.save(out / f"{s['id']}.png")
        done.append(s["id"])
    return out, done


def diff_pair(a, b):
    a = np.asarray(Image.open(a).convert("RGB"), np.float32)
    b = np.asarray(Image.open(b).convert("RGB"), np.float32)
    if a.shape != b.shape:
        return {"mean": 255.0, "block": 255.0, "ok": False, "note": f"size {a.shape} vs {b.shape}"}
    d = np.abs(a - b).mean(2)
    H, W = d.shape
    hh, ww = H - H % BLOCK, W - W % BLOCK
    blocks = d[:hh, :ww].reshape(hh // BLOCK, BLOCK, ww // BLOCK, BLOCK).mean((1, 3))
    m, bm = float(d.mean()), float(blocks.max())
    return {"mean": round(m, 3), "block": round(bm, 1), "ok": m <= MEAN_MAX and bm <= BLOCK_MAX}


def compare(film_dir, ta, tb):
    base = Path(film_dir) / "out_regress"
    rows = []
    for pa in sorted((base / ta).glob("*.png"), key=lambda p: int("".join(c for c in p.stem if c.isdigit()) or 0)):
        pb = base / tb / pa.name
        r = diff_pair(pa, pb) if pb.exists() else {"mean": None, "block": None, "ok": False, "note": "missing"}
        rows.append((pa.stem, r))
    return rows


def main():
    cmd = sys.argv[1]
    if cmd == "render":
        out, done = render(sys.argv[2], sys.argv[3], sys.argv[4:] or None)
        print(f"{len(done)} frames -> {out}")
    elif cmd == "compare":
        rows = compare(sys.argv[2], sys.argv[3], sys.argv[4])
        bad = 0
        for sid, r in rows:
            bad += not r["ok"]
            print(f"{Path(sys.argv[2]).name} {sid}: mean {r['mean']} block16 {r['block']} {'pass' if r['ok'] else 'FAIL'} {r.get('note', '')}")
        sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()

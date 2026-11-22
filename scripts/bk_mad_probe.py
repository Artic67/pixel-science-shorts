"""bk_mad_probe: per-frame mean abs luma difference (clean frames) between two film times. Usage: FILM_DIR t0 t1"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
from psl import render, read_json, gates as G
d = Path(sys.argv[1]); b = d / "build"
res = read_json(b / "film.resolved.json"); tl = read_json(b / "timeline.json")
paths, _ = render.render_film(res, b, log=lambda *_: None)
c = G.Ctx(res, tl, paths, d)
dd = G._mad_series(c)
f0, f1 = int(float(sys.argv[2]) * c.fps), int(float(sys.argv[3]) * c.fps)
print("cuts", [x for x in c.cuts if f0 <= x <= f1])
print([(f, round(float(dd[f]), 2)) for f in range(f0, f1)])

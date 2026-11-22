"""bk_band_probe: colours in the caption band of the clean frame at given film times. Usage: FILM_DIR t1 t2 ..."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
from psl import render, read_json
from psl.palette import Palette
d = Path(sys.argv[1]); b = d / "build"
res = read_json(b / "film.resolved.json"); tl = read_json(b / "timeline.json")
paths, _ = render.render_film(res, b, log=lambda *_: None)
pal = Palette()
names = {v: k for k, v in pal.index.items()}
for t in map(float, sys.argv[2:]):
    s = [x for x in tl["scenes"] if x["t"] <= t][-1]
    fr, meta = render.load_scene(paths[s["id"]])
    f = int(round((t - s["t"]) * tl["fps"]))
    z = fr[f, 37:83]
    print(s["id"], t, "grade", meta.get("grade"))
    for y in range(0, 46, 3):
        u, c = np.unique(z[y], return_counts=True)
        print("  row", 37 + y, [(names.get(int(i), i), int(n)) for i, n in zip(u, c)][:6])

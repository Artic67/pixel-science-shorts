"""bk_look_compare: render one or more scenes of a built film twice, once as built and once with param overrides, and
write a side-by-side sheet (built on the left) at a few times. Usage:
python scripts/bk_look_compare.py FILM_DIR OUT.png --scenes s4:0.9,0.97 s5:0.1,0.3,0.6,0.9 --right zoom_look=p4
--left / --right: param overrides (key=value) for each side; times are fractions of each scene."""
import argparse
import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
from PIL import Image, ImageDraw

from psl import read_json, render
from psl.font import draw_text, font
from psl.palette import Palette


def _ov(items):
    out = {}
    for kv in items or []:
        k, v = kv.split("=", 1)
        try:
            v = json.loads(v)
        except ValueError:
            pass
        out[k] = v
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("film")
    ap.add_argument("out")
    ap.add_argument("--scenes", nargs="+", required=True)
    ap.add_argument("--left", nargs="*", default=[])
    ap.add_argument("--right", nargs="*", default=[])
    ap.add_argument("--labels", nargs=2, default=["LEFT", "RIGHT"])
    a = ap.parse_args()
    d = Path(a.film)
    res = read_json(d / "build" / "film.resolved.json")
    tl = read_json(d / "build" / "timeline.json")
    t0s = {s["id"]: s["t"] for s in tl["scenes"]}
    pal = Palette()
    rows = []
    for item in a.scenes:
        sid, fr = item.split(":")
        sc = next(s for s in res["scenes"] if s["id"] == sid)
        sides = []
        for ov in (_ov(a.left), _ov(a.right)):
            s2 = copy.deepcopy(sc)
            s2.setdefault("params", {}).update(ov)
            frames, _ = render.render_scene(s2, res)
            sides.append(frames)
        for f_ in fr.split(","):
            f = min(len(sides[0]) - 1, int(round(float(f_) * (len(sides[0]) - 1))))
            rows.append((sid, round(t0s[sid] + f / 24, 2), [pal.rgb[x[f]] for x in sides]))
    W, H, g = 270, 480, 8
    sheet = np.full((len(rows) * (H + 24) + 30, 2 * W + 3 * g, 3), 20, np.uint8)
    fnt = font("label8")
    draw_text(sheet, a.labels[0], g, 8, (237, 228, 221), fnt)
    draw_text(sheet, a.labels[1], 2 * g + W, 8, (237, 228, 221), fnt)
    for i, (sid, t, imgs) in enumerate(rows):
        y = 30 + i * (H + 24)
        draw_text(sheet, f"{sid} {t:.2f} S", g, y, (243, 189, 116), fnt)
        for j, im in enumerate(imgs):
            sheet[y + 12:y + 12 + H, g + j * (W + g):g + j * (W + g) + W] = im[..., :3]
    big = Image.fromarray(sheet).resize((sheet.shape[1] * 2, sheet.shape[0] * 2), Image.NEAREST)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    big.save(a.out)
    print(a.out, big.size)


if __name__ == "__main__":
    main()

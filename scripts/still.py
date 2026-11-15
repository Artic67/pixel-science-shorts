#!/usr/bin/env python3
"""Render stills of one scene for a quick look (no cache, no audio).

  python scripts/still.py <archetype> [--params '{"tod": "night"}'] [--camera wide_push] [--dur 6]
                          [--t 0,3,5.9] [--out stills/] [--scale 2] [--caption "TEXT WITH *KEY* WORD"]
  python scripts/still.py --film film.json --scene s3 --t 1.5

Writes <out>/<archetype>_<t>.png, upscaled with nearest neighbour, and prints the scene summary.
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

from archetypes import build_scene  # noqa: E402
from psl.palette import Palette, grade  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("archetype", nargs="?")
    ap.add_argument("--params", default="{}")
    ap.add_argument("--camera")
    ap.add_argument("--dur", type=float, default=6.0)
    ap.add_argument("--t", default="0,3")
    ap.add_argument("--out", default="stills")
    ap.add_argument("--scale", type=int, default=2)
    ap.add_argument("--caption")
    ap.add_argument("--film")
    ap.add_argument("--scene")
    ap.add_argument("--annotations", default="[]")
    ap.add_argument("--sheet", action="store_true", help="also write one side-by-side sheet of all times")
    a = ap.parse_args()
    pal = Palette()
    seed = 0
    if a.film:
        film = json.loads(Path(a.film).read_text(encoding="utf-8"))
        spec = next(s for s in film["scenes"] if s["id"] == a.scene)
        seed = film.get("seed", 0)
        spec.setdefault("dur", a.dur)
    else:
        spec = {"id": "still", "archetype": a.archetype, "dur": a.dur, "params": json.loads(a.params),
                "annotations": json.loads(a.annotations)}
        if a.camera:
            spec["camera"] = {"setup": a.camera}
    t0 = time.time()
    sc = build_scene(spec, pal, seed)
    built = time.time() - t0
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    ims = []
    for ts in a.t.split(","):
        t = float(ts)
        t1 = time.time()
        frame = sc.render(int(round(t * sc.fps)))
        idx = pal.quantize(grade(frame, spec.get("grade")))
        dt = time.time() - t1
        if a.caption:
            from psl.captions import draw_caption
            idx = draw_caption(idx, pal, a.caption)
        rgb = pal.to_rgb(idx)
        im = Image.fromarray(rgb).resize((sc.W * a.scale, sc.H * a.scale), Image.NEAREST)
        p = out / f"{spec['archetype']}_{ts}.png"
        im.save(p)
        ims.append(im)
        L = rgb.astype(np.float32) @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
        print(f"{p}  frame {dt * 1000:.0f} ms  mean luma {L.mean():.0f}  centre {L[144:336, 81:189].mean():.0f}")
    if a.sheet and len(ims) > 1:
        sheet = Image.new("RGB", (sum(i.width for i in ims) + 6 * (len(ims) - 1), ims[0].height), (0, 0, 0))
        x = 0
        for im in ims:
            sheet.paste(im, (x, 0))
            x += im.width + 6
        sheet.save(out / f"{spec['archetype']}_sheet.png")
    d = sc.describe()
    print(f"build {built:.2f} s  layers {d['depth_layers']}  lights {d['lights']}  particles {d['particles']}  kinds {len(d['kinds'])}")


if __name__ == "__main__":
    main()

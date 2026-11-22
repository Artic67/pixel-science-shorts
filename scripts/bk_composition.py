"""bk_composition: adjacent-scene composition check on frames of the final render. For each scene, the frame at 60%
of its span (clean of captions) gives a 9x16 luma layout and the subject box; two scenes share a composition when the
layouts correlate above 0.85 and the subject boxes overlap (IoU) above 0.6. Writes a strip of keyframes and pair images.
Usage: python scripts/bk_composition.py FILM_DIR OUT_DIR [--pair s2 s9]"""
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
from PIL import Image
from psl import render, read_json
from psl.palette import Palette

LUMA = np.array([0.2126, 0.7152, 0.0722], np.float32)


def layout(rgb):
    L = rgb.astype(np.float32) @ LUMA
    L = L[100:]                                            # below the caption rows
    h, w = L.shape
    g = L[:h // 16 * 16, :w // 9 * 9].reshape(16, h // 16, 9, w // 9).mean((1, 3))
    return (g - g.mean()) / (g.std() + 1e-6)


def iou(a, b):
    x0, y0, x1, y1 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    i = max(0, x1 - x0) * max(0, y1 - y0)
    u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - i
    return i / u if u > 0 else 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("film"); ap.add_argument("out"); ap.add_argument("--pair", nargs=2, action="append", default=[])
    a = ap.parse_args()
    d, out = Path(a.film), Path(a.out); out.mkdir(parents=True, exist_ok=True)
    res = read_json(d / "build" / "film.resolved.json"); tl = read_json(d / "build" / "timeline.json")
    paths, _ = render.render_film(res, d / "build", log=lambda *_: None)
    pal = Palette()
    keys = {}
    for s in tl["scenes"]:
        fr, meta = render.load_scene(paths[s["id"]])
        k = int((s["frames"] - 1) * 0.6)
        sub = meta["subject"][min(k, len(meta["subject"]) - 1)] if meta.get("subject") else (0, 0, 270, 480)
        keys[s["id"]] = (pal.rgb[fr[k]], tuple(sub))
    ids = [s["id"] for s in tl["scenes"]]
    rows = []
    pairs = list(zip(ids, ids[1:])) + [tuple(p) for p in a.pair]
    for p, q in pairs:
        (ra, sa), (rb, sb) = keys[p], keys[q]
        corr = float((layout(ra) * layout(rb)).mean())
        ov = iou(sa, sb)
        rows.append({"pair": f"{p}-{q}", "layout_corr": round(corr, 2), "subject_iou": round(ov, 2),
                     "same": corr > 0.85 and ov > 0.6, "adjacent": (p, q) in list(zip(ids, ids[1:]))})
    strip = np.concatenate([keys[i][0] for i in ids], 1)
    Image.fromarray(strip).save(out / "composition_strip.png")
    for p, q in a.pair:
        Image.fromarray(np.concatenate([keys[p][0], np.full((480, 6, 3), 255, np.uint8), keys[q][0]], 1)).resize((1092, 960), Image.NEAREST).save(out / f"pair_{p}_{q}.png")
    (out / "composition.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    for r in rows:
        print(r)


if __name__ == "__main__":
    main()

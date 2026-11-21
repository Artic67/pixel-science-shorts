"""Blind defect-review packs (phase 3, C3): built like the phase 2 packs, denser in time so defects can be found.

Usage: python -P defect_pack.py --cut NAME=film.mp4 [--cut ...] --out DIR [--seed N]

For each cut, under a random id (key in DIR/key.json, main agent only):
  sheet_1..4.jpg   contact sheets, one frame per second at the logical 270x480 size (exact for 4x pixel art),
                   4 x 3 cells, each cell stamped with its time
  full.png         two full-resolution 1080 px wide crops side by side (caption band and middle of frame) at 1/3 and 2/3
  motion.jpg       two motion strips, 6 frames at 1/6 s steps, starting at 25% and 70% of the film
Images are written fresh (no metadata). The longest side of any image is at most 1568 px.
"""
import argparse
import json
import random
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


def probe(mp4):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp4)],
                         capture_output=True, text=True).stdout
    return float(out.strip())


def grab(mp4, t, w=270, h=480):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", str(mp4), "-frames:v", "1", "-vf",
                          f"scale={w}:{h}:flags=neighbor", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(h, w, 3) if raw else np.zeros((h, w, 3), np.uint8)


def stamp(img, text):
    im = Image.fromarray(img).copy()
    d = ImageDraw.Draw(im)
    d.rectangle([0, im.height - 14, 44, im.height], fill=(0, 0, 0))
    d.text((3, im.height - 13), text, fill=(255, 255, 0))
    return np.array(im)


def grid(cells, cols, gap=6, bg=(40, 40, 40)):
    h, w = cells[0].shape[:2]
    rows = (len(cells) + cols - 1) // cols
    out = np.full((rows * h + (rows - 1) * gap, cols * w + (cols - 1) * gap, 3), bg, np.uint8)
    for i, c in enumerate(cells):
        r, k = divmod(i, cols)
        out[r * (h + gap):r * (h + gap) + h, k * (w + gap):k * (w + gap) + w] = c
    return out


def save(path, arr, q=92):
    im = Image.fromarray(arr)
    if max(im.size) > 1568:
        s = 1568 / max(im.size)
        im = im.resize((int(im.width * s), int(im.height * s)), Image.NEAREST)
    if str(path).endswith(".png"):
        im.save(path)
    else:
        im.save(path, quality=q)


def build(mp4, dst):
    dst.mkdir(parents=True, exist_ok=True)
    dur = probe(mp4)
    times = np.arange(0.5, dur, 1.0)
    cells = [stamp(grab(mp4, t), f"{t:4.1f}s") for t in times]
    for k in range(0, len(cells), 12):
        save(dst / f"sheet_{k // 12 + 1}.jpg", grid(cells[k:k + 12], 4))
    fulls = []
    for t in (dur / 3, 2 * dur / 3):
        f = grab(mp4, t, 1080, 1920)
        fulls.append(stamp(np.concatenate([f[0:700], f[900:1600]], 0), f"{t:4.1f}s"))
    save(dst / "full.png", grid(fulls, 2, gap=12))
    strips = []
    for t0 in (0.25 * dur, 0.70 * dur):
        strips.append(grid([stamp(grab(mp4, t0 + i / 6), f"{t0 + i / 6:4.1f}s") for i in range(6)], 6))
    save(dst / "motion.jpg", np.concatenate([strips[0], np.full((10, strips[0].shape[1], 3), 40, np.uint8), strips[1]], 0))
    (dst / "README.txt").write_text(f"duration {dur:.1f} s. sheet_N: one frame per second at 270x480 (time in the corner). "
                                    "full.png: full-resolution crops (top band and middle) at two moments. motion.jpg: two strips "
                                    "of 6 frames at 1/6 s steps.\n", encoding="utf-8")
    return dur


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cut", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=None)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    out = Path(a.out)
    ids = rng.sample(range(10, 99), len(a.cut))
    key = {}
    for spec, i in zip(a.cut, ids):
        name, mp4 = spec.split("=", 1)
        bid = f"c{i}"
        build(Path(mp4), out / bid)
        key[bid] = name
        print(bid, "built", flush=True)
    (out / "key.json").write_text(json.dumps(key, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()

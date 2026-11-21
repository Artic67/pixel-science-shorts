"""Ring-step glow measurement (phase 3): replaces phase 1's glow proxy, which missed mid-value stepped halos.

Usage: python -P glow_rings.py --files a.mp4 b.mp4 ... --out glow_rings.csv [--step 2.0]

Each video is sampled every --step seconds, scaled to 270x480 (area filter, so every source lands on the kit's
logical size), and the brightest local maxima below the caption zone are analysed with the detector in
scripts/psl/refgates.py (radial profile, count of hard luminance steps, halo radius). One row per video:
share of sampled frames with a stepped halo, kind counts, median steps and radius (radius reported at 1080 wide)."""
import argparse
import csv
import subprocess
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from psl.refgates import find_glows  # noqa: E402

W, H = 270, 480
LUMA = np.array([0.2126, 0.7152, 0.0722])


def frames(path, step):
    cmd = ["ffmpeg", "-v", "error", "-i", str(path), "-vf", f"fps=1/{step},scale={W}:{H}:flags=area", "-f", "rawvideo",
           "-pix_fmt", "rgb24", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3)


def measure(path, step=2.0, skip_top=91):
    fr = frames(path, step)
    kinds, steps, radii, stepped_frames = Counter(), [], [], 0
    for f in fr:
        lum = (f.astype(np.float32) @ LUMA) / 255.0
        gl = [g for g in find_glows(lum, skip_top=skip_top) if g["kind"] != "none"]
        kinds.update(g["kind"] for g in gl)
        for g in gl:
            if g["kind"] in ("stepped", "disc", "many", "smooth"):
                steps.append(g["steps"])
                radii.append(g["radius"] * 4)
        stepped_frames += any(g["kind"] == "stepped" for g in gl)
    n = max(1, len(fr))
    return {"file": Path(path).name, "frames": len(fr), "stepped_frame_share": round(stepped_frames / n, 3),
            "stepped": kinds["stepped"], "smooth": kinds["smooth"], "many": kinds["many"], "disc": kinds["disc"],
            "median_steps": float(np.median(steps)) if steps else 0.0,
            "median_radius_px1080": float(np.median(radii)) if radii else 0.0}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--files", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--step", type=float, default=2.0)
    a = ap.parse_args()
    rows = []
    for f in a.files:
        r = measure(f, a.step)
        rows.append(r)
        print(r["file"][:40], r["stepped_frame_share"], r["stepped"], r["smooth"], r["median_steps"], r["median_radius_px1080"], flush=True)
    with open(a.out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()

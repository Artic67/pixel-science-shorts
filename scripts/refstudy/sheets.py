"""Contact sheets: 1 frame every 2 s, 8 columns, 200x356 per frame.

Usage: python -P sheets.py --out DIR video1.mp4 video2.mp4 ...
"""
import argparse, math, subprocess, json
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("files", nargs="+")
a = ap.parse_args()
out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
for f in a.files:
    f = Path(f)
    dst = out / f"{f.stem}.jpg"
    if dst.exists():
        continue
    d = float(json.loads(subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", str(f)],
                                        capture_output=True, text=True).stdout)["format"]["duration"])
    rows = math.ceil(d / 2 / 8)
    vf = f"fps=0.5,scale=200:356:flags=area,tile=8x{rows}:padding=2:color=black"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(f), "-vf", vf, "-frames:v", "1", "-q:v", "4", str(dst)], check=True)
    print(dst.name)

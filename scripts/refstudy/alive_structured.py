"""Structured-motion calibration (phase 4): per video, the lowest 1 s window of refgates.structured_series, and the
same measure over named stretches. Usage: python -P alive_structured.py --files *.mp4 --out alive_structured.csv
[--stretch NAME=FILE:T0:T1 ...]. Frames at 270x480 (area filter), Rec.709 luma, caption band (top 91 rows) excluded."""
import argparse, csv, subprocess, sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from psl.refgates import structured_series  # noqa: E402

W, H = 270, 480


def lum_frames(path):
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True).stdout.strip().split("/")
    fps = float(p[0]) / float(p[1] if len(p) > 1 else 1)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vf", f"fps=24,scale={W}:{H}:flags=area,format=gray", "-f", "rawvideo",
                          "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
    lum = np.frombuffer(raw, np.uint8).reshape(-1, H, W)          # luma 0..255, scaled after block averaging
    fps = 24.0
    return lum, fps


def windows(s, fps, cut_thresh=0.5):
    s = s.copy()
    s[s > cut_thresh] = np.nan
    win = int(round(fps))
    return [(i / fps, float(np.nanmean(s[i:i + win]))) for i in range(0, len(s) - win + 1, max(1, win // 2))
            if np.isfinite(s[i:i + win]).sum() > win // 3]


LEVELS = (0.001, 0.002, 0.003, 0.005)


def runs(w):
    """Longest stretch (s) of consecutive 1 s windows (0.5 s step) below each level."""
    out = {}
    for lv in LEVELS:
        best = cur = 0
        for _, x in w:
            cur = cur + 1 if x < lv else 0
            best = max(best, cur)
        out[f"run_below_{lv * 100:g}pct_s"] = 0.0 if best == 0 else 0.5 * (best - 1) + 1.0
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--files", nargs="*", default=[]); ap.add_argument("--out")
    ap.add_argument("--stretch", nargs="*", default=[])
    a = ap.parse_args()
    rows = []
    for f in a.files:
        lum, fps = lum_frames(f)
        w = windows(structured_series(lum, fps, 91), fps)
        v = [x for _, x in w]
        rows.append(dict({"file": Path(f).name, "min_window_pct": round(min(v) * 100, 3), "p5_window_pct": round(float(np.percentile(v, 5)) * 100, 3),
                     "median_pct": round(float(np.median(v)) * 100, 3), "t_min": round(w[int(np.argmin(v))][0], 1)}, **runs(w)))
        print(rows[-1], flush=True)
    for spec in a.stretch:
        name, rest = spec.split("=", 1)
        f, t0, t1 = rest.rsplit(":", 2)
        lum, fps = lum_frames(f)
        w = [(t, x) for t, x in windows(structured_series(lum, fps, 91), fps) if float(t0) <= t <= float(t1) - 1]
        v = [x for _, x in w]
        rows.append(dict({"file": name, "min_window_pct": round(min(v) * 100, 3), "p5_window_pct": round(float(np.percentile(v, 5)) * 100, 3),
                     "median_pct": round(float(np.median(v)) * 100, 3), "t_min": round(w[int(np.argmin(v))][0], 1)}, **runs(w)))
        print(rows[-1], flush=True)
    with open(a.out, "w", newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(rows[0])); wr.writeheader(); wr.writerows(rows)


if __name__ == "__main__":
    main()

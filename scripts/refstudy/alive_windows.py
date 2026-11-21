"""Aliveness calibration (phase 3): for each video, the lowest 1 s window of the changed-pixel share per 0.1 s.

Usage: python -P alive_windows.py --files *.mp4 --out alive_windows.csv
Frames are scaled to 270x480 (area); a pixel counts as changed when a channel moves by more than 24 of 255 against
the frame 0.1 s earlier (above compression noise). The caption band (top 19%) is excluded and cut frames are skipped."""
import argparse, csv, subprocess
from pathlib import Path
import numpy as np

W, H = 270, 480


def series(path):
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True).stdout.strip().split("/")
    fps = float(p[0]) / float(p[1] if len(p) > 1 else 1)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vf", f"scale={W}:{H}:flags=area", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    fr = np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3)[:, 91:].astype(np.int16)
    lag = max(1, int(round(0.1 * fps)))
    ch = np.array([(np.abs(fr[i] - fr[i - lag]).max(-1) > 24).mean() for i in range(lag, len(fr))])
    return ch, fps


def lowest_window(ch, fps):
    s = ch.copy()
    s[s > 0.5] = np.nan                                     # cuts
    win = int(round(fps))
    vals = [np.nanmean(s[i:i + win]) for i in range(0, len(s) - win + 1, win // 2) if np.isfinite(s[i:i + win]).sum() > win // 3]
    return float(min(vals)), float(np.percentile(vals, 5))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--files", nargs="+"); ap.add_argument("--out")
    a = ap.parse_args()
    rows = []
    for f in a.files:
        ch, fps = series(f)
        lo, p5 = lowest_window(ch, fps)
        rows.append({"file": Path(f).name, "min_window_pct": round(lo * 100, 3), "p5_window_pct": round(p5 * 100, 3)})
        print(rows[-1], flush=True)
    with open(a.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)


if __name__ == "__main__":
    main()

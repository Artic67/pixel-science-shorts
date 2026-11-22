"""bk_before_after: contact sheet of two cuts of one film, scene by scene (before left, after right), frames taken at
the same share of each scene so timing changes between the cuts do not misalign them.
Usage: python scripts/bk_before_after.py BEFORE_BUILD_DIR AFTER_BUILD_DIR OUT.png s1:0.1,0.3,0.6 s2:0.5 ...
Each build dir holds film.mp4 and timeline.json."""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

W, H = 270, 480


def frame_at(mp4, t):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", str(mp4), "-frames:v", "1", "-vf",
                          f"scale={W}:{H}:flags=area", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(H, W, 3)


def main():
    before, after, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    picks = [(a.split(":")[0], [float(x) for x in a.split(":")[1].split(",")]) for a in sys.argv[4:]]
    tls = [json.loads((b / "timeline.json").read_text(encoding="utf-8")) for b in (before, after)]
    spans = [{s["id"]: (s["t"], s["dur"]) for s in tl["scenes"]} for tl in tls]
    rows = []
    for sid, fracs in picks:
        for fr in fracs:
            imgs, ts = [], []
            for k, b in enumerate((before, after)):
                t0, d = spans[k][sid]
                t = t0 + fr * d
                imgs.append(frame_at(b / "film.mp4", t))
                ts.append(t)
            rows.append((sid, ts, imgs))
    g, top = 8, 22
    sheet = Image.new("RGB", (2 * W + 3 * g, len(rows) * (H + top) + 30), (20, 20, 26))
    dr = ImageDraw.Draw(sheet)
    dr.text((g, 8), "BEFORE (phase 4)", fill=(237, 228, 221))
    dr.text((2 * g + W, 8), "AFTER (phase 5)", fill=(237, 228, 221))
    for i, (sid, ts, imgs) in enumerate(rows):
        y = 30 + i * (H + top)
        for j, im in enumerate(imgs):
            x = g + j * (W + g)
            dr.text((x, y), f"{sid}  {ts[j]:.2f} s", fill=(243, 189, 116))
            sheet.paste(Image.fromarray(im), (x, y + 12))
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    print(out, sheet.size, len(rows), "rows")


if __name__ == "__main__":
    main()

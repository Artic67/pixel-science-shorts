"""Build blind review packs for the vision study (phase 2).

Usage: python -P vision_pack.py --analysis DIR --videos DIR --ours a.mp4 b.mp4 [--seed N]

Reads DIR/selection.json, adds the control films, assigns random ids v01..vNN, writes the mapping to
DIR/vision/blind_map.json (main agent only) and one pack per video in DIR/vision/blind/vNN/:
sheet.jpg, frame_colour.png, frame_glow.png, frame_text.png, crop_contrast.png, crop_halo.png,
motion_1..3.jpg, loop.jpg, README.txt. Images are re-encoded by OpenCV, so no file metadata is kept.
"""
import argparse, json, random, subprocess, sys
from pathlib import Path

import numpy as np
import cv2

sys.path.insert(0, str(Path(__file__).parent))
from metrics import probe, frames, native_frame, frame_light_colour  # noqa: E402


def distinct(f):
    q = (f[::2, ::2] >> 4).astype(np.int32)
    code = (q[..., 0] << 8) | (q[..., 1] << 4) | q[..., 2]
    cnt = np.bincount(code.ravel(), minlength=4096)
    return int((cnt >= max(1, int(0.0005 * code.size))).sum())


def halo_map(f):
    """per-pixel halo score: luminance of ring around bright pixels minus outer ring (at native res)."""
    L = cv2.cvtColor(f, cv2.COLOR_RGB2LAB)[..., 0].astype(np.float32) / 255
    bright = (L > 0.85).astype(np.uint8)
    if bright.mean() < 0.0002:
        return None, L
    k = max(3, int(f.shape[1] / 540 * 6)) * 2 + 1
    d1 = cv2.dilate(bright, np.ones((k, k), np.uint8)); d2 = cv2.dilate(bright, np.ones((2 * k, 2 * k), np.uint8))
    r1 = ((d1 > 0) & (bright == 0)).astype(np.float32); r2 = ((d2 > 0) & (d1 == 0)).astype(np.float32)
    win = (4 * k + 1, 4 * k + 1)
    m1 = cv2.boxFilter(L * r1, -1, win) / (cv2.boxFilter(r1, -1, win) + 1e-6)
    m2 = cv2.boxFilter(L * r2, -1, win) / (cv2.boxFilter(r2, -1, win) + 1e-6)
    score = (m1 - m2) * (cv2.boxFilter(bright.astype(np.float32), -1, win) > 0.002)
    return score, L


def crop_at(f, cx, cy, s=540):
    h, w = f.shape[:2]
    s = min(s, w, h)
    x0 = int(np.clip(cx - s // 2, 0, w - s)); y0 = int(np.clip(cy - s // 2, 0, h - s))
    return f[y0:y0 + s, x0:x0 + s]


def save(path, rgb, q=None):
    if path.suffix == ".jpg":
        cv2.imwrite(str(path), cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, q or 90])
    else:
        cv2.imwrite(str(path), cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))


def tile(imgs, cols):
    h, w = imgs[0].shape[:2]
    rows = (len(imgs) + cols - 1) // cols
    out = np.zeros((rows * h + (rows - 1) * 4, cols * w + (cols - 1) * 4, 3), np.uint8)
    for i, im in enumerate(imgs):
        r, c = divmod(i, cols)
        out[r * (h + 4): r * (h + 4) + h, c * (w + 4): c * (w + 4) + w] = im
    return out


def build(src, dst, cut_frames, ocr_rows):
    dst.mkdir(parents=True, exist_ok=True)
    info = probe(src)
    W, H, dur = info["width"], info["height"], info["duration"]
    # 1. contact sheet: 1 frame / 2 s, 8 cols, 200x356
    sheet = [cv2.resize(f, (200, 356), interpolation=cv2.INTER_AREA) for f in frames(src, 200, 356, fps=0.5)]
    save(dst / "sheet.jpg", tile(sheet, 8), 88)
    # 2. native frames at 1 fps: most colours, strongest halo; text frame from OCR rows
    best_c, best_g = (-1, 0.0), (-1e9, 0.0)
    for i, f in enumerate(frames(src, W, H, fps=1)):
        t = float(i)
        if t < 0.5 or t > dur - 0.5:
            continue
        dc = distinct(f)
        if dc > best_c[0]:
            best_c = (dc, t)
        g = frame_light_colour(cv2.resize(f, (540, 960), interpolation=cv2.INTER_AREA))["glow"]
        if g > best_g[0]:
            best_g = (g, t)
    texts = [r for r in ocr_rows if r["text"] and 0.5 < r["t"] < dur - 0.5]
    t_text = texts[len(texts) // 2]["t"] if texts else dur / 2

    def nat(t):
        f = native_frame(src, t, W, H)
        if W > 1080:
            f = cv2.resize(f, (1080, int(H * 1080 / W)), interpolation=cv2.INTER_NEAREST)
        return f
    fc, fg, ft = nat(best_c[1]), nat(best_g[1]), nat(t_text)
    save(dst / "frame_colour.png", fc); save(dst / "frame_glow.png", fg); save(dst / "frame_text.png", ft)
    # 3. crops 1:1: highest local contrast (on colour frame), brightest halo (on glow frame)
    g = cv2.cvtColor(fc, cv2.COLOR_RGB2GRAY).astype(np.float32)
    k = (61, 61)
    std = np.sqrt(np.maximum(cv2.blur(g * g, k) - cv2.blur(g, k) ** 2, 0))
    m = int(H * 0.12)  # avoid caption band at top
    std[:m] = 0
    cy, cx = np.unravel_index(np.argmax(std), std.shape)
    save(dst / "crop_contrast.png", crop_at(fc, cx, cy))
    hs, _ = halo_map(fg)
    if hs is not None:
        cy, cx = np.unravel_index(np.argmax(hs), hs.shape)
    else:
        cy, cx = H // 2, W // 2
    save(dst / "crop_halo.png", crop_at(fg, cx, cy))
    # 4. motion strips: 3 largest motion peaks (one at a cut), 8 frames every 5th at 30 fps
    grays = [cv2.resize(cv2.cvtColor(f, cv2.COLOR_RGB2GRAY), (135, 240), interpolation=cv2.INTER_AREA)
             for f in frames(src, 270, 480, fps=30)]
    n = len(grays)
    frac = np.zeros(n)
    for i in range(3, n):
        frac[i] = (cv2.absdiff(grays[i], grays[i - 3]) > 12).mean()
    cutset = set(cut_frames)
    near_cut = np.zeros(n, bool)
    for c in cut_frames:
        near_cut[max(0, c - 4): c + 5] = True
    centres = []
    if cut_frames:
        c = max(cut_frames, key=lambda c: frac[c] if c < n else 0)
        centres.append(int(c))
    order = np.argsort(-np.where(near_cut, 0, frac))
    for i in order:
        if len(centres) >= 3:
            break
        if all(abs(int(i) - c) > 60 for c in centres) and 20 <= i < n - 20:
            centres.append(int(i))
    labels = []
    for j, c in enumerate(sorted(centres)):
        idx = [min(n - 1, max(0, c - 20 + 5 * k_)) for k_ in range(8)]
        imgs = []
        sel = set(idx)
        for i, f in enumerate(frames(src, 270, 480, fps=30)):
            if i in sel:
                imgs.append(f)
            if i > max(idx):
                break
        save(dst / f"motion_{j + 1}.jpg", tile(imgs, 4), 90)
        labels.append(f"motion_{j + 1}.jpg: 8 frames, every 5th frame at 30 fps (1/6 s apart), read left to right, top row first"
                      + (" ; a cut happens inside this strip" if c in cutset else ""))
    # 5. loop strip: first 1 s (2 frames) and last 1 s (2 frames)
    lt = [0.0, 0.9, max(0, dur - 1.0), max(0, dur - 0.1)]
    loop = [cv2.resize(native_frame(src, t, W, H), (270, 480), interpolation=cv2.INTER_AREA) for t in lt]
    save(dst / "loop.jpg", tile(loop, 4), 90)
    low = W < 1000
    readme = [
        "Review pack. All images come from one vertical video (9:16).",
        f"Source resolution group: {'LOW RESOLUTION source: do not judge fine dither or anti-aliasing' if low else 'full resolution (1080 wide)'}.",
        "sheet.jpg: contact sheet, 1 frame every 2 s, 8 columns, read left to right, top to bottom.",
        "frame_colour.png: native frame with the most distinct colours.",
        "frame_glow.png: native frame with the strongest halo or glow around bright pixels.",
        "frame_text.png: native frame with on-screen text.",
        "crop_contrast.png: 1:1 pixel crop (no scaling) around the highest local contrast of frame_colour.",
        "crop_halo.png: 1:1 pixel crop (no scaling) around the brightest halo of frame_glow.",
        *labels,
        "loop.jpg: 4 frames: the first two are from the first 1 s, the last two from the last 1 s (loop check).",
    ]
    (dst / "README.txt").write_text("\n".join(readme) + "\n", encoding="utf-8")
    return dict(low_res=low)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--analysis", required=True); ap.add_argument("--videos", required=True)
    ap.add_argument("--ours", nargs="+", required=True); ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    A = Path(a.analysis); V = Path(a.videos)
    sel = json.loads((A / "selection.json").read_text())["picks"]
    items = [dict(file=p["file"], path=str(V / p["file"]), group="reference", reason=p["reason"]) for p in sel]
    items += [dict(file=Path(o).name, path=o, group="control", reason="control: our film") for o in a.ours]
    mp = A / "vision" / "blind_map.json"
    if mp.exists():
        bmap = json.loads(mp.read_text())
    else:
        rnd = random.Random(a.seed)
        rnd.shuffle(items)
        bmap = {f"v{i + 1:02d}": it for i, it in enumerate(items)}
        mp.parent.mkdir(parents=True, exist_ok=True)
        mp.write_text(json.dumps(bmap, indent=1), encoding="utf-8")
    for vid, it in bmap.items():
        if a.only and vid not in a.only:
            continue
        stem = Path(it["file"]).stem
        pv = json.loads((A / "per_video" / f"{stem}.json").read_text())
        ocr = json.loads((A / "ocr" / f"{stem}.json").read_text(encoding="utf-8"))
        r = build(Path(it["path"]), A / "vision" / "blind" / vid, pv["cut_frames"], ocr)
        print(vid, "low_res" if r["low_res"] else "full", flush=True)


if __name__ == "__main__":
    main()

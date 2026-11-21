"""Token-saving composites for a review pack: 5 images instead of 11.

Usage: python -P vision_compose.py PACK_DIR [PACK_DIR ...]
Writes PACK/review/: A_sheet.jpg, B_frames.png (3 native frames side by side, scaled to fit 1568 px with
nearest neighbour), C_crops.png (both crops at 1:1, no scaling), D_motion12.jpg, E_motion3_loop.jpg, README.txt.
"""
import sys
from pathlib import Path

import cv2
import numpy as np

MAXS = 1568


def fit(im, interp):
    h, w = im.shape[:2]
    s = min(1.0, MAXS / max(h, w))
    return im if s == 1.0 else cv2.resize(im, (int(w * s), int(h * s)), interpolation=interp)


def hcat(ims, gap=8):
    h = max(i.shape[0] for i in ims)
    ims = [np.pad(i, ((0, h - i.shape[0]), (0, 0), (0, 0))) for i in ims]
    out = []
    for k, i in enumerate(ims):
        out.append(i)
        if k < len(ims) - 1:
            out.append(np.full((h, gap, 3), 255, np.uint8))
    return np.concatenate(out, 1)


def vcat(ims, gap=8):
    w = max(i.shape[1] for i in ims)
    ims = [np.pad(i, ((0, 0), (0, w - i.shape[1]), (0, 0))) for i in ims]
    out = []
    for k, i in enumerate(ims):
        out.append(i)
        if k < len(ims) - 1:
            out.append(np.full((gap, w, 3), 255, np.uint8))
    return np.concatenate(out, 0)


for d in sys.argv[1:]:
    P = Path(d); R = P / "review"; R.mkdir(exist_ok=True)
    rd = lambda n: cv2.imread(str(P / n))
    cv2.imwrite(str(R / "A_sheet.jpg"), fit(rd("sheet.jpg"), cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 90])
    fr = hcat([rd("frame_colour.png"), rd("frame_glow.png"), rd("frame_text.png")], 16)
    cv2.imwrite(str(R / "B_frames.png"), fit(fr, cv2.INTER_NEAREST))
    cv2.imwrite(str(R / "C_crops.png"), hcat([rd("crop_contrast.png"), rd("crop_halo.png")], 16))
    cv2.imwrite(str(R / "D_motion12.jpg"), fit(vcat([rd("motion_1.jpg"), rd("motion_2.jpg")], 16), cv2.INTER_AREA),
                [cv2.IMWRITE_JPEG_QUALITY, 90])
    cv2.imwrite(str(R / "E_motion3_loop.jpg"), fit(vcat([rd("motion_3.jpg"), rd("loop.jpg")], 16), cv2.INTER_AREA),
                [cv2.IMWRITE_JPEG_QUALITY, 90])
    src = (P / "README.txt").read_text(encoding="utf-8").splitlines()
    res = src[1]
    m3 = [l for l in src if l.startswith("motion_3")]
    m12 = [l for l in src if l.startswith(("motion_1", "motion_2"))]
    cut_note = lambda ls, tag: [f"{tag}: a cut happens inside this strip" for l in ls if "cut happens" in l]
    lines = [
        src[0], res,
        "A_sheet.jpg: contact sheet, 1 frame every 2 s, 8 columns, read left to right, top to bottom.",
        "B_frames.png: three native frames side by side, scaled down to fit with nearest neighbour: left = most distinct colours, middle = strongest halo or glow, right = a frame with on-screen text.",
        "C_crops.png: two 1:1 pixel crops (no scaling, 540x540 each): left = highest local contrast of the left frame, right = brightest halo of the middle frame. Measure pixel sizes and radii here.",
        "D_motion12.jpg: two motion strips stacked (upper = strip 1, lower = strip 2). Each strip is 8 frames, every 5th frame at 30 fps (1/6 s apart), 4x2, read left to right, top row first.",
        *cut_note(m12[:1], "strip 1"), *cut_note(m12[1:2], "strip 2"),
        "E_motion3_loop.jpg: upper = motion strip 3 (same layout); lower = 4 frames: the first two are from the first 1 s of the video, the last two from the last 1 s (loop check).",
        *cut_note(m3, "strip 3"),
    ]
    (R / "README.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(P.name, "composed")

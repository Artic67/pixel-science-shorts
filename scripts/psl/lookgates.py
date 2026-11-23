"""Look gates: mechanical defects that reviewers kept finding, measured by code so a reviewer only judges look.

Each report function takes plain arrays or lists (easy to test with fixtures) and returns a dict with "ok".
  dither_report      ordered dither sits on gradient bands, with bounded coverage, never spread over flat fills
  caption_zone_report  the picture under the caption band is calm, and the subject stays out of it
  label_report       label boxes clear of the subject, of each other and of the caption zone
  scale_report       objects with a real-world size share one scale; size numbers on screen match the spec"""
import re

import numpy as np

CAPTION_ZONE_Y = 96            # rows 0..95 of the 480 px frame are reserved for the caption


def checker_mask(idx):
    """Pixels inside a two-colour checkerboard: unlike all four neighbours, like all four diagonals."""
    c = idx[1:-1, 1:-1]
    up, dn, lf, rt = idx[:-2, 1:-1], idx[2:, 1:-1], idx[1:-1, :-2], idx[1:-1, 2:]
    m = (c != up) & (up == dn) & (up == lf) & (up == rt)
    m &= (idx[:-2, :-2] == c) & (idx[:-2, 2:] == c) & (idx[2:, :-2] == c) & (idx[2:, 2:] == c)
    out = np.zeros(idx.shape, bool)
    out[1:-1, 1:-1] = m
    return out


def _box_any(mask, r):
    """True where any pixel of mask lies within a (2r+1) square: a box dilation by integral image."""
    ii = np.pad(mask.astype(np.int32), ((r + 1, r), (r + 1, r))).cumsum(0).cumsum(1)
    h, w = mask.shape
    s = ii[2 * r + 1:2 * r + 1 + h, 2 * r + 1:2 * r + 1 + w] - ii[:h, 2 * r + 1:2 * r + 1 + w] \
        - ii[2 * r + 1:2 * r + 1 + h, :w] + ii[:h, :w]
    return s > 0


def isolated_mask(idx):
    """Pixels unlike all four neighbours: what ordered dither (and stipple) is made of."""
    c = idx[1:-1, 1:-1]
    m = (c != idx[:-2, 1:-1]) & (c != idx[2:, 1:-1]) & (c != idx[1:-1, :-2]) & (c != idx[1:-1, 2:])
    out = np.zeros(idx.shape, bool)
    out[1:-1, 1:-1] = m
    return out


def dither_stats(idx, cell=30):
    """coverage: share of isolated pixels. dense: share of cells where more than 15% of pixels are isolated
    (a cell is `cell` px at 270 wide; pass a scaled cell for other widths)."""
    m = isolated_mask(idx)
    h, w = idx.shape
    hh, ww = h // cell, w // cell
    cells = m[:hh * cell, :ww * cell].reshape(hh, cell, ww, cell).mean((1, 3))
    return {"coverage": round(float(m.mean()), 4), "dense": round(float((cells > 0.15).mean()), 3)}


def dither_report(idx, max_coverage=0.15, max_dense=0.32, max_orphan=0.25, radius=12):
    """Dither belongs on gradient bands and light edges. coverage and dense are compared with limits taken from the
    reference measurements (style_bible.json, dither.reference). orphan: share of checker pixels that do not sit
    between two different flat colours within `radius` px: dither used as texture on a fill, or spread everywhere."""
    st = dither_stats(idx)
    cm = checker_mask(idx)
    orphan = 0.0
    if cm.mean() > 1e-4:
        solid = ~isolated_mask(idx)
        kinds = np.zeros(idx.shape, dtype=np.int16)            # how many different flat colours lie within reach
        for col in np.unique(idx[solid]):
            kinds += _box_any(solid & (idx == col), radius)
        orphan = float((kinds[cm] < 2).mean())                 # dither with one flat colour around it, or none
    ok = st["coverage"] <= max_coverage and st["dense"] <= max_dense and orphan <= max_orphan
    return {"ok": ok, "coverage": st["coverage"], "dense": st["dense"], "orphan": round(orphan, 3)}


def caption_zone_report(luma, band, subject_boxes=(), max_edge=0.16, max_std=26.0):
    """luma: clean frame (no caption) as luma. band: (y0, y1) rows of the caption band.
    Calm means few edges and a narrow luma spread under the band. subject_boxes are (x0, y0, x1, y1)."""
    y0, y1 = band
    z = luma[y0:y1]
    edges = (np.abs(np.diff(z, axis=1))[:-1] > 14) | (np.abs(np.diff(z, axis=0))[:, :-1] > 14)
    edge = float(edges.mean())
    std = float(z.std())
    hit = [b for b in subject_boxes if b[1] < y1 and b[3] > y0 and b[2] > 0 and b[0] < luma.shape[1]]
    return {"ok": edge <= max_edge and std <= max_std and not hit, "edge_share": round(edge, 3), "luma_std": round(std, 1),
            "subject_in_zone": bool(hit)}


def _overlap(a, b, pad=0):
    return a[0] < b[2] + pad and b[0] < a[2] + pad and a[1] < b[3] + pad and b[1] < a[3] + pad


def label_report(labels, subject=None, zone_y=CAPTION_ZONE_Y, frame=(270, 480), margin=6):
    """labels: [(id, (x0, y0, x1, y1))] on one frame. subject: (x0, y0, x1, y1) or None."""
    problems = []
    for i, (nid, box) in enumerate(labels):
        if box[1] < zone_y:
            problems.append(f"label '{nid}' is in the caption zone")
        if box[0] < margin or box[2] > frame[0] - margin or box[3] > frame[1] - margin:
            problems.append(f"label '{nid}' touches the frame edge")
        if subject is not None and _overlap(box, subject, 3):
            problems.append(f"label '{nid}' covers or touches the subject")
        for nid2, b2 in labels[i + 1:]:
            if _overlap(box, b2, 2):
                problems.append(f"labels '{nid}' and '{nid2}' overlap")
    return {"ok": not problems, "problems": problems}


_LEN_UNITS = {"nm": 1e-9, "mm": 0.001, "cm": 0.01, "m": 1.0, "metre": 1.0, "metres": 1.0, "meter": 1.0, "meters": 1.0, "km": 1000.0}


def size_numbers(text):
    """Lengths written in a caption or label: '1 METRE', '96 M', '2.5 KM' -> metres. Speeds (M/S) are not sizes."""
    out = []
    for m in re.finditer(r"(\d[\d,]*(?:\.\d+)?)\s*(nm|mm|cm|km|metres?|meters?|m)\b(?!\s*/)", text.lower().replace("*", "")):
        out.append(float(m.group(1).replace(",", "")) * _LEN_UNITS[m.group(2)])
    return out


def scale_report(sizes, texts=(), tol=0.05):
    """sizes: [{"name", "meters", "px", "plane"}] declared by the scene. Objects in one plane must share one scale
    (px per metre) within tol. Every length in texts must equal a declared size within tol."""
    problems = []
    planes = {}
    for s in sizes:
        if s.get("symbol"):
            continue
        planes.setdefault(s.get("plane", "main"), []).append(s)
    for plane, items in planes.items():
        ref = items[0]["px"] / items[0]["meters"]
        for it in items[1:]:
            ppm = it["px"] / it["meters"]
            if abs(ppm - ref) > tol * ref:
                problems.append(f"{it['name']} is drawn at {ppm:.3g} px/m but {items[0]['name']} sets {ref:.3g} px/m in plane '{plane}'")
    declared = [s["meters"] for s in sizes]
    for t in texts:
        for v in size_numbers(t):
            if not any(abs(v - d) <= tol * max(d, 1e-9) for d in declared):
                problems.append(f"'{t}' cites {v:g} m, which is no declared object size in this scene")
    return {"ok": not problems, "problems": problems}

#!/usr/bin/env python3
"""Measure reference screenshots and write the style bible (numbers only, no pixels are copied).

  python scripts/style_extract.py <refs_dir> [--out references]

Writes <out>/style_bible.json and <out>/style_bible.md. The screenshots stay outside the repository;
the bible holds derived measurements: a k-means palette, the pixel grid and dither estimate, caption
band geometry and alpha, cap-height ratio, a depth-layer estimate, lighting direction, glow and the
annotation accent. Needs numpy and Pillow.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from psl import lookgates  # noqa: E402

UI_TOP = 0.075          # share of the height covered by the video player's own buttons in a screenshot


def luma(a):
    return a[..., 0] * 0.2126 + a[..., 1] * 0.7152 + a[..., 2] * 0.0722


def kmeans(px, k, seed=7, iters=40):
    rng = np.random.default_rng(seed)
    cent = px[rng.choice(len(px), 1)]
    for _ in range(k - 1):                                   # k-means++ seeding
        d = ((px[:, None, :] - cent[None]) ** 2).sum(-1).min(1)
        cent = np.vstack([cent, px[rng.choice(len(px), 1, p=d / d.sum())]])
    for _ in range(iters):
        lab = ((px[:, None, :] - cent[None]) ** 2).sum(-1).argmin(1)
        new = np.array([px[lab == i].mean(0) if (lab == i).any() else cent[i] for i in range(k)])
        if np.allclose(new, cent, atol=0.05):
            break
        cent = new
    lab = ((px[:, None, :] - cent[None]) ** 2).sum(-1).argmin(1)
    return cent, np.bincount(lab, minlength=k) / len(px)


def grid_scale(a):
    """Screen pixels per art pixel: gaps between strong horizontal edges are multiples of the block size."""
    g = np.abs(np.diff(luma(a), axis=1))
    gaps = []
    for row in g[::3]:
        xs = np.where(row > 14)[0]
        d = np.diff(xs)
        gaps.append(d[(d > 1) & (d < 40)])
    gaps = np.concatenate(gaps).astype(float)
    cands = np.arange(1.3, 4.01, 0.01)
    score = np.array([np.cos(2 * np.pi * gaps / b).mean() for b in cands])
    best = int(score.argmax())
    return float(cands[best]), float(score[best])


def to_native(img, scale):
    w = int(round(img.width / scale))
    h = int(round(img.height / scale))
    return np.asarray(img.resize((w, h), Image.BOX), dtype=np.float32)


def dither_stats(n):
    """Share of art pixels that sit in a checkerboard: equal to the diagonals, different from the 4 neighbours."""
    L = luma(n)
    c = L[1:-1, 1:-1]
    orth = [L[:-2, 1:-1], L[2:, 1:-1], L[1:-1, :-2], L[1:-1, 2:]]
    diag = [L[:-2, :-2], L[:-2, 2:], L[2:, :-2], L[2:, 2:]]
    od = np.mean([np.abs(c - o) for o in orth], 0)
    dd = np.mean([np.abs(c - d) for d in diag], 0)
    sign = np.all([np.sign(c - o) == np.sign(c - orth[0]) for o in orth], 0)
    checker = (od > 5) & (dd < od * 0.5) & sign
    return float(checker.mean()), float(od[checker].mean() if checker.any() else 0)


def caption_geometry(a):
    """Text rows (near-white share), cap height, the band's rows and its alpha from the luma step at its lower edge."""
    h, w, _ = a.shape
    top = a[int(h * UI_TOP):int(h * 0.30)]
    y0 = int(h * UI_TOP)
    L = luma(top)
    sat = top.max(-1) - top.min(-1)
    white = (L > 200) & (sat < 40)
    amber = (top[..., 0] > 200) & (top[..., 1] > 130) & (top[..., 1] < 215) & (top[..., 2] < 120)
    ink = white | amber
    rows = ink[:, int(w * 0.05):int(w * 0.95)].mean(1) > 0.03
    runs, start = [], None
    for i, r in enumerate(list(rows) + [False]):
        if r and start is None:
            start = i
        if not r and start is not None:
            if i - start >= 6:
                runs.append((start + y0, i + y0))
            start = None
    cols = np.where(ink.any(0))[0]
    out = {"lines": len(runs), "line_rows": runs}
    if not runs:
        return out
    caps = [b - t for t, b in runs]
    out["cap_height_ratio_w"] = round(float(np.median(caps)) / w, 4)
    out["first_line_top_ratio_h"] = round(runs[0][0] / h, 4)
    out["line_pitch_ratio_w"] = round((runs[1][0] - runs[0][0]) / w, 4) if len(runs) > 1 else None
    out["text_width_ratio"] = round(float(cols.max() - cols.min()) / w, 3)
    out["centered_offset_ratio"] = round(float((cols.max() + cols.min()) / 2 - w / 2) / w, 4)
    amber_px = top[amber]
    out["amber_rgb"] = [int(v) for v in amber_px.mean(0)] if len(amber_px) > 30 else None
    out["white_rgb"] = [int(v) for v in top[white].mean(0)]
    # band: strongest sustained luma step below the last text line (rows inside the band are darker)
    full = luma(a)[:, int(w * 0.1):int(w * 0.9)]
    med = np.median(full, 1)
    lo, hi = runs[-1][1] + 2, int(h * 0.36)
    best, edge = 0.0, None
    for y in range(lo + 4, hi):
        inside, outside = med[y - 4:y].mean(), med[y + 1:y + 5].mean()
        if outside - inside > best:
            best, edge = outside - inside, y
    if edge is not None and best > 3:
        inside, outside = med[edge - 4:edge].mean(), med[edge + 1:edge + 5].mean()
        out["band_bottom_ratio_h"] = round(edge / h, 4)
        out["band_alpha"] = round(float(1 - inside / max(outside, 1)), 3)
        out["band_pad_below_text_ratio_w"] = round((edge - runs[-1][1]) / w, 4)
    else:
        out["band_alpha"] = 0.0
    return out


def depth_layers(n):
    """Estimate of stacked depth bands: contiguous row groups whose mean colour differs from the group above."""
    rows = n[int(n.shape[0] * 0.2):].mean(1)
    sm = np.array([np.convolve(rows[:, c], np.ones(7) / 7, "valid") for c in range(3)]).T
    step = np.linalg.norm(np.diff(sm, axis=0), axis=1)
    thr = max(2.0, float(np.percentile(step, 90)))
    peaks, last = 0, -20
    for i, s in enumerate(step):
        if s >= thr and i - last > 12:
            peaks, last = peaks + 1, i
    return peaks + 1


def lighting(n):
    L = luma(n)
    h, w = L.shape
    body = L[int(h * 0.2):]
    yy, xx = np.mgrid[0:body.shape[0], 0:w]
    wgt = np.clip(body - np.percentile(body, 75), 0, None)
    cx, cy = float((xx * wgt).sum() / wgt.sum()) / w, float((yy * wgt).sum() / wgt.sum()) / body.shape[0]
    bright = body > np.percentile(body, 98.5)
    # glow: how far the light spreads, as mean luma in a ring around the brightest pixels over the frame mean
    pad = 6
    ring = np.zeros_like(bright)
    ys, xs = np.where(bright)
    for dy in (-pad, 0, pad):
        for dx in (-pad, 0, pad):
            ring[np.clip(ys + dy, 0, body.shape[0] - 1), np.clip(xs + dx, 0, w - 1)] = True
    ring &= ~bright
    return {"bright_centroid_xy": [round(cx, 3), round(cy, 3)],
            "mean_luma": round(float(body.mean()), 1),
            "center40_luma": round(float(body[int(body.shape[0] * 0.3):int(body.shape[0] * 0.7),
                                              int(w * 0.3):int(w * 0.7)].mean()), 1),
            "p05_p95_luma": [round(float(np.percentile(body, 5)), 1), round(float(np.percentile(body, 95)), 1)],
            "glow_ring_ratio": round(float(body[ring].mean() / body.mean()), 2),
            "warm_light": bool(n[int(h * 0.2):][bright][:, 0].mean() > n[int(h * 0.2):][bright][:, 2].mean() + 12)}


def detail_density(n):
    L = luma(n)[int(n.shape[0] * 0.2):]
    edges = (np.abs(np.diff(L, axis=1))[:-1] > 10) | (np.abs(np.diff(L, axis=0))[:, :-1] > 10)
    cell = 16
    hh, ww = edges.shape[0] // cell, edges.shape[1] // cell
    blocks = edges[:hh * cell, :ww * cell].reshape(hh, cell, ww, cell).mean((1, 3))
    return {"edge_share": round(float(edges.mean()), 3), "flat_cell_share": round(float((blocks < 0.04).mean()), 3)}


def markdown(b):
    c, li = b["caption"], b["lighting"]["per_ref"]
    sw = b["palette"]["swatches"]
    rows = [" ".join(s["hex"] for s in sw[i:i + 8]) for i in range(0, len(sw), 8)]
    w = b["grid"]["internal_default"][0]
    lines = [
        "# Style bible", "",
        "Measured by `scripts/style_extract.py`; the numbers live in `style_bible.json`. The reference",
        "screenshots are style inspiration only and are never copied or shipped.", "",
        "## Palette", "",
        f"{len(sw)} colours, k-means on art pixels, sorted dark to light:", "", "```", *rows, "```", "",
        "- Dark end is blue-violet, never neutral black. Light end is warm cream.",
        "- Warm accents (orange, amber, salmon) sit on cool violet and slate grounds.",
        "- Film palettes in `formats/preset.json` are built from this set; a film may shift warmth, not invent hues.", "",
        "## Pixel grid and dither", "",
        f"- Internal frame {w}x{b['grid']['internal_default'][1]}, nearest-neighbour x4 to 1080x1920. Estimated native width of",
        f"  the references: about {b['grid']['native_width_estimate']} px (low confidence, screenshots are resampled).",
        "- Gradients (sky, light shafts, shadows) are ordered checker dither between neighbouring palette colours,",
        "  one art pixel per cell, fixed to the screen grid so it never crawls.",
        "- Flat sprite colours are exact palette entries without dither.",
        f"- Measured: {[d['coverage'] for d in b['dither']['reference']['per_ref']]} of reference pixels are isolated dither pixels,",
        f"  dense in {[d['dense'] for d in b['dither']['reference']['per_ref']]} of 30 px cells. Dither sits on gradient bands and light",
        "  edges, never over flat fills or the whole frame. Gate: coverage and density under the stored limits.", "",
        "## Caption", "",
        "- Top anchored, centred, 1 to 2 lines, ALL CAPS, white with the key word or number in amber.",
        f"- Cap height {c['cap_height_ratio_w']:.4f} of frame width: {c['cap_height_ratio_w'] * w:.1f} px at {w} wide, so the 8 px",
        "  face (5 px caps) at scale 2.",
        f"- Line pitch {c['line_pitch_ratio_w']:.4f} of width ({c['line_pitch_ratio_w'] * w:.0f} px). First line starts near {c['first_line_top_ratio_h']:.2f} of the height.",
        f"- White {tuple(c['white_rgb'])}, amber {tuple(c['amber_rgb']) if c['amber_rgb'] else '-'}.",
        f"- Band: thin dark translucent strip behind the text only. Measured alpha per reference: {c['band_alpha_measured']}",
        "  (the highest value sits on a scene edge and is unreliable). Ours: 0.30, hard ceiling 0.35.",
        "- The scene stays readable through the band. No full-frame dimming, ever.", "",
        "## Depth and detail", "",
        f"- Stacked depth bands per reference (estimate): {b['depth']['layer_estimates']}. Floor for our scenes: 3 parallax",
        "  layers or a perspective floor.",
        f"- Edge share per reference: {[d['edge_share'] for d in b['detail']['per_ref']]}; flat 16 px cells: "
        f"{[d['flat_cell_share'] for d in b['detail']['per_ref']]}.",
        f"- Gate floor: edge share >= {b['detail']['edge_share_floor']}, flat cells <= {b['detail']['flat_cell_share_ceiling']}.",
        "- Large surfaces carry texture: bricks, tiles, window grids, wave lines, strata.", "",
        "## Light", "",
        f"- Mean luma per reference: {[l['mean_luma'] for l in li]}; centre 40%: {[l['center40_luma'] for l in li]}.",
        "  Our gates are stricter (mean >= 70, centre >= 85) because a dark film already failed review.",
        f"- One visible source per scene (sun, lamp, window, fire). Glow ring ratio measured: {[l['glow_ring_ratio'] for l in li]}.",
        "- The subject sits in the brightest part of the frame; shadows fall to violet.",
        "- Light shafts and halos are dithered, with dust or sparks drifting inside them.", "",
        "## Annotation", "",
        "- Drawn inside the scene: 1 px leader lines, tick marks, arcs, small ALL CAPS labels (8 px face).",
        "- Accent is the caption amber. Numbers use fixed-width digit cells so they never jitter.",
        "- One annotation block on screen at a time, anchored to whole pixels.", "",
        "## Motion feel", "",
        "- Sprites step on twos (12 fps); camera and particles run at 24 fps.",
        "- Every scene has ambient life: dust, embers, shimmer, flicker or sway.",
    ]
    assert len(lines) < 80, len(lines)
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("refs")
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent.parent / "references"))
    ap.add_argument("--colors", type=int, default=32)
    a = ap.parse_args()
    files = sorted(p for p in Path(a.refs).iterdir() if p.suffix.lower() in (".webp", ".png", ".jpg", ".jpeg"))
    if not files:
        sys.exit("no reference images found")
    per, pool, natives = [], [], []
    for i, f in enumerate(files):
        img = Image.open(f).convert("RGB")
        arr = np.asarray(img, dtype=np.float32)
        scale, conf = grid_scale(arr[int(arr.shape[0] * 0.3):])
        nat = to_native(img, scale)
        share, contrast = dither_stats(nat[int(nat.shape[0] * 0.2):])
        body = nat[int(nat.shape[0] * 0.32):]                 # below the caption band and player buttons
        pool.append(body.reshape(-1, 3)[:: max(1, body.size // 3 // 9000)])
        natives.append(nat[int(nat.shape[0] * 0.2):])
        per.append({"ref": f"ref{i + 1}", "screen_px_per_art_px": round(scale, 2), "grid_confidence": round(conf, 3),
                    "native_width_estimate": int(round(img.width / scale)),
                    "dither_checker_share": round(share, 4), "dither_contrast_luma": round(contrast, 1),
                    "caption": caption_geometry(arr), "depth_layer_estimate": depth_layers(nat),
                    "lighting": lighting(nat), "detail": detail_density(nat)})
    cent, share = kmeans(np.vstack(pool), a.colors)
    order = np.argsort(luma(cent))
    palette = [{"hex": "#%02x%02x%02x" % tuple(int(round(v)) for v in cent[i]), "share": round(float(share[i]), 4)}
               for i in order]
    # dither as isolated pixels, measured on each reference snapped to the extracted palette
    ref_dither = []
    for nat in natives:
        idx = ((nat[:, :, None, :] - cent[None, None]) ** 2).sum(-1).argmin(-1)
        ref_dither.append(lookgates.dither_stats(idx, cell=max(8, int(30 * nat.shape[1] / 270))))
    caps = [p["caption"] for p in per if p["caption"].get("lines")]
    med = lambda key: round(float(np.median([c[key] for c in caps if c.get(key) is not None])), 4)
    amb = [c["amber_rgb"] for c in caps if c.get("amber_rgb")]
    bible = {
        "source": "measured by scripts/style_extract.py from %d reference screenshots (not distributed)" % len(files),
        "palette": {"colors": len(palette), "method": "k-means++ in RGB on art pixels below the caption band",
                    "swatches": palette},
        "grid": {"native_width_estimate": int(np.median([p["native_width_estimate"] for p in per])),
                 "internal_default": [270, 480], "upscale": "nearest, integer x4 to 1080x1920"},
        "dither": {"pattern": "ordered 2x2 checker (Bayer family), anchored to the screen grid",
                   "checker_share_mean": round(float(np.mean([p["dither_checker_share"] for p in per])), 4),
                   "contrast_luma_mean": round(float(np.mean([p["dither_contrast_luma"] for p in per])), 1),
                   "scale_art_px": 1,
                   "reference": {"metric": "share of pixels unlike all four neighbours (coverage); share of 30 px cells where over 15% are (dense)",
                                 "per_ref": ref_dither,
                                 "coverage_max": max(d["coverage"] for d in ref_dither), "dense_max": max(d["dense"] for d in ref_dither)},
                   "gate": {"coverage_max": round(1.6 * max(d["coverage"] for d in ref_dither), 3),
                            "dense_max": round(2.0 * max(d["dense"] for d in ref_dither), 3),
                            "note": "limits are the reference maximum times 1.6 and 2.0; screenshots are resampled, so the true reference values are a little higher than measured"}},
        "caption": {"anchor": "top, centred", "lines_seen": [c["lines"] for c in caps],
                    "cap_height_ratio_w": med("cap_height_ratio_w"),
                    "first_line_top_ratio_h": med("first_line_top_ratio_h"),
                    "line_pitch_ratio_w": med("line_pitch_ratio_w"),
                    "text_width_ratio_max": max(c["text_width_ratio"] for c in caps),
                    "band_alpha_measured": [c.get("band_alpha") for c in caps],
                    "band_alpha_max_allowed": 0.35,
                    "white_rgb": [int(np.mean([c["white_rgb"][k] for c in caps])) for k in range(3)],
                    "amber_rgb": [int(np.mean([c[k] for c in amb])) for k in range(3)] if amb else None,
                    "case": "ALL CAPS", "highlight": "key word or number in amber"},
        "depth": {"layer_estimates": [p["depth_layer_estimate"] for p in per], "floor": 3},
        "lighting": {"per_ref": [p["lighting"] for p in per],
                     "mean_luma_floor": 70, "center40_luma_floor": 85},
        "detail": {"per_ref": [p["detail"] for p in per],
                   "edge_share_floor": round(0.6 * float(np.min([p["detail"]["edge_share"] for p in per])), 3),
                   "flat_cell_share_ceiling": round(min(0.5, 2.0 * float(np.max([p["detail"]["flat_cell_share"] for p in per])) + 0.1), 3)},
        "annotation": {"line_width_art_px": 1, "label_case": "ALL CAPS", "accent": "amber, same as the caption highlight",
                       "style": "thin leader lines, tick marks and small labels drawn inside the scene"},
        "per_ref": per,
    }
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "style_bible.json").write_text(json.dumps(bible, indent=1), encoding="utf-8")
    (out / "style_bible.md").write_text(markdown(bible), encoding="utf-8")
    print(json.dumps({k: bible[k] for k in ("grid", "dither", "caption", "depth")}, indent=1))
    print("palette:", " ".join(s["hex"] for s in palette))
    for p in per:
        print(p["ref"], p["lighting"], p["detail"], "grid", p["screen_px_per_art_px"], p["grid_confidence"])


if __name__ == "__main__":
    main()

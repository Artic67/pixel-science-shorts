"""Caption layer: top anchored, centred, 1 to 2 lines, ALL CAPS, white with *key words* in amber, on a thin
translucent dark band. Composited over quantized scene frames at assembly, so a caption edit never re-renders a
scene. Mark the highlight with asterisks: "ABOUT *11°* AN HOUR"."""
import re

import numpy as np

from . import preset
from .font import caps, font

_CACHE = {}
TRACK = 1          # extra pixel between letters, as measured on the references


def parse(text):
    """'A *KEY* WORD' -> [(word, highlighted)] in upper case."""
    words = []
    for part in re.split(r"(\*[^*]+\*)", text.strip()):
        hi = part.startswith("*") and part.endswith("*") and len(part) > 2
        for w in caps(part.strip("*")).split():
            words.append((w, hi))
    return words


def layout(text, cfg=None):
    """Wrap into at most max_lines centred lines. Returns [[(word, hi), ...], ...]; raises if it cannot fit."""
    cfg = cfg or preset()["caption"]
    fnt = font(cfg["font"])
    words = parse(text)
    full = fnt.width(" ".join(w for w, _ in words), TRACK)
    if full <= cfg["max_width"]:
        return [words]
    best = None
    for cut in range(1, len(words)):                       # balanced two-line break
        a = fnt.width(" ".join(w for w, _ in words[:cut]), TRACK)
        b = fnt.width(" ".join(w for w, _ in words[cut:]), TRACK)
        if a <= cfg["max_width"] and b <= cfg["max_width"]:
            score = abs(a - b)
            if best is None or score < best[0]:
                best = (score, cut)
    if best is None or cfg["max_lines"] < 2:
        raise ValueError(f"caption does not fit {cfg['max_lines']} lines of {cfg['max_width']} px: '{text}'")
    return [words[:best[1]], words[best[1]:]]


def render(text, pal, cfg=None, size=(270, 480), hide_numbers=False):
    """-> dict(band=(y0, y1), ink=bool mask, amber=bool mask, rim=bool mask, boxes=[line bboxes]); cached.
    hide_numbers leaves highlighted numbers undrawn (same layout), for the moment before they are spoken."""
    cfg = cfg or preset()["caption"]
    key = (text, size, cfg["band_alpha"], cfg["top_y"], cfg.get("band_pad_y"), hide_numbers)
    if key in _CACHE:
        return _CACHE[key]
    W, H = size
    fnt = font(cfg["font"])
    lines = layout(text, cfg)
    ink = np.zeros((H, W), bool)
    amber = np.zeros((H, W), bool)
    boxes = []
    for li, words in enumerate(lines):
        y = cfg["top_y"] + li * cfg["line_pitch"]
        total = fnt.width(" ".join(w for w, _ in words), TRACK)
        x = (W - total) // 2
        x0 = x
        for w, hi in words:
            m = fnt.mask(w, TRACK)
            h, ww = m.shape
            if not (hide_numbers and hi and any(ch.isdigit() for ch in w)):
                (amber if hi else ink)[y:y + h, x:x + ww] |= m
            x += ww + fnt.space + 2 * TRACK
        boxes.append((x0, y, x0 + total, y + fnt.cap_height))
    both = ink | amber
    rim = np.zeros_like(both)                               # 1 px dark outline plus a drop shadow below
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            rim |= np.roll(np.roll(both, dy, 0), dx, 1)
    rim |= np.roll(both, 2, 0)
    rim &= ~both
    y0 = max(0, cfg["top_y"] - cfg["band_pad_y"])
    y1 = min(H, cfg["top_y"] + (len(lines) - 1) * cfg["line_pitch"] + fnt.cap_height + cfg["band_pad_y"] + 1)
    out = {"band": (y0, y1), "ink": ink, "amber": amber, "rim": rim, "boxes": boxes, "lines": len(lines)}
    _CACHE[key] = out
    return out


def draw_caption(idx, pal, text, cfg=None, fade=1.0, hide_numbers=False):
    """Composite one caption over a palette-index frame; returns a new index frame.
    The band is a blend toward the band colour at band_alpha, snapped back to the palette, so the scene stays
    visible through it. fade 0..1 scales the band (used for the two-frame in and out)."""
    cfg = cfg or preset()["caption"]
    H, W = idx.shape
    r = render(text, pal, cfg, (W, H), hide_numbers)
    out = idx.copy()
    y0, y1 = r["band"]
    alpha = min(cfg["band_alpha"], cfg.get("band_alpha_max", 0.35)) * fade
    if alpha > 0:
        rgb = pal.rgb[idx[y0:y1]].astype(np.float32)
        band = np.array(pal.c(cfg["band_color"])[:3], dtype=np.float32)
        a = np.full((y1 - y0, 1, 1), alpha, dtype=np.float32)
        a[0] *= 0.5                                         # soft one-pixel edge rows
        a[-1] *= 0.5
        out[y0:y1] = pal.quantize(rgb * (1 - a) + band * a)
    if fade >= 0.5:
        out[r["rim"]] = pal.index[cfg["shadow"]]
        out[r["ink"]] = pal.index[cfg["ink"]]
        out[r["amber"]] = pal.index[cfg["highlight"]]
    return out

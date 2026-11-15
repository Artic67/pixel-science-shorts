"""Caption layer: top anchored, centred, 1 to 2 lines, ALL CAPS, white with *key words* in amber, on a thin
translucent dark band. Composited over quantized scene frames at assembly, so a caption edit never re-renders a
scene. Mark the highlight with asterisks: "ABOUT *11°* AN HOUR"."""
import re

import numpy as np

from . import preset
from .font import caps, font

_CACHE = {}
TRACK = 0          # extra pixels between letters (the face already spaces its caps)


def _w(fnt, text, cfg):
    return fnt.width(text, TRACK) * int(cfg.get("scale", 1))


def _mask(fnt, word, cfg):
    m = fnt.mask(word, TRACK)[:fnt.cap_height + 2]
    k = int(cfg.get("scale", 1))
    return np.repeat(np.repeat(m, k, 0), k, 1) if k > 1 else m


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
    full = _w(fnt, " ".join(w for w, _ in words), cfg)
    if full <= cfg["max_width"]:
        return [words]
    best = None
    for cut in range(1, len(words)):                       # balanced two-line break
        a = _w(fnt, " ".join(w for w, _ in words[:cut]), cfg)
        b = _w(fnt, " ".join(w for w, _ in words[cut:]), cfg)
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
    key = (text, size, cfg["band_alpha"], cfg["top_y"], cfg.get("band_pad_y"), cfg.get("scale", 1), cfg["font"], hide_numbers)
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
        total = _w(fnt, " ".join(w for w, _ in words), cfg)
        x = (W - total) // 2
        x0 = x
        for w, hi in words:
            m = _mask(fnt, w, cfg)
            h, ww = m.shape
            if hide_numbers and hi and any(ch.isdigit() for ch in w):
                amber[y + h - 4:y + h - 2, x:x + ww] = True    # a placeholder rule where the number will land
            else:
                (amber if hi else ink)[y:y + h, x:x + ww] |= m
            x += ww + (fnt.space + 2 * TRACK) * int(cfg.get("scale", 1))
        boxes.append((x0, y, x0 + total, y + fnt.cap_height * int(cfg.get("scale", 1))))
    both = ink | amber
    rim = np.zeros_like(both)                               # dark outline one font pixel wide, plus a drop shadow
    k = int(cfg.get("scale", 1))
    for dy in range(-k, k + 1):
        for dx in range(-k, k + 1):
            if abs(dy) + abs(dx) <= k + 1:
                rim |= np.roll(np.roll(both, dy, 0), dx, 1)
    rim |= np.roll(both, k + 1, 0)
    rim &= ~both
    y0 = max(0, cfg["top_y"] - cfg["band_pad_y"])
    y1 = min(H, cfg["top_y"] + (len(lines) - 1) * cfg["line_pitch"] + fnt.cap_height * int(cfg.get("scale", 1)) + cfg["band_pad_y"] + 1)
    out = {"band": (y0, y1), "ink": ink, "amber": amber, "rim": rim, "boxes": boxes, "lines": len(lines)}
    _CACHE[key] = out
    return out


def arrival(age_frames):
    """(dy, fade) for a caption that has been up for this many frames: it drops in from 5 px above, overshoots
    by one pixel, settles, while its band fades up. Whole pixels only."""
    steps = (-5, -3, -1, 1, 1, 0)
    if age_frames >= len(steps):
        return 0, 1.0
    return steps[max(0, int(age_frames))], min(1.0, (int(age_frames) + 1) / 4)


def draw_caption(idx, pal, text, cfg=None, fade=1.0, hide_numbers=False, dy=0):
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
        sh = (lambda m: np.roll(m, dy, 0)) if dy else (lambda m: m)
        out[sh(r["rim"])] = pal.index[cfg["shadow"]]
        out[sh(r["ink"])] = pal.index[cfg["ink"]]
        out[sh(r["amber"])] = pal.index[cfg["highlight"]]
    return out

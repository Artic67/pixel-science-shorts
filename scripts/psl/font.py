"""Bitmap text from baked glyph atlases (assets/fonts/*.json). Whole-pixel anchors, integer scale, tabular digits."""
import json
from functools import lru_cache

import numpy as np

from . import ROOT


def caps(s):
    """Upper case for display, keeping the micro sign (str.upper turns it into a Greek capital)."""
    return "\u00b5".join(part.upper() for part in str(s).split("\u00b5"))


# Hand fixes on top of the baked atlas (kept here so a re-bake cannot bring the faults back).
# oy is relative to the atlas, "base" means the glyph's last row sits on the baseline (cap_top + cap_height - 1).
GLYPH_FIXES = {
    "label8": {
        ".": {"adv": 3, "ox": 1, "base": 0, "rows": ["1"]},                    # was one row above the baseline
        ",": {"adv": 4, "ox": 1, "base": 1, "rows": ["01", "10"]},             # sits on the baseline, tail drops
        "%": {"adv": 7, "ox": 1, "base": 0, "rows": ["11001", "11010", "00100", "01011", "10011"]},  # o / o
    },
}


class Font:
    def __init__(self, name):
        a = json.loads((ROOT / "assets" / "fonts" / f"{name}.json").read_text(encoding="utf-8"))
        self.name, self.size = name, a["size"]
        self.cap_top, self.cap_height, self.digit_cell = a["cap_top"], a["cap_height"], a["digit_cell"]
        base_row = self.cap_top + self.cap_height - 1
        for ch, fx in GLYPH_FIXES.get(name, {}).items():
            a["glyphs"][ch] = {"adv": fx["adv"], "ox": fx["ox"], "rows": fx["rows"],
                               "oy": base_row + fx["base"] - len(fx["rows"]) + 1}
        self.glyphs = {}
        for ch, g in a["glyphs"].items():
            bits = np.array([[c == "1" for c in row] for row in g["rows"]], dtype=bool) if g["rows"] else np.zeros((0, 0), bool)
            self.glyphs[ch] = (g["adv"], g["ox"], g["oy"], bits)
        self.space = self.glyphs[" "][0]

    def glyph(self, ch):
        return self.glyphs.get(ch) or self.glyphs["?"]

    def width(self, text, tracking=0):
        if not text:
            return 0
        return sum(self.glyph(c)[0] + tracking for c in text) - tracking

    def mask(self, text, tracking=0):
        """Boolean mask of one line; row 0 is the cap top, height is the cap height plus room for descenders."""
        w = max(1, self.width(text, tracking))
        h = self.cap_height + 4
        m = np.zeros((h, w + 2), dtype=bool)
        x = 0
        for ch in text:
            adv, ox, oy, bits = self.glyph(ch)
            gh, gw = bits.shape
            y0, x0 = oy - self.cap_top, x + ox
            ys, xs = max(0, y0), max(0, x0)
            ye, xe = min(h, y0 + gh), min(w + 2, x0 + gw)
            if ye > ys and xe > xs:
                m[ys:ye, xs:xe] |= bits[ys - y0:ye - y0, xs - x0:xe - x0]
            x += adv + tracking
        return m[:, :w]


@lru_cache(maxsize=4)
def font(name):
    return Font(name)


def outline(mask):
    """8-neighbour dilation minus the mask: the dark rim that keeps text readable on any backdrop."""
    p = np.pad(mask, 1)
    d = np.zeros_like(p)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            d |= np.roll(np.roll(p, dy, 0), dx, 1)
    return d, p


def draw_text(rgb, text, x, y, color, fnt, outline_color=None, align="left", scale=1, tracking=0):
    """Draw one line into an RGB array (uint8 or float). (x, y) is the cap-top anchor in whole pixels.
    Returns the ink bounding box (x0, y0, x1, y1)."""
    x, y = int(x), int(y)
    m = fnt.mask(text, tracking)
    if scale > 1:
        m = np.repeat(np.repeat(m, scale, 0), scale, 1)
    h, w = m.shape
    if align == "center":
        x -= w // 2
    elif align == "right":
        x -= w
    H, W = rgb.shape[:2]

    def put(mask, ox, oy, col):
        mh, mw = mask.shape
        ys, xs = max(0, oy), max(0, ox)
        ye, xe = min(H, oy + mh), min(W, ox + mw)
        if ye <= ys or xe <= xs:
            return
        sub = mask[ys - oy:ye - oy, xs - ox:xe - ox]
        rgb[ys:ye, xs:xe][sub] = col

    if outline_color is not None:
        d, p = outline(m)
        put(d & ~p, x - 1, y - 1, outline_color)
    put(m, x, y, color)
    ys, xs = np.where(m)
    if len(xs) == 0:
        return (x, y, x, y)
    return (x + int(xs.min()), y + int(ys.min()), x + int(xs.max()) + 1, y + int(ys.max()) + 1)

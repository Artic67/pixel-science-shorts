"""Palette, colour grade and the final quantize with screen-anchored Bayer dither."""
import numpy as np

from . import preset

BAYER4 = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], dtype=np.float32) + 0.5) / 16 - 0.5
BAYER8 = None


def bayer8():
    global BAYER8
    if BAYER8 is None:
        b4 = ((BAYER4 + 0.5) * 16 - 0.5).astype(int)
        b8 = np.block([[4 * b4, 4 * b4 + 2], [4 * b4 + 3, 4 * b4 + 1]])
        BAYER8 = (b8 + 0.5) / 64
    return BAYER8


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


class Palette:
    """Named colours plus a 64-cube lookup from RGB to the nearest palette index."""

    def __init__(self, colors=None, spread=None):
        p = preset()
        colors = colors or p["palette"]["colors"]
        self.names = list(colors)
        self.rgb = np.array([hex_rgb(colors[n]) for n in self.names], dtype=np.uint8)
        self.index = {n: i for i, n in enumerate(self.names)}
        self.spread = float(spread if spread is not None else p["dither"]["spread"])
        self.band = float(p["dither"].get("band", 0.75))
        self.inks = [self.index[n] for n in p["palette"]["caption_inks"] if n in self.index]
        self._lut = None
        self._exact = {tuple(int(v) for v in c): i for i, c in enumerate(self.rgb)}

    def c(self, name):
        """RGB tuple of a named colour (or pass an (r, g, b) tuple through)."""
        if isinstance(name, str):
            return tuple(int(v) for v in self.rgb[self.index[name]])
        return tuple(name)

    def mix(self, a, b, t):
        a, b = np.array(self.c(a), dtype=np.float32), np.array(self.c(b), dtype=np.float32)
        return tuple(a + (b - a) * t)

    @property
    def lut(self):
        if self._lut is None:
            g = (np.arange(64, dtype=np.float32) * 4 + 2)
            grid = np.stack(np.meshgrid(g, g, g, indexing="ij"), -1).reshape(-1, 3)
            scene = np.array([i for i in range(len(self.rgb)) if i not in self.inks])
            pal = self.rgb[scene].astype(np.float32)
            w = np.array([0.30, 0.59, 0.11], dtype=np.float32)            # perceptual weights
            best = np.zeros(len(grid), dtype=np.int64)
            bestd = np.full(len(grid), np.inf, dtype=np.float32)
            for k, col in enumerate(pal):
                d = (((grid - col) ** 2) * w).sum(1)
                m = d < bestd
                best[m], bestd[m] = k, d[m]
            self._lut = scene[best].astype(np.uint8).reshape(64, 64, 64)
        return self._lut

    def nearest(self, rgb):
        q = np.clip(rgb, 0, 255).astype(np.uint8) >> 2
        return self.lut[q[..., 0], q[..., 1], q[..., 2]]

    def quantize(self, rgb, dither=True):
        """Float RGB frame -> palette indices. A pixel becomes its nearest palette colour. Only where the colour
        sits between two palette colours (a gradient band or the edge of a light pool) a 2x2 checker blends the
        two, fixed to the screen. Flat fills stay flat, so there is no stipple and no shimmer."""
        h, w, _ = rgb.shape
        base = self.nearest(rgb)
        if not dither:
            return base
        d = self.spread * 0.5
        lo, hi = self.nearest(rgb - d), self.nearest(rgb + d)
        alt = np.where(hi != base, hi, lo)
        pr = self.rgb.astype(np.float32)
        d1 = np.abs(rgb - pr[base]).sum(-1)
        d2 = np.abs(rgb - pr[alt]).sum(-1)
        between = (alt != base) & (d1 > self.band * d2)          # only close to the midpoint of the two colours
        yy, xx = np.mgrid[0:h, 0:w]
        even = ((yy + xx) & 1) == 0
        out = base.copy()
        out[between & even] = alt[between & even]
        return out

    def to_rgb(self, idx):
        return self.rgb[idx]


def grade(rgb, g):
    """Colour grade applied before the quantize, so the frame stays on the palette. g: warmth, brightness,
    contrast, saturation; each 0 is neutral, the useful range is about -0.5..0.5."""
    if not g:
        return rgb
    out = rgb
    b = float(g.get("brightness", 0))
    c = float(g.get("contrast", 0))
    s = float(g.get("saturation", 0))
    wm = float(g.get("warmth", 0))
    if c:
        out = (out - 110) * (1 + c) + 110
    if b:
        out = out + 255 * b * (1 - out / 255) * (out / 255 + 0.35)
    if s:
        lum = (out * np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)).sum(-1, keepdims=True)
        out = lum + (out - lum) * (1 + s)
    if wm:
        out = out * np.array([1 + 0.22 * wm, 1 + 0.05 * wm, 1 - 0.24 * wm], dtype=np.float32)
    return np.clip(out, 0, 255)

"""Drawing surface for pixel art: aliased primitives (Pillow) plus numpy textures. Colours are palette names or RGB.

A Canvas is an RGBA image in world pixels. Flat shapes drawn with palette names stay exact palette colours through
the final quantize; gradients and blends are left as in-between RGB and get the screen-anchored dither there."""
import math

import numpy as np
from PIL import Image, ImageDraw

from .font import draw_text, font


class _Draw:
    """ImageDraw with an origin: scene code draws in home-view coordinates, the canvas keeps a margin around it."""

    def __init__(self, im, ox, oy):
        self._d, self.ox, self.oy = ImageDraw.Draw(im), ox, oy

    def _box(self, b):
        return [b[0] + self.ox, b[1] + self.oy, b[2] + self.ox, b[3] + self.oy]

    def _pts(self, pts):
        return [(x + self.ox, y + self.oy) for x, y in pts]

    def rectangle(self, box, **k):
        self._d.rectangle(self._box(box), **k)

    def ellipse(self, box, **k):
        self._d.ellipse(self._box(box), **k)

    def arc(self, box, a0, a1, **k):
        self._d.arc(self._box(box), a0, a1, **k)

    def line(self, pts, **k):
        self._d.line(self._pts(pts), **k)

    def polygon(self, pts, **k):
        self._d.polygon(self._pts(pts), **k)

    def point(self, pts, **k):
        self._d.point(self._pts(pts), **k)


class Canvas:
    def __init__(self, w, h, pal, fill=None, ox=0, oy=0):
        """w, h: full size in pixels including the margin; (ox, oy): where home-view (0, 0) sits inside it."""
        self.w, self.h, self.pal, self.ox, self.oy = int(w), int(h), pal, int(ox), int(oy)
        self.im = Image.new("RGBA", (self.w, self.h), self._c(fill) if fill is not None else (0, 0, 0, 0))
        self.d = _Draw(self.im, self.ox, self.oy)
        self.texts = []                  # [(text, ink box in home-view px)]: G39 measures every text the kit draws

    def _c(self, color, alpha=255):
        if color is None:
            return None
        c = self.pal.c(color)
        if len(c) == 4:
            return tuple(int(round(v)) for v in c)
        return tuple(int(round(v)) for v in c) + (int(alpha),)

    # ---- primitives (all aliased, whole pixels) ----
    def rect(self, x, y, w, h, color, alpha=255):
        if w <= 0 or h <= 0:
            return
        x, y = int(round(x)), int(round(y))
        self.d.rectangle([x, y, x + int(round(w)) - 1, y + int(round(h)) - 1], fill=self._c(color, alpha))

    def frame(self, x, y, w, h, color):
        x, y = int(round(x)), int(round(y))
        self.d.rectangle([x, y, x + int(round(w)) - 1, y + int(round(h)) - 1], outline=self._c(color))

    def line(self, pts, color, width=1, alpha=255):
        self.d.line([(int(round(px)), int(round(py))) for px, py in pts], fill=self._c(color, alpha), width=width)

    def ellipse(self, cx, cy, rx, ry, color=None, outline=None, alpha=255):
        box = [int(round(cx - rx)), int(round(cy - ry)), int(round(cx + rx)), int(round(cy + ry))]
        self.d.ellipse(box, fill=self._c(color, alpha), outline=self._c(outline))

    def arc(self, cx, cy, rx, ry, a0, a1, color, width=1):
        box = [int(round(cx - rx)), int(round(cy - ry)), int(round(cx + rx)), int(round(cy + ry))]
        self.d.arc(box, a0, a1, fill=self._c(color), width=width)

    def poly(self, pts, color, outline=None, alpha=255):
        self.d.polygon([(int(round(px)), int(round(py))) for px, py in pts], fill=self._c(color, alpha),
                       outline=self._c(outline))

    def px(self, x, y, color, alpha=255):
        x, y = int(round(x)) + self.ox, int(round(y)) + self.oy
        if 0 <= x < self.w and 0 <= y < self.h:
            self.im.putpixel((x, y), self._c(color, alpha))

    def dots(self, pts, color):
        self.d.point([(int(round(px)), int(round(py))) for px, py in pts], fill=self._c(color))

    def text(self, s, x, y, color="cream1", outline="ink", fnt="label8", align="left", scale=1):
        a = self.get()
        rgb = a[..., :3]
        before = rgb.copy()
        box = draw_text(rgb, s, int(x) + self.ox, int(y) + self.oy, self.pal.c(color), font(fnt), self.pal.c(outline) if outline else None, align, scale)
        a[..., 3][(rgb != before).any(-1)] = 255
        self.set(a)
        if box[2] > box[0]:
            self.texts.append((s, (box[0] - self.ox, box[1] - self.oy, box[2] - self.ox, box[3] - self.oy)))
        return box

    def blit(self, src, x, y):
        """Paste another canvas (or RGBA image) using its alpha."""
        im = src.im if isinstance(src, Canvas) else src
        self._blit_clip(im, int(round(x)) + self.ox, int(round(y)) + self.oy)

    def _blit_clip(self, im, x, y):
        x0, y0 = max(0, -x), max(0, -y)
        x1, y1 = min(im.width, self.w - x), min(im.height, self.h - y)
        if x1 > x0 and y1 > y0:
            self.im.alpha_composite(im.crop((x0, y0, x1, y1)), (x + x0, y + y0))

    # ---- numpy access ----
    def get(self):
        return np.array(self.im)

    def set(self, a):
        self.im = Image.fromarray(np.ascontiguousarray(a).astype(np.uint8), "RGBA")
        self.d = _Draw(self.im, self.ox, self.oy)

    def array(self):
        return np.asarray(self.im)

    def copy(self):
        c = Canvas.__new__(Canvas)
        c.w, c.h, c.pal, c.ox, c.oy = self.w, self.h, self.pal, self.ox, self.oy
        c.im = self.im.copy()
        c.d = _Draw(c.im, c.ox, c.oy)
        c.texts = list(self.texts)
        return c

    # ---- gradients and textures ----
    def vgrad(self, x, y, w, h, stops):
        """Vertical gradient; stops are [(pos 0..1, colour), ...]. Left as smooth RGB, dithered at the end."""
        x, y, w, h = int(x) + self.ox, int(y) + self.oy, int(w), int(h)
        if y < 0:
            y, h = 0, h + y
        a = self.get()
        pos = np.array([s[0] for s in stops], dtype=np.float32)
        cols = np.array([self.pal.c(s[1])[:3] for s in stops], dtype=np.float32)
        t = np.linspace(0, 1, h, dtype=np.float32)
        col = np.stack([np.interp(t, pos, cols[:, k]) for k in range(3)], -1)
        x = max(0, x)
        n = a[y:y + h, x:x + w].shape[0]
        a[y:y + h, x:x + w, :3] = np.clip(col[:n, None, :], 0, 255)
        a[y:y + h, x:x + w, 3] = 255
        self.set(a)

    def speckle(self, x, y, w, h, colors, density, rng, mask_color=None):
        """Scatter single pixels of the given colours (texture for large flat surfaces)."""
        a = self.get()
        x, y = int(x) + self.ox, int(y) + self.oy
        sub = a[max(0, y):max(0, int(y + h)), max(0, x):max(0, int(x + w))]
        hit = rng.random(sub.shape[:2]) < density
        if mask_color is not None:
            hit &= (sub[..., :3] == np.array(self.pal.c(mask_color), dtype=np.uint8)).all(-1)
        hit &= sub[..., 3] > 0
        pick = rng.integers(0, len(colors), sub.shape[:2])
        for i, c in enumerate(colors):
            sub[hit & (pick == i), :3] = self.pal.c(c)
        self.set(a)

    def bricks(self, x, y, w, h, bw, bh, colors, mortar, rng):
        x, y, w, h = int(x), int(y), int(w), int(h)
        self.rect(x, y, w, h, mortar)
        row = 0
        for yy in range(y, y + h, bh):
            off = (bw // 2) if row % 2 else 0
            for xx in range(x - off, x + w, bw):
                c = colors[int(rng.integers(0, len(colors)))] if rng.random() < 0.45 else colors[0]
                x0, x1 = max(x, xx), min(x + w, xx + bw - 1)
                if x1 > x0:
                    self.rect(x0, yy, x1 - x0, min(bh - 1, y + h - yy), c)
            row += 1

    def rim(self, color, dx=-1, dy=-1, alpha=255):
        """Rim light: recolour edge pixels that face the light direction (dx, dy)."""
        a = self.get()
        solid = a[..., 3] > 0
        shifted = np.roll(np.roll(solid, -dy, 0), -dx, 1)
        edge = solid & ~shifted
        a[edge, :3] = self.pal.c(color)[:3]
        self.set(a)

    def shade(self, color, dx=1, dy=1):
        """Core shadow on the side away from the light."""
        self.rim(color, -dx, -dy)


def value_noise(w, h, scale, seed, octaves=3):
    """Tileable-free value noise in 0..1, deterministic per seed."""
    rng = np.random.default_rng(seed)
    out = np.zeros((h, w), dtype=np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        s = max(1.0, scale / (2 ** o))
        gw, gh = int(w / s) + 3, int(h / s) + 3
        g = rng.random((gh, gw)).astype(np.float32)
        xs, ys = np.arange(w) / s, np.arange(h) / s
        x0, y0 = xs.astype(int), ys.astype(int)
        fx, fy = xs - x0, ys - y0
        fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
        a = g[y0][:, x0] * (1 - fx) + g[y0][:, x0 + 1] * fx
        b = g[y0 + 1][:, x0] * (1 - fx) + g[y0 + 1][:, x0 + 1] * fx
        out += amp * (a * (1 - fy[:, None]) + b * fy[:, None])
        tot += amp
        amp *= 0.5
    return out / tot


def ridge(w, base, amp, seed, rough=0.55, detail=6):
    """Midpoint-displacement skyline: heights (pixels above base) for mountains and hills."""
    rng = np.random.default_rng(seed)
    n = 2 ** detail + 1
    hgt = np.zeros(n)
    hgt[0], hgt[-1] = rng.random() * amp, rng.random() * amp
    stepn, a = n - 1, amp
    while stepn > 1:
        half = stepn // 2
        for i in range(half, n - 1, stepn):
            hgt[i] = (hgt[i - half] + hgt[i + half]) / 2 + (rng.random() - 0.5) * a
        a *= rough
        stepn = half
    xs = np.linspace(0, n - 1, w)
    return base + np.clip(np.interp(xs, np.arange(n), hgt), 0, None)


def perspective_floor(cv, horizon, bottom, vanish_x, tile, colors, haze, angle=0.0, accent=None, rng=None,
                      cam_h=60.0, x0=None, x1=None, focal=400.0):
    """Checker floor in one-point perspective. colors: (a, b) tile colours; haze: colour the far tiles fade to.
    angle turns the grid (radians); accent adds a small diamond inlay to some tiles."""
    x0 = -cv.ox if x0 is None else x0
    x1 = cv.w - cv.ox if x1 is None else x1
    bottom = min(bottom, cv.h - cv.oy)
    a = cv.get()
    ys = np.arange(int(horizon) + 1, int(bottom))
    xs = np.arange(int(x0), int(x1))
    Y, X = np.meshgrid(ys, xs, indexing="ij")
    z = cam_h * focal / (Y - horizon)                    # depth grows toward the horizon
    wx = (X - vanish_x) * z / focal
    ca, sa = math.cos(angle), math.sin(angle)
    u, v = wx * ca - z * sa, wx * sa + z * ca
    iu, iv = np.floor(u / tile).astype(int), np.floor(v / tile).astype(int)
    fu, fv = u / tile - iu, v / tile - iv
    check = (iu + iv) % 2 == 0
    ca_, cb_ = np.array(cv.pal.c(colors[0])[:3], np.float32), np.array(cv.pal.c(colors[1])[:3], np.float32)
    col = np.where(check[..., None], ca_, cb_).astype(np.float32)
    h = (iu * 73856093 ^ iv * 19349663) & 0xFFFF
    if len(colors) > 2:                                  # per-tile variation
        for k, extra in enumerate(colors[2:]):
            col[(h % 7 == k + 1)] = cv.pal.c(extra)[:3]
    if accent is not None:
        dia = (np.abs(fu - 0.5) + np.abs(fv - 0.5) < 0.2) & (h % 3 == 0) & (z < 520)
        col[dia] = cv.pal.c(accent)[:3]
    # distance haze in 4 flat steps, each snapped to an exact palette colour: clean bands, no speckle
    fade = np.floor(np.clip((z - 190) / 520, 0, 1) * 4) / 4
    hz = np.array(cv.pal.c(haze)[:3], np.float32)
    mixed = col * (1 - fade[..., None]) + hz * fade[..., None]
    snapped = cv.pal.rgb[cv.pal.nearest(mixed)].astype(np.float32)
    col = np.where((fade > 0)[..., None], snapped, col)
    col[z > 760] = hz                                    # past this the tiles are smaller than a pixel
    r0, c0 = ys[0] + cv.oy, int(x0) + cv.ox
    a[r0:r0 + len(ys), c0:c0 + len(xs), :3] = np.clip(col, 0, 255)
    a[r0:r0 + len(ys), c0:c0 + len(xs), 3] = 255
    cv.set(a)


def disc_mask(r):
    y, x = np.mgrid[-r:r + 1, -r:r + 1]
    return x * x + y * y <= r * r + r * 0.5

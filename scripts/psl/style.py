"""House style tokens and pixel helpers (GRAPHICS_QA_RULES section 0, R6, R17). Library v1.

Values come from the four approved films (game-water, sun-bombs, airplane-windows, acid-rain); film sessions read
them from here and never re-pick them. Generated functions keep the films' code unchanged so the films re-render the
same; see ASSETS.md for the call examples."""
import math
from functools import lru_cache

import numpy as np
from PIL import Image

from psl.canvas import value_noise
from psl.palette import Palette

_PAL = Palette()
B4 = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], np.float32) / 16.0 + 1 / 32.0


# from films/airplane-windows/local_aw_art.py (rgb)
def rgb(name):
    return np.array(_PAL.c(name)[:3], np.float32)


# from films/airplane-windows/local_aw_art.py (blit_arr)
def blit_arr(cv, arr, x, y):
    """Paste an RGBA float/uint8 array with its top-left at home-view (x, y)."""
    a = np.clip(arr, 0, 255).astype(np.uint8)
    cv.blit(Image.fromarray(a, "RGBA"), x, y)


# from films/airplane-windows/local_aw_art.py (snap)
def snap(cv):
    """Snap a canvas to the nearest palette colours without dither: a plane stays flat bands instead of checker pixels."""
    a = cv.get()
    idx = _PAL.quantize(a[..., :3].astype(np.float32), dither=False)
    a[..., :3] = _PAL.rgb[idx]
    cv.set(a)


# from films/airplane-windows/local_aw_art.py (texture)
def texture(cv, step=4, dash=3, period=7, k=0.88, calm=150):
    """R17 material texture: short dashes, about 12% darker, laid in a brick pattern only where the plane is flat
    (3x3 neighbourhood uniform). Clustered dashes, never single pixels, so dither placement stays clean."""
    a = cv.get()
    rgb = a[..., :3].astype(np.int16)
    H, W = rgb.shape[:2]
    flat = np.ones((H, W), bool)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            flat &= (np.abs(np.roll(rgb, (dy, dx), (0, 1)) - rgb).sum(-1) == 0)
    yy, xx = np.mgrid[0:H, 0:W]
    pat = ((yy - cv.oy) % step == 0) & (((xx - cv.ox) + ((yy - cv.oy) // step) * 5) % period < dash)
    m = flat & pat & (a[..., 3] > 0) & ((yy - cv.oy) >= calm)       # nothing under the caption band
    a[m, :3] = np.clip(a[m, :3].astype(np.int16) - 18, 0, 255).astype(np.uint8)
    cv.set(a)


# from films/airplane-windows/local_aw_art.py (blotch)
def blotch(cv, box, colors, seed, scale=7.0, thresholds=(0.45, 0.6)):
    """Blotchy texture in exact palette colours (no isolated pixels): nebulae, brushed metal, panel grain."""
    x0, y0, x1, y1 = (int(v) for v in box)
    w, h = x1 - x0, y1 - y0
    n = value_noise(w, h, scale, seed, 3)
    a = cv.get()
    X, Y = x0 + cv.ox, y0 + cv.oy
    sub = a[max(0, Y):Y + h, max(0, X):X + w]
    nn = n[max(0, -Y):max(0, -Y) + sub.shape[0], max(0, -X):max(0, -X) + sub.shape[1]]
    for th, c in zip(thresholds, colors[1:]):
        m = nn > th
        sub[m, :3] = rgb(c)
        sub[m, 3] = 255
    cv.set(a)


# from films/acid-rain/local_ar_art.py (streaks)
def streaks(cv, box, color, step=6, period=17, length=7, phase=0.0, mask=None):
    """Rows of short dashes: cloud streets, current lines, map grids. Adds fine edges without isolated pixels.
    mask: optional fn(x, y) -> bool, dashes only where it is true."""
    x0, y0, x1, y1 = box
    for yy in range(int(y0), int(y1), step):
        off = (yy * 5 + int(phase)) % period
        for xx in range(int(x0) + off, int(x1) - length, period):
            if mask is None or mask(xx, yy):
                cv.rect(xx, yy, length, 1, color)


# from films/airplane-windows/local_aw_art.py (rrect_pts)
def rrect_pts(cx, cy, w, h, r, n=10):
    """Rounded rectangle polygon, w x h, corner radius r (clamped), clockwise from the top-left arc."""
    r = max(0.0, min(r, w / 2, h / 2))
    pts = []
    for (ax, ay, a0) in ((cx - w / 2 + r, cy - h / 2 + r, 180), (cx + w / 2 - r, cy - h / 2 + r, 270),
                         (cx + w / 2 - r, cy + h / 2 - r, 0), (cx - w / 2 + r, cy + h / 2 - r, 90)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((ax + r * math.cos(a), ay + r * math.sin(a)))
    return pts


# from archetypes/bk_water_art.py (bayer)
def bayer(h, w, oy=0, ox=0):
    yy = (np.arange(h)[:, None] + oy) % 4
    xx = (np.arange(w)[None, :] + ox) % 4
    return B4[yy, xx]


# from sun-explosions/local_archetypes/bk_sb_space.py (_glow)
def glow(cv, cx, cy, rx, ry, col="violet0", col2="indigo"):
    cv.ellipse(cx, cy, rx, ry, col2, alpha=110)
    cv.ellipse(cx, cy, rx * 0.6, ry * 0.6, col, alpha=120)


# from archetypes/bk_water.py (chip)
def chip(cv, x, y, text, accent=False):
    """Solid label box at size 2 (G39: 32 px glyphs at 1080 x 1920), drawn in a layer."""
    tmp = cv.copy()
    box = tmp.text(text, x + 3, y + 2, "cream1", None, scale=2)
    w = box[2] - box[0] + 6
    h = box[3] - box[1] + 4
    cv.rect(x, y, w, h, "amber" if accent else "ink")
    cv.frame(x, y, w, h, "ink" if accent else "slate3")
    cv.text(text, x + 3, y + 2, "ink" if accent else "cream1", None, scale=2)


# from archetypes/bk_water.py (_chips)
def chip_plane(sc, fn, name="chips"):
    """Screen-fixed chip plane (k = 0, no parallax): fn(t) -> [(x, y, text, accent)]."""
    def draw(cv, t):
        for x, y, text, acc in fn(t):
            chip(cv, x, y, text, acc)
    from psl import depth
    depth.plane(sc, name, 1.0, draw, static=False, role="ui", k=0.0, haze=0.0)


# ====================================================================== tokens (house style, section 0)
LIB_VERSION = "1.0.0"          # printed in every delivery log; bump in a consolidation session

W, H = 270, 480                # logical frame (home view); output is SCALE x larger with nearest neighbour
SCALE = 4                      # 270 x 480 -> 1080 x 1920
MARGIN = 48                    # canvas margin around the home view (parallax room)
FONT = "label8"                # pixel font for chips and labels; captions use the preset caption font
CHIP_SCALE = 2                 # G39: 32 px glyphs at 1080 x 1920

# One warm accent, reserved for the hero, the caption keyword and key numbers (never elsewhere at full saturation).
ACCENT = "amber"
ACCENT_RAMP = ("gold", "amber", "orange")

# Base families from the four approved films. A film names one in film.json ("palette": "storm"); haze is the colour
# far planes blend toward, band is the caption band tint, sky is the top-to-horizon ramp for sky_bands().
PALETTES = {
    "water": {"film": "game-water", "base": ("slate0", "slate1", "slate2", "slate3", "blue0", "blue1", "grey3"),
              "haze": "blue1", "band": "grey4", "sky": ("blue1", "sky", "cream0", "cream1"), "ground": ("slate2", "slate1")},
    "windows": {"film": "airplane-windows", "base": ("slate0", "slate1", "slate2", "slate3", "grey1", "grey2", "grey3"),
                "haze": "grey3", "band": "grey4", "sky": ("blue0", "blue1", "sky", "cream0"), "ground": ("slate1", "slate0")},
    "sun": {"film": "sun-bombs", "base": ("ink", "navy", "deep", "indigo", "violet0", "violet1", "mauve"),
            "haze": "violet1", "band": "navy", "sky": ("navy", "indigo", "violet0", "violet1"), "ground": ("grey1", "slate1")},
    "storm": {"film": "acid-rain", "base": ("soot", "slate0", "slate1", "grey1", "grey2", "green0", "green1"),
              "haze": "grey2", "band": "grey3", "sky": ("soot", "slate1", "grey1", "grey2"), "ground": ("green0", "green1")},
}
DEFAULT_PALETTE = "water"

# Safe zones (R6), in home-view pixels of the 270 x 480 frame.
SAFE = {
    "caption": (0, 0, W, round(H * 0.22)),             # top 22 %: caption band
    "source": (0, round(H * 0.88), W, H),              # bottom 12 %: source chip
    "left": (0, round(H * 0.22), 40, round(H * 0.88)),   # value chips may sit in the side margins
    "right": (W - 40, round(H * 0.22), W, round(H * 0.88)),
}


def palette(name=None):
    """Named base family (PALETTES) with the accent added: {'base', 'haze', 'band', 'sky', 'ground', 'accent'}."""
    p = dict(PALETTES[name or DEFAULT_PALETTE])
    p["accent"] = ACCENT
    return p


def keyword(text, word):
    """Caption text with exactly one keyword in the accent colour, in the caption engine's *markup*.
    keyword("RAIN IS ACID", "ACID") -> "RAIN IS *ACID*". Raises if the word is missing or a keyword is already marked."""
    if "*" in text:
        raise ValueError("caption already has a marked keyword")
    i = text.upper().find(word.upper())
    if i < 0:
        raise ValueError(f"keyword {word!r} not in caption {text!r}")
    return text[:i] + "*" + text[i:i + len(word)] + "*" + text[i + len(word):]


def text_box(cv, text, x, y, scale=CHIP_SCALE):
    """(x0, y0, x1, y1) a chip of this text would cover at (x, y), without drawing."""
    tmp = cv.copy()
    b = tmp.text(text, x + 3, y + 2, "cream1", None, scale=scale)
    return (x, y, x + (b[2] - b[0]) + 6, y + (b[3] - b[1]) + 4)


def boxed(cv, text, x, y, fill="ink", border=ACCENT, color="cream1", scale=CHIP_SCALE):
    """Dark chip with a 1 px border (house style). Returns its box."""
    x0, y0, x1, y1 = text_box(cv, text, x, y, scale)
    cv.rect(x0, y0, x1 - x0, y1 - y0, fill)
    cv.frame(x0, y0, x1 - x0, y1 - y0, border)
    cv.text(text, x + 3, y + 2, color, None, scale=scale)
    return (x0, y0, x1, y1)


def value_chip(cv, text, x, y, target=None, accent=True):
    """Value chip beside the object it labels. target (tx, ty): a 1 px leader line from the nearest chip edge to the
    object when the chip does not touch it. The number is drawn in the accent colour."""
    box = text_box(cv, text, x, y)
    if target is not None:
        tx, ty = target
        x0, y0, x1, y1 = box
        if not (x0 <= tx <= x1 and y0 <= ty <= y1):
            sx = min(max(tx, x0), x1)
            sy = min(max(ty, y0), y1)
            cv.line([(sx, sy), (tx, ty)], "grey4")
            cv.px(tx, ty, ACCENT)
    return boxed(cv, text, x, y, color=ACCENT if accent else "cream1")


def qualifier_chip(cv, text, x, y):
    """Qualifier on a model number, an assumption or a log axis ("ILLUSTRATIVE MODEL", "LOG SCALE"): small, grey border."""
    return boxed(cv, text.upper(), x, y, fill="ink", border="slate3", color="grey4", scale=1)


def source_chip(cv, name, y=None):
    """'SRC: NAME' centred in the bottom safe zone (every scene that shows a sourced fact)."""
    s = f"SRC: {name.upper()}"
    x0, y0, x1, y1 = text_box(cv, s, 0, 0, scale=1)
    w = x1 - x0
    yy = SAFE["source"][1] + 18 if y is None else y
    return boxed(cv, s, (W - w) // 2, yy, fill="ink", border="slate3", color="grey4", scale=1)


def boxes_overlap(a, b, pad=0):
    return not (a[2] + pad <= b[0] or b[2] + pad <= a[0] or a[3] + pad <= b[1] or b[3] + pad <= a[1])


def in_safe(box, zone):
    z = SAFE[zone]
    return box[0] >= z[0] and box[1] >= z[1] and box[2] <= z[2] and box[3] <= z[3]


def dither_gradient(cv, y0, y1, colors, x0=None, x1=None):
    """Linear vertical gradient through palette colours with 4 x 4 ordered dither (house rule: no smooth ramps)."""
    a = cv.get()
    H, Wc = a.shape[:2]
    r0, r1 = max(0, int(y0 + cv.oy)), min(H, int(y1 + cv.oy))
    c0 = 0 if x0 is None else max(0, int(x0 + cv.ox))
    c1 = Wc if x1 is None else min(Wc, int(x1 + cv.ox))
    if r1 <= r0 or c1 <= c0:
        return
    cols = np.stack([np.array(cv.pal.c(c)[:3], np.float32) for c in colors])
    u = (np.arange(r0, r1) - r0) / max(1, r1 - r0 - 1)
    pos = u * (len(colors) - 1)
    th = bayer(r1 - r0, c1 - c0, r0, c0)
    lev = np.clip(np.floor(pos[:, None] + th), 0, len(colors) - 1).astype(int)
    a[r0:r1, c0:c1, :3] = cols[lev].astype(np.uint8)
    a[r0:r1, c0:c1, 3] = 255
    cv.set(a)

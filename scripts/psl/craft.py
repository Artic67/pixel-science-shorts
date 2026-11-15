"""Pixel-art craft: hue-shifted colour ramps and shaded building blocks.

A material is a ramp of 5 or 6 palette colours from shadow to light. Shadows lean blue-violet, lights lean warm
amber, and no step is a pure grey. Shapes are shaded by picking ramp steps from a simple normal or height estimate,
so there are no flat fills: every form has a lit side, a core tone, a shadow side, a contact shadow and a
selective outline in the darkest step of its own ramp (never black)."""
import math

import numpy as np

RAMPS = {
    "stone": ["indigo", "slate1", "slate3", "grey1", "grey3", "cream0"],
    "plaster": ["violet0", "violet1", "mauve", "taupe", "grey3", "cream0"],
    "brick": ["violet0", "maroon", "rose", "salmon", "tan", "gold"],
    "wood": ["soot", "umber", "brown", "ochre", "tan", "gold"],
    "brass": ["umber", "brown", "ochre", "gold", "cream0", "cream1"],
    "iron": ["navy", "slate0", "slate2", "blue0", "blue1", "grey4"],
    "foliage": ["deep", "green0", "green1", "green2", "gold"],
    "roof": ["soot", "maroon", "rust", "orange", "gold"],
    "water": ["navy", "indigo", "violet1", "blue0", "blue1"],
    "glow": ["rust", "orange", "gold", "cream0", "cream1"],
    "night": ["navy", "indigo", "violet0", "violet1", "mauve"],
    "paper": ["mauve", "taupe", "grey3", "cream0", "cream1"],
    "moonrock": ["indigo", "slate2", "blue0", "blue1", "grey4", "cream1"],
}


def step(ramp, k):
    """Colour name at position k (0 shadow .. 1 light) of a ramp."""
    r = RAMPS[ramp] if isinstance(ramp, str) else ramp
    return r[int(max(0, min(len(r) - 1, round(k * (len(r) - 1)))))]


def level(ramp, i):
    r = RAMPS[ramp] if isinstance(ramp, str) else ramp
    return r[int(max(0, min(len(r) - 1, i)))]


def box(cv, x, y, w, h, ramp, light="left", base=2, top_light=True, outline=True):
    """Front-facing block: core tone, a lit edge toward the light, a shadow edge away from it, a top highlight,
    a contact line at the bottom and an outline on the shadow sides only."""
    x, y, w, h = int(round(x)), int(round(y)), int(round(w)), int(round(h))
    if w <= 0 or h <= 0:
        return
    cv.rect(x, y, w, h, level(ramp, base))
    e = max(1, w // 7)
    lit_x, sh_x = (x, x + w - e) if light == "left" else (x + w - e, x)
    cv.rect(lit_x, y, e, h, level(ramp, base + 1))
    cv.rect(sh_x, y, e, h, level(ramp, base - 1))
    if top_light:
        cv.rect(x, y, w, 1, level(ramp, base + 2))
    cv.rect(x, y + h - 1, w, 1, level(ramp, base - 1))
    if outline:
        cv.rect(sh_x + (e - 1 if light == "left" else 0), y, 1, h, level(ramp, base - 2))


def cylinder(cv, x, y, w, h, ramp, light="left", base=2):
    """Upright cylinder: ramp steps across its width from the lit side to the shadow side."""
    x, y, w, h = int(round(x)), int(round(y)), int(round(w)), int(round(h))
    for i in range(w):
        u = (i + 0.5) / w
        if light != "left":
            u = 1 - u
        n = math.cos((u - 0.3) * math.pi * 0.95)                 # brightest a third of the way in from the lit edge
        cv.rect(x + i, y, 1, h, level(ramp, base - 1 + round(n * 2.2)))
    cv.rect(x if light != "left" else x + w - 1, y, 1, h, level(ramp, base - 2))


def ball(cv, cx, cy, r, ramp, light=(-0.55, -0.55), base=2, outline=True, spec=True):
    """Shaded sphere from its normals: ramp bands, a specular dot, an outline in the darkest step on the shadow side."""
    r = int(round(r))
    a = cv.get()
    names = RAMPS[ramp] if isinstance(ramp, str) else ramp
    cols = np.array([cv.pal.c(n)[:3] for n in names], dtype=np.uint8)
    y, x = np.mgrid[-r:r + 1, -r:r + 1].astype(np.float32)
    d2 = x * x + y * y
    inside = d2 <= r * r + r * 0.6
    z = np.sqrt(np.clip(r * r - d2, 0, None))
    lx, ly = light
    lz = math.sqrt(max(0.05, 1 - lx * lx - ly * ly))
    ndl = (x * lx + y * ly + z * lz) / max(r, 1)
    lvl = np.clip(np.round(base + ndl * 2.6), 0, len(names) - 1).astype(int)
    if outline:
        rim = inside & (d2 >= (r - 1) * (r - 1)) & (ndl < 0.15)
        lvl[rim] = 0
    X0, Y0 = int(round(cx)) - r + cv.ox, int(round(cy)) - r + cv.oy
    ys, xs = np.where(inside)
    Y, X = ys + Y0, xs + X0
    ok = (Y >= 0) & (Y < cv.h) & (X >= 0) & (X < cv.w)
    a[Y[ok], X[ok], :3] = cols[lvl[ys[ok], xs[ok]]]
    a[Y[ok], X[ok], 3] = 255
    cv.set(a)
    if spec and r >= 4:
        cv.rect(cx + lx * r * 0.5 - 1, cy + ly * r * 0.5 - 1, 2, 2, names[-1])


def contact(cv, x, y, w, ramp, depth=2):
    """Baked ambient occlusion where an object meets a surface: darker steps of the surface ramp, narrowing down."""
    for i in range(depth):
        cv.rect(x + i * 2, y + i, max(1, w - i * 4), 1, level(ramp, i))


def lit_surface(cv, x, y, w, h, ramp, cell, light_at, radius, rng, base=1, gain=3.2, shade=None, mortar=None, jitter=0.6,
                offset_rows=True):
    """A wall or floor made of cells (bricks, boards, tiles) whose ramp step is baked from the distance to a
    practical light: a visible pool of light in exact palette colours. shade(x, y) -> steps to subtract (cast shadows)."""
    cw, ch = cell
    x, y, w, h = int(x), int(y), int(w), int(h)
    if mortar:
        cv.rect(x, y, w, h, mortar)
    row = 0
    for yy in range(y, y + h, ch):
        off = (cw // 2) if (offset_rows and row % 2) else 0
        for xx in range(x - off, x + w, cw):
            cx_, cy_ = xx + cw / 2, yy + ch / 2
            d = math.hypot((cx_ - light_at[0]), (cy_ - light_at[1]) * 1.15) / radius
            lv = base + gain * max(0.0, 1 - d) ** 1.3 + (rng.random() - 0.5) * jitter * 2
            if shade is not None:
                lv -= shade(cx_, cy_)
            x0, x1 = max(x, xx), min(x + w, xx + cw - (1 if mortar else 0))
            if x1 > x0:
                cv.rect(x0, yy, x1 - x0, min(ch - (1 if mortar else 0), y + h - yy), level(ramp, round(lv)))
        row += 1

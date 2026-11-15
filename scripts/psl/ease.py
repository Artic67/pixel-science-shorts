"""Easing library and keyframe tracks. Every curve maps 0..1 to 0..1 (overshoot curves leave the range on purpose).
Positions that come out of a track are snapped to whole pixels by the caller with snap()."""
import math

import numpy as np


def clamp01(x):
    return 0.0 if x < 0 else 1.0 if x > 1 else x


def linear(x):
    return x


def ease_in(x):
    return x * x * x


def ease_out(x):
    return 1 - (1 - x) ** 3


def ease_inout(x):
    return 4 * x * x * x if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def anticipate(x, s=1.6):
    """Pull back first, then go (anticipation)."""
    return x * x * ((s + 1) * x - s)


def overshoot(x, s=1.7):
    """Pass the target, then come back to it."""
    x -= 1
    return x * x * ((s + 1) * x + s) + 1


def anticipate_overshoot(x, s=1.4):
    s *= 1.525
    x *= 2
    if x < 1:
        return 0.5 * (x * x * ((s + 1) * x - s))
    x -= 2
    return 0.5 * (x * x * ((s + 1) * x + s) + 2)


def settle(x, bounces=2.5, decay=5.0):
    """Arrive fast, then ring down to rest (overshoot and settle)."""
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    return 1 - math.exp(-decay * x) * math.cos(2 * math.pi * bounces * x)


def bounce(x):
    n, d = 7.5625, 2.75
    if x < 1 / d:
        return n * x * x
    if x < 2 / d:
        x -= 1.5 / d
        return n * x * x + 0.75
    if x < 2.5 / d:
        x -= 2.25 / d
        return n * x * x + 0.9375
    x -= 2.625 / d
    return n * x * x + 0.984375


def step(x):
    return 0.0 if x < 1 else 1.0


EASES = {"linear": linear, "in": ease_in, "out": ease_out, "inout": ease_inout, "anticipate": anticipate,
         "overshoot": overshoot, "anticipate_overshoot": anticipate_overshoot, "settle": settle, "bounce": bounce,
         "step": step}


def ease(name, x):
    return EASES[name](clamp01(x))


def snap(v):
    """Whole-pixel position (round half away from zero so motion is symmetric)."""
    return int(math.floor(v + 0.5))


def lerp(a, b, t):
    return a + (b - a) * t


class Track:
    """Keyframes [[t, value], ...] or [[t, value, ease], ...]; the ease of a key shapes the segment that ends at it."""

    def __init__(self, keys, default_ease="inout"):
        self.keys = sorted(([float(k[0]), float(k[1]), (k[2] if len(k) > 2 else default_ease)] for k in keys),
                           key=lambda k: k[0])
        for k in self.keys:
            if k[2] not in EASES:
                raise ValueError(f"unknown ease '{k[2]}'; choose from {sorted(EASES)}")

    def at(self, t):
        ks = self.keys
        if t <= ks[0][0]:
            return ks[0][1]
        if t >= ks[-1][0]:
            return ks[-1][1]
        for a, b in zip(ks, ks[1:]):
            if a[0] <= t <= b[0]:
                x = (t - a[0]) / max(b[0] - a[0], 1e-9)
                return lerp(a[1], b[1], EASES[b[2]](x))
        return ks[-1][1]

    def times(self):
        return [k[0] for k in self.keys]


def on_twos(t, fps=24):
    """Time held on twos: sprite poses change every second frame (12 poses a second at 24 fps)."""
    f = int(math.floor(t * fps + 1e-6))
    return (f - f % 2) / fps


def smooth_noise(t, seed=0.0):
    """Deterministic smooth 1-D noise in -1..1 (for flicker and sway)."""
    return float(np.sin(t * 2.31 + seed * 12.9) * 0.5 + np.sin(t * 5.17 + seed * 4.1) * 0.3 + np.sin(t * 11.3 + seed) * 0.2)

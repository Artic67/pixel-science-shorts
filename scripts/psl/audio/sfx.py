"""Sound effects: filtered noise with fades only. No oscillators, so an effect can never be a beep.

make(name, seed) -> float32 mono at 48 kHz, peak 1.0. Names: whoosh, tick, thud, rise, sparkle, rain, splash, click, rumble."""
import numpy as np

from . import SR, band


def _fade(x, a, r):
    n = len(x)
    a, r = min(n // 2, int(a * SR)), min(n // 2, int(r * SR))
    e = np.ones(n, dtype=np.float32)
    if a:
        e[:a] = np.linspace(0, 1, a) ** 2
    if r:
        e[-r:] = np.linspace(1, 0, r) ** 2
    return x * e


def _noise(rng, dur):
    return rng.standard_normal(int(dur * SR)).astype(np.float32)


def make(name, seed=0):
    rng = np.random.default_rng(seed * 31 + sum(map(ord, name)))
    if name == "whoosh":                                    # three noise bands that swell one after another
        dur = 0.6
        out = np.zeros(int(dur * SR), dtype=np.float32)
        t = np.linspace(0, 1, len(out))
        for lo, hi, c in ((300, 900, 0.35), (900, 2600, 0.5), (2600, 7000, 0.65)):
            out += band(_noise(rng, dur), lo, hi) * np.exp(-((t - c) / 0.16) ** 2)
        x = _fade(out, 0.05, 0.15)
    elif name == "tick":
        x = _fade(band(_noise(rng, 0.03), 2500, 9000), 0.0005, 0.024)
    elif name == "click":
        x = _fade(band(_noise(rng, 0.018), 1200, 5000), 0.0005, 0.014)
    elif name == "thud":
        x = _fade(band(_noise(rng, 0.28), 90, 420), 0.002, 0.24)
    elif name == "rumble":
        x = _fade(band(_noise(rng, 1.6), 85, 300), 0.5, 0.8)
    elif name == "rise":
        dur = 1.2
        t = np.linspace(0, 1, int(dur * SR))
        x = _fade((band(_noise(rng, dur), 500, 3000) * t ** 2 + band(_noise(rng, dur), 3000, 9000) * t ** 4), 0.1, 0.06)
    elif name == "sparkle":
        dur = 0.7
        x = np.zeros(int(dur * SR), dtype=np.float32)
        for _ in range(9):
            g = _fade(band(_noise(rng, 0.05), 5000, 12000), 0.001, 0.045)
            i = int(rng.random() * (len(x) - len(g)))
            x[i:i + len(g)] += g * rng.uniform(0.4, 1.0)
        x = _fade(x, 0.01, 0.2)
    elif name == "rain":
        x = _fade(band(_noise(rng, 3.0), 1500, 9000) * 0.6 + band(_noise(rng, 3.0), 300, 1500) * 0.3, 0.6, 0.9)
    elif name == "splash":
        t = np.linspace(0, 1, int(0.5 * SR))
        x = _fade(band(_noise(rng, 0.5), 700, 6000) * np.exp(-t * 5), 0.004, 0.2)
    else:
        raise KeyError(f"unknown sfx '{name}'; have whoosh, tick, click, thud, rumble, rise, sparkle, rain, splash")
    peak = float(np.abs(x).max()) or 1.0
    return (x / peak).astype(np.float32)


NAMES = ("whoosh", "tick", "click", "thud", "rumble", "rise", "sparkle", "rain", "splash")

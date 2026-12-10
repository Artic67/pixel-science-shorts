"""Data widgets in the house style (GRAPHICS_QA_RULES section 0, R17): extruded bars, legend bars with ticks, log bars
and axes, counters, stopwatch, log time axis, split-screen A/B with one shared scale, and a textured backdrop panel
so data scenes keep detail (the Sun stopwatch scenes failed detail_density on a flat wall). Library v1.

    from psl import dataviz as D
    D.backdrop_panel(cv, 20, 120, 250, 420)                 # textured panel behind the chart
    D.log_bar(cv, x=40, base=400, w=40, h=240, value=3e4, lo=1, hi=1e6, markers={1e3: "1K"}, grow=g)
    D.split_ab(cv, left=draw_a, right=draw_b, t=t, labels=("WITH", "WITHOUT"), scale=...)  # mirrored halves"""
import math

import numpy as np

from psl.style import ACCENT, H, W, blotch, boxed, qualifier_chip, text_box, value_chip  # noqa: F401

HEAT = ("navy", "violet1", "blue0", "mauve", "rose", "salmon", "orange", "gold", "cream1", "white")
LEGEND_TXT = {2: "1X", 6: "3X", 9: "6X+"}


# from films/airplane-windows/local_aw_art.py (bar3d)
def bar3d(cv, x, y_base, w, h, front, top, side, depth=6):
    """Extruded bar: front face, a lit top face and a dark side face."""
    h = max(0, int(round(h)))
    cv.poly([(x + w, y_base), (x + w + depth, y_base - depth), (x + w + depth, y_base - h - depth), (x + w, y_base - h)], side)
    cv.poly([(x, y_base - h), (x + w, y_base - h), (x + w + depth, y_base - h - depth), (x + depth, y_base - h - depth)], top)
    if h > 0:
        cv.rect(x, y_base - h, w, h, front)
        cv.rect(x, y_base - h, 2, h, top)


# from archetypes/bk_water_art.py (box3)
def box3(cv, x, y, w, h, d, tones, dx=0.6, dy=-0.45):
    """Extruded box in oblique projection: front face (x, y, w, h), top and right faces of depth d.
    tones: (top, front, side)."""
    ox, oy = d * dx, d * dy
    cv.poly([(x, y), (x + w, y), (x + w + ox, y + oy), (x + ox, y + oy)], tones[0])
    cv.rect(x, y, w, h, tones[1])
    cv.poly([(x + w, y), (x + w + ox, y + oy), (x + w + ox, y + h + oy), (x + w, y + h)], tones[2])


# from films/acid-rain/local_ar_art.py (mult_arrow)
def hop_arrow(cv, x, y0, y1, grow=1.0, color="cream1"):
    """Curved arrow from y0 down to y1 on the right of the bar (a multiplier hop)."""
    if grow <= 0:
        return
    pts = []
    for k in np.linspace(0, grow, 18):
        yy = y0 + (y1 - y0) * k
        pts.append((x + math.sin(k * math.pi) * 22, yy))
    cv.line(pts, "ink", 4)
    cv.line(pts, color, 2)
    if grow >= 0.98:
        cv.poly([(x - 1, y1), (x + 7, y1 - 7), (x + 8, y1 + 1)], color)


# from films/airplane-windows/local_aw_art.py (legend)
def legend_bar(cv, x, y, h=120, w=10, labels=True, ramp=HEAT, ticks=LEGEND_TXT):
    """Vertical legend, one extruded swatch per band, labels at 1X, 3X, 6X+ (multiples of the plate stress)."""
    n = len(ramp)
    sh = h / n
    cv.rect(x - 3, y - 3, w + 12, h + 6, "ink")
    for k in range(n):
        yy = y + h - (k + 1) * sh
        cv.rect(x, yy, w, math.ceil(sh), ramp[k])
    cv.poly([(x + w, y), (x + w + 3, y - 3), (x + w + 3, y + h - 3), (x + w, y + h)], "slate1")
    cv.poly([(x, y), (x + w, y), (x + w + 3, y - 3), (x + 3, y - 3)], "grey1")
    if labels:
        for k, s in ticks.items():
            yy = y + h - (k + 0.5) * sh
            cv.line([(x + w + 3, yy), (x + w + 6, yy)], "grey4")
            cv.text(s, x + w + 8, yy - 4, color="cream1", outline="ink", scale=1)


# from airplane-windows/local_archetypes/bk_aw_heat.py (hlegend)
def legend_bar_h(cv, x, y, w=150, h=8, text=True, ramp=HEAT, ticks=LEGEND_TXT):
    n = len(ramp)
    sw = w / n
    cv.rect(x - 3, y - 3, w + 6, h + 9, "ink")
    for k in range(n):
        cv.rect(x + k * sw, y, math.ceil(sw), h, ramp[k])
    cv.rect(x, y + h, w, 3, "slate1")                          # extruded underside
    for k, s in (ticks.items() if text else ()):
        xx = x + (k + 0.5) * sw
        cv.line([(xx, y + h + 3), (xx, y + h + 6)], "grey4")
        cv.text(s, xx - 6 * len(s), y + h + 8, color="cream1", outline="ink", scale=2)


# from airplane-windows/local_archetypes/bk_aw_heat.py (_arrows)
def load_arrows(cv, x0, y0, w, h, t, side=0.0):
    """Load arrows: vertical hoop pull top and bottom; side > 0 adds horizontal axial arrows at half length."""
    L = 8 + 8 * abs(math.sin(t * math.pi / 1.2))
    for k in range(4):
        x = x0 + (k + 0.5) / 4 * w
        for sgn, yy in ((-1, y0 - 3), (1, y0 + h + 3)):
            cv.line([(x, yy), (x, yy + sgn * L)], "amber", 3)
            cv.poly([(x, yy + sgn * (L + 6)), (x - 5, yy + sgn * L), (x + 5, yy + sgn * L)], "amber")
    if side > 0:
        for k in range(3):
            y = y0 + (k + 0.5) / 3 * h
            for sgn, xx in ((-1, x0 + 2), (1, x0 + w - 2)):
                L2 = L * 0.5
                cv.line([(xx, y), (xx + sgn * L2, y)], "gold", 1)
                cv.poly([(xx + sgn * (L2 + 3), y), (xx + sgn * L2, y - 2), (xx + sgn * L2, y + 2)], "gold")


# from sun-explosions/local_archetypes/bk_sb_meter.py (_panel)
def backdrop_panel(cv, x0, y0, x1, y1):
    cv.rect(x0 + 8, y0 + 8, x1 - x0, y1 - y0, "ink")                       # drop shadow
    cv.poly([(x1, y0), (x1 + 6, y0 - 6), (x1 + 6, y1 - 6), (x1, y1)], "slate0")      # side face
    cv.poly([(x0, y0), (x1, y0), (x1 + 6, y0 - 6), (x0 + 6, y0 - 6)], "slate3")       # top face
    cv.rect(x0, y0, x1 - x0, y1 - y0, "slate3")
    blotch(cv, (x0, y0, x1, y1), ("slate3", "slate2", "grey0"), 61, 5.0, (0.58, 0.74))
    for y in range(y0 + 12, y1, 12):
        cv.line([(x0 + 4, y), (x1 - 4, y)], "grey0")
    for x in range(x0 + 12, x1, 12):
        cv.line([(x, y0 + 4), (x, y1 - 4)], "slate2")
    cv.rect(x0, y0, x1 - x0, 2, "grey0")


# from sun-explosions/local_archetypes/bk_sb_meter.py (_clock)
def stopwatch(cv, cx, cy, r, s):
    """Stopwatch at (cx, cy), radius r, showing s seconds: 60 ticks, red seconds hand, a 0 to 10 minute subdial."""
    cv.ellipse(cx + 4, cy + 5, r, r, "ink")
    cv.rect(cx - 6, cy - r - 9, 12, 7, "grey1")
    cv.rect(cx - 3, cy - r - 13, 6, 4, "grey3")
    cv.ellipse(cx, cy, r, r, "grey3")
    cv.ellipse(cx, cy, r - 3, r - 3, "cream1")
    cv.ellipse(cx - 6, cy - 7, r - 16, r - 18, "white", alpha=120)
    for k in range(60):
        a = k / 60 * 2 * math.pi
        L = 5 if k % 5 == 0 else 2
        cv.line([(cx + math.sin(a) * (r - 4), cy - math.cos(a) * (r - 4)),
                 (cx + math.sin(a) * (r - 4 - L), cy - math.cos(a) * (r - 4 - L))], "slate1" if k % 5 else "ink")
    m = s / 60.0                                                            # minute subdial (0 to 10 minutes)
    sx, sy, sr = cx, cy + 16, 9
    cv.ellipse(sx, sy, sr, sr, None, outline="slate3")
    am = m / 10 * 2 * math.pi
    cv.line([(sx, sy), (sx + math.sin(am) * (sr - 2), sy - math.cos(am) * (sr - 2))], "red", 2)
    a = (s % 60) / 60 * 2 * math.pi
    cv.line([(cx, cy), (cx + math.sin(a) * (r - 7), cy - math.cos(a) * (r - 7))], "red", 2)
    cv.ellipse(cx, cy, 3, 3, "ink")


# ====================================================================== new widgets (library v1)
def log_pos(v, lo, hi):
    """0..1 position of value v on a log axis from lo to hi (clamped)."""
    v = max(float(v), 1e-300)
    return min(1.0, max(0.0, (math.log10(v) - math.log10(lo)) / (math.log10(hi) - math.log10(lo))))


def log_axis(cv, x, y0, y1, lo, hi, ticks=None, side=1, color="grey4", label_scale=1):
    """Vertical log axis from y0 (lo, bottom) to y1 (hi, top) at x. ticks: {value: label}; default one per decade.
    side +1 puts labels to the right. Returns value -> y."""
    ticks = ticks or {10 ** k: _short(10 ** k) for k in range(int(math.floor(math.log10(lo))), int(math.ceil(math.log10(hi))) + 1)}
    cv.line([(x, y0), (x, y1)], color)
    ymap = lambda v: y0 + (y1 - y0) * log_pos(v, lo, hi)
    for v, s in ticks.items():
        yy = ymap(v)
        cv.line([(x, yy), (x + 3 * side, yy)], color)
        if s:
            tx = x + 5 if side > 0 else x - 5 - 6 * len(s) * label_scale
            cv.text(s, tx, yy - 4, color="cream1", outline="ink", scale=label_scale)
    return ymap


def _short(v):
    for d, s in ((1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K")):
        if abs(v) >= d:
            n = v / d
            return f"{n:g}{s}"
    return f"{v:g}"


def log_bar(cv, x, base, w, h, value, lo, hi, markers=None, grow=1.0, colors=("amber", "gold", "orange"),
            qualifier=True, axis=True, depth=6):
    """Extruded bar on a log scale: height = log position of value (times grow 0..1) of h px above base. markers:
    {value: label} drawn as ticks on the axis at the left. qualifier: a 'LOG SCALE' chip above the axis. Returns the
    bar's top y."""
    if axis:
        log_axis(cv, x - 6, base, base - h, lo, hi, ticks=markers, side=-1)
    hh = h * log_pos(value, lo, hi) * max(0.0, min(1.0, grow))
    bar3d(cv, x, base, w, hh, colors[0], colors[1], colors[2], depth)
    if qualifier:
        qualifier_chip(cv, "LOG SCALE", x - 6, base - h - 16)
    return base - hh


def bars(cv, x, base, values, w=30, gap=12, h=220, vmax=None, colors=None, labels=None, grow=1.0, depth=6):
    """Row of extruded bars on a linear scale (R17 top and side faces). colors: list of (front, top, side)."""
    vmax = vmax or max(values) or 1
    colors = colors or [("slate3", "grey3", "slate1")] * len(values)
    tops = []
    for i, v in enumerate(values):
        xx = x + i * (w + gap)
        hh = h * v / vmax * max(0.0, min(1.0, grow))
        bar3d(cv, xx, base, w, hh, *colors[i], depth)
        if labels:
            cv.text(labels[i], xx + w // 2 - 3 * len(labels[i]), base + 4, color="cream1", outline="ink")
        tops.append(base - hh)
    return tops


def counter(cv, x, y, value, unit="", fmt="{:,.0f}", accent=True):
    """Counter in a chip: the live number in the accent colour. Returns the chip box."""
    s = fmt.format(value) + (f" {unit}" if unit else "")
    return value_chip(cv, s, x, y, accent=accent)


def time_axis_log(cv, x0, x1, y, lo_s, hi_s, marks=None, color="grey4"):
    """Horizontal log time axis from lo_s to hi_s seconds with labelled marks {seconds: label}
    (default: 1 S, 1 MIN, 1 H, 1 DAY, 1 YR, 1K YR inside the range). Returns seconds -> x."""
    default = {1: "1S", 60: "1MIN", 3600: "1H", 86400: "1DAY", 3.156e7: "1YR", 3.156e10: "1KYR", 3.156e13: "1MYR"}
    marks = marks or {k: v for k, v in default.items() if lo_s <= k <= hi_s}
    cv.line([(x0, y), (x1, y)], color)
    xmap = lambda s: x0 + (x1 - x0) * log_pos(s, lo_s, hi_s)
    for s, lab in marks.items():
        xx = xmap(s)
        cv.line([(xx, y - 2), (xx, y + 2)], color)
        cv.text(lab, xx - 3 * len(lab), y + 5, color="cream1", outline="ink")
    return xmap


def timeline(cv, x0, x1, y, events, t_lo, t_hi, color="grey4"):
    """Linear timeline: events [(time, label)] as ticks with labels alternating above and below."""
    cv.line([(x0, y), (x1, y)], color)
    for i, (tt, lab) in enumerate(events):
        xx = x0 + (x1 - x0) * (tt - t_lo) / max(1e-9, t_hi - t_lo)
        cv.line([(xx, y - 3), (xx, y + 3)], ACCENT if i == len(events) - 1 else color)
        cv.text(lab, xx - 3 * len(lab), y - 13 if i % 2 else y + 6, color="cream1", outline="ink")


SPLIT_X = W // 2


def split_ab(cv, left, right, t, labels=("A", "B"), divider="grey4", scale=None, label_y=78):
    """Split-screen A/B (house style): a thin light divider, mirrored halves, labels at the top of each half and one
    shared scale or axis below. left/right: draw(cv, t, x0, x1) for their half; scale: draw(cv, t, x0, x1) across the
    full width (the shared axis). Both halves are clipped to their side."""
    from psl.canvas import Canvas
    for fn, x0, x1 in ((left, -cv.ox, SPLIT_X), (right, SPLIT_X + 1, W + cv.ox)):
        sub = Canvas(cv.w, cv.h, cv.pal, ox=cv.ox, oy=cv.oy)
        fn(sub, t, max(0, x0), min(W, x1))
        a = np.array(sub.im)
        lo, hi = x0 + cv.ox, x1 + cv.ox
        a[:, :max(0, lo)] = 0
        a[:, max(0, hi):] = 0
        base = np.array(cv.im)
        m = a[..., 3:4].astype(np.float32) / 255
        base[..., :3] = (base[..., :3] * (1 - m) + a[..., :3] * m).astype(np.uint8)
        base[..., 3] = np.maximum(base[..., 3], a[..., 3])
        cv.set(base)
    cv.rect(SPLIT_X, -cv.oy, 1, H + 2 * cv.oy, divider)
    for lab, cx in (() if labels is None else ((labels[0], SPLIT_X // 2), (labels[1], SPLIT_X + SPLIT_X // 2))):
        x0, y0, x1, y1 = text_box(cv, lab, 0, 0)
        boxed(cv, lab, cx - (x1 - x0) // 2, label_y)
    if scale is not None:
        scale(cv, t, 0, W)
